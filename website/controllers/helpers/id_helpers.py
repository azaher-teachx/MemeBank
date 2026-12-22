def parse_int_id(value: str | None) -> int | None:
    """Parse a decimal integer id. Rejects Unicode numeric characters."""
    if value is None:
        return None
    if not value.isascii() or not value.isdigit():
        return None
    return int(value)


def parse_cursor_id(value: str) -> int:
    """Parse a cursor id for fx.cursor; raise ValueError when invalid."""
    parsed = parse_int_id(value)
    if parsed is None:
        raise ValueError("invalid cursor id")
    return parsed
