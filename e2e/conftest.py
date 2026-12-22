"""Pytest fixtures for Playwright end-to-end tests."""

from __future__ import annotations

import threading
from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from flask_migrate import stamp
from playwright.sync_api import Browser, BrowserContext, Page
from werkzeug.serving import make_server

from website import create_app
from website.config import TestConfig
from website.database import db

from . import helpers

E2E_DIR = Path(__file__).resolve().parent
TEST_DATA = E2E_DIR / "testData"


@pytest.fixture(scope="session")
def e2e_paths(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("memebank-e2e")
    uploads = root / "uploads"
    downloads = root / "downloads"
    uploads.mkdir()
    downloads.mkdir()
    return {
        "root": root,
        "db": root / f"{uuid4().hex}.db",
        "uploads": uploads,
        "downloads": downloads,
        "meme_image": TEST_DATA / "test_meme.jpg",
    }


@pytest.fixture(scope="session")
def app(e2e_paths: dict[str, Path]):
    config = TestConfig(
        str(e2e_paths["db"]),
        str(e2e_paths["uploads"]),
        csrf_protection=True,
    )
    application = create_app(config)
    with application.app_context():
        stamp()
    return application


@pytest.fixture(scope="session")
def live_server(app) -> Generator[tuple[object, str], None, None]:
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        yield server, base_url
    finally:
        server.shutdown()


@pytest.fixture(scope="session")
def base_url(live_server) -> str:
    return live_server[1]


@pytest.fixture(autouse=True)
def _reset_database(app, e2e_paths: dict[str, Path]) -> Generator[None, None, None]:
    """Give every test a clean database and empty upload folders."""
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.create_all()
        stamp()
    helpers.clear_directory(e2e_paths["uploads"])
    helpers.clear_directory(e2e_paths["downloads"])
    yield
    with app.app_context():
        db.session.remove()


@pytest.fixture
def factory(app, e2e_paths: dict[str, Path]) -> helpers.DataFactory:
    return helpers.DataFactory(app, e2e_paths["uploads"], e2e_paths["meme_image"])


@pytest.fixture
def context(
    browser: Browser,
    base_url: str,
    e2e_paths: dict[str, Path],
) -> Generator[BrowserContext, None, None]:
    ctx = browser.new_context(
        base_url=base_url,
        viewport={"width": 1280, "height": 900},
        accept_downloads=True,
    )
    yield ctx
    ctx.close()


@pytest.fixture
def page(context: BrowserContext) -> Generator[Page, None, None]:
    pg = context.new_page()
    yield pg
    pg.close()


@pytest.fixture
def auth(app, page: Page, base_url: str) -> helpers.AuthHelper:
    return helpers.AuthHelper(app, page, base_url)
