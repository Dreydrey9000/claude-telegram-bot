# Changelog

## [2026-03-12] - Public Release

### Added
- .env.example template for easy setup
- MIT License

### Changed
- Made bot fully portable — no hardcoded paths or personal info
- Claude CLI binary auto-detected via PATH and common install locations (no more hardcoded /root/.local/bin/claude)
- LAPTOP_SSH now configurable via .env (was hardcoded)
- All directory defaults use home directory instead of /root
- README rewritten for public use with step-by-step setup guide

## [2026-03-12] - Initial Deploy

### Added
- `/run <cmd>` — execute shell commands from Telegram
- `/status` — system health check (disk, memory, uptime, services)
- `/logs <service>` — tail systemd service logs
- `/send <path>` — send files to phone via Telegram
- `/push <path>` — SCP files to laptop
- Claude CLI integration — no API key needed, uses Max/Pro subscription
- systemd service for 24/7 operation with auto-restart
- README and CHANGELOG

### Changed
- Rewrote claude_client.py to use Claude CLI instead of Anthropic API SDK
- Removed anthropic dependency from requirements.txt
- Removed workspace path restriction — full filesystem access
- Updated /start and /help with command center layout
- Rate limit default bumped from 50 to 100 requests/hour

### Removed
- Anthropic API key requirement (replaced with Claude CLI)

## [2025-02-10] - Initial Build

### Added
- Chat with Claude, conversation history, photo/file analysis
- Directory navigation (/cd, /ls, /pwd)
- Git operations (/git status, log, diff)
- Conversation export as markdown
- SQLite storage for persistence
- Rate limiting and user whitelist auth
