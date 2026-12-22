"""Browsing flows: home, about, search, profiles, infinite scroll."""

from __future__ import annotations

from playwright.sync_api import Page, expect

from .helpers import AuthHelper, DataFactory, expect_flash, meme_card


def test_home_empty_state(page: Page):
    page.goto("/")
    expect(page.locator(".empty-state")).to_contain_text("No memes have been uploaded yet")


def test_home_shows_memes_and_about(page: Page, factory: DataFactory):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "cats")
    page.goto("/")
    expect(meme_card(page, meme_id)).to_be_visible()
    expect(meme_card(page, meme_id).locator('a[href="/search?search=cats"]')).to_be_visible()

    page.goto("/about")
    expect(page.get_by_role("heading", name="About").first).to_be_visible()
    expect(page.locator("body")).to_contain_text("Queen's University")


def test_home_infinite_scroll(page: Page, factory: DataFactory):
    user = factory.create_user()
    factory.create_memes(user.id, 25, tag="scrolltag")
    page.goto("/", wait_until="networkidle")
    expect(page.locator("#memes .meme")).to_have_count(20)
    expect(page.locator("a.load-more[data-fx-trigger='revealed']")).to_have_count(1)
    page.locator("a.load-more").scroll_into_view_if_needed()
    page.wait_for_function("document.querySelectorAll('#memes .meme').length >= 25")
    expect(page.locator("#memes .meme")).to_have_count(25)
    expect(page.locator("a.load-more")).to_have_count(0)


def test_search_results_and_no_results(page: Page, factory: DataFactory):
    user = factory.create_user()
    hit_id = factory.create_meme(user.id, "uniquehit")
    factory.create_meme(user.id, "other")

    page.goto("/")
    page.locator('form[action="/search"] input[name=search]').fill("uniquehit")
    page.locator('form[action="/search"] button[type=submit]').click()
    page.wait_for_url("**/search?search=uniquehit")
    expect(page.locator("h3")).to_contain_text("uniquehit")
    expect(meme_card(page, hit_id)).to_be_visible()

    page.goto("/search?search=doesnotexist")
    expect(page.locator(".empty-state")).to_contain_text("No memes matched your search")


def test_search_invalid_redirects_home(page: Page):
    page.goto("/search")
    page.wait_for_url("**/")
    expect_flash(page, "Invalid Search")


def test_search_infinite_scroll(page: Page, factory: DataFactory):
    user = factory.create_user()
    factory.create_memes(user.id, 25, tag="searchscroll")
    page.goto("/search?search=searchscroll", wait_until="networkidle")
    expect(page.locator("#memes .meme")).to_have_count(20)
    page.locator("a.load-more").scroll_into_view_if_needed()
    page.wait_for_function("document.querySelectorAll('#memes .meme').length >= 25")
    expect(page.locator("#memes .meme")).to_have_count(25)


def test_profile_own_and_other(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    owner = factory.create_user(
        username="owner_user",
        description="Hello from owner",
        username_colour="#112233",
    )
    visitor = factory.create_user(username="visitor_user")
    meme_id = factory.create_meme(owner.id, "profiletag")

    page.goto(f"/profile/{owner.username}")
    expect(page.locator("#profile-username")).to_have_text(owner.username)
    expect(page.locator(".profile-desc-box")).to_contain_text("Hello from owner")
    expect(meme_card(page, meme_id)).to_be_visible()

    auth.login_via_session(visitor)
    page.goto(f"/profile/{owner.username}")
    expect(meme_card(page, meme_id)).to_be_visible()
    page.goto(f"/profile/{visitor.username}")
    expect(page.locator(".empty-state")).to_contain_text("has not uploaded any memes yet")


def test_profile_infinite_scroll(page: Page, factory: DataFactory):
    user = factory.create_user(username="scroll_profile")
    factory.create_memes(user.id, 25, tag="profilescroll")
    page.goto(f"/profile/{user.username}", wait_until="networkidle")
    expect(page.locator("#memes .meme")).to_have_count(20)
    page.locator("a.load-more").scroll_into_view_if_needed()
    page.wait_for_function("document.querySelectorAll('#memes .meme').length >= 25")
    expect(page.locator("#memes .meme")).to_have_count(25)


def test_profile_not_found(page: Page):
    response = page.goto("/profile/no_such_user_xyz")
    assert response is not None
    assert response.status == 404


def test_popular_tags_sidebar(page: Page, factory: DataFactory):
    user = factory.create_user()
    factory.create_meme(user.id, "populartag")
    page.goto("/")
    page.locator("#sidebar-toggle").click()
    link = page.locator('#sidebar-links a[href="/search?search=populartag"]')
    expect(link).to_be_visible()
    link.click()
    page.wait_for_url("**/search?search=populartag")
