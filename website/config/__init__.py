from os import environ
from secrets import token_hex
from dotenv import load_dotenv
import logging

load_dotenv()

def _parse_port(raw_value: str | None, default: int = 5000) -> int:
    if raw_value is None or raw_value.strip() == '':
        return default
    return int(raw_value)

class Config():
    def __init__(self):
        self.SECRET_KEY = environ.get("SECRET_KEY")
        self.RECAPTCHA_PUBLIC_KEY = environ.get("RECAPTCHA_PUBLIC_KEY") or ''
        self.RECAPTCHA_PRIVATE_KEY = environ.get("RECAPTCHA_PRIVATE_KEY") or ''
        self.UPLOADS_BASE_PATH = environ.get("UPLOADS_BASE_PATH")
        self.DB_PATH = environ.get('DB_PATH')
        self.APP_PORT = _parse_port(environ.get('APP_PORT'))
        self.DEBUG = False
        self.TESTING = False
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = 'Lax'
        self.REMEMBER_COOKIE_HTTPONLY = True
        self.REMEMBER_COOKIE_SAMESITE = 'Lax'
        self.SESSION_COOKIE_SECURE = False
        self.REMEMBER_COOKIE_SECURE = False
        self.RATELIMIT_ENABLED = True

class DevelopmentConfig(Config):
    def __init__(self):
        super().__init__()
        self.DEBUG = True
        if not self.SECRET_KEY:
            self.SECRET_KEY = token_hex()
            logger = logging.getLogger(__name__)
            logger.warning("WARNING: SECRET_KEY not set in environment or .env file. Using a random key for development. This will not work in production.")
        # Missing reCAPTCHA keys disable the widget; do not set TESTING=True,
        # which would also disable CSRF validation and other safety checks.

class ProductionConfig(Config):
    def __init__(self):
        super().__init__()
        self.DEBUG = False
        self.SESSION_COOKIE_SECURE = True
        self.REMEMBER_COOKIE_SECURE = True
        if not self.SECRET_KEY:
            raise ValueError("SECRET_KEY must be set in production.")

class TestConfig(Config):
    def __init__(self, db_path, uploads_base_path, csrf_protection = False):
        super().__init__()

        self.DB_PATH = db_path
        self.UPLOADS_BASE_PATH = uploads_base_path
        if not self.SECRET_KEY:
            self.SECRET_KEY = token_hex()
        self.RECAPTCHA_PUBLIC_KEY = ''
        self.RECAPTCHA_PRIVATE_KEY = ''
        self.TESTING = True
        self.DEBUG = False
        self.WTF_CSRF_ENABLED = csrf_protection
        self.RATELIMIT_ENABLED = False
