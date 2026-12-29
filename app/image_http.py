"""Consulta de uma imagem pública solicitada pelo usuário. Não segue redirecionamentos."""

import socket
import ssl
import time
from http.client import HTTPSConnection
from ipaddress import ip_address
from urllib.parse import urlsplit

from activity import image_url

LIMIT = 5 * 1024 * 1024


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
    safe = image_url(url)
    if not safe:
        raise ValueError("Informe o link HTTPS de uma imagem.")
    parts = urlsplit(safe)
    conn = PublicConnection(parts.hostname, 443, timeout=4, context=ssl.create_default_context())
    deadline = time.monotonic() + 9
    try:
        conn.request(
            "GET",
            parts.path + ("?" + parts.query if parts.query else ""),
            headers={"Accept": "image/png, image/jpeg, image/gif, image/webp"},
        )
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
