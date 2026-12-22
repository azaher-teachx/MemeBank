"""Account and profile settings flows."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, expect

from .helpers import AuthHelper, DataFactory, expect_flash

E2E_DIR = Path(__file__).resolve().parent
TEST_MEME = E2E_DIR / "testData" / "test_meme.jpg"


def test_settings_require_login(page: Page):
    page.goto("/settings/profile")
    page.wait_for_url("**/login**")
    page.goto("/settings/account")
    page.wait_for_url("**/login**")


def test_update_profile_settings(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user(username="profile_edit")
    auth.login_via_session(user)
    page.goto("/settings/profile")
    page.locator("textarea[name=description]").fill("Updated bio line")
    page.locator("input[name=username_colour]").fill("#abcdef")
    page.locator("input[name=profile_image]").set_input_files(str(TEST_MEME))
    page.locator("input[type=submit]").click()
    page.wait_for_url("**/settings/profile")
    expect_flash(page, "Profile settings saved")

    page.goto(f"/profile/{user.username}")
    expect(page.locator(".profile-desc-box")).to_contain_text("Updated bio line")
    expect(page.locator("#profile-username")).to_have_attribute(
        "data-username-color", "#abcdef"
    )
    # Custom avatar should be served from profile image route, not the default.
    src = page.locator(".profile-info-box img").get_attribute("src")
    assert src and f"/profile/image/{user.id}" in src


def test_update_account_settings_and_password(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user(
        username="acct_edit",
        email="acct@example.com",
        password="OldPassword1",
    )
    auth.login_via_form(user.email, password="OldPassword1")
    page.goto("/settings/account")
    page.locator("input[name=first_name]").fill("NewFirst")
    page.locator("input[name=last_name]").fill("NewLast")
    page.locator("input[name=email]").fill("acct-new@example.com")
    page.locator("input[name=current_password]").fill("OldPassword1")
    page.locator("input[name=new_password]").fill("NewPassword1")
    page.locator("input[name=confirm_new_password]").fill("NewPassword1")
    page.locator("input[type=submit]").click()
    page.wait_for_url("**/settings/account")
    expect_flash(page, "Account settings saved")

    # Log out and back in with the new credentials.
    page.locator("button.dropdown-toggle").click()
    page.locator(".dropdown-menu form[action^='/logout'] button").click()
    page.wait_for_url("**/")
    page.goto("/login")
    form = page.locator("form.account-form")
    form.locator("input[name=username_or_email]").fill("acct-new@example.com")
    form.locator("input[name=password]").fill("NewPassword1")
    form.locator("input[type=submit]").click()
    page.wait_for_url("**/")
    expect_flash(page, "NewFirst")


def test_account_settings_wrong_current_password(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user(
        email="wrongpw@example.com",
        password="CorrectPassword1",
    )
    auth.login_via_form(user.email, password="CorrectPassword1")
    page.goto("/settings/account")
    expect(page.locator("input[name=email]")).to_have_value(user.email)
    page.locator("input[name=current_password]").fill("WrongPassword1")
    page.locator("input[name=new_password]").fill("NewPassword1")
    page.locator("input[name=confirm_new_password]").fill("NewPassword1")
    page.locator("input[type=submit]").click()
    page.wait_for_load_state("networkidle")
    assert "/settings/account" in page.url
    expect_flash(page, "Current password is incorrect")


def test_account_settings_duplicate_email(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    factory.create_user(username="other_acct", email="taken@example.com")
    user = factory.create_user(username="self_acct", email="self@example.com")
    auth.login_via_session(user)
    page.goto("/settings/account")
    page.locator("input[name=email]").fill("taken@example.com")
    page.locator("input[type=submit]").click()
    page.wait_for_load_state("networkidle")
    assert "/settings/account" in page.url
    expect_flash(page, "Email already belongs to another account")
