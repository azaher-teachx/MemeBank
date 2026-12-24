"""Unit regression tests for QA-confirmed failures."""

import unittest
from io import BytesIO
from os import path, remove, mkdir
from uuid import uuid4
from shutil import rmtree

from werkzeug.datastructures import FileStorage
from werkzeug.security import check_password_hash
from flask_migrate import stamp

from website import create_app
from website.config import TestConfig
from website.database import db
from website.database.user_model import User
from website.database.tag_model import Tag

from .base_test_class import BaseTestClass

OVERFLOW_ID = "99999999999999999999999"


class OverflowIdTests(BaseTestClass):
    def test_meme_page_overflow_id_is_not_found(self):
        response = self.client.get(f"/meme/{OVERFLOW_ID}")
        self.assertEqual(response.status_code, 404)

    def test_meme_image_overflow_id_is_not_found(self):
        response = self.client.get(f"/meme/image/{OVERFLOW_ID}")
        self.assertEqual(response.status_code, 404)

    def test_profile_image_overflow_id_is_not_found(self):
        response = self.client.get(f"/profile/image/{OVERFLOW_ID}")
        self.assertEqual(response.status_code, 404)

    def test_home_overflow_last_id_is_not_found(self):
        response = self.client.get(f"/?last_id={OVERFLOW_ID}")
        self.assertEqual(response.status_code, 404)

    def test_search_overflow_last_id_is_not_found(self):
        response = self.client.get(f"/search?search=coffee&last_id={OVERFLOW_ID}")
        self.assertEqual(response.status_code, 404)

    def test_toggle_like_overflow_id_is_not_found(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/api/toggleLike",
                data=dict(id=OVERFLOW_ID),
                headers={"X-FX-Request": "true"},
            )
            self.assertEqual(response.status_code, 404)

    def test_delete_overflow_id_is_not_found(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/delete",
                data=dict(id=OVERFLOW_ID),
                content_type="multipart/form-data",
            )
            self.assertEqual(response.status_code, 302)
            with self.client.session_transaction() as session:
                messages = [message for _, message in session.get("_flashes", [])]
            self.assertTrue(
                any("Unable to locate meme" in message for message in messages),
                messages,
            )


class SearchRegressionTests(BaseTestClass):
    def test_partial_tag_search(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "coffee")
        response = self.client.get("/search?search=cof")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f'data-meme-id="{meme_id}"', response.text)

    def test_space_separated_tag_search(self):
        user_id = self.createTestUser()
        coffee_id = self.createTestMeme(user_id, "coffee")
        dogs_id = self.createTestMeme(user_id, "dogs")
        response = self.client.get("/search?search=coffee%20dogs")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f'data-meme-id="{coffee_id}"', response.text)
        self.assertIn(f'data-meme-id="{dogs_id}"', response.text)

    def test_hash_prefixed_tag_search(self):
        user_id = self.createTestUser()
        meme_id = self.createTestMeme(user_id, "coffee")
        response = self.client.get("/search?search=%23coffee")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f'data-meme-id="{meme_id}"', response.text)


class TagValidationRegressionTests(BaseTestClass):
    def _jpeg_storage(self) -> FileStorage:
        with open(path.join(self.test_dir, "test_meme.jpg"), "rb") as handle:
            return FileStorage(
                stream=BytesIO(handle.read()),
                content_type="image/jpeg",
                filename="meme.jpg",
            )

    def test_overlong_tag_has_specific_error(self):
        user_id = self.createTestUser()
        long_tag = "a" * 120
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/upload",
                data=dict(
                    meme=self._jpeg_storage(),
                    tags=f'[{{"value": "{long_tag}"}}]',
                ),
                content_type="multipart/form-data",
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("100", response.text)
            self.assertNotIn("cannot be empty or contain commas", response.text)

    def test_hash_prefixed_tag_is_stripped_on_store(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/upload",
                data=dict(
                    meme=self._jpeg_storage(),
                    tags='[{"value": "#coffee"}]',
                ),
                content_type="multipart/form-data",
            )
            self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            tag = db.session.query(Tag).filter(Tag.name == "coffee").one_or_none()
            self.assertIsNotNone(tag)
            hash_tag = db.session.query(Tag).filter(Tag.name == "#coffee").one_or_none()
            self.assertIsNone(hash_tag)


class UploadVariantRegressionTests(BaseTestClass):
    def _upload(self, fixture_name: str, filename: str, tag: str):
        with open(path.join(self.test_dir, fixture_name), "rb") as handle:
            storage = FileStorage(
                stream=BytesIO(handle.read()),
                content_type="application/octet-stream",
                filename=filename,
            )
        return self.client.post(
            "/upload",
            data=dict(meme=storage, tags=f'[{{"value": "{tag}"}}]'),
            content_type="multipart/form-data",
        )

    def test_rejects_tiff_named_jpg_via_upload(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self._upload("tiff_as.jpg", "photo.jpg", "tiff")
            self.assertEqual(response.status_code, 200)
            self.assertIn("supported format", response.text.lower())

    def test_rejects_huge_dimensions_via_upload(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self._upload("huge_dims.png", "huge.png", "huge")
            self.assertEqual(response.status_code, 200)
            self.assertIn("dimension", response.text.lower())


class AccountEmailPasswordRegressionTests(BaseTestClass):
    def test_email_change_requires_current_password(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/settings/account",
                data=dict(
                    first_name=self.TEST_FIRST_NAME,
                    last_name=self.TEST_LAST_NAME,
                    email="new-email@memebank.com",
                ),
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("Current password", response.text)
        with self.app.app_context():
            user = db.session.get(User, user_id)
            self.assertEqual(
                user.email,
                self.TEST_USER_EMAIL_TEMPLATE.format(user_id),
            )

    def test_email_change_with_current_password_succeeds(self):
        user_id = self.createTestUser()
        with self.logged_in_context(user_id):
            response = self.client.post(
                "/settings/account",
                data=dict(
                    first_name=self.TEST_FIRST_NAME,
                    last_name=self.TEST_LAST_NAME,
                    email="changed@memebank.com",
                    current_password=self.TEST_USER_PASSWORD,
                ),
            )
            self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            user = db.session.get(User, user_id)
            self.assertEqual(user.email, "changed@memebank.com")
            self.assertTrue(
                check_password_hash(user.password, self.TEST_USER_PASSWORD)
            )


class ErrorPageRegressionTests(BaseTestClass):
    def test_404_uses_app_layout(self):
        response = self.client.get("/meme/999999")
        self.assertEqual(response.status_code, 404)
        self.assertIn("memebank", response.text)
        self.assertIn("navbar", response.text)
        self.assertNotIn("Werkzeug", response.text)

    def test_413_uses_app_layout(self):
        from flask import request
        from werkzeug.exceptions import RequestEntityTooLarge

        size = self.app.config["MAX_CONTENT_LENGTH"] + 1
        with self.app.test_request_context(
            "/upload",
            method="POST",
            data=b"x" * size,
            content_type="application/octet-stream",
            content_length=size,
        ):
            with self.assertRaises(RequestEntityTooLarge) as raised:
                request.get_data()
            response = self.app.handle_user_exception(raised.exception)
        if isinstance(response, tuple):
            body, status = response[0], response[1]
            text = body if isinstance(body, str) else body.get_data(as_text=True)
        else:
            status = response.status_code
            text = response.get_data(as_text=True)
        self.assertEqual(status, 413)
        self.assertIn("memebank", text)
        self.assertIn("navbar", text)


class RateLimitRegressionTests(unittest.TestCase):
    """Login/register limits must count POST submissions, not GET page views."""

    @classmethod
    def setUpClass(cls):
        from os import path as ospath

        cls.test_dir = ospath.join(ospath.dirname(ospath.realpath(__file__)), "testData")
        cls.uploads_dir = ospath.join(cls.test_dir, f"uploads_rate_{uuid4().hex}")
        mkdir(cls.uploads_dir)
        cls.db_path = ospath.join(cls.test_dir, f"{uuid4().hex}.db")
        config = TestConfig(cls.db_path, cls.uploads_dir)
        config.RATELIMIT_ENABLED = True
        cls.app = create_app(config)

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.engine.dispose()
            remove(cls.db_path)
        rmtree(cls.uploads_dir)

    def setUp(self):
        self.client = self.app.test_client()
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()
            stamp()

    def test_login_get_views_do_not_trigger_rate_limit(self):
        for _ in range(12):
            response = self.client.get("/login")
            self.assertEqual(response.status_code, 200, response.text)

    def test_login_post_submissions_are_rate_limited(self):
        limited = False
        for _ in range(12):
            response = self.client.post(
                "/login",
                data=dict(username_or_email="nobody", password="bad-password"),
            )
            if response.status_code == 429:
                limited = True
                self.assertIn("memebank", response.text)
                break
        self.assertTrue(limited, "Expected POST /login to be rate limited")
