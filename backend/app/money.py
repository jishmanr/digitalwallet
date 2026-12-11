from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MAX_PAYMENT_MINOR = 100_000_000  # 1,000,000.00 LRD per payment


def parse_amount(value) -> int:
    """Convert user input to integer minor units. Raises ValueError with a friendly message."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("Amount is required")
    if isinstance(value, bool):
        raise ValueError("Amount must be a number")
    if isinstance(value, float):
        value = repr(value)
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("Amount must be a valid number") from None
    if not d.is_finite():
        raise ValueError("Amount must be a valid number")
    if d <= 0:
        raise ValueError("Amount must be greater than zero")
    if d > Decimal(MAX_PAYMENT_MINOR) / 100:
        raise ValueError("Amount exceeds the maximum allowed per payment (1,000,000.00)")
    if d.as_tuple().exponent < -2:
        raise ValueError("Amount can have at most 2 decimal places")
    minor = int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if minor > MAX_PAYMENT_MINOR:
        raise ValueError("Amount exceeds the maximum allowed per payment (1,000,000.00)")
    return minor


def fmt(minor: int | None) -> str:
    minor = int(minor or 0)
    sign = "-" if minor < 0 else ""
    minor = abs(minor)
    return f"{sign}{minor // 100}.{minor % 100:02d}"
