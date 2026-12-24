# Sandiq_99_Bot

A beginner-friendly Telegram bot that monitors one TikTok LIVE account and sends a Telegram notification when TikTokLive emits a supported `EnvelopeEvent`.

## What it does

- Uses the Telegram Bot API through `python-telegram-bot`.
- Uses `TikTokLive` 7.0.1 to read LIVE WebSocket events.
- Registers the documented `EnvelopeEvent` listener.
- Sends the TikTok username and LIVE URL with each new envelope notification.
- Uses an in-memory set of envelope IDs to suppress duplicate events.
- Reads all secrets and account settings from environment variables.

This project is **not guaranteed to detect every TikTok treasure-box or envelope variant**. TikTokLive is an unofficial reverse-engineered API, and TikTok can change its protocol. The code does not claim that a specific envelope gift or regional variant is supported unless TikTokLive emits `EnvelopeEvent`.

## Requirements

- Python 3.10 or newer
- A Telegram bot token from [BotFather](https://t.me/BotFather)
- A numeric Telegram chat/group/channel ID
- A TikTok username for the account you want to monitor

## Telegram setup

1. Start a chat with [BotFather](https://t.me/BotFather).
2. Run `/newbot` and follow the prompts.
3. Copy the bot token.
4. Start a chat with your bot, or add it to a group.
5. Get the chat ID. For a private chat, a bot such as `@userinfobot` can help. For a group, add your bot and verify the group ID reported by your chosen bot/Telegram API client.

Keep `TELEGRAM_BOT_TOKEN` private. Anyone with the token can control the bot.

## Local setup

```bash
git clone https://github.com/hezret100-sys/sandiq-99-bot.git
cd sandiq-99-bot
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:

```dotenv
TELEGRAM_BOT_TOKEN=123456789:your-real-token
TELEGRAM_CHAT_ID=-1001234567890
TIKTOK_USERNAME=example_username
POLL_INTERVAL_SECONDS=30
LOG_LEVEL=INFO
```

Do not include `@` in `TIKTOK_USERNAME`; `@` is accepted and removed by the code, but a plain username is simpler.

Start the bot:

```bash
python main.py
```

In Telegram, use:

- `/start`
- `/help`
- `/status`

## Cloud server deployment

Example with a Linux server:

```bash
sudo apt update
sudo apt install -y python3 python3-venv git
git clone https://github.com/hezret100-sys/sandiq-99-bot.git
cd sandiq-99-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
nano .env
python main.py
```

For a persistent process, use `systemd`. Create `/etc/systemd/system/sandiq-99-bot.service`:

```ini
[Unit]
Description=Sandiq_99_Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/sandiq-99-bot
EnvironmentFile=/opt/sandiq-99-bot/.env
ExecStart=/opt/sandiq-99-bot/.venv/bin/python /opt/sandiq-99-bot/main.py
Restart=always
RestartSec=10
User=bot

[Install]
WantedBy=multi-user.target
```

Then run:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sandiq-99-bot
sudo systemctl status sandiq-99-bot
sudo journalctl -u sandiq-99-bot -f
```

Adjust `/opt/sandiq-99-bot` and `User=bot` to your server setup. Restrict `.env` permissions:

```bash
chmod 600 /opt/sandiq-99-bot/.env
```

## Duplicate prevention

The bot uses `envelope_info.envelope_id` when available. If an event has no envelope ID, it creates a SHA-256 digest of the event representation. It keeps 2,000 recent IDs in memory. Duplicate protection resets whenever the process restarts or after the cache reaches 2,000 entries.

## Troubleshooting

- `Missing required environment variable`: copy `.env.example` to `.env` and fill every required value.
- `TELEGRAM_CHAT_ID must be an integer chat ID`: remove quotes and provide the numeric ID, including a leading `-` for groups if present.
- `User is offline`: the configured account is not broadcasting at the moment. The bot retries every `POLL_INTERVAL_SECONDS`.
- TikTok connection or CAPTCHA errors: TikTokLive is unofficial and network/TikTok conditions can block or change the connection. Review the logs rather than assuming an envelope is supported.
