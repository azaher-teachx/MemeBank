from typing import IO, Optional
from pathvalidate import is_valid_filepath, is_valid_filename, sanitize_filename
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError
from PIL._typing import StrOrBytesPath
from werkzeug.utils import safe_join
import os
from io import BytesIO

# SVG is intentionally omitted: Pillow cannot decode SVG, so uploads would always fail.
IMAGES = tuple('jpg jpe jpeg png gif bmp webp'.split())
ALLOWED_FORMATS = frozenset({'JPEG', 'PNG', 'GIF', 'BMP', 'WEBP'})
# Reject images that exceed a reasonable dimension on either side.
MAX_IMAGE_DIMENSION = 8192
_FORMAT_EXTENSIONS = {
    'JPEG': '.jpg',
    'PNG': '.png',
    'GIF': '.gif',
    'WEBP': '.webp',
}


def configure_uploads(base_path: str):
    if not is_valid_filepath(base_path, platform="auto"):
        raise ValueError(f"The base uploads path provided does not have valid path syntax! Provided: {base_path}")

    os.makedirs(base_path, exist_ok=True)

    ImageUploadSet.base_path = base_path


def _normalize_high_bit_depth(image: Image.Image) -> Image.Image:
    """Scale 16-bit / 32-bit integer modes down to 8-bit so mid-tones stay mid-tones."""
    if image.mode in ('I;16', 'I;16L', 'I;16B', 'I;16N', 'I'):
        # Pillow's convert('L') / convert('RGB') maps the full 16-bit range poorly
        # (mid-gray 32768 becomes white). Scale to 8-bit first.
        scaled = image.point(lambda value: value * (1.0 / 256.0))
        return scaled.convert('L')
    return image


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    """Convert to RGB, compositing transparency onto a light background."""
    image = _normalize_high_bit_depth(image)
    if image.mode in ('RGBA', 'LA') or (image.mode == 'P' and 'transparency' in image.info):
        rgba = image.convert('RGBA')
        background = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
        composited = Image.alpha_composite(background, rgba)
        rgba.close()
        background.close()
        rgb = composited.convert('RGB')
        composited.close()
        return rgb
    if image.mode != 'RGB':
        return image.convert('RGB')
    return image


def _is_animated(image: Image.Image) -> bool:
    return bool(getattr(image, 'is_animated', False) and getattr(image, 'n_frames', 1) > 1)


def _replace_extension(filename: str, extension: str) -> str:
    root, _ = os.path.splitext(filename)
    return f'{root}{extension}'


def _save_animated(image: Image.Image, full_path: str, fmt: str) -> None:
    frames = []
    durations = []
    try:
        for frame in ImageSequence.Iterator(image):
            copied = frame.copy()
            transposed = ImageOps.exif_transpose(copied)
            if transposed is not None and transposed is not copied:
                copied.close()
                copied = transposed
            frames.append(copied)
            durations.append(frame.info.get('duration', image.info.get('duration', 100)))
        if not frames:
            raise ValueError("The uploaded meme is not in a supported format. Please upload a proper image.")
        save_kwargs = {
            'format': fmt,
            'save_all': True,
            'append_images': frames[1:],
            'duration': durations if len(set(durations)) > 1 else durations[0],
            'loop': image.info.get('loop', 0),
        }
        frames[0].save(full_path, **save_kwargs)
    finally:
        for frame in frames:
            frame.close()


class ImageUploadSet():
    base_path: Optional[str] = None

    def __init__(self, destination: str):
        self._destination_folder = sanitize_filename(destination)

    @property
    def destination(self) -> str:
        if ImageUploadSet.base_path is None:
            raise RuntimeError("The application is not properly configured. Please make sure to use `configure_uploads`.")

        full_path = os.path.join(ImageUploadSet.base_path, self._destination_folder)
        os.makedirs(full_path, exist_ok=True)
        return full_path

    @property
    def extensions(self) -> tuple[str, ...]:
        return IMAGES

    def save(self, image_data: StrOrBytesPath | IO[bytes], filename: str) -> str:
        """Validate and store an upload. Returns the filename actually written."""
        if not is_valid_filename(filename):
            raise ValueError("The filename provided does not have valid path syntax!")
        image = None
        try:
            # Fully load into memory so callers can close the source stream safely,
            # and so format/dimension checks happen before we write anything.
            if hasattr(image_data, 'read'):
                raw_bytes = image_data.read()
                image = Image.open(BytesIO(raw_bytes))
            else:
                image = Image.open(image_data)
            image.load()

            fmt = (image.format or '').upper()
            if fmt not in ALLOWED_FORMATS:
                raise ValueError("The uploaded meme is not in a supported format. Please upload a proper image.")

            width, height = image.size
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise ValueError(
                    f"Image dimensions may not exceed {MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION} pixels."
                )

            if _is_animated(image) and fmt in ('GIF', 'WEBP'):
                stored_name = _replace_extension(filename, _FORMAT_EXTENSIONS[fmt])
                full_path = os.path.join(self.destination, stored_name)
                _save_animated(image, full_path, fmt)
                return stored_name

            # Still images: apply EXIF orientation, flatten alpha, normalize bit depth.
            oriented = ImageOps.exif_transpose(image)
            if oriented is not None and oriented is not image:
                image.close()
                image = oriented

            rgb_image = _flatten_to_rgb(image)
            if rgb_image is not image:
                image.close()
                image = rgb_image

            stored_name = _replace_extension(filename, '.jpg')
            full_path = os.path.join(self.destination, stored_name)
            image.save(full_path, format='JPEG', quality=85)
            return stored_name
        except UnidentifiedImageError as exc:
            raise ValueError("The uploaded meme is not in a supported format. Please upload a proper image.") from exc
        finally:
            if image is not None:
                image.close()

    def delete(self, filename: str):
        if not filename or not is_valid_filename(filename):
            raise ValueError("The filename provided does not have valid path syntax!")
        full_path = safe_join(self.destination, filename)
        if full_path is None:
            raise ValueError("The filename provided does not resolve inside the upload folder!")
        if os.path.exists(full_path):
            os.remove(full_path)
