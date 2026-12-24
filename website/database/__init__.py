from sqlalchemy import MetaData, event
from sqlalchemy.engine import Engine
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate, stamp, upgrade
from os import path

DB_PATH = path.join(path.dirname(path.realpath(__file__)), 'database.db')

convention = {
    "ix": 'ix_%(column_0_label)s',
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

metadata = MetaData(naming_convention=convention)

db = SQLAlchemy(metadata=metadata)
migrate = Migrate()


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    """SQLite only enforces foreign keys when this pragma is on."""
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def initialize_database(app, db_path):
    db_path = db_path or DB_PATH

    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    from . import user_model, meme_model, tag_model, comment_model  # noqa: F401
    db.init_app(app)

    db_directory = path.dirname(path.realpath(__file__))

    migrations_directory = path.join(db_directory, 'migrations')
    migrate.init_app(app, db, directory=migrations_directory)

    with app.app_context():
        '''Initializes the database file and sets up the table.'''
        if not path.exists(db_path):
            db.create_all()
            stamp()
            print('Created!')
        else:
            upgrade()
