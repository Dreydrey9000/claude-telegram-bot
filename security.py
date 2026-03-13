"""Security: user authentication, rate limiting, path validation."""

from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict


class Security:
    """Handles user auth, rate limiting, and path safety."""

    def __init__(self, allowed_users: set[int], rate_limit_per_hour: int = 50):
        self.allowed_users = allowed_users
        self.rate_limit = rate_limit_per_hour
        self._requests: dict[int, list[datetime]] = defaultdict(list)

    def is_authorized(self, user_id: int) -> bool:
        """Check if a Telegram user ID is whitelisted."""
        return user_id in self.allowed_users

    def check_rate_limit(self, user_id: int) -> bool:
        """Return True if user is within rate limit, False if exceeded."""
        now = datetime.utcnow()
        cutoff = now - timedelta(hours=1)

        # Drop old entries
        self._requests[user_id] = [
            t for t in self._requests[user_id] if t > cutoff
        ]

        if len(self._requests[user_id]) >= self.rate_limit:
            return False

        self._requests[user_id].append(now)
        return True

    def validate_path(self, target: Path, workspace: Path) -> bool:
        """Ensure target path is inside the workspace boundary."""
        try:
            resolved = target.resolve()
            boundary = workspace.resolve()
            return resolved == boundary or boundary in resolved.parents
        except (OSError, ValueError):
            return False
