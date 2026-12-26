from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


root = Path(__file__).resolve().parent
target = root / "dist" / "voice-bot.zip"
target.parent.mkdir(exist_ok=True)
with ZipFile(target, "w", ZIP_DEFLATED) as archive:
    for name in ("voice_bot.py", "install.sh"):
        archive.writestr(name, (root / name).read_bytes().replace(b"\r\n", b"\n"))
print(target)
