from urllib.parse import urljoin, urlparse, urlsplit

from flask import request, url_for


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


def fragment_return_path(fallback: str | None = None) -> str:
    """Best-effort path to return to after a non-fragment form POST."""
    home = fallback or url_for('public.home')
    hinted = request.headers.get('X-FX-Current-URL', '')
    if hinted:
        return safe_redirect_target(hinted, home)
    parts = urlsplit(request.referrer or '')
    if parts.path.startswith('/') and (not parts.netloc or parts.netloc == request.host):
        path = parts.path
        if parts.query:
            path = f'{path}?{parts.query}'
        return safe_redirect_target(path, home)
    return home
