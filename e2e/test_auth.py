"""Authentication flows: register, login, logout, forgot password."""

from __future__ import annotations

import re
from urllib.parse import quote

from playwright.sync_api import Page, expect

from .helpers import DEFAULT_PASSWORD, AuthHelper, DataFactory, expect_flash, open_account_menu


def test_register_success(page: Page):
    page.goto("/register")
    form = page.locator("form.account-form")
    form.locator("input[name=first_name]").fill("Ada")
    form.locator("input[name=last_name]").fill("Lovelace")
    form.locator("input[name=username]").fill("ada_lovelace")
    form.locator("input[name=email]").fill("ada@example.com")
    form.locator("input[name=password]").fill(DEFAULT_PASSWORD)
    form.locator("input[name=confirm_password]").fill(DEFAULT_PASSWORD)
    form.locator("input[type=submit]").click()
    page.wait_for_url(re.compile(r"/$"))
    expect_flash(page, "Ada")
    open_account_menu(page)
    expect(page.locator(".dropdown-menu .text-dropdown-item")).to_have_text("ada_lovelace")


def test_register_validation_errors(page: Page):
    page.goto("/register")
    form = page.locator("form.account-form")
    form.locator("input[name=first_name]").fill("Ada")
    form.locator("input[name=last_name]").fill("Lovelace")
    form.locator("input[name=username]").fill("ab")  # too short
    form.locator("input[name=email]").fill("not-an-email")
    form.locator("input[name=password]").fill("short")
    form.locator("input[name=confirm_password]").fill("different")
    form.locator("input[type=submit]").click()
    # Client-side HTML5 / custom validation should keep the user on the page.
    assert "/register" in page.url
    expect(form.locator("input[name=username]")).to_be_visible()


def test_register_duplicate_username(page: Page, factory: DataFactory):
    factory.create_user(username="taken_user", email="first@example.com")
    page.goto("/register")
    form = page.locator("form.account-form")
    form.locator("input[name=first_name]").fill("Ada")
    form.locator("input[name=last_name]").fill("Lovelace")
    form.locator("input[name=username]").fill("taken_user")
    form.locator("input[name=email]").fill("second@example.com")
    form.locator("input[name=password]").fill(DEFAULT_PASSWORD)
    form.locator("input[name=confirm_password]").fill(DEFAULT_PASSWORD)
    form.locator("input[type=submit]").click()
    page.wait_for_load_state("networkidle")
    assert "/register" in page.url
    expect_flash(page, "Username already exists")


def test_register_duplicate_email(page: Page, factory: DataFactory):
    factory.create_user(username="first_user", email="dup@example.com")
    page.goto("/register")
    form = page.locator("form.account-form")
    form.locator("input[name=first_name]").fill("Ada")
    form.locator("input[name=last_name]").fill("Lovelace")
    form.locator("input[name=username]").fill("second_user")
    form.locator("input[name=email]").fill("dup@example.com")
    form.locator("input[name=password]").fill(DEFAULT_PASSWORD)
    form.locator("input[name=confirm_password]").fill(DEFAULT_PASSWORD)
    form.locator("input[type=submit]").click()
    page.wait_for_load_state("networkidle")
    assert "/register" in page.url
    expect_flash(page, "Email already belongs")


def test_login_username_and_email(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user(username="login_user", email="login@example.com")
    auth.login_via_form(user.username)
    page.wait_for_url(re.compile(r"/$"))
    expect_flash(page, user.first_name)
    open_account_menu(page)
    expect(page.locator(".dropdown-menu .text-dropdown-item")).to_have_text(user.username)

    auth.logout_via_nav()
    expect_flash(page, "logged out")

    auth.login_via_form(user.email)
    page.wait_for_url(re.compile(r"/$"))
    open_account_menu(page)
    expect(page.locator(".dropdown-menu .text-dropdown-item")).to_have_text(user.username)


def test_login_bad_credentials(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    auth.login_via_form(user.email, password="WrongPassword1")
    page.wait_for_load_state("networkidle")
    assert "/login" in page.url
    expect_flash(page, "Invalid email/username or password")


def test_login_next_redirect(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    auth.login_via_form(user.email, next_url="/about")
    page.wait_for_url(re.compile(r"/about"))
    expect(page.get_by_role("heading", name="About").first).to_be_visible()


def test_login_rejects_open_redirect(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    auth.login_via_form(user.email, next_url="https://evil.example/")
    page.wait_for_url(re.compile(r"/$"))
    assert "evil.example" not in page.url


def test_navbar_login(page: Page, factory: DataFactory):
    user = factory.create_user(username="nav_user", email="nav@example.com")
    page.goto("/")
    open_account_menu(page)
    form = page.locator(".dropdown-menu form").filter(has=page.locator("input[name=username_or_email]"))
    form.locator("input[name=username_or_email]").fill(user.email)
    form.locator("input[name=password]").fill(DEFAULT_PASSWORD)
    form.locator("button[type=submit]").click()
    page.wait_for_load_state("networkidle")
    open_account_menu(page)
    expect(page.locator(".dropdown-menu .text-dropdown-item")).to_have_text(user.username)


def test_logout(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    auth.login_via_session(user)
    open_account_menu(page)
    expect(page.locator(".dropdown-menu .text-dropdown-item")).to_have_text(user.username)
    auth.logout_via_nav()
    expect_flash(page, "logged out")
    open_account_menu(page)
    expect(
        page.locator(".dropdown-menu a.dropdown-item[href='/register']")
    ).to_be_visible()


def test_anonymous_only_pages_redirect_when_logged_in(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/login")
    page.wait_for_url(re.compile(r"/$"))
    expect_flash(page, "logged out users")
    page.goto("/register")
    page.wait_for_url(re.compile(r"/$"))
    page.goto("/forget_password")
    page.wait_for_url(re.compile(r"/$"))


def test_forget_password_page(page: Page):
    page.goto("/forget_password")
    expect(page.get_by_role("heading", name="Forgot Password")).to_be_visible()
    expect(page.locator("body")).to_contain_text("does not send password-reset emails")
    expect(page.locator("a[href='/login']")).to_be_visible()


def test_login_required_upload_redirects(page: Page):
    page.goto("/upload")
    page.wait_for_url(re.compile(r"/login"))
    assert "next=" in page.url
    assert quote("/upload", safe="") in page.url or "/upload" in page.url
