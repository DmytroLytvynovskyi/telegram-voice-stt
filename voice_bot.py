import json
import logging
import os
from pathlib import Path
import sqlite3
import shutil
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
MAX_SECONDS = 300
CHUNK_SIZE = 2000
MESSAGES = {
    "en": {
        "help": "Send or forward a voice message up to 5 minutes and 20 MiB.",
        "limit": "Voice messages are limited to 5 minutes and 20 MiB.",
        "queued": "Voice message queued. I will send the transcript when it is ready.",
        "empty": "No speech detected.",
        "failed": "Could not process the voice message. Please send it again.",
    },
    "uk": {
        "help": "Надішліть або перешліть голосове до 5 хвилин і 20 МБ.",
        "limit": "Ліміт голосового — 5 хвилин і 20 МБ.",
        "queued": "Голосове в черзі. Надішлю текст після розпізнавання.",
        "empty": "Не вдалося розпізнати мовлення.",
        "failed": "Не вдалося обробити голосове. Надішліть його ще раз.",
    },
}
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
    api("sendMessage", chat_id=chat, text=text)


def transcribe(file_id):
    remote = api("getFile", file_id=file_id)["file_path"]
    with tempfile.TemporaryDirectory(dir=HOME, prefix="stt-") as directory:
        source = Path(directory) / "voice.ogg"
        wav = source.with_suffix(".wav")
        with urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{remote}", timeout=60) as response:
            data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("File too large")
        source.write_bytes(data)
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file",
            "-f", "ogg", "-c:a", "opus", "-i", str(source), "-map", "0:a:0",
            "-t", str(MAX_SECONDS + 1), "-fs", "10000000",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav),
        ], check=True, timeout=120, stderr=subprocess.DEVNULL)
        with wave.open(str(wav)) as stream:
            seconds = stream.getnframes() / stream.getframerate()
        if not 0 < seconds <= MAX_SECONDS:
            raise ValueError("Invalid duration")
        subprocess.run([
            "whisper-cli", "-m", str(MODEL), "-f", str(wav), "-l", "auto",
            "-t", "4", "-ac", "600" if seconds <= 11 else "0",
            "-nt", "-otxt", "-of", str(source),
        ], check=True, timeout=3600, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return Path(str(source) + ".txt").read_text().strip()


def deliver(db, update, chat, text, sent, failures):
    for start in range(sent, len(text), CHUNK_SIZE):
        try:
            send(chat, text[start:start + CHUNK_SIZE])
        except Exception as error:
            if isinstance(error, HTTPError) and error.code in (400, 403):
                logging.warning("Recipient unavailable: %d", error.code)
                break
            delay = min(300, 10 * 2 ** min(failures, 5))
            logging.warning("Delivery deferred: %s", type(error).__name__)
            with db:
                db.execute("UPDATE jobs SET retry_at=?, failures=failures+1 WHERE id=?",
                           (int(time.time()) + delay, update))
            return
        with db:
            db.execute("UPDATE jobs SET sent=?, failures=0 WHERE id=?",
                       (start + CHUNK_SIZE, update))
        failures = 0
    with db:
        db.execute("DELETE FROM jobs WHERE id=?", (update,))


def worker():
    db = sqlite3.connect(HOME / "queue.db")
    while True:
        job = db.execute(
            "SELECT id, chat, file, sent, failures, language FROM jobs "
            "WHERE retry_at <= ? ORDER BY id LIMIT 1",
            (int(time.time()),),
        ).fetchone()
        if not job:
            time.sleep(1)
            continue
        update, chat, file_id, sent, failures, language = job
        if chat in ALLOWED:
            try:
                text = transcribe(file_id) or MESSAGES[language]["empty"]
            except Exception as error:
                logging.warning("STT failed: %s", type(error).__name__)
                text = MESSAGES[language]["failed"]
            deliver(db, update, chat, text, sent, failures)
            continue
        with db:
            db.execute("DELETE FROM jobs WHERE id=?", (update,))


def accept(db, update):
    message = update.get("message", {})
    chat = message.get("chat", {})
    user = message.get("from", {}).get("id")
    if chat.get("type") != "private" or user not in ALLOWED or chat.get("id") != user:
        return
    tag = message["from"].get("language_code") or ""
    language = "uk" if tag.lower().split("-", 1)[0] == "uk" else "en"
    voice = message.get("voice")
    if not voice:
        send(user, MESSAGES[language]["help"])
    elif voice["duration"] > MAX_SECONDS or voice.get("file_size", 0) > MAX_BYTES:
        send(user, MESSAGES[language]["limit"])
    else:
        with db:
            inserted = db.execute(
                "INSERT OR IGNORE INTO jobs(id,chat,file,language) VALUES (?,?,?,?)",
                (update["update_id"], user, voice["file_id"], language),
            ).rowcount
        if inserted:
            send(user, MESSAGES[language]["queued"])


def prepare_queue(db):
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, chat INTEGER, file TEXT)")
        columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
        if "language" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN language TEXT NOT NULL DEFAULT 'en'")
        for column in ("sent", "retry_at", "failures"):
            if column not in columns:
                db.execute(f"ALTER TABLE jobs ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0")


if __name__ == "__main__":
    import fcntl

    os.umask(0o077)
    lock = (HOME / "bot.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    for folder in HOME.glob("stt-????????"):
        if folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder)
    logging.info("Voice bot waiting for configuration")
    while not (HOME / "config.json").is_file():
        time.sleep(5)
    config = json.loads((HOME / "config.json").read_text())
    TOKEN = config["token"]
    ALLOWED = set(config["users"])
    if len(ALLOWED) not in (1, 2) or not all(type(uid) is int and uid > 0 for uid in ALLOWED):
        raise SystemExit("One or two Telegram user IDs required")
    db = sqlite3.connect(HOME / "queue.db")
    prepare_queue(db)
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
