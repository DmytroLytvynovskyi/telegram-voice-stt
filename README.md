# Telegram Voice STT

A Telegram bot that transcribes original and forwarded voice messages locally on Android using whisper.cpp and FFmpeg. It accepts one or two authorized users and replies only in the sender's private chat.

## Usage

The bot sends status messages in Ukrainian when Telegram reports a Ukrainian interface for the sender. All other languages and missing language codes default to English. Whisper detects the spoken language independently.

Tap **Start** and send a voice message up to 5 minutes long and 20 MiB in size. The bot confirms that it queued the message and sends the transcript when ready. Long replies arrive in several parts.

The phone needs internet access to Telegram. Recognition runs locally without an external AI service. Telegram retains the original message and reply in the chat.

## Deployment

The working prototype runs on a Samsung Galaxy S21 FE with Android 16, Homedroid 1.3.0, Alpine Linux 3.25 ARM64, Python 3.14, whisper.cpp 1.9.6 and FFmpeg 9.1. The standalone ZIP deployment still needs a clean installation test.

### 1. Prepare the phone and bot

Allow about 3 GB of free storage. Install Python 3 and OpenSSH on your computer. Create a bot with `/newbot` in [BotFather](https://t.me/BotFather). Keep its token private. Collect the numeric Telegram user ID of each authorized user. Run only one polling instance per token and disable any existing webhook.

Start Homedroid and add your computer's SSH public key under **Settings → SSH public keys**. Replace the example address with your phone's LAN address. Verify the SSH host fingerprint before accepting it.

```powershell
$phone = '192.168.1.100'
ssh -p 8022 "homedroid@$phone"
```

### 2. Build and deploy

Run `python build.py` from the repository root. In Homedroid, open **Deployments → New deployment → Upload an archive**. Set these fields and upload `dist/voice-bot.zip`.

| Field | Value |
|---|---|
| Name | voice-bot |
| Port | 19488 or another unused port |
| Runtime | Python |
| Build command | `sh install.sh` |
| Start command | `.venv/bin/python voice_bot.py` |

Homedroid requires a port number. The bot only makes outbound HTTPS requests. Homedroid prepares Alpine and Python. The build installs dependencies, downloads the multilingual Large v3 Turbo model (1.62 GB) and verifies its SHA-256 checksum. Wait for `Voice bot waiting for configuration` in the deployment log.

### 3. Configure access

From the repository root in the same PowerShell session, run the setup script. Enter your numeric ID, an optional second ID and the bot token at the masked prompt.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\set-voice-bot.ps1 -Phone $phone
```

If you skipped the second ID, add it later without re-entering the token.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\add-voice-user.ps1 -Phone $phone
```

The scripts use SSH port 8022 and the standard Alpine directory in Homedroid 1.3.0. The bot reads the second ID on its next polling cycle. Once the log shows `Voice bot polling`, send a short voice message.

## Updates

Run `python build.py` again and upload the new ZIP through the existing deployment's **Upload** tab. Keep `/root/voice-bot` intact. When migrating from the prototype, stop the previous polling process first. Restart the bot after replacing its token.

[Architecture and troubleshooting](ARCHITECTURE.md) · [Roadmap](ROADMAP.md)

## References

[Homedroid](https://github.com/sudiptacmd/homedroid/tree/v1.3.0) · [Telegram Bot API](https://core.telegram.org/bots/api) · [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [Models](https://huggingface.co/ggerganov/whisper.cpp/tree/main)
