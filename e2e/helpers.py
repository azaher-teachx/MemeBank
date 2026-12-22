"""Shared helpers for MemeBank Playwright e2e tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile, rmtree
from flask import Response
from flask_login import login_user
from playwright.sync_api import Page, expect
from werkzeug.security import generate_password_hash

from website.database import db
from website.database.meme_model import Meme
from website.database.tag_model import Tag
from website.database.user_model import User

DEFAULT_PASSWORD = "TestPassword1"


def clear_directory(path: Path) -> None:
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        return
    for child in path.iterdir():
        if child.is_dir():
            rmtree(child)
        else:
            child.unlink()


def flashes_contain(page: Page, text: str) -> bool:
    container = page.locator("#messages-container")
    if container.count() == 0:
        return False
    return text.lower() in (container.inner_text() or "").lower()


def expect_flash(page: Page, text: str, *, timeout: float = 10_000) -> None:
    expect(page.locator("#messages-container")).to_contain_text(text, timeout=timeout)


@dataclass
class CreatedUser:
    id: int
    username: str
    email: str
    password: str
    first_name: str
    last_name: str


class DataFactory:
    def __init__(self, app, uploads_dir: Path, meme_image: Path):
        self.app = app
        self.uploads_dir = uploads_dir
        self.meme_image = meme_image
        self._user_seq = 0

    def create_user(
        self,
        *,
        username: str | None = None,
        email: str | None = None,
        password: str = DEFAULT_PASSWORD,
        first_name: str = "Unit",
        last_name: str = "Test",
        description: str | None = None,
        username_colour: str | None = None,
    ) -> CreatedUser:
        self._user_seq += 1
        seq = self._user_seq
        username = username or f"user_{seq}"
        email = email or f"user_{seq}@memebank.com"
        with self.app.app_context():
            user = User(
                email=email,
                username=username,
                first_name=first_name,
                last_name=last_name,
                password=generate_password_hash(password),
                description=description,
                username_colour=username_colour,
            )
            db.session.add(user)
            db.session.commit()
            return CreatedUser(
                id=user.id,
                username=user.username,
                email=user.email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )

    def create_meme(self, user_id: int, tags: str | list[str] = "meme") -> int:
        tag_names = tags.split() if isinstance(tags, str) else list(tags)
        memes_dir = self.uploads_dir / "memes"
        memes_dir.mkdir(parents=True, exist_ok=True)
        file_name = f"meme_{user_id}_{len(list(memes_dir.glob('*.jpg')))}.jpg"
        copyfile(self.meme_image, memes_dir / file_name)
        with self.app.app_context():
            meme = Meme(user_id=user_id, url=file_name)
            for name in tag_names:
                tag = db.session.query(Tag).filter(Tag.name == name).one_or_none()
                if not tag:
                    tag = Tag(name=name)
                meme.tags.append(tag)
            db.session.add(meme)
            db.session.commit()
            return meme.id

    def create_memes(self, user_id: int, count: int, tag: str = "scrolltag") -> list[int]:
        return [self.create_meme(user_id, tag) for _ in range(count)]

    def like_meme(self, meme_id: int, user_id: int) -> None:
        with self.app.app_context():
            meme = db.session.get(Meme, meme_id)
            user = db.session.get(User, user_id)
            assert meme is not None and user is not None
            meme.users_liked.append(user)
            db.session.commit()


class AuthHelper:
    def __init__(self, app, page: Page, base_url: str):
        self.app = app
        self.page = page
        self.base_url = base_url

    def login_via_form(
        self,
        identifier: str,
        password: str = DEFAULT_PASSWORD,
        *,
        next_url: str | None = None,
    ) -> None:
        path = "/login" if not next_url else f"/login?next={next_url}"
        self.page.goto(path, wait_until="domcontentloaded")
        form = self.page.locator("form.account-form")
        form.locator("input[name=username_or_email]").fill(identifier)
        form.locator("input[name=password]").fill(password)
        form.locator("input[type=submit]").click()

    def login_via_session(self, user: CreatedUser) -> None:
        """Inject a Flask session cookie without filling the login form."""
        self.page.goto("/", wait_until="domcontentloaded")
        with self.app.test_request_context("/") as request_context:
            db_user = db.session.get(User, user.id)
            assert db_user is not None
            login_user(db_user)
            assert request_context.session is not None
            response = Response()
            self.app.session_interface.save_session(
                self.app, request_context.session, response
            )
            cookie_header = None
            for header in response.headers.getlist("Set-Cookie"):
                if header.startswith("session="):
                    cookie_header = header
                    break
            assert cookie_header is not None, "Failed to mint a session cookie"
            value = cookie_header.split(";", 1)[0].split("=", 1)[1]
        self.page.context.add_cookies(
            [
                {
                    "name": "session",
                    "value": value,
                    "url": self.base_url,
                }
            ]
        )
        self.page.goto("/", wait_until="domcontentloaded")

    def logout_via_nav(self) -> None:
        toggle = self.page.locator("button.dropdown-toggle")
        toggle.click()
        logout = self.page.locator(".dropdown-menu form[action^='/logout'] button")
        if not logout.is_visible():
            toggle.click()
        with self.page.expect_navigation():
            logout.click()
        self.page.wait_for_load_state("domcontentloaded")


def fill_tagify(page: Page, tag: str) -> None:
    tag_input = page.locator("tags .tagify__input")
    tag_input.click()
    tag_input.type(tag)
    page.keyboard.press("Enter")


def meme_card(page: Page, meme_id: int):
    return page.locator(f'#memes .meme[data-meme-id="{meme_id}"]')


def like_button(page: Page, meme_id: int):
    return meme_card(page, meme_id).locator("button[data-role=like-button]")


def open_account_menu(page: Page) -> None:
    page.locator("button.dropdown-toggle").click()
