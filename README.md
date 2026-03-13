# Claude Telegram Bot

A Telegram bot that gives you mobile access to Claude AI and your server. No API key needed — runs on your Claude Max/Pro subscription via the Claude CLI.

## How It Works

```
You (Telegram) → Bot (Python on your server) → Claude CLI → Claude (your subscription)
```

No API key. No extra cost. Uses your existing Claude plan.

## Features

- **Chat with Claude** — send any message, get Claude responses
- **Run shell commands** — `/run df -h` executes on your server
- **System health** — `/status` shows disk, memory, uptime
- **Tail logs** — `/logs nginx` for any systemd service
- **Send files to phone** — `/send /path/to/file` downloads via Telegram
- **Push files to laptop** — `/push /path/to/file ~/Desktop/`
- **Navigate filesystem** — `/cd`, `/ls`, `/pwd`
- **Git operations** — `/git status`, `/git log`, `/git diff`
- **Photo/file analysis** — send images or files for Claude to analyze
- **Conversation export** — `/export` downloads chat as markdown

## Quick Start

### 1. Install Claude CLI on your server

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

Then authenticate with your Claude account:

```bash
claude auth login
```

Verify it worked:

```bash
claude auth status
```

### 2. Get a Telegram bot token

1. Open Telegram, search for **@BotFather**
2. Send `/newbot`, follow the prompts
3. Copy the token it gives you

### 3. Get your Telegram user ID

1. Open Telegram, search for **@userinfobot**
2. Send `/start`
3. It replies with your user ID number

### 4. Clone and set up

```bash
git clone https://github.com/dreybuilds/claude-telegram-bot.git
cd claude-telegram-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 5. Configure

```bash
cp .env.example .env
```

Edit `.env` with your values:

```
TELEGRAM_BOT_TOKEN=your-token-from-botfather
ALLOWED_USER_IDS=your-telegram-user-id
```

### 6. Run it

```bash
source venv/bin/activate
python3 bot.py
```

### 7. Run 24/7 with systemd (recommended for VPS)

Create the service file — adjust paths to match where you cloned the repo:

```bash
sudo tee /etc/systemd/system/claude-telegram-bot.service << 'EOF'
[Unit]
Description=Claude Telegram Bot
After=network.target

[Service]
Type=simple
User=YOUR_USERNAME
WorkingDirectory=/path/to/claude-telegram-bot
ExecStart=/path/to/claude-telegram-bot/venv/bin/python3 bot.py
Restart=always
RestartSec=10
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable claude-telegram-bot
sudo systemctl start claude-telegram-bot
```

## Commands

| Command | What it does |
|---------|-------------|
| `/run <cmd>` | Execute shell command on server |
| `/status` | System health (disk, memory, uptime) |
| `/logs <service>` | Tail systemd service logs |
| `/send <path>` | Send file to Telegram (download to phone) |
| `/push <path>` | SCP file to laptop (requires SSH setup) |
| `/cd <path>` | Change directory |
| `/ls [path]` | List files |
| `/pwd` | Current directory |
| `/git status\|log\|diff` | Git operations |
| `/new` | Fresh conversation |
| `/clear` | Wipe conversation history |
| `/export` | Download conversation as .md |

Or just send a message — Claude responds naturally.

## Push-to-Laptop Setup (optional)

The `/push` command lets you SCP files from your server to another machine. To set it up:

1. Generate an SSH key on your server: `ssh-keygen -t ed25519`
2. Copy the public key to your laptop: `ssh-copy-id user@your-laptop-ip`
3. Add an SSH config alias on your server (`~/.ssh/config`):
   ```
   Host my-laptop
       HostName your-laptop-ip
       User your-username
   ```
4. Set `LAPTOP_SSH=my-laptop` in your `.env`

## Configuration

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | Yes | — | Bot token from @BotFather |
| `ALLOWED_USER_IDS` | Yes | — | Comma-separated Telegram user IDs |
| `WORKSPACE_DIR` | No | `~` | Default working directory |
| `RATE_LIMIT_PER_HOUR` | No | `100` | Max requests per user per hour |
| `LAPTOP_SSH` | No | `my-laptop` | SSH config alias for /push |

## Project Structure

| File | Purpose |
|------|---------|
| `bot.py` | Entry point, config loading, handler registration |
| `claude_client.py` | Claude CLI wrapper (subprocess calls) |
| `handlers.py` | Telegram command and message handlers |
| `features.py` | Shell exec, file transfer, system health, navigation, git |
| `security.py` | User whitelist + rate limiting |
| `storage.py` | SQLite persistence for conversations and user state |

## Requirements

- Python 3.10+
- [Claude CLI](https://claude.ai/install.sh) installed and authenticated
- Telegram bot token (free from @BotFather)
- A machine to run the bot (VPS, Raspberry Pi, home server, etc.)

## License

MIT
