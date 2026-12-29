"""Rich Presence local. Não usa HTTP, OAuth, token, bot, segredo ou convite."""
from __future__ import annotations

import os
from pathlib import Path
from queue import Empty, SimpleQueue
import socket
import struct
import threading
import time

from activity import Card, TITLE, NAME, payload
from customrp_core import DEFAULT_APPLICATION_ID, DiscordIPC
from customrp_core.ipc import connect_path

from voice import Call


def local_socket(pid: int):
    """Aceita somente o IPC pertencente ao próprio processo de voz e usuário."""
    base = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    peer = struct.Struct("3i")
    for n in range(10):
        path = base / f"discord-ipc-{n}"
        stream = None
        try:
            if not path.is_socket() or path.stat().st_uid != os.getuid():
                continue
            stream = connect_path(str(path))
            stream.sock.settimeout(3.0)
            info = stream.sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, peer.size)
            other_pid, uid, _ = peer.unpack(info)
            if uid == os.getuid() and other_pid == pid:
                return stream
        except OSError:
            pass
        if stream is not None:
            stream.close()
    raise ConnectionError("O cliente de voz não está respondendo ao IPC local.")


class Publisher:
    """Publica uma vez por sessão e aguarda confirmação do Discord."""
    def __init__(self, transport=local_socket):
        self.transport = transport
        self.queue = SimpleQueue()
        self.client = self.call = None
        self.timer = True
        self.card = Card()
        self.status = "idle"
        self.deadline = 0.0
        self.retry_at = 0.0
        self.failures = 0
        self.generation = 0
        self.cleared = None
        self.verified = False
        self.reason = 0
        self.submitted = False

    def _disconnect(self):
        self.generation += 1
        if self.client is not None:
            if self.submitted:
                self.client.set_activity(None)
                self.cleared.wait(0.55)
            self.client.close()
        self.client = None
        self.verified = self.submitted = False

    def stop(self):
        self._disconnect()
        self.call = None
        self.status = "idle"
        self.reason = self.failures = self.retry_at = 0

    def _connect(self, now):
        self.generation += 1
        seq, pid = self.generation, self.call.pid
        self.cleared = clear_ack = threading.Event()
        def notice(kind, value=None):
            self.queue.put((seq, kind, value))

        def ready(user):
            # O evento READY inclui a conta local. Não precisamos de nenhum campo.
            user.clear()
            notice("ready")

        def updated(data):
            if not data:
                clear_ack.set()
            # O worker principal só recebe a confirmação, sem dados de conta.
            verified = (isinstance(data, dict) and (data.get("details") or "") == self.card.details
                        and not any(data.get(k) for k in ("party", "secrets", "buttons",
                                                           "state_url", "details_url")))
            notice("published", verified)

        self.client = DiscordIPC(
            DEFAULT_APPLICATION_ID, transport_factory=lambda _: self.transport(pid),
            on_ready=ready, on_presence_update=updated,
            on_connection_failed=lambda _: notice("failed", -1),
            on_error=lambda code, _: notice("failed", code or -2))
        self.client.start()
        self.status = "sending"
        self.deadline = now + 9.0

    def _send(self, now):
        self.verified = False
        self.client.set_activity(payload(self.call.start, self.timer, self.card))
        self.submitted = True
        self.deadline = now + 9.0
        self.status = "sending"

    def _failed(self, now, reason):
        self._disconnect()
        self.status, self.reason = "retry", reason
        self.retry_at = now + min(45.0, 3 * 2 ** min(4, self.failures))
        self.failures += 1

    def tick(self, call: Call | None, timer: bool, now=None, card=Card()):
        if now is None:
            now = time.monotonic()
        if call != self.call:
            self.stop()
            self.call = call
        changed = self.timer != timer or self.card != card
        self.timer, self.card = timer, card
        if not self.call:
            return self.status
        if not self.client and now >= self.retry_at:
            self._connect(now)
        if changed and self.client and self.submitted:
            self._send(now)
        while True:
            try:
                seq, kind, value = self.queue.get_nowait()
            except Empty:
                break
            if seq != self.generation:
                continue
            if kind == "ready":
                self._send(now)
            elif kind == "published":
                self.status, self.verified = "accepted", value
                self.failures = self.reason = 0
            elif kind == "failed":
                self._failed(now, value)
        if self.client and self.status == "sending" and now > self.deadline:
            self._failed(now, -3)
        return self.status
