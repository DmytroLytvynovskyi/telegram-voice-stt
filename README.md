# Telegram Voice STT

Приватний Telegram-бот для розпізнавання голосових на Android. Приймає звичайні й переслані голосові в приватному чаті, ставить їх у чергу та повертає текст відправнику. Розпізнавання виконує whisper.cpp на телефоні. Для роботи потрібен інтернет до Telegram.

## Використання

1. Відкрийте свого бота й натисніть Start.
2. Надішліть голосове до 5 хвилин і 20 МіБ.
3. Дочекайтеся повідомлення про чергу та транскрипції. Довгі відповіді надходять частинами.

Доступ за числовими Telegram ID для одного або двох користувачів. Telegram зберігає оригінал і відповідь у чаті. На телефоні бот використовує тимчасові файли й SQLite для черги. Текст і аудіо не передаються зовнішнім сервісам розпізнавання.

## Розгортання

Перевірене середовище — Samsung Galaxy S21 FE, Android 16, Homedroid 1.3.0, Alpine 3.25 ARM64, Python 3.14, whisper.cpp 1.9.6, FFmpeg 9.1. Потрібні комп’ютер із Python 3, OpenSSH, доступ до панелі Homedroid та близько 3 ГБ вільного місця на телефоні.

### 1. Підготовка

У [BotFather](https://t.me/BotFather) створіть бота командою `/newbot`. Збережіть токен приватно. Потрібен числовий ID кожного користувача, а не username. Для роботи через long polling використовуйте один екземпляр бота без webhook.

Запустіть Homedroid. У Settings → SSH public keys додайте публічний ключ ПК. Перевірте підключення, звіривши відбиток SSH-сервера. У прикладах замініть адресу на адресу телефона.

```powershell
$phone = '192.168.1.100'
ssh -p 8022 "homedroid@$phone"
```

### 2. Збірка й запуск

У корені проєкту виконайте `python build.py`. У панелі Homedroid відкрийте **Deployments → New deployment → Upload an archive**. Заповніть поля й завантажте `dist/voice-bot.zip`.

| Поле | Значення |
|---|---|
| Name | voice-bot |
| Port | 19488 або інший вільний |
| Runtime | Python |
| Build command | `sh install.sh` |
| Start command | `.venv/bin/python voice_bot.py` |

Homedroid вимагає номер порту для розгортання. Бот використовує тільки вихідні HTTPS-запити. Під час першого розгортання Homedroid готує Alpine й Python. Скрипт встановлює пакети, завантажує мультимовну модель Large v3 Turbo (1,62 ГБ) і перевіряє SHA-256. Дочекайтеся `Voice bot waiting for configuration` у журналі.

### 3. Налаштування доступу

У PowerShell із кореня проєкту запустіть команду. Введіть перший ID, за бажанням другий ID та токен у прихованому полі. Порожній другий ID дозволяє стартувати з одним користувачем.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\set-voice-bot.ps1 -Phone $phone
```

Для додавання другого користувача пізніше

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\add-voice-user.ps1 -Phone $phone
```

Скрипти використовують SSH на порту 8022 і каталог штатного Alpine в Homedroid 1.3.0. Конфігурація зберігається поза каталогом розгортання. Бот підхоплює другий ID під час чергового опитування. Після появи `Voice bot polling` надішліть коротке голосове.

## Оновлення

Повторно виконайте `python build.py` і завантажте ZIP у вкладці Upload поточного розгортання. Для переходу з експериментального запуску спочатку зупиніть старий екземпляр. Збережіть каталог `/root/voice-bot` у штатному Alpine. Заміна токена потребує перезапуску.

[Архітектура та експлуатація](ARCHITECTURE.md) · [План розвитку](ROADMAP.md)

## Джерела

[Homedroid](https://github.com/sudiptacmd/homedroid/tree/v1.3.0) · [Telegram Bot API](https://core.telegram.org/bots/api) · [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [Моделі](https://huggingface.co/ggerganov/whisper.cpp/tree/main)
