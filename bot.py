#!/usr/bin/env python3
"""Claude Telegram Command Center — entry point."""

import os
import sys
import logging
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from claude_client import ClaudeClient
from handlers import (
    start_handler,
    help_handler,
    clear_handler,
    new_handler,
    export_handler,
    run_handler,
    status_handler,
    logs_handler,
    send_handler,
    push_handler,
    cd_handler,
    ls_handler,
    pwd_handler,
    git_handler,
    message_handler,
    photo_handler,
    document_handler,
)
from storage import Storage
from security import Security


def load_config() -> dict:
    """Load and validate configuration from .env file."""
    load_dotenv()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    users_raw = os.getenv("ALLOWED_USER_IDS", "").strip()
    workspace = os.getenv("WORKSPACE_DIR", str(Path.home())).strip()
    rate_limit = int(os.getenv("RATE_LIMIT_PER_HOUR", "100"))

    errors = []
    if not token:
        errors.append("TELEGRAM_BOT_TOKEN is missing")
    if not users_raw:
        errors.append("ALLOWED_USER_IDS is missing")

    if errors:
        print("Configuration errors in .env:")
        for e in errors:
            print(f"  - {e}")
        print("\nCopy .env.example to .env and fill in your values.")
        sys.exit(1)

    allowed_users = {int(uid.strip()) for uid in users_raw.split(",") if uid.strip()}

    return {
        "token": token,
        "allowed_users": allowed_users,
        "workspace": Path(workspace).expanduser().resolve(),
        "rate_limit": rate_limit,
    }


def main():
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        level=logging.INFO,
    )
    logger = logging.getLogger("bot")

    cfg = load_config()
    logger.info("Config loaded — %d allowed user(s)", len(cfg["allowed_users"]))

    # Initialize services
    storage = Storage()
    claude = ClaudeClient()
    security = Security(cfg["allowed_users"], cfg["rate_limit"])

    # Build Telegram application
    app = Application.builder().token(cfg["token"]).build()

    # Shared state accessible in all handlers via context.bot_data
    app.bot_data["storage"] = storage
    app.bot_data["claude"] = claude
    app.bot_data["security"] = security
    app.bot_data["workspace_dir"] = cfg["workspace"]

    # Register handlers — power commands first
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", help_handler))
    app.add_handler(CommandHandler("run", run_handler))
    app.add_handler(CommandHandler("status", status_handler))
    app.add_handler(CommandHandler("logs", logs_handler))
    app.add_handler(CommandHandler("send", send_handler))
    app.add_handler(CommandHandler("push", push_handler))
    app.add_handler(CommandHandler("clear", clear_handler))
    app.add_handler(CommandHandler("new", new_handler))
    app.add_handler(CommandHandler("export", export_handler))
    app.add_handler(CommandHandler("cd", cd_handler))
    app.add_handler(CommandHandler("ls", ls_handler))
    app.add_handler(CommandHandler("pwd", pwd_handler))
    app.add_handler(CommandHandler("git", git_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.Document.ALL, document_handler))

    logger.info("Bot starting — press Ctrl+C to stop")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
