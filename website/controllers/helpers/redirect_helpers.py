from urllib.parse import urljoin, urlparse

from flask import request


def is_safe_redirect_url(target: str | None) -> bool:
    """Return True only for relative same-host redirects (no open redirects)."""
    if not target:
        return False

    # Reject backslash tricks and bare scheme-relative URLs early.
    if '\\' in target or target.startswith('///'):
        return False

    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))

    if redirect_url.scheme not in ('http', 'https'):
        return False
    if redirect_url.netloc != host_url.netloc:
        return False
    # Protocol-relative URLs like //evil.example resolve to another host above;
    # also reject anything that still looks scheme-relative after join.
    if target.startswith('//'):
        return False
    return True


def safe_redirect_target(target: str | None, fallback: str) -> str:
    if is_safe_redirect_url(target):
        return target  # type: ignore[return-value]
    return fallback
