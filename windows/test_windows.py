"""Testes locais do Windows. O Discord real e as preferências do usuário ficam de fora."""

import os
import sys
import tempfile
import time
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("Execute com o Python para Windows.")

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "windows"), str(ROOT)]

import desktop
import shell_ui
import win_audio
from activity import Card, picture
from customrp_core.ipc import ipc_paths
from rpc import Publisher
from voice import Call

from test_support import FakeDiscord


class WindowsTests(unittest.TestCase):
    def test_editor(self):
        import tkinter as tk

        from main import App

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(desktop, "PREFS", Path(tmp) / "opcoes.json"),
        ):
            root = tk.Tk()
            app = App(root, diagnostic=True)
            try:
                app.edit()
                editor = app.editor
                editor.fill(Card(name="Sala de estudos", state="Ocupado", kind=0))
                editor.tab(1)
                editor.pick("1f399")
                editor.tab(2)
                root.update()
                editor.save()
                app.switches["timer"].toggle()
                self.assertFalse(desktop.Options.read().timer)
                self.assertEqual(
                    desktop.Options.read().card,
                    Card(name="Sala de estudos", state="Ocupado", kind=0, image="1f399"),
                )
            finally:
                app.quit()

    def test_capture(self):
        # Simula duas sessões, uma inativa. Verifica se o PID só é lido da ativa.
        with (
            patch.object(win_audio, "interface", side_effect=lambda *args: nullcontext(1)),
            patch.object(win_audio, "number", side_effect=[2, 0, 1, 123]) as number,
        ):
            self.assertEqual(win_audio.session_pids(1), {123})
            self.assertEqual([c.args[1] for c in number.call_args_list], [3, 3, 3, 14])
        with (
            patch.object(
                win_audio, "interface", side_effect=lambda *args: nullcontext(1)
            ) as interface,
            patch.object(win_audio, "number", return_value=1),
            patch.object(win_audio, "session_pids", return_value={123, 456}),
            patch.object(win_audio, "client_path", side_effect=lambda pid: pid == 123),
        ):
            self.assertEqual(win_audio.capture_clients(), frozenset({123}))
            self.assertEqual(interface.call_args_list[1].args[-2:], (1, 1))  # eCapture, ativo

    def test_options(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(desktop, "PREFS", Path(tmp) / "EmCall" / "opcoes.json"),
        ):
            options = desktop.Options(
                automatic=False, card=Card(name="Chamada à noite", image="1f319")
            )
            options.save()
            self.assertEqual(options, desktop.Options.read())
            options.timer = False
            options.save()
            self.assertEqual(options, desktop.Options.read())

    def test_shortcut(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Em call.lnk"
            with (
                patch.object(shell_ui, "startup_path", return_value=target),
                patch.object(sys, "frozen", True, create=True),
            ):
                shell_ui.change_startup(True)
                self.assertIn("--background".encode("utf-16-le"), target.read_bytes())
                shell_ui.change_startup(False)
                self.assertFalse(target.exists())

    def test_ignore_non_discord(self):
        self.assertIsNone(win_audio.client_path(os.getpid()))
        with patch.object(win_audio, "connect_path") as connect:
            with self.assertRaises(ConnectionError):
                win_audio.discord_pipe(os.getpid())
            connect.assert_not_called()

    def test_phoenix_process(self):
        for name, allowed in [
            ("Discord-Phoenix.exe", True),
            ("discord-phoenix-helper.exe", False),
            ("Discord.exe", True),
            ("phoenix.exe", False),
        ]:
            path = "C:\\Apps\\" + name

            def query(handle, flags, buf, size):
                buf.value = path
                return True

            with self.subTest(name=name), patch.object(win_audio, "query_path", query):
                result = win_audio.client_path(os.getpid())
                self.assertEqual(result, path.lower() if allowed else None)

    def test_foreign_pipe(self):
        with (
            patch.object(win_audio, "ipc_paths", return_value=["test"]),
            patch.object(win_audio, "connect_path") as connect,
            patch.object(win_audio, "pipe_pid", return_value=True),
            patch.object(win_audio, "client_path", side_effect=["a", "b"]),
        ):
            with self.assertRaises(ConnectionError):
                win_audio.discord_pipe(1234)
            connect.return_value.close.assert_called_once()

    def test_presence(self):
        self.assertEqual(next(ipc_paths(-1)), r"\\.\pipe\discord-ipc-0")
        addr = rf"\\.\pipe\em-call-test-{os.getpid()}"

        def identify(pid):
            # O servidor de teste roda neste processo. O Windows identifica a outra ponta.
            if pid == os.getpid():
                return r"c:\simulador\discord.exe"

        with (
            FakeDiscord(addr) as fake,
            patch.object(win_audio, "ipc_paths", return_value=[addr]),
            patch.object(win_audio, "client_path", side_effect=identify),
        ):
            pub = Publisher(transport=win_audio.discord_pipe)
            call = Call(os.getpid(), int(time.time()) - 30)
            card = Card(
                name="Grupo de estudo", details="Em uma chamada", image="1f319", badge="1f49c"
            )
            try:
                deadline = time.monotonic() + 6
                while pub.tick(call, True, card=card) != "accepted" and time.monotonic() < deadline:
                    time.sleep(0.03)
                self.assertTrue(pub.verified, (pub.status, pub.reason))
                self.assertEqual(
                    fake.wait_for_activity(),
                    {
                        "name": card.name,
                        "details": card.details,
                        "type": 2,
                        "status_display_type": 0,
                        "timestamps": {"start": call.start * 1000},
                        "assets": {
                            "large_image": picture("1f319"),
                            "small_image": picture("1f49c"),
                        },
                    },
                )
            finally:
                pub.stop()
            self.assertIsNone(fake.wait_for_activity(2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
