set -eu
umask 077
apk add --no-cache whisper.cpp ffmpeg curl ca-certificates
mkdir -p /root/voice-bot /root/stt
chmod 700 /root/voice-bot /root/stt
cd /root/stt
model=ggml-large-v3-turbo.bin
digest=1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69
if [ ! -f "$model" ]; then
    curl -fsSL --retry 3 --max-time 900 -o "$model.part" \
        "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/$model"
    echo "$digest  $model.part" | sha256sum -c -
    mv "$model.part" "$model"
else
    echo "$digest  $model" | sha256sum -c -
fi
