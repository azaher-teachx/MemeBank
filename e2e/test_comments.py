"""Playwright coverage for nested Markdown comments."""

from __future__ import annotations

from playwright.sync_api import Page, expect

from .helpers import AuthHelper, DataFactory, expect_flash


def test_anonymous_can_read_but_not_post(page: Page, factory: DataFactory):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "commenttag")
    page.goto(f"/meme/{meme_id}")
    expect(page.locator("#comment-section")).to_be_visible()
    expect(page.locator("#comment-section")).to_contain_text("Log in")
    expect(page.locator("#comment-section form.comment-compose")).to_have_count(0)


def test_post_reply_edit_delete_comments(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    owner = factory.create_user(username="meme_owner")
    author = factory.create_user(username="comment_author")
    meme_id = factory.create_meme(owner.id, "threadtag")

    auth.login_via_session(author)
    page.goto(f"/meme/{meme_id}")
    compose = page.locator("form.comment-compose")
    compose.locator("textarea[name=body]").fill("Top **level** comment")
    compose.locator("input[type=submit]").click()
    expect(page.locator("#comments-thread .comment").first).to_contain_text("level")
    expect(page.locator("#comments-thread .comment strong")).to_have_text("level")

    # Reply
    page.locator("[data-role=comment-reply-toggle]").first.click()
    reply_box = page.locator("[data-role=comment-reply-box]").first
    expect(reply_box).to_be_visible()
    reply_box.locator("textarea[name=body]").fill("A nested reply")
    reply_box.locator("button[type=submit]").click()
    expect(page.locator("#comments-thread")).to_contain_text("A nested reply")
    expect(page.locator(".comment-depth-1")).to_contain_text("A nested reply")

    # Edit top-level
    page.locator("[data-role=comment-edit-toggle]").first.click()
    edit_form = page.locator("[data-role=comment-edit-form]").first
    expect(edit_form).to_be_visible()
    edit_form.locator("textarea[name=body]").fill("Edited top comment")
    edit_form.locator("button[type=submit]").click()
    expect(page.locator("#comments-thread")).to_contain_text("Edited top comment")
    expect(page.locator("#comments-thread")).to_contain_text("(edited)")

    # Delete the reply (leaf) as author
    reply_comment = page.locator(".comment-depth-1")
    reply_comment.locator("button:has-text('Delete')").click()
    expect(page.locator("#comments-thread")).not_to_contain_text("A nested reply")

    # Delete top-level as author when it has no replies: removed
    page.locator(".comment-depth-0 button:has-text('Delete')").click()
    expect(page.locator("#comments-thread")).to_contain_text("No comments yet")


def test_meme_owner_can_delete_others_comment(
    page: Page, factory: DataFactory, auth: AuthHelper, app
):
    from website.database import db
    from website.database.comment_model import Comment

    owner = factory.create_user(username="owner_del_c")
    author = factory.create_user(username="author_del_c")
    meme_id = factory.create_meme(owner.id, "owndel")
    with app.app_context():
        comment = Comment(user_id=author.id, meme_id=meme_id, body="Please remove me")
        db.session.add(comment)
        db.session.commit()
        comment_id = comment.id

    auth.login_via_session(owner)
    page.goto(f"/meme/{meme_id}")
    expect(page.locator(f"#comment-{comment_id}")).to_contain_text("Please remove me")
    page.locator(f"#comment-{comment_id} button:has-text('Delete')").click()
    expect(page.locator("#comments-thread")).to_contain_text("No comments yet")


def test_soft_delete_keeps_placeholder_for_replies(
    page: Page, factory: DataFactory, auth: AuthHelper, app
):
    from website.database import db
    from website.database.comment_model import Comment

    user = factory.create_user(username="soft_del")
    meme_id = factory.create_meme(user.id, "softdel")
    with app.app_context():
        parent = Comment(user_id=user.id, meme_id=meme_id, body="Parent keeps tree")
        db.session.add(parent)
        db.session.commit()
        child = Comment(
            user_id=user.id,
            meme_id=meme_id,
            parent_id=parent.id,
            body="Child remains",
        )
        db.session.add(child)
        db.session.commit()
        parent_id = parent.id

    auth.login_via_session(user)
    page.goto(f"/meme/{meme_id}")
    page.locator(
        f"#comment-{parent_id} > .comment-content > .comment-actions button:has-text('Delete')"
    ).click()
    expect(page.locator(f"#comment-{parent_id}")).to_contain_text("Comment deleted")
    expect(page.locator("#comments-thread")).to_contain_text("Child remains")


def test_comment_preview_sanitizes(
    page: Page, factory: DataFactory, auth: AuthHelper
):
    user = factory.create_user()
    meme_id = factory.create_meme(user.id, "previewtag")
    auth.login_via_session(user)
    page.goto(f"/meme/{meme_id}")
    compose = page.locator("form.comment-compose")
    compose.locator("textarea[name=body]").fill(
        "**hi** <script>alert(1)</script> ![x](https://example.com/a.png)"
    )
    compose.locator("[data-role=comment-preview-btn]").click()
    preview = compose.locator("[data-role=comment-preview-slot]")
    expect(preview.locator("strong")).to_have_text("hi", timeout=5_000)
    html = preview.inner_html().lower()
    assert "<script>" not in html
    assert "<img" not in html


def test_reply_and_edit_forms_have_preview(
    page: Page, factory: DataFactory, auth: AuthHelper, app
):
    from website.database import db
    from website.database.comment_model import Comment

    user = factory.create_user(username="preview_forms")
    meme_id = factory.create_meme(user.id, "previewforms")
    with app.app_context():
        comment = Comment(user_id=user.id, meme_id=meme_id, body="Editable")
        db.session.add(comment)
        db.session.commit()

    auth.login_via_session(user)
    page.goto(f"/meme/{meme_id}")

    page.locator("[data-role=comment-reply-toggle]").first.click()
    reply_box = page.locator("[data-role=comment-reply-box]").first
    expect(reply_box.locator("[data-role=comment-preview-btn]")).to_be_visible()
    reply_box.locator("textarea[name=body]").fill("**reply** preview")
    reply_box.locator("[data-role=comment-preview-btn]").click()
    expect(reply_box.locator("[data-role=comment-preview-slot] strong")).to_have_text(
        "reply", timeout=5_000
    )

    page.locator("[data-role=comment-edit-toggle]").first.click()
    edit_form = page.locator("[data-role=comment-edit-form]").first
    expect(edit_form.locator("[data-role=comment-preview-btn]")).to_be_visible()
    edit_form.locator("textarea[name=body]").fill("*edit* preview")
    edit_form.locator("[data-role=comment-preview-btn]").click()
    expect(edit_form.locator("[data-role=comment-preview-slot] em")).to_have_text(
        "edit", timeout=5_000
    )


def test_deep_replies_stop_indenting_after_four_levels(
    page: Page, factory: DataFactory, auth: AuthHelper, app
):
    from website.database import db
    from website.database.comment_model import Comment

    user = factory.create_user(username="deep_indent")
    meme_id = factory.create_meme(user.id, "deepindent")
    with app.app_context():
        parent_id = None
        for index in range(6):
            comment = Comment(
                user_id=user.id,
                meme_id=meme_id,
                parent_id=parent_id,
                body=f"Depth {index}",
            )
            db.session.add(comment)
            db.session.commit()
            parent_id = comment.id

    auth.login_via_session(user)
    page.goto(f"/meme/{meme_id}")
    expect(page.locator('[data-depth="5"]')).to_contain_text("Depth 5")

    x3 = page.locator('[data-depth="3"]').bounding_box()["x"]
    x4 = page.locator('[data-depth="4"]').first.bounding_box()["x"]
    x5 = page.locator('[data-depth="5"]').bounding_box()["x"]
    assert x4 > x3 + 5, f"depth 4 should indent further than depth 3: {x3=} {x4=}"
    assert abs(x5 - x4) < 2, f"depth 5+ should match depth 4 indent: {x4=} {x5=}"
