from flask import current_app, request
from flask_login import login_required as login_required_org
from urllib.parse import urlparse

from .redirect_helpers import is_safe_redirect_url

LOGIN_REQUIRED = "__login_required__"

def login_required(func):
    wrapped = login_required_org(func)
    setattr(wrapped, LOGIN_REQUIRED, True)
    return wrapped

def is_login_required(url: str):
    """Return whether the path of a same-origin URL requires login.

    Raises ValueError for URLs that are not same-origin or not served by the app.
    """
    if not is_safe_redirect_url(url):
        raise ValueError("The URL provided is not served by this application.")

    parsed_url = urlparse(url)
    path = parsed_url.path or '/'
    try:
        endpoint, _ = current_app.url_map.bind_to_environ(request.environ).match(path)
        view_func = current_app.view_functions.get(endpoint)
        if not view_func:
            return False

        return hasattr(view_func, LOGIN_REQUIRED)
    except Exception:
        raise ValueError("The URL provided is not served by this application.")
