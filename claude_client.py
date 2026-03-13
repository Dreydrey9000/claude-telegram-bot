"""Claude client using the Claude CLI (no API key needed)."""

import subprocess
import shutil
import logging

logger = logging.getLogger(__name__)


def _find_claude() -> str:
    """Find the Claude CLI binary. Checks PATH, then common install locations."""
    found = shutil.which("claude")
    if found:
        return found

    from pathlib import Path
    import os
    home = Path.home()
    candidates = [
        home / ".local" / "bin" / "claude",
        home / ".claude" / "bin" / "claude",
        Path("/usr/local/bin/claude"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)

    return "claude"  # fall back, let subprocess raise FileNotFoundError


CLAUDE_PATH = _find_claude()


class ClaudeClient:
    """Wrapper around the Claude CLI for chat responses."""

    SYSTEM_PROMPT = (
        "You are a helpful assistant running inside a Telegram bot. "
        "You can help with code, debugging, architecture, git, and general questions. "
        "Keep responses concise but thorough. Use markdown code blocks for code."
    )

    def __init__(self):
        # conversation history keyed by user_id (for context)
        self._history: dict[int, list[dict]] = {}

    def _get_history(self, user_id: int) -> list[dict]:
        return self._history.setdefault(user_id, [])

    def _trim_history(self, user_id: int, max_messages: int = 20):
        hist = self._get_history(user_id)
        if len(hist) > max_messages:
            self._history[user_id] = hist[-max_messages:]

    def _build_prompt(self, user_id: int, new_message: str) -> str:
        """Build a prompt with recent conversation context."""
        hist = self._get_history(user_id)

        # Include recent history as context
        parts = []
        for msg in hist[-10:]:  # last 10 messages for context
            role = "User" if msg["role"] == "user" else "Assistant"
            parts.append(f"{role}: {msg['content']}")

        parts.append(f"User: {new_message}")
        return "\n\n".join(parts)

    def send_message(self, user_id: int, text: str) -> str:
        """Send a text message to Claude via CLI and return the response."""
        hist = self._get_history(user_id)

        prompt = self._build_prompt(user_id, text)

        try:
            result = subprocess.run(
                [
                    CLAUDE_PATH,
                    "--print",  # non-interactive, just print response
                    "--system-prompt", self.SYSTEM_PROMPT,
                    prompt,  # positional argument, not a flag
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode != 0:
                err = result.stderr.strip()
                logger.error("Claude CLI error: %s", err)
                return f"Error: {err[:500]}"

            reply = result.stdout.strip()
            if not reply:
                return "Claude returned an empty response. Try again."

            # Update history
            hist.append({"role": "user", "content": text})
            hist.append({"role": "assistant", "content": reply})
            self._trim_history(user_id)

            return reply

        except subprocess.TimeoutExpired:
            return "Claude took too long to respond. Try a shorter message."
        except FileNotFoundError:
            return (
                "Claude CLI not found. Install it: "
                "curl -fsSL https://claude.ai/install.sh | bash"
            )
        except Exception as e:
            logger.error("Unexpected error: %s", e)
            return f"Something went wrong: {str(e)[:200]}"

    def send_image(self, user_id: int, image_bytes: bytes, caption: str, media_type: str = "image/jpeg") -> str:
        """For images, describe what was sent and ask Claude about the caption."""
        # Claude CLI doesn't support direct image input, so we handle it as text
        prompt = (
            f"The user sent an image with this caption/question: {caption}\n\n"
            "Note: I cannot see the image directly in this mode. "
            "Please help based on the caption/question provided."
        )
        return self.send_message(user_id, prompt)

    def clear(self, user_id: int):
        """Wipe conversation history for a user."""
        self._history.pop(user_id, None)

    def new_session(self, user_id: int):
        """Start a fresh session."""
        self.clear(user_id)

    def get_history(self, user_id: int) -> list[dict]:
        """Return a copy of conversation history for export."""
        return list(self._get_history(user_id))
