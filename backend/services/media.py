import io
import logging

from PIL import Image, ImageOps, UnidentifiedImageError

from . import faces, storage

Image.MAX_IMAGE_PIXELS = 32_000_000


def index(code, photo, raw):
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"]) as im:
            if im.width * im.height > Image.MAX_IMAGE_PIXELS or min(im.size) < 32:
                raise ValueError("Unsupported dimensions")
            mime = Image.MIME[im.format]
            im.thumbnail((2048, 2048))
            frame = ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValueError("Invalid image")
    preview = io.BytesIO()
    frame.save(preview, "JPEG", quality=85)
    frame.thumbnail((540, 540))
    thumb = io.BytesIO()
    frame.save(thumb, "JPEG", quality=82)
    storage.put(code, photo, raw, mime, thumb.getvalue())
    ids = faces.index(code, photo, preview.getvalue())
    logging.getLogger("uvicorn.error").info(
        "Event %s indexed %d face(s)", code, len(ids)
    )
    return ids


def remove(code, pid, ids):
    faces.remove(code, ids)
    storage.remove(code, pid)
