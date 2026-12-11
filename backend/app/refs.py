import secrets
from datetime import UTC, datetime


def make_ref(prefix: str) -> str:
    """Human-readable unique reference, e.g. TXN-20261210-7F3A9C21."""
    return f"{prefix}-{datetime.now(UTC):%Y%m%d}-{secrets.token_hex(4).upper()}"
