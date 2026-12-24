from website.database import db
from website.database.comment_model import Comment
from website.database.meme_model import Meme

from .base_test_class import BaseTestClass


class CommentTests(BaseTestClass):
    def _create_comment(self, user_id: int, meme_id: int, body: str = "Hello", parent_id=None) -> int:
        with self.app.app_context():
            comment = Comment(
                user_id=user_id,
                meme_id=meme_id,
                body=body,
                parent_id=parent_id,
            )
            db.session.add(comment)
            db.session.commit()
            return comment.id

    def test_meme_page_lists_comments_for_anonymous(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        self._create_comment(user_id, meme_id, "Public note")
        response = self.client.get(f"/meme/{meme_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Public note", response.text)
        self.assertIn("Log in", response.text)
        self.assertIn("to leave a comment", response.text)

    def test_anonymous_cannot_post_comment(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        response = self.client.post(
            f"/meme/{meme_id}/comments",
            data=dict(body="Nope"),
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.startswith("/login"))
        with self.app.app_context():
            self.assertEqual(db.session.query(Comment).count(), 0)

    def test_signed_in_user_can_post_and_reply(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        with self.logged_in_context(user_id):
            response = self.client.post(
                f"/meme/{meme_id}/comments",
                data=dict(body="Top level **hi**"),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("<strong>hi</strong>", response.text)
            self.assertIn('id="comment-section"', response.text)

        with self.app.app_context():
            parent = db.session.query(Comment).one()
            parent_id = parent.id

        with self.logged_in_context(user_id):
            response = self.client.post(
                f"/meme/{meme_id}/comments",
                data=dict(body="A reply", parent_id=parent_id),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("A reply", response.text)
            self.assertIn("comment-depth-1", response.text)

    def test_reply_cannot_attach_to_other_memes_comment(self):
        user_id = self.createTestUser()
        meme_a = self.createTestMeme(user_id, "a")
        meme_b = self.createTestMeme(user_id, "b")
        foreign_comment = self._create_comment(user_id, meme_a, "on A")
        with self.logged_in_context(user_id):
            response = self.client.post(
                f"/meme/{meme_b}/comments",
                data=dict(body="bad reply", parent_id=foreign_comment),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 404)
        with self.app.app_context():
            self.assertEqual(db.session.query(Comment).count(), 1)

    def test_non_author_cannot_edit(self):
        author_id = self.createTestUser()
        other_id = self.createTestUser()
        meme_id = self.createTestMeme(author_id, "tag")
        comment_id = self._create_comment(author_id, meme_id, "original")
        with self.logged_in_context(other_id):
            response = self.client.post(
                f"/comment/{comment_id}/edit",
                data=dict(body="hacked"),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 403)
        with self.app.app_context():
            comment = db.session.get(Comment, comment_id)
            self.assertEqual(comment.body, "original")

    def test_author_can_edit(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        comment_id = self._create_comment(user_id, meme_id, "original")
        with self.logged_in_context(user_id):
            response = self.client.post(
                f"/comment/{comment_id}/edit",
                data=dict(body="updated body"),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("updated body", response.text)
            self.assertIn("(edited)", response.text)

    def test_only_author_or_meme_owner_can_delete(self):
        owner_id = self.createTestUser()
        author_id = self.createTestUser()
        stranger_id = self.createTestUser()
        meme_id = self.createTestMeme(owner_id, "tag")
        comment_id = self._create_comment(author_id, meme_id, "bye")

        with self.logged_in_context(stranger_id):
            response = self.client.post(
                f"/comment/{comment_id}/delete",
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 403)

        with self.logged_in_context(owner_id):
            response = self.client.post(
                f"/comment/{comment_id}/delete",
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("bye", response.text)

        with self.app.app_context():
            self.assertIsNone(db.session.get(Comment, comment_id))

    def test_deleted_comment_with_replies_becomes_placeholder(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        parent_id = self._create_comment(user_id, meme_id, "parent")
        self._create_comment(user_id, meme_id, "child", parent_id=parent_id)

        with self.logged_in_context(user_id):
            response = self.client.post(
                f"/comment/{parent_id}/delete",
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("Comment deleted", response.text)
            self.assertIn("child", response.text)

        with self.app.app_context():
            parent = db.session.get(Comment, parent_id)
            self.assertIsNotNone(parent)
            self.assertTrue(parent.is_deleted)
            self.assertIsNone(parent.body)

    def test_reject_empty_and_overlong_comments(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        with self.logged_in_context(user_id):
            empty = self.client.post(
                f"/meme/{meme_id}/comments",
                data=dict(body="   "),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(empty.status_code, 400)
            long_body = "x" * 2001
            too_long = self.client.post(
                f"/meme/{meme_id}/comments",
                data=dict(body=long_body),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(too_long.status_code, 400)
        with self.app.app_context():
            self.assertEqual(db.session.query(Comment).count(), 0)

    def test_deleting_meme_removes_comments(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "tag")
        parent_id = self._create_comment(user_id, meme_id, "parent")
        self._create_comment(user_id, meme_id, "child", parent_id=parent_id)
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/delete",
                data=dict(id=meme_id),
                content_type="multipart/form-data",
            )
            self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Meme, meme_id))
            self.assertEqual(db.session.query(Comment).count(), 0)

    def test_preview_uses_same_renderer(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/comments/preview",
                data=dict(body="**safe** <script>bad</script> ![x](https://x/y.png)"),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("<strong>safe</strong>", response.text)
            self.assertNotIn("<script>", response.text.lower())
            self.assertNotIn("<img", response.text.lower())

    def test_oversized_comment_id_is_not_found(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/comment/99999999999999999999999/delete",
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 404)
