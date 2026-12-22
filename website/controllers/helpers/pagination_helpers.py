from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Query

from ...database.meme_model import Meme

PAGE_SIZE = 20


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


def paginate_query(query: Query, *, page_size: int = PAGE_SIZE) -> tuple[list, int | None]:
    """Return one page of rows plus the next cursor id when more remain."""
    window = query.limit(page_size + 1).all()
    has_more = len(window) > page_size
    page = window[:page_size]
    next_id = page[-1].id if has_more and page else None
    return page, next_id
