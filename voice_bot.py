import json
import logging
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import wave


HOME = Path("/root/voice-bot")
MODEL = Path("/root/stt/ggml-large-v3-turbo.bin")
MAX_BYTES = 20 * 1024 * 1024
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")


def api(method, **params):
    request = Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}",
        json.dumps(params).encode(), {"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    if not result["ok"]:
        raise RuntimeError("Telegram request failed")
    return result["result"]


def send(chat, text):
    for start in range(0, len(text), 2000):
        api("sendMessage", chat_id=chat, text=text[start:start + 2000])


def transcribe(file_id):
    remote = api("getFile", file_id=file_id)["file_path"]
    with tempfile.TemporaryDirectory(dir=HOME) as directory:
        source = Path(directory) / "voice.ogg"
        wav = source.with_suffix(".wav")
        with urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{remote}", timeout=60) as response:
            data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("File too large")
        source.write_bytes(data)
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(source),
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav),
        ], check=True, timeout=120, stderr=subprocess.DEVNULL)
        with wave.open(str(wav)) as stream:
            seconds = stream.getnframes() / stream.getframerate()
        if not 0 < seconds <= 300:
            raise ValueError("Invalid duration")
        subprocess.run([
            "whisper-cli", "-m", str(MODEL), "-f", str(wav), "-l", "auto",
            "-t", "4", "-ac", "600" if seconds <= 11 else "0",
            "-nt", "-otxt", "-of", str(source),
        ], check=True, timeout=3600, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return Path(str(source) + ".txt").read_text().strip()


def worker():
    db = sqlite3.connect(HOME / "queue.db")
    while True:
        job = db.execute("SELECT id, chat, file FROM jobs ORDER BY id LIMIT 1").fetchone()
        if not job:
            time.sleep(1)
            continue
        update, chat, file_id = job
        if chat in ALLOWED:
            try:
                text = transcribe(file_id) or "No speech detected."
            except Exception as error:
                logging.warning("STT failed: %s", type(error).__name__)
                text = "Could not process the voice message. Please send it again."
            while True:
                try:
                    send(chat, text)
                    break
                except HTTPError as error:
                    if error.code in (400, 403):
                        logging.warning("Recipient unavailable: %d", error.code)
                        break
                    time.sleep(10)
                except Exception as error:
                    logging.warning("Delivery failed: %s", type(error).__name__)
                    time.sleep(10)
        with db:
            db.execute("DELETE FROM jobs WHERE id=?", (update,))


def accept(db, update):
    message = update.get("message", {})
    chat = message.get("chat", {})
    user = message.get("from", {}).get("id")
    if chat.get("type") != "private" or user not in ALLOWED or chat.get("id") != user:
        return
    voice = message.get("voice")
    if not voice:
        send(user, "Send or forward a voice message up to 5 minutes and 20 MiB.")
    elif voice["duration"] > 300 or voice.get("file_size", 0) > MAX_BYTES:
        send(user, "Voice messages are limited to 5 minutes and 20 MiB.")
    else:
        with db:
            db.execute("INSERT OR IGNORE INTO jobs VALUES (?,?,?)",
                       (update["update_id"], user, voice["file_id"]))
        send(user, "Voice message queued. I will send the transcript when it is ready.")


if __name__ == "__main__":
    os.umask(0o077)
    logging.info("Voice bot waiting for configuration")
    while not (HOME / "config.json").is_file():
        time.sleep(5)
    config = json.loads((HOME / "config.json").read_text())
    TOKEN = config["token"]
    ALLOWED = set(config["users"])
    if len(ALLOWED) not in (1, 2) or not all(type(uid) is int and uid > 0 for uid in ALLOWED):
        raise SystemExit("One or two Telegram user IDs required")
    db = sqlite3.connect(HOME / "queue.db")
    db.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, chat INTEGER, file TEXT)")
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    logging.info("Voice bot polling")
    offset = None
    while thread.is_alive():
        try:
            updates = api("getUpdates", offset=offset, timeout=25, allowed_updates=["message"])
            if len(ALLOWED) == 1 and (HOME / "second.id").is_file():
                second = int((HOME / "second.id").read_text())
                if second > 0:
                    ALLOWED.add(second)
            for update in updates:
                accept(db, update)
                offset = update["update_id"] + 1
        except Exception as error:
            logging.warning("Polling failed: %s", type(error).__name__)
            time.sleep(5)
    raise SystemExit(1)
