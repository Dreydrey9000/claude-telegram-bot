"""Telegram command and message handlers."""

import logging
from functools import wraps
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from features import (
    run_command,
    system_status,
    tail_logs,
    get_file_for_send,
    push_to_laptop,
    change_directory,
    list_directory,
    get_current_directory,
    git_status,
    git_log,
    git_diff,
    process_file,
    process_image,
)

logger = logging.getLogger(__name__)

MAX_TG_MESSAGE = 4096


# ── helpers ───────────────────────────────────────────────────

def require_auth(func):
    """Decorator — blocks unauthorized users and enforces rate limit."""

    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        security = context.bot_data["security"]

        if not security.is_authorized(user_id):
            await update.message.reply_text("Unauthorized.")
            return

        if not security.check_rate_limit(user_id):
            await update.message.reply_text("Rate limit exceeded — wait a bit.")
            return

        return await func(update, context)

    return wrapper


async def _send_long(message, text: str):
    """Send text, splitting into chunks if it exceeds Telegram's limit."""
    if not text:
        text = "(empty response)"

    if len(text) <= MAX_TG_MESSAGE:
        await message.reply_text(text)
    else:
        for i in range(0, len(text), MAX_TG_MESSAGE):
            await message.reply_text(text[i : i + MAX_TG_MESSAGE])


# ── basic commands ────────────────────────────────────────────

@require_auth
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Claude Command Center\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Talk to me naturally or use commands:\n\n"
        "Power:\n"
        "  /run <cmd>     — execute shell command\n"
        "  /status        — system health\n"
        "  /logs <svc>    — tail service logs\n\n"
        "Files:\n"
        "  /send <path>   — download file to phone\n"
        "  /push <path>   — SCP file to laptop\n\n"
        "Navigate:\n"
        "  /cd /ls /pwd /git\n\n"
        "Chat:\n"
        "  /new /clear /export\n\n"
        "Or just send a message. I'm Claude."
    )


@require_auth
async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Commands\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "POWER\n"
        "  /run <command>  — run shell command on VPS\n"
        "  /status         — disk, memory, uptime, services\n"
        "  /logs <service> — last 20 log lines\n\n"
        "FILES\n"
        "  /send <path>    — send file to Telegram\n"
        "  /push <path>    — SCP file to laptop\n\n"
        "NAVIGATE\n"
        "  /cd <path>      — change directory\n"
        "  /ls [path]      — list files\n"
        "  /pwd            — current directory\n\n"
        "GIT\n"
        "  /git status | log | diff\n\n"
        "CHAT\n"
        "  /new    — fresh session\n"
        "  /clear  — wipe history\n"
        "  /export — download conversation\n\n"
        "Send photos or files for analysis.\n"
        "Or just type naturally — I'm Claude."
    )


@require_auth
async def clear_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    context.bot_data["claude"].clear(uid)
    context.bot_data["storage"].clear_messages(uid)
    await update.message.reply_text("Conversation cleared.")


@require_auth
async def new_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    context.bot_data["claude"].new_session(uid)
    await update.message.reply_text("New session started.")


@require_auth
async def export_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    messages = context.bot_data["storage"].get_messages(uid)

    if not messages:
        await update.message.reply_text("Nothing to export.")
        return

    md = "# Conversation Export\n\n"
    for m in messages:
        role = "You" if m["role"] == "user" else "Claude"
        md += f"**{role}:**\n{m['content']}\n\n---\n\n"

    await update.message.reply_document(
        document=md.encode(), filename="conversation.md"
    )


# ── POWER commands ───────────────────────────────────────────

@require_auth
async def run_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Execute a shell command on the VPS."""
    if not context.args:
        await update.message.reply_text("Usage: /run <command>\nExample: /run df -h")
        return

    command = " ".join(context.args)
    await update.message.chat.send_action("typing")

    result = run_command(command)
    await _send_long(update.message, f"$ {command}\n\n{result}")


@require_auth
async def status_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show VPS system health."""
    await update.message.chat.send_action("typing")
    result = system_status()
    await _send_long(update.message, result)


@require_auth
async def logs_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tail logs for a systemd service."""
    if not context.args:
        await update.message.reply_text(
            "Usage: /logs <service> [lines]\n"
            "Example: /logs claude-telegram-bot 30"
        )
        return

    service = context.args[0]
    lines = int(context.args[1]) if len(context.args) > 1 else 20

    await update.message.chat.send_action("typing")
    result = tail_logs(service, lines)
    await _send_long(update.message, result)


# ── FILE commands ────────────────────────────────────────────

@require_auth
async def send_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a file from VPS to Telegram (download to phone)."""
    if not context.args:
        await update.message.reply_text(
            "Usage: /send <file_path>\n"
            "Example: /send /root/claude-telegram-bot/bot.py"
        )
        return

    file_path = " ".join(context.args)
    path, msg = get_file_for_send(file_path)

    if path is None:
        await update.message.reply_text(msg)
        return

    await update.message.reply_text(msg)
    await update.message.reply_document(document=open(path, "rb"), filename=path.name)


@require_auth
async def push_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """SCP a file from VPS to laptop."""
    if not context.args:
        await update.message.reply_text(
            "Usage: /push <file_path> [dest]\n"
            "Example: /push /root/data.db ~/Desktop/"
        )
        return

    file_path = context.args[0]
    dest = context.args[1] if len(context.args) > 1 else "~/Desktop/"

    await update.message.chat.send_action("typing")
    result = push_to_laptop(file_path, dest)
    await update.message.reply_text(result)


# ── directory navigation ──────────────────────────────────────

@require_auth
async def cd_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /cd <path>")
        return

    target = " ".join(context.args)
    result = change_directory(
        update.effective_user.id,
        target,
        context.bot_data["workspace_dir"],
        context.bot_data["storage"],
        context.bot_data["security"],
    )
    await update.message.reply_text(result)


@require_auth
async def ls_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    path = " ".join(context.args) if context.args else None
    result = list_directory(
        update.effective_user.id,
        path,
        context.bot_data["workspace_dir"],
        context.bot_data["storage"],
        context.bot_data["security"],
    )
    await _send_long(update.message, result)


@require_auth
async def pwd_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = get_current_directory(update.effective_user.id, context.bot_data["storage"])
    await update.message.reply_text(result)


# ── git ───────────────────────────────────────────────────────

@require_auth
async def git_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    storage = context.bot_data["storage"]

    sub = context.args[0] if context.args else "status"

    if sub == "status":
        result = git_status(uid, storage)
    elif sub == "log":
        result = git_log(uid, storage)
    elif sub == "diff":
        result = git_diff(uid, storage)
    else:
        result = f"Unknown: /git {sub}\nSupported: status, log, diff"

    await _send_long(update.message, result)


# ── messages, photos, files ───────────────────────────────────

@require_auth
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text
    claude = context.bot_data["claude"]
    storage = context.bot_data["storage"]

    await update.message.chat.send_action("typing")

    response = claude.send_message(uid, text)

    storage.save_message(uid, "user", text)
    storage.save_message(uid, "assistant", response)

    await _send_long(update.message, response)


@require_auth
async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    claude = context.bot_data["claude"]
    storage = context.bot_data["storage"]

    await update.message.chat.send_action("typing")

    photo = update.message.photo[-1]
    photo_file = await photo.get_file()
    photo_bytes = await photo_file.download_as_bytearray()

    caption = update.message.caption or "What's in this image? Describe and analyze it."

    result = await process_image(uid, bytes(photo_bytes), caption, claude, storage)
    await _send_long(update.message, result)


@require_auth
async def document_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    claude = context.bot_data["claude"]
    storage = context.bot_data["storage"]

    await update.message.chat.send_action("typing")

    doc = update.message.document
    doc_file = await doc.get_file()
    doc_bytes = await doc_file.download_as_bytearray()

    result = await process_file(uid, bytes(doc_bytes), doc.file_name, claude, storage)
    await _send_long(update.message, result)
