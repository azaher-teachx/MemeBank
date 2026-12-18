from sqlalchemy import and_, func, or_

from ...database.meme_model import Meme


def meme_before_cursor(last_meme: Meme):
    """Filter expression for memes older than a cursor meme (date desc, id desc).

    Uses julianday() so SQLite string/microsecond datetime formatting cannot
    break keyset pagination when CURRENT_TIMESTAMP values lack fractional seconds.
    """
    cursor_day = func.julianday(last_meme.date)
    return or_(
        func.julianday(Meme.date) < cursor_day,
        and_(func.julianday(Meme.date) == cursor_day, Meme.id < last_meme.id),
    )
