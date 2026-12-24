"""Playwright regressions for QA-confirmed UI/UX failures."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, expect

from .helpers import AuthHelper, DataFactory, expect_flash, fill_tagify, meme_card

E2E_DIR = Path(__file__).resolve().parent
TEST_DATA = E2E_DIR / "testData"
TEST_MEME = TEST_DATA / "test_meme.jpg"
SQUARE_CAPTIONS = TEST_DATA / "square_captions.jpg"


def test_feed_uses_uniform_cropped_thumbnails(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    """Listing cards keep a uniform cropped tile; tall images must not stretch cards."""
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/upload")
    page.set_input_files("input#file-upload", str(SQUARE_CAPTIONS))
    fill_tagify(page, "captions")
    page.locator("form.upload-form input[type=submit]").click()
    page.wait_for_url("**/")
    img = page.locator("#memes .meme img").first
    expect(img).to_be_visible()
    styles = img.evaluate(
        """el => {
          const s = getComputedStyle(el);
          return { fit: s.objectFit, aspectRatio: s.aspectRatio };
        }"""
    )
    assert styles["fit"] == "cover", styles
    assert styles["aspectRatio"].startswith("1.35"), styles
    box = img.bounding_box()
    assert box is not None
    ratio = box["width"] / box["height"]
    assert 1.25 <= ratio <= 1.45, f"expected ~1.35 feed thumbnail, got ratio {ratio}"


def test_username_colour_applied_on_first_load(
    page: Page, factory: DataFactory
):
    user = factory.create_user(username="green_user", username_colour="#00ff00")
    meme_id = factory.create_meme(user.id, "greentag")
    page.goto("/")
    page.wait_for_load_state("networkidle")
    color = page.locator(
        f'#memes .meme[data-meme-id="{meme_id}"] a.meme-username'
    ).evaluate("el => getComputedStyle(el).color")
    assert color in ("rgb(0, 255, 0)", "rgba(0, 255, 0, 1)"), color

    page.goto(f"/profile/{user.username}")
    page.wait_for_load_state("networkidle")
    profile_color = page.locator("#profile-username").evaluate(
        "el => getComputedStyle(el).color"
    )
    assert profile_color in ("rgb(0, 255, 0)", "rgba(0, 255, 0, 1)"), profile_color


def test_upload_preview_empty_state_has_no_broken_image(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/upload")
    preview = page.locator("#imageResult")
    # Empty preview should not paint a broken-image icon.
    visible_broken = preview.evaluate(
        """el => {
          const style = getComputedStyle(el);
          if (style.display === 'none' || style.visibility === 'hidden') return false;
          if (!el.getAttribute('src')) return el.offsetWidth > 0 && el.offsetHeight > 0;
          return false;
        }"""
    )
    assert not visible_broken, "empty upload preview should not show a broken image element"


def test_upload_does_not_request_missing_tagify_polyfill(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    failed = []

    def on_response(response):
        if "tagify.polyfills" in response.url:
            failed.append((response.url, response.status))

    page.on("response", on_response)
    page.goto("/upload")
    page.wait_for_load_state("networkidle")
    assert not failed, f"tagify polyfill requests should not be made: {failed}"


def test_overlong_tag_keeps_file_and_shows_length_error(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/upload")
    page.set_input_files("input#file-upload", str(TEST_MEME))
    fill_tagify(page, "a" * 120)
    # Tagify rejects the overlong tag client-side; file must stay selected.
    expect(page.locator("#messages-container")).to_contain_text("100", timeout=5_000)
    assert "/upload" in page.url
    file_count = page.locator("input#file-upload").evaluate("el => el.files.length")
    assert file_count == 1


def test_hash_tag_displays_single_hash(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/upload")
    page.set_input_files("input#file-upload", str(TEST_MEME))
    fill_tagify(page, "#coffee")
    page.locator("form.upload-form input[type=submit]").click()
    page.wait_for_url("**/")
    expect_flash(page, "Meme Successfully Uploaded")
    expect(page.locator('#memes .meme a[href="/search?search=coffee"]')).to_have_text(
        "#coffee"
    )
    expect(page.locator("text=##coffee")).to_have_count(0)


def test_long_profile_description_wraps(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    long_token = "supercalifragilisticexpialidocious" * 8
    user = factory.create_user(username="wrap_user", description=long_token)
    auth.login_via_session(user)
    page.goto(f"/profile/{user.username}")
    desc = page.locator(".profile-desc-box")
    username = page.locator("#profile-username")
    desc_box = desc.bounding_box()
    user_box = username.bounding_box()
    assert desc_box is not None and user_box is not None
    # Username should remain fully visible (not clipped off the left).
    assert user_box["x"] >= 0
    overflow_x = desc.evaluate(
        "el => el.scrollWidth > el.clientWidth + 1"
    )
    # Description should wrap rather than force horizontal overflow of the header.
    header_overflow = page.locator(".profile-info-box").evaluate(
        "el => el.scrollWidth > el.clientWidth + 5"
    )
    assert not header_overflow, "profile header should not overflow horizontally"


def test_partial_and_hash_search_work(
    page: Page, factory: DataFactory
):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "coffee")
    page.goto("/")
    page.locator('form[action="/search"] input[name=search]').fill("cof")
    page.locator('form[action="/search"] button[type=submit]').click()
    page.wait_for_url("**/search?search=cof")
    expect(meme_card(page, meme_id)).to_be_visible()
    # Search box should keep the submitted query.
    expect(page.locator('form[action="/search"] input[name=search]')).to_have_value("cof")

    page.goto("/search?search=%23coffee")
    expect(meme_card(page, meme_id)).to_be_visible()


def test_many_tags_do_not_overflow_like_button(
    page: Page, factory: DataFactory
):
    user = factory.create_user()
    tags = [f"tag{i}longname" for i in range(12)]
    meme_id = factory.create_meme(user.id, tags)
    page.goto("/")
    card = meme_card(page, meme_id)
    like = card.locator("button[data-role=like-button]")
    expect(like).to_be_visible()
    card_box = card.bounding_box()
    like_box = like.bounding_box()
    assert card_box is not None and like_box is not None
    assert like_box["x"] + like_box["width"] <= card_box["x"] + card_box["width"] + 2
    assert like_box["y"] + like_box["height"] <= card_box["y"] + card_box["height"] + 2


def test_styled_404_page(page: Page):
    response = page.goto("/meme/999999")
    assert response is not None
    assert response.status == 404
    expect(page.locator("nav.navbar")).to_be_visible()
    expect(page.locator("a.navbar-brand")).to_contain_text("memebank")


def test_email_change_requires_password(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user(
        username="email_guard",
        email="guard@example.com",
        password="GuardPass1",
    )
    auth.login_via_form(user.email, password="GuardPass1")
    page.goto("/settings/account")
    page.locator("input[name=email]").fill("guard-new@example.com")
    page.locator("input[type=submit]").click()
    page.wait_for_load_state("networkidle")
    assert "/settings/account" in page.url
    expect_flash(page, "password")
    # Re-load settings; stored email must remain unchanged.
    page.goto("/settings/account")
    expect(page.locator("input[name=email]")).to_have_value(user.email)
