# Architecture and operations

Telegram → long polling → private chat and user ID checks → SQLite queue → single worker → FFmpeg → whisper.cpp → reply to the sender.

## Data

| Path in Homedroid Alpine | Purpose |
|---|---|
| /root/voice-bot/config.json | Token and authorized user IDs |
| /root/voice-bot/second.id | Optional second ID added later |
| /root/voice-bot/queue.db | Update, chat and Telegram file IDs, delivery progress and reply language |
| /root/stt/ggml-large-v3-turbo.bin | Local model |

The configuration directory uses mode 700 and new files use mode 600. Keep credentials, queue data and recordings out of Git. The phone administrator can access temporary files during processing. Telegram bots use regular private chats.

The bot accepts a message only if the sender is authorized and their ID matches the private chat ID. The worker checks the ID again before processing. A single Whisper process limits peak RAM use. Additional messages wait in the queue.

FFmpeg reads local Ogg Opus files and converts audio to 16 kHz mono 16-bit PCM. It caps decoding at 301 seconds and approximately 10 MB. The extra second lets the bot reject recordings over five minutes. Whisper uses four threads, automatic language detection and an audio context of 600 for clips up to 11 seconds. Longer clips use the default context. Detection selects one primary language for the entire recording. Mixed-language phrases may contain errors.

## Recovery

Homedroid restarts failed processes. Enable Homedroid autostart for recovery after an Android reboot. Check deployment status after unlocking the phone. A file lock prevents concurrent instances in the same data directory. At startup the bot removes stale `stt-*` working directories. Older versions used `tmp*` directories.

The bot upgrades the existing SQLite queue in place. It records progress after each delivered chunk and defers failed deliveries for 10 seconds to 5 minutes, allowing other jobs to run. A retry regenerates the transcript from the original voice message. If the text changes, the saved offset may fall at a different word. A crash between Telegram accepting a chunk and the database update can duplicate that chunk.

| Symptom | Check |
|---|---|
| Waiting for configuration | Confirm that config.json exists in the standard Alpine environment |
| Polling failed | Check connectivity, token, webhook and competing instances |
| No reply | Verify the numeric ID, private chat and voice message format |
| STT failed | Check the model, FFmpeg, whisper-cli, available RAM and disk space |
| Slow response | Check queue length, CPU load and recording duration |

## Measurements

On a Samsung Galaxy S21 FE, an 11-second English clip took 47 seconds with context 600 and 78 seconds with the default context. Peak RAM was about 1.75 and 1.80 GiB respectively. The first 5.8-second Telegram voice message took nearly two minutes with automatic language detection. These are individual observations.

Copy stt_bench.py and a sample recording to Alpine to repeat the measurement. The script prints the transcript to the terminal, so use a non-sensitive sample.

```sh
python3 stt_bench.py sample.ogg uk /root/stt/ggml-large-v3-turbo.bin --audio-context 600
```
