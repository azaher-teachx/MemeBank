from flask import Flask, render_template
from flask_login import LoginManager
from os import path
from werkzeug.exceptions import RequestEntityTooLarge

from .controllers import initialize_controllers
from .database import initialize_database
from .uploads import initialize_uploads
from .forms import initialize_forms
from .templates import initialize_templates
from .extensions import limiter, fragments

from .config import Config, DevelopmentConfig

def create_app(config: Config | None = None) -> Flask:
    '''Creates the server instance and sets up all views and databases.'''
    config = config or DevelopmentConfig()
    app = Flask(__name__)
    app.config.from_object(config)
    app.config['MAX_CONTENT_LENGTH'] = 25165824
    app.config.setdefault('FRAGMENTS_ERROR_TARGET', '#messages-container')
    app.config.setdefault('FRAGMENTS_ERROR_TEMPLATE', 'components/messages_snippet.html')
    app.config.setdefault('FRAGMENTS_FLASH_TEMPLATE', 'components/flash_messages.html')
    app.config.setdefault('FRAGMENTS_AUTO_FLASH', True)
    app.config.setdefault('FRAGMENTS_CSRF_HEADER', 'X-CSRFToken')

    initialize_database(app, config.DB_PATH)

    limiter.init_app(app)

    initialize_controllers(app)

    login_manager = LoginManager()
    login_manager.login_view = 'account.login' # type: ignore
    login_manager.login_message_category = 'error'
    login_manager.init_app(app)

    from .database.user_model import User
    from .database import db
    @login_manager.user_loader
    def load_user(id):
        return db.session.get(User, int(id))

    # After LoginManager so flask-fragments can install the unauthorized handler.
    fragments.init_app(app)
    
    assets_dir = path.join(path.dirname(path.realpath(__file__)), 'assets')
    app.config['ASSETS_DIR_PATH'] = assets_dir
    
    initialize_uploads(app)
    initialize_forms(app)
    initialize_templates(app)
    _register_error_handlers(app)

    return app


def _register_error_handlers(app: Flask) -> None:
    def render_error(status_code: int, title: str, message: str):
        return render_template(
            'errors/error.html',
            status_code=status_code,
            error_title=title,
            error_message=message,
        ), status_code

    @app.errorhandler(404)
    def not_found(error):
        return render_error(
            404,
            'Page Not Found',
            'The page or meme you requested could not be found.',
        )

    @app.errorhandler(413)
    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(error):
        return render_error(
            413,
            'Upload Too Large',
            'That file is too large to upload. Please choose a smaller image.',
        )

    @app.errorhandler(429)
    def rate_limited(error):
        return render_error(
            429,
            'Too Many Requests',
            'You have made too many requests. Please wait a moment and try again.',
        )

    @app.errorhandler(500)
    def server_error(error):
        return render_error(
            500,
            'Something Went Wrong',
            'An unexpected error occurred. Please try again later.',
        )
