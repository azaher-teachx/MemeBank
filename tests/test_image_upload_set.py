from website.uploads.helpers.image_upload_set import ImageUploadSet, configure_uploads
from os import path
from io import BytesIO
import unittest
import tempfile

from PIL import Image, ImageOps


class ImageUploadSetTests(unittest.TestCase):
    def setUp(self):
        ImageUploadSet.base_path = None
        self.test_dir = path.join(path.dirname(path.realpath(__file__)), 'testData')
        return super().setUp()

    def _configure(self, tmpdir: str) -> ImageUploadSet:
        configure_uploads(tmpdir)
        return ImageUploadSet("testing")

    def _save_fixture(self, image_set: ImageUploadSet, fixture_name: str, out_name: str = "test_upload.jpg") -> str:
        fixture_path = path.join(self.test_dir, fixture_name)
        with open(fixture_path, "rb") as file:
            return image_set.save(file, out_name)

    def test_non_configured_upload_set(self):
        image_set = ImageUploadSet("testing")
        self.assertRaises(RuntimeError, lambda: image_set.destination)

    def test_create_upload_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            configure_uploads(tmpdir)
            image_set = ImageUploadSet("testing")
            image_set.destination

    def test_delete_nonexistent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            image_set.delete("nonexistent_file")

    def test_delete_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            self.assertRaises(ValueError, image_set.delete, "../outside.jpg")
            self.assertRaises(ValueError, image_set.delete, "/tmp/absolute.jpg")

    def test_save_jpeg(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "test_meme.jpg", "test_upload.jpg")
            stored_name = stored or "test_upload.jpg"
            self.assertTrue(path.exists(path.join(image_set.destination, stored_name)))

    def test_save_png(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "test_meme.png", "test_upload.jpg")
            stored_name = stored or "test_upload.jpg"
            self.assertTrue(path.exists(path.join(image_set.destination, stored_name)))

    def test_preserves_animated_gif(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "animated.gif", "meme_anim.jpg")
            stored_path = path.join(image_set.destination, stored)
            self.assertTrue(path.exists(stored_path))
            with Image.open(stored_path) as saved:
                self.assertEqual(saved.format, "GIF")
                self.assertGreater(getattr(saved, "n_frames", 1), 1)

    def test_preserves_animated_webp(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "animated.webp", "meme_anim.jpg")
            stored_path = path.join(image_set.destination, stored)
            self.assertTrue(path.exists(stored_path))
            with Image.open(stored_path) as saved:
                self.assertEqual(saved.format, "WEBP")
                self.assertGreater(getattr(saved, "n_frames", 1), 1)

    def test_applies_exif_orientation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "exif6_portrait.jpg")
            stored_path = path.join(image_set.destination, stored)
            with Image.open(path.join(self.test_dir, "exif6_portrait.jpg")) as source:
                expected = ImageOps.exif_transpose(source)
                self.assertIsNotNone(expected)
                expected_size = expected.size
                expected.close()
            with Image.open(stored_path) as saved:
                self.assertEqual(saved.size, expected_size)
                # Orientation tag should not be required for correct display.
                self.assertNotEqual(saved.getexif().get(274, 1), 6)

    def test_transparent_png_not_black_background(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "alpha.png")
            stored_path = path.join(image_set.destination, stored)
            with Image.open(stored_path) as saved:
                rgb = saved.convert("RGB")
                # Corner was fully transparent; should be light, not black.
                corner = rgb.getpixel((0, 0))
                self.assertGreaterEqual(min(corner), 200)
                rgb.close()

    def test_preserves_16bit_grayscale_midtones(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            stored = self._save_fixture(image_set, "gray16.png")
            stored_path = path.join(image_set.destination, stored)
            with Image.open(stored_path) as saved:
                rgb = saved.convert("RGB")
                pixel = rgb.getpixel((0, 0))
                # Mid-gray ~128, not white (255) or black (0).
                self.assertTrue(80 <= pixel[0] <= 176, f"expected mid-gray, got {pixel}")
                rgb.close()

    def test_rejects_oversized_dimensions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            with open(path.join(self.test_dir, "huge_dims.png"), "rb") as file:
                with self.assertRaises(ValueError) as ctx:
                    image_set.save(file, "huge.jpg")
            self.assertIn("dimensions", str(ctx.exception).lower())

    def test_rejects_tiff_content_despite_jpg_extension(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_set = self._configure(tmpdir)
            with open(path.join(self.test_dir, "tiff_as.jpg"), "rb") as file:
                with self.assertRaises(ValueError) as ctx:
                    image_set.save(file, "fake.jpg")
            self.assertIn("supported format", str(ctx.exception).lower())
