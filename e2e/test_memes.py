"""Meme flows: upload, view, like, delete, download."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, expect

from .helpers import (
    AuthHelper,
    DataFactory,
    expect_flash,
    fill_tagify,
    like_button,
    meme_card,
)

E2E_DIR = Path(__file__).resolve().parent
TEST_MEME = E2E_DIR / "testData" / "test_meme.jpg"


def test_upload_meme(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/upload")
    page.set_input_files("input#file-upload", str(TEST_MEME))
    fill_tagify(page, "uploadedtag")
    page.locator("form.upload-form input[type=submit]").click()
    page.wait_for_url("**/")
    expect_flash(page, "Meme Successfully Uploaded")
    expect(page.locator("#memes .meme")).to_have_count(1)
    expect(
        page.locator('#memes .meme a[href="/search?search=uploadedtag"]').first
    ).to_be_visible()


def test_upload_requires_image_and_tags(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/upload")
    # Submit empty form — HTML5 validation or server flash.
    page.locator("form.upload-form input[type=submit]").click()
    assert "/upload" in page.url
    expect(page.locator("form.upload-form")).to_be_visible()


def test_view_meme_and_download(
    page: Page, factory: DataFactory, e2e_paths: dict
):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "viewtag")
    page.goto("/")
    page.locator(f'a[href="/meme/{meme_id}"]').first.click()
    page.wait_for_url(f"**/meme/{meme_id}")
    image = page.locator(f'img[src="/meme/image/{meme_id}"]')
    expect(image).to_be_visible()
    assert page.evaluate(
        """(el) => el.complete && el.naturalWidth > 0""",
        image.element_handle(),
    )

    with page.expect_download() as download_info:
        page.locator(f'a[download="meme_{meme_id}.jpg"]').click()
    download = download_info.value
    assert download.suggested_filename == f"meme_{meme_id}.jpg"
    target = e2e_paths["downloads"] / download.suggested_filename
    download.save_as(target)
    assert target.exists() and target.stat().st_size > 0


def test_like_and_unlike(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "liketag")
    auth.login_via_session(user)
    page.goto("/")
    button = like_button(page, meme_id)
    before = button.locator("span").inner_text().strip()
    button.click()
    page.wait_for_function(
        """([id, before]) => {
          const btn = document.querySelector(
            `#memes .meme[data-meme-id="${id}"] button[data-role=like-button]`
          );
          return btn && btn.querySelector('span')?.textContent.trim() !== before;
        }""",
        arg=[str(meme_id), before],
    )
    after = like_button(page, meme_id).locator("span").inner_text().strip()
    assert int(after) == int(before) + 1
    expect(
        meme_card(page, meme_id).locator('use[href$="#unlike-icon"]')
    ).to_have_count(1)

    like_button(page, meme_id).click()
    page.wait_for_function(
        """([id, liked]) => {
          const btn = document.querySelector(
            `#memes .meme[data-meme-id="${id}"] button[data-role=like-button]`
          );
          return btn && btn.querySelector('span')?.textContent.trim() === liked;
        }""",
        arg=[str(meme_id), before],
    )
    expect(
        meme_card(page, meme_id).locator('use[href$="#like-icon"]')
    ).to_have_count(1)


def test_like_logged_out_redirects_to_login(page: Page, factory: DataFactory):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "needlogin")
    page.goto("/")
    like_button(page, meme_id).click()
    page.wait_for_url("**/login**")
    assert "/login" in page.url


def test_delete_own_meme(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "deletetag")
    auth.login_via_session(user)
    page.goto(f"/meme/{meme_id}")
    page.locator('button.link-danger[data-bs-toggle="modal"]').click()
    modal = page.locator("#deleteModal")
    expect(modal).to_be_visible()
    modal.locator("button[type=submit]").click()
    page.wait_for_url("**/")
    expect_flash(page, "Successfully deleted meme")
    expect(page.locator(f'a[href="/meme/{meme_id}"]')).to_have_count(0)


def test_cannot_delete_other_users_meme(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    owner = factory.create_user(username="owner_del")
    other = factory.create_user(username="other_del")
    meme_id = factory.create_meme(owner.id, "protected")
    auth.login_via_session(other)
    page.goto(f"/meme/{meme_id}")
    expect(page.locator('button.link-danger[data-bs-toggle="modal"]')).to_have_count(0)

    # Direct POST without a valid CSRF is rejected; with CSRF from the page it is 403.
    # Navigate home first so we have a CSRF meta token, then post via fetch.
    page.goto("/")
    status = page.evaluate(
        """async (memeId) => {
          const token = document.querySelector('meta[name=csrf-token]')?.content;
          const body = new FormData();
          body.append('id', memeId);
          body.append('csrf_token', token);
          const response = await fetch('/delete', { method: 'POST', body, credentials: 'same-origin' });
          return response.status;
        }""",
        meme_id,
    )
    assert status == 403


def test_meme_not_found(page: Page):
    response = page.goto("/meme/999999")
    assert response is not None
    assert response.status == 404
