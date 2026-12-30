"""Metadados do PipeWire/PulseAudio e transições de chamada. Não abre fluxos de áudio."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
import threading
import time
from typing import Callable

# Nomes exatos dos clientes oficiais, sem a extensão .exe do Windows.
DISCORD_CLIENTS = frozenset({
    "discord", "discordptb", "discordcanary", "discorddevelopment", "discord-phoenix",
})


def process_id(props) -> int | None:
    raw = props.get("application.process.id", "")
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 10 or int(raw) <= 1:
        return None
    return int(raw)


def discord_pid(stream, direction: str) -> int | None:
    # O cliente clássico identifica as chamadas como WEBRTC VoiceEngine.
    props = stream.proplist or {}
    if stream.corked:
        return None
    if props.get("application.process.binary", "").casefold() not in DISCORD_CLIENTS:
        return None
    if props.get("application.name", "").casefold() != "webrtc voiceengine":
        return None
    if props.get("media.name", "").casefold() != direction:
        return None
    return process_id(props)


def phoenix_capture(stream):
    # No Phoenix, o nó de reprodução também pode tocar notificações.
    # O nó de captura de voz continua válido com o volume silenciado.
    props = stream.proplist or {}
    return (not stream.corked and props.get("node.name") == "discord-capture"
            and props.get("application.name") == "Discord"
            and props.get("media.name") == "Discord capture"
            and props.get("stream.capture.sink") not in ("true", "1"))


def phoenix_pid(stream, clients):
    # O índice PulseAudio do cliente e o client.id nativo do PipeWire diferem.
    client = clients.get(stream.client)
    if client is None:
        return None
    props = client.proplist or {}
    if props.get("application.process.binary", "").casefold() != "discord-phoenix":
        return None
    pid = process_id(props)
    if props.get("pipewire.sec.pid", str(pid)) != str(pid):
        return None
    return pid


def voice_processes(playbacks, captures, clients=()) -> frozenset[int]:
    """Apenas os PIDs locais dos clientes ativos. Não há dados do canal."""
    pids = set()
    by_index = {client.index: client for client in clients}
    for streams, kind in ((playbacks, "playstream"), (captures, "recstream")):
        for stream in streams:
            if kind == "recstream" and phoenix_capture(stream):
                pid = phoenix_pid(stream, by_index)
            else:
                pid = discord_pid(stream, kind)
            if pid is not None:
                pids.add(pid)
    return frozenset(pids)


def read_desktop(pulse):
    playbacks = pulse.sink_input_list()
    captures = pulse.source_output_list()
    clients = pulse.client_list() if any(map(phoenix_capture, captures)) else ()
    return voice_processes(playbacks, captures, clients)


@dataclass(frozen=True)
class Call:
    pid: int
    start: int


class Detector:
    """Evita avisos breves e mantém o relógio durante trocas de dispositivo."""
    JOIN_DELAY = 1.7
    LEAVE_DELAY = 3.0

    def __init__(self):
        self.call: Call | None = None
        self.candidate: Call | None = None
        self.since = 0.0
        self.lost_at: float | None = None

    def reset(self):
        self.call = self.candidate = self.lost_at = None

    def update(self, pids, now: float, wall: int) -> Call | None:
        if self.call:
            if self.call.pid in pids:
                self.lost_at = None
                return self.call
            if self.lost_at is None:
                self.lost_at = now
            if not pids and now - self.lost_at < self.LEAVE_DELAY:
                return self.call
            self.reset()
        if len(pids) != 1:
            self.candidate = None
            return None
        pid = next(iter(pids))
        if not self.candidate or self.candidate.pid != pid:
            self.candidate = Call(pid, wall)
            self.since = now
        elif now - self.since >= self.JOIN_DELAY:
            self.call, self.candidate = self.candidate, None
        return self.call


def _changed(_):
    # Consultas à lista de fluxos devem ocorrer fora do callback do Pulse.
    import pulsectl
    raise pulsectl.PulseLoopStop


class AudioWatch(threading.Thread):
    """Uma conexão local, orientada a eventos. Somente o conjunto de PIDs sai daqui."""
    def __init__(self, snapshot: Callable):
        super().__init__(name="em-call-voz", daemon=True)
        self.snapshot = snapshot
        self.stop_requested = threading.Event()

    def run(self):
        import pulsectl
        stop = self.stop_requested
        path = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "pulse/native"
        while not stop.is_set():
            try:
                with pulsectl.Pulse("Em call", server="unix:" + str(path), connect=False) as pulse:
                    pulse.connect(timeout=0.8)
                    pulse.event_mask_set("sink_input", "source_output")
                    pulse.event_callback_set(_changed)
                    while not stop.is_set():
                        self.snapshot(read_desktop(pulse), time.monotonic())
                        pulse.event_listen(timeout=3.0)
                        # Agrupa eventos da mesma troca de saída de som.
                        if stop.wait(0.14):
                            break
            except (pulsectl.PulseError, OSError, ValueError, RuntimeError):
                self.snapshot(None, time.monotonic())
                stop.wait(3)
