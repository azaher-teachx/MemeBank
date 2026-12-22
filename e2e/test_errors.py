"""Flash messages, 404s, and CSRF behaviour."""

from __future__ import annotations

from playwright.sync_api import Page, expect

from .helpers import AuthHelper, DataFactory, expect_flash


def test_404_pages(page: Page):
    for path in ("/meme/999999", "/profile/missing_user_zzz", "/meme/image/999999"):
        response = page.goto(path)
        assert response is not None, path
        assert response.status == 404, path


def test_flash_messages_render_as_alerts(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_form(user.email)
    page.wait_for_url("**/")
    expect(page.locator("#messages-container .alert")).to_have_count(1)
    expect(page.locator("#messages-container .alert")).to_contain_text(user.first_name)


def test_like_error_appends_alert(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/")
    # Inject a like form for a missing meme; fx.js scans new nodes and swaps errors
    # into #messages-container.
    page.evaluate(
        """() => {
          const form = document.createElement('form');
          form.method = 'post';
          form.setAttribute('data-fx-post', '/api/toggleLike');
          form.setAttribute('data-fx-target', 'this');
          form.setAttribute('data-fx-swap', 'replace');
          form.innerHTML = '<input type="hidden" name="id" value="999999">'
            + '<button type="submit" id="missing-like">like missing</button>';
          document.body.appendChild(form);
        }"""
    )
    page.locator("#missing-like").click()
    expect(page.locator("#messages-container .alert")).to_contain_text(
        "Unable to locate meme",
        timeout=10_000,
    )


def test_csrf_rejection_on_logout(page: Page, factory: DataFactory, auth: AuthHelper):
    user = factory.create_user()
    auth.login_via_session(user)
    page.goto("/")
    # Strip the CSRF token from the logout form and submit it.
    page.locator("button.dropdown-toggle").click()
    page.evaluate(
        """() => {
          const input = document.querySelector(
            ".dropdown-menu form[action^='/logout'] input[name=csrf_token]"
          );
          if (input) input.remove();
        }"""
    )
    response_status = {"code": None}

    def handle(response):
        if "/logout" in response.url and response.request.method == "POST":
            response_status["code"] = response.status

    page.on("response", handle)
    page.locator(".dropdown-menu form[action^='/logout'] button").click()
    page.wait_for_timeout(1000)
    assert response_status["code"] == 400
    # Session should still be alive after rejected logout.
    page.goto("/")
    page.locator("button.dropdown-toggle").click()
    expect(page.locator(".dropdown-menu .text-dropdown-item")).to_have_text(user.username)


def test_fragments_assets_and_csrf_meta(page: Page):
    page.goto("/")
    expect(page.locator('meta[name="csrf-token"]')).to_have_count(1)
    expect(page.locator('meta[name="csrf-header"]')).to_have_count(1)
    script_src = page.locator('script[src*="/fx/"]').first.get_attribute("src")
    assert script_src and "/fx/" in script_src
