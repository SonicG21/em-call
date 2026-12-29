"""Miniaturas da prévia. Só consulta um link externo após clicar em Ver foto."""
from __future__ import annotations
from io import BytesIO
from pathlib import Path
from image_http import LIMIT, download
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib
from activity import IMAGES


def builtin(code, size):
    if code not in IMAGES:
        return None
    path = str(Path(__file__).parent / "images" / (code + ".png"))
    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
    loader.set_size(size, size)
    loader.write(__loader__.get_data(path))
    loader.close()
    return loader.get_pixbuf()


def thumbnail(data, size=72):
    from PIL import Image
    if len(data) > LIMIT:
        raise ValueError
    with Image.open(BytesIO(data), formats=["PNG", "JPEG", "GIF", "WEBP"]) as img:
        if img.width * img.height > 16777216:
            raise ValueError
        img.thumbnail((size, size))
        img = img.convert("RGBA")
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(img.tobytes()),
            GdkPixbuf.Colorspace.RGB, True, 8, img.width, img.height, img.width*4)


def read_on_demand(url, callback):
    import threading
    def worker():
        try:
            image = thumbnail(download(url))
        except Exception:
            image = None
        GLib.idle_add(callback, url, image)
    threading.Thread(target=worker, name="em-call-previa", daemon=True).start()
