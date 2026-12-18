from os import environ

from website import create_app
from website.config import DevelopmentConfig, ProductionConfig

def _load_config():
    env = (environ.get('FLASK_ENV') or environ.get('APP_ENV') or 'development').lower()
    if env in ('production', 'prod'):
        return ProductionConfig()
    return DevelopmentConfig()

app = create_app(_load_config())

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(prog='MemeBank', description='Run the MemeBank Flask web application.')
    parser.add_argument('-p', '--port', type=int, default=app.config['APP_PORT'], help=f'Port to run the server on (default: {app.config["APP_PORT"]})')
    args = parser.parse_args()
    app.run(debug=app.config.get('DEBUG', False), port=args.port)
