"""Coordenação da detecção local e da publicação de uma única atividade."""
from __future__ import annotations
from dataclasses import dataclass
import time
import os

from rpc import Publisher
from voice import AudioWatch, Detector


@dataclass(frozen=True)
class View:
    mode: str
    since: int = 0
    verified: bool = False
    error: int = 0

    @property
    def title(self):
        return {
            "loading": "Conectando ao áudio",
            "paused": "Aviso pausado",
            "hidden": "Chamada oculta",
            "unavailable": "Áudio indisponível",
            "ambiguous": "Dois clientes de voz",
            "idle": "Aguardando chamada",
            "checking": "Detectando chamada",
            "sending": "Enviando aviso",
            "accepted": "Em uma chamada",
            "retry": "Reconectando",
        }[self.mode]

    def duration(self):
        count = max(0, int(time.time()) - self.since) if self.since else 0
        return f"{count//3600:02d}:{(count//60)%60:02d}:{count%60:02d}"


class Engine:
    def __init__(self, options, rpc=None, watcher=AudioWatch):
        self.options = options
        self.detector = Detector()
        self.rpc = rpc or Publisher()
        self.watch_type = watcher
        self.monitor = None
        self.raw = None
        self.serial = 0
        self.view = View("loading")
        self.active_call = None
        self.sharing = False
        # Dado efêmero da troca de versão. Nunca é salvo no disco.
        self.resume = os.environ.pop("EMCALL_CONTINUE", "")
        self.resume_deadline = time.monotonic() + 7

    def share_current(self, show):
        if self.active_call:
            self.sharing = show

    def forget_call(self):
        self.active_call = None
        self.sharing = False

    def _start(self):
        self.serial += 1
        seq = self.serial
        def deliver(pids, received):
            if self.serial == seq:
                self.raw = (seq, pids, received)
        self.monitor = self.watch_type(deliver)
        self.monitor.start()

    def close(self):
        self.serial += 1
        if self.monitor:
            self.monitor.stop_requested.set()
            self.monitor = None
        self.raw = None
        self.detector.reset()
        self.forget_call()
        self.resume = ""
        self.rpc.stop()

    def _step(self):
        now = time.monotonic()
        if not self.options.enabled:
            if self.monitor:
                self.close()
            return View("paused")
        if self.monitor is None:
            self._start()
        current = self.raw
        if not current or current[0] != self.serial:
            return View("loading")
        _, pids, received = current
        if pids is None or now - received > 8:
            self.detector.reset()
            self.forget_call()
            self.resume = ""
            self.rpc.tick(None, False)
            if now - received > 8:
                self.close()
            return View("unavailable")
        call = self.detector.update(pids, now, int(time.time()))
        if not pids:
            self.resume = ""
        if call and self.resume:
            try:
                pid, since = map(int, self.resume.split(","))
                if (now <= self.resume_deadline and pid == call.pid and
                        0 < since <= call.start and call.start - since < 60*60*24*30):
                    call = self.detector.call = type(call)(pid, since)
            except ValueError:
                pass
            self.resume = ""
        if call != self.active_call:
            self.active_call = call
            self.sharing = bool(call) and self.options.automatic
        if call and not self.sharing:
            self.rpc.tick(None, False, now)
            return View("hidden", call.start)
        result = self.rpc.tick(call, self.options.timer, now, card=self.options.card)
        if call:
            return View(result, call.start, self.rpc.verified, self.rpc.reason)
        if len(pids) > 1:
            return View("ambiguous")
        return View("checking" if pids else "idle")

    def step(self):
        self.view = self._step()
        return self.view
