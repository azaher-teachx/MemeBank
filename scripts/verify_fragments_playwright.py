#!/usr/bin/env python3
"""One-off Playwright check for flask-fragments infinite scroll and likes."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from shutil import copyfile
from uuid import uuid4

from flask_migrate import stamp
from playwright.sync_api import sync_playwright
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from website import create_app
from website.config import TestConfig
from website.database import db
from website.database.meme_model import Meme
from website.database.tag_model import Tag
from website.database.user_model import User

TEST_DIR = ROOT / "tests" / "testData"
TEST_MEME = TEST_DIR / "test_meme.jpg"
PASSWORD = "TestPassword1"


def seed(app, uploads_dir: Path) -> tuple[str, str, int]:
    memes_dir = uploads_dir / "memes"
    memes_dir.mkdir(parents=True, exist_ok=True)
    copyfile(TEST_MEME, memes_dir / "test_meme.jpg")

    with app.app_context():
        user = User(
            email="playwright@memebank.com",
            username="playwright",
            first_name="Play",
            last_name="Wright",
            password=generate_password_hash(PASSWORD),
        )
        db.session.add(user)
        db.session.flush()

        tag = Tag(name="scrolltag")
        db.session.add(tag)
        db.session.flush()

        for index in range(25):
            meme = Meme(user_id=user.id, url="test_meme.jpg")
            meme.tags.append(tag)
            db.session.add(meme)
        db.session.commit()
        first_meme_id = (
            db.session.query(Meme).order_by(Meme.id.desc()).limit(1).one().id
        )
        return user.username, user.email, first_meme_id


def main() -> int:
    uploads_dir = TEST_DIR / f"pw_uploads_{uuid4().hex}"
    db_path = TEST_DIR / f"pw_{uuid4().hex}.db"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    config = TestConfig(str(db_path), str(uploads_dir), csrf_protection=True)
    app = create_app(config)
    with app.app_context():
        stamp()

    username, email, newest_id = seed(app, uploads_dir)
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"

    failures: list[str] = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})

            page.goto(f"{base}/", wait_until="networkidle")
            initial_count = page.locator("#memes .meme").count()
            if initial_count != 20:
                failures.append(f"expected 20 memes on first page, got {initial_count}")
            if page.locator("a.load-more[data-fx-trigger='revealed']").count() != 1:
                failures.append("missing revealed load-more sentinel on home")

            page.locator("a.load-more").scroll_into_view_if_needed()
            page.wait_for_function("document.querySelectorAll('#memes .meme').length > 20")
            after_scroll = page.locator("#memes .meme").count()
            if after_scroll < 25:
                failures.append(f"infinite scroll did not append memes (count={after_scroll})")
            if page.locator("a.load-more").count() != 0:
                failures.append("load-more sentinel remained after final page")

            page.goto(f"{base}/login", wait_until="networkidle")
            page.locator("form.account-form input[name=username_or_email]").fill(email)
            page.locator("form.account-form input[name=password]").fill(PASSWORD)
            page.locator("form.account-form input[type=submit]").click()
            page.wait_for_url(f"{base}/")

            like_btn = page.locator(f'#memes .meme[data-meme-id="{newest_id}"] button[data-role=like-button]')
            like_btn.wait_for()
            before = like_btn.locator("span").inner_text().strip()
            like_btn.click()
            page.wait_for_function(
                """([id, before]) => {
                  const btn = document.querySelector(`#memes .meme[data-meme-id="${id}"] button[data-role=like-button]`);
                  return btn && btn.querySelector('span')?.textContent.trim() !== before;
                }""",
                arg=[str(newest_id), before],
            )
            after = page.locator(
                f'#memes .meme[data-meme-id="{newest_id}"] button[data-role=like-button] span'
            ).inner_text().strip()
            if int(after) != int(before) + 1:
                failures.append(f"like count did not increase ({before} -> {after})")
            if page.locator(
                f'#memes .meme[data-meme-id="{newest_id}"] use[href$="#unlike-icon"]'
            ).count() != 1:
                failures.append("liked state icon missing after toggle")

            page.context.clear_cookies()
            page.goto(f"{base}/", wait_until="networkidle")
            page.locator(
                f'#memes .meme[data-meme-id="{newest_id}"] button[data-role=like-button]'
            ).click()
            page.wait_for_url("**/login**")
            if "/login" not in page.url:
                failures.append(f"logged-out like did not redirect to login (url={page.url})")

            page.goto(f"{base}/search?search=scrolltag", wait_until="networkidle")
            if page.locator("a.load-more[data-fx-trigger='revealed']").count() != 1:
                failures.append("missing load-more on search page")
            page.locator("a.load-more").scroll_into_view_if_needed()
            page.wait_for_function("document.querySelectorAll('#memes .meme').length > 20")

            page.goto(f"{base}/profile/{username}", wait_until="networkidle")
            if page.locator("a.load-more[data-fx-trigger='revealed']").count() != 1:
                failures.append("missing load-more on profile page")
            page.locator("a.load-more").scroll_into_view_if_needed()
            page.wait_for_function("document.querySelectorAll('#memes .meme').length > 20")

            browser.close()
    finally:
        server.shutdown()
        with app.app_context():
            db.engine.dispose()
        if db_path.exists():
            db_path.unlink()
        for path in uploads_dir.rglob("*"):
            if path.is_file():
                path.unlink()
        for path in sorted(uploads_dir.rglob("*"), reverse=True):
            if path.is_dir():
                path.rmdir()
        if uploads_dir.exists():
            uploads_dir.rmdir()

    if failures:
        print("VERIFY FAILED:")
        for item in failures:
            print(f" - {item}")
        return 1
    print("VERIFY OK: home/search/profile infinite scroll and like toggle behaved as expected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
