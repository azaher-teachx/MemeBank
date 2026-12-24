"""Server-side Markdown rendering and HTML sanitization for comments."""

from __future__ import annotations

import mistune
import nh3
from markupsafe import Markup

_MAX_COMMENT_LENGTH = 2000

_ALLOWED_TAGS = frozenset({
    'p',
    'br',
    'strong',
    'em',
    's',
    'del',
    'code',
    'pre',
    'blockquote',
    'ul',
    'ol',
    'li',
    'a',
})

_ALLOWED_ATTRIBUTES = {
    'a': {'href', 'title'},
}

_MARKDOWN = mistune.create_markdown(escape=True, plugins=['strikethrough'])


def _attribute_filter(tag: str, attribute: str, value: str) -> str | None:
    if tag == 'a' and attribute == 'href':
        if not (value.startswith('http://') or value.startswith('https://')):
            return None
    return value


def render_comment_markdown(source: str | None) -> Markup:
    """Convert stored Markdown to sanitized HTML safe for templates.

    mistune escapes raw HTML. nh3 then allows only a small tag set, strips
    images, and keeps http/https links with a safe rel attribute.
    """
    if not source:
        return Markup('')
    html = _MARKDOWN(source)
    cleaned = nh3.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        attribute_filter=_attribute_filter,
        url_schemes={'http', 'https'},
        link_rel='noopener noreferrer nofollow',
    )
    return Markup(cleaned)


def normalize_comment_body(raw: str | None) -> str | None:
    """Return stripped body, or None when empty/whitespace-only."""
    if raw is None:
        return None
    stripped = raw.strip()
    return stripped or None


MAX_COMMENT_LENGTH = _MAX_COMMENT_LENGTH
