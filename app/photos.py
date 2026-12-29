"""Miniaturas da prévia. Só consulta um link externo após clicar em Ver foto."""
from __future__ import annotations
from http.client import HTTPSConnection
from io import BytesIO
from ipaddress import ip_address
import socket
import ssl
from urllib.parse import urlsplit
from pathlib import Path
import time
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib
from activity import Card, IMAGES

LIMIT = 5 * 1024 * 1024


def builtin(code, size):
    if code not in IMAGES:
        return None
    path = str(Path(__file__).parent / "images" / (code + ".png"))
    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
    loader.set_size(size, size)
    loader.write(__loader__.get_data(path))
    loader.close()
    return loader.get_pixbuf()


class PublicConnection(HTTPSConnection):
    def connect(self):
        results = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        if not results or any(not ip_address(row[4][0]).is_global for row in results):
            raise ValueError
        for family, kind, proto, _, address in results:
            handle = socket.socket(family, kind, proto)
            handle.settimeout(4)
            try:
                handle.connect(address)
                self.sock = self._context.wrap_socket(handle, server_hostname=self.host)
                return
            except OSError:
                handle.close()
        raise OSError


def download(url):
    # Sem redirecionamento, cookies, proxy de terceiros ou gravação no disco.
    from activity import payload
    safe = payload(0, False, Card(image=url))["assets"]["large_image"]
    parts = urlsplit(safe)
    conn = PublicConnection(parts.hostname, 443, timeout=4, context=ssl.create_default_context())
    deadline = time.monotonic() + 9
    try:
        conn.request("GET", parts.path + ("?"+parts.query if parts.query else ""),
                     headers={"Accept":"image/png, image/jpeg, image/gif, image/webp"})
        response = conn.getresponse()
        if response.status != 200 or int(response.getheader("Content-Length") or 0) > LIMIT:
            raise ValueError
        body = bytearray()
        while time.monotonic() < deadline and len(body) <= LIMIT:
            chunk = response.read1(65536)
            if not chunk:
                return bytes(body)
            body.extend(chunk)
        raise ValueError
    finally:
        conn.close()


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
