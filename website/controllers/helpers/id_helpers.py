def parse_int_id(value: str | None) -> int | None:
    """Parse a decimal integer id. Rejects Unicode numeric characters."""
    if value is None:
        return None
    if not value.isascii() or not value.isdigit():
        return None
    return int(value)
