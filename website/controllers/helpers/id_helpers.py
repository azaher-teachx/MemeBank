from flask import abort

# SQLite binds integers as signed 64-bit; larger values raise OverflowError.
_MAX_SQLITE_INT = (2 ** 63) - 1


def parse_int_id(value: str | None) -> int | None:
    """Parse a decimal integer id. Rejects Unicode numerics and SQLite overflows."""
    if value is None:
        return None
    if not value.isascii() or not value.isdigit():
        return None
    parsed = int(value)
    if parsed > _MAX_SQLITE_INT:
        return None
    return parsed


def parse_cursor_id(value: str) -> int:
    """Parse a cursor id for fx.cursor; raise ValueError when invalid.

    Digit strings that overflow SQLite's integer range are treated as not found.
    """
    if not value.isascii() or not value.isdigit():
        raise ValueError("invalid cursor id")
    parsed = int(value)
    if parsed > _MAX_SQLITE_INT:
        abort(404)
    return parsed


def is_oversized_digit_id(value: str | None) -> bool:
    """True when value is an all-digit id that exceeds SQLite's integer range."""
    if value is None or not value.isascii() or not value.isdigit():
        return False
    return int(value) > _MAX_SQLITE_INT
