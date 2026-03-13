"""Feature implementations: shell execution, file transfer, system health, dir nav, git."""

import subprocess
import shutil
import os
from pathlib import Path

from security import Security
from storage import Storage
from claude_client import ClaudeClient

# SSH config Host alias for push-to-laptop — set LAPTOP_SSH in .env
LAPTOP_SSH = os.getenv("LAPTOP_SSH", "my-laptop")


# ── shell execution ──────────────────────────────────────

def run_command(command: str, timeout: int = 30) -> str:
    """Execute a shell command on the VPS and return output."""
    # Block truly destructive commands
    dangerous = ["rm -rf /", "mkfs", "dd if=", "> /dev/sd"]
    for d in dangerous:
        if d in command:
            return "Blocked: that command could destroy the system."

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(Path.home()),
        )
        output = result.stdout.strip()
        errors = result.stderr.strip()

        parts = []
        if output:
            parts.append(output)
        if errors:
            parts.append(f"stderr:\n{errors}")
        if result.returncode != 0:
            parts.append(f"(exit code {result.returncode})")

        return "\n".join(parts) if parts else "(no output)"

    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s."
    except Exception as e:
        return f"Error: {str(e)[:300]}"


# ── system health ────────────────────────────────────────

def system_status() -> str:
    """Get VPS health: disk, memory, uptime, services."""
    checks = {
        "uptime": "uptime -p",
        "disk": "df -h / | tail -1 | awk '{print $3 \"/\" $2 \" (\" $5 \" used)\"}'",
        "memory": "free -h | awk '/Mem:/{print $3 \"/\" $2}'",
        "load": "cat /proc/loadavg | awk '{print $1, $2, $3}'",
        "services": "systemctl list-units --type=service --state=running --no-pager --no-legend | wc -l",
    }

    lines = ["System Status\n"]
    for name, cmd in checks.items():
        try:
            out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5).stdout.strip()
            lines.append(f"  {name}: {out}")
        except Exception:
            lines.append(f"  {name}: (error)")

    # Check claude-telegram-bot service specifically
    try:
        bot_status = subprocess.run(
            "systemctl is-active claude-telegram-bot",
            shell=True, capture_output=True, text=True, timeout=5
        ).stdout.strip()
        lines.append(f"  bot: {bot_status}")
    except Exception:
        pass

    return "\n".join(lines)


# ── log viewer ───────────────────────────────────────────

def tail_logs(service: str, lines: int = 20) -> str:
    """Tail recent logs for a systemd service."""
    try:
        result = subprocess.run(
            ["journalctl", "-u", service, "-n", str(lines), "--no-pager"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = result.stdout.strip()
        return output if output else f"No logs found for {service}."
    except Exception as e:
        return f"Error reading logs: {str(e)[:200]}"


# ── file transfer: VPS → Telegram ────────────────────────

def get_file_for_send(file_path: str) -> tuple[Path | None, str]:
    """Validate and resolve a file path for sending via Telegram.
    Returns (resolved_path, message). Path is None on error."""
    path = Path(file_path).expanduser().resolve()

    if not path.exists():
        return None, f"File not found: {path}"

    if not path.is_file():
        return None, f"Not a file: {path}"

    # Telegram file size limit: 50MB
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > 50:
        return None, f"File too large for Telegram ({size_mb:.1f}MB, max 50MB)."

    return path, f"Sending: {path.name} ({size_mb:.1f}MB)"


# ── file transfer: VPS → Laptop ──────────────────────────

def push_to_laptop(file_path: str, dest: str = "~/Desktop/") -> str:
    """SCP a file from VPS to the laptop."""
    path = Path(file_path).expanduser().resolve()

    if not path.exists():
        return f"File not found: {path}"

    if not path.is_file():
        return f"Not a file: {path}"

    try:
        result = subprocess.run(
            ["scp", str(path), f"{LAPTOP_SSH}:{dest}"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0:
            return f"Sent {path.name} → laptop:{dest}"
        else:
            return f"SCP failed: {result.stderr.strip()[:300]}"
    except subprocess.TimeoutExpired:
        return "Transfer timed out after 60s."
    except Exception as e:
        return f"Error: {str(e)[:200]}"


# ── directory navigation ──────────────────────────────────

def change_directory(
    user_id: int, target: str, workspace: Path, storage: Storage, security: Security
) -> str:
    current = storage.get_current_dir(user_id) or Path.home()
    new_path = (current / target).resolve() if not target.startswith("/") else Path(target).resolve()

    if not new_path.exists():
        return f"Not found: {new_path}"

    if not new_path.is_dir():
        return f"Not a directory: {new_path}"

    storage.set_current_dir(user_id, new_path)
    return f"Changed to: {new_path}"


def list_directory(
    user_id: int, path: str | None, workspace: Path, storage: Storage, security: Security
) -> str:
    current = storage.get_current_dir(user_id) or Path.home()
    target = (current / path).resolve() if path else current

    if not target.exists() or not target.is_dir():
        return f"Not a directory: {target}"

    try:
        items = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except PermissionError:
        return "Permission denied."

    if not items:
        return f"{target}\n(empty)"

    lines = [str(target), ""]
    for item in items[:60]:
        prefix = "dir  " if item.is_dir() else "file "
        lines.append(f"{prefix} {item.name}")

    if len(items) > 60:
        lines.append(f"\n... and {len(items) - 60} more")

    return "\n".join(lines)


def get_current_directory(user_id: int, storage: Storage) -> str:
    d = storage.get_current_dir(user_id)
    return str(d) if d else str(Path.home())


# ── git operations (read-only) ────────────────────────────

def _run_git(args: list[str], cwd: Path, timeout: int = 10) -> str:
    try:
        result = subprocess.run(
            ["git"] + args,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            err = result.stderr.strip()
            if "not a git repository" in err.lower():
                return "Not a git repository."
            return f"git error: {err}"
        return result.stdout.strip() or "(no output)"
    except subprocess.TimeoutExpired:
        return "Command timed out."
    except FileNotFoundError:
        return "git is not installed."


def git_status(user_id: int, storage: Storage) -> str:
    cwd = storage.get_current_dir(user_id)
    if not cwd:
        return "No directory set. Use /cd first."
    out = _run_git(["status", "--short"], cwd)
    if out == "(no output)":
        return "Working tree clean."
    return f"Git status:\n```\n{out}\n```"


def git_log(user_id: int, storage: Storage) -> str:
    cwd = storage.get_current_dir(user_id)
    if not cwd:
        return "No directory set. Use /cd first."
    out = _run_git(["log", "--oneline", "-15"], cwd)
    return f"Recent commits:\n```\n{out}\n```"


def git_diff(user_id: int, storage: Storage) -> str:
    cwd = storage.get_current_dir(user_id)
    if not cwd:
        return "No directory set. Use /cd first."
    out = _run_git(["diff", "--stat"], cwd)
    if out == "(no output)":
        return "No uncommitted changes."
    return f"Changes:\n```\n{out}\n```"


# ── file handling ─────────────────────────────────────────

async def process_file(
    user_id: int, file_bytes: bytes, filename: str, claude: ClaudeClient, storage: Storage
) -> str:
    try:
        text = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return "Can't read binary files — please upload text/code files."

    if len(text) > 15_000:
        text = text[:15_000] + "\n\n... (truncated at 15 000 chars)"

    prompt = f"Analyze this file ({filename}):\n\n```\n{text}\n```"
    response = claude.send_message(user_id, prompt)

    storage.save_message(user_id, "user", f"[File: {filename}]")
    storage.save_message(user_id, "assistant", response)
    return response


async def process_image(
    user_id: int, image_bytes: bytes, caption: str, claude: ClaudeClient, storage: Storage
) -> str:
    response = claude.send_image(user_id, image_bytes, caption)

    storage.save_message(user_id, "user", f"[Image] {caption}")
    storage.save_message(user_id, "assistant", response)
    return response
