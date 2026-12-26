"""Local comparison of multilingual Whisper models on a single audio file."""
import argparse
import json
from pathlib import Path
import os
import subprocess
import tempfile
import time
import wave


def cpu_temperature():
    values = []
    for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
        try:
            if (zone / "type").read_text().strip().startswith("cpu-0-0-usr"):
                values.append(int((zone / "temp").read_text()) / 1000)
        except (OSError, ValueError):
            continue
    return max(values, default=None)


def benchmark(audio, language, models, threads, audio_context):
    with tempfile.TemporaryDirectory() as directory:
        wav = Path(directory) / "speech.wav"
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(audio),
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav),
        ], check=True)
        with wave.open(str(wav)) as stream:
            duration = stream.getnframes() / stream.getframerate()
        if not duration:
            raise ValueError("Empty audio")
        for model in models:
            output = Path(directory) / model.stem
            start_temp = cpu_temperature()
            started = time.monotonic()
            with tempfile.TemporaryFile() as errors:
                child = subprocess.Popen([
                    "whisper-cli", "-m", str(model), "-f", str(wav), "-l", language,
                    "-ac", str(audio_context),
                    "-t", str(threads), "-nt", "-otxt", "-of", str(output),
                ], stdout=subprocess.DEVNULL, stderr=errors)
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
                elapsed = time.monotonic() - started
                if child.returncode:
                    errors.seek(0)
                    raise RuntimeError(errors.read().decode(errors="replace")[-500:])
            print(json.dumps({
                "model": model.name, "language": language, "audio_s": round(duration, 2),
                "audio_context": audio_context, "threads": threads,
                "elapsed_s": round(elapsed, 2), "real_time_factor": round(elapsed / duration, 2),
                "peak_rss_mib": round(usage.ru_maxrss / 1024, 1),
                "cpu_before_c": start_temp, "cpu_after_c": cpu_temperature(),
                "text": output.with_suffix(".txt").read_text().strip(),
            }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("language", choices=["uk", "en", "pl", "auto"])
    parser.add_argument("models", nargs="+", type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--audio-context", type=int, default=0)
    args = parser.parse_args()
    benchmark(args.audio, args.language, args.models, args.threads, args.audio_context)
