import os
import time
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from activity import Card, IMAGES, picture, payload
from desktop import Options
from engine import Engine
from rpc import Publisher
from test_support import FakeDiscord
from voice import Call
from photos import builtin, thumbnail


class Personalization(unittest.TestCase):
    def test_migration(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "settings.json"
            with patch("desktop.PREFS",path):
                path.write_text('{"timer":false,"enabled":true}')
                settings=Options.read()
                self.assertFalse(settings.timer)
                self.assertTrue(settings.automatic)
                self.assertEqual(settings.card,Card())
                settings.card=Card(name="Meus amigos",details="Boa noite",state="Até logo",
                         kind=0,image="1f3ae",tooltip="Minha imagem",badge="1f319",show_details=True)
                settings.automatic=False
                settings.save()
                self.assertEqual(settings,Options.read())
                self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_malformed_config_off(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "settings.json"
            with patch("desktop.PREFS",path):
                path.write_text('{"card":{"image":"file:///tmp/file"}}')
                self.assertFalse(Options.read().enabled)

    def test_presets(self):
        for code in IMAGES:
            self.assertEqual(builtin(code,32).get_width(),32)
            body=payload(900,False,Card(image=code))
            self.assertEqual(body["assets"], {"large_image":picture(code)})
            self.assertNotIn("timestamps",body)
            file=Path(__file__).parent/"app"/"images"/(code+".png")
            self.assertEqual(thumbnail(file.read_bytes(),64).get_width(),64)

    def test_custom_image(self):
        pic="https://example.org/myphoto.jpg"
        card=Card("Conversa","Com amigos","De boa",3,True,pic,"Chamada","1f319")
        self.assertEqual(payload(900,True,card),{
            "name":"Conversa","details":"Com amigos","state":"De boa","type":3,
            "status_display_type":2,"timestamps":{"start":900000},
            "assets":{"large_image":pic,"large_text":"Chamada","small_image":picture("1f319")}})
        no_description=Card(name="Olá!",kind=0,details="",show_details=True)
        self.assertEqual(payload(900,False,no_description),{"name":"Olá!","type":0,"status_display_type":0})

    def test_no_invites_or_private_links(self):
        for bad in ["http://mysite.com/a.png","https://127.0.0.1/img","https://localhost/file",
                    "file:///tmp/photo","https://site:pw@domain.net/secret.png",
                    "https://discord.gg/example","https://discord.com/invite/test","https://192.168.0.3/path"]:
            with self.assertRaises(ValueError):
                payload(0,False,Card(image=bad))
        for bad in [Card(name=""),Card(name="   "),Card(details="🙂"*40),Card(kind=4),
                    Card(state="discord.gg/hello"),Card(name="https://discord.com/channels/123")]:
            with self.assertRaises(ValueError):
                payload(0,True,bad)

    def test_customized_while_shown(self):
        with tempfile.TemporaryDirectory() as temp, FakeDiscord(str(Path(temp)/"ipc")) as fake:
            pub=Publisher(transport=fake.transport_factory)
            call=Call(304,int(time.time())-222)
            def apply(card):
                for _ in range(120):
                    if pub.tick(call,True,card=card)=="accepted":
                        self.assertTrue(pub.verified)
                        return
                    time.sleep(.02)
                self.fail(pub.status)
            apply(Card())
            apply(Card("Conversando","Com uma pessoa",image="1f3a7"))
            self.assertEqual(fake.activities[0]["timestamps"],fake.activities[1]["timestamps"])
            self.assertEqual(len(fake.handshakes),1)
            self.assertEqual(fake.activities[1]["assets"]["large_image"],picture("1f3a7"))
            for msg in fake.activities:
                self.assertFalse(set(msg) & {"buttons","secrets","party","state_url","details_url"})
            pub.stop()
            self.assertIsNone(fake.wait_for_activity(3))

    def test_manual_call_sharing(self):
        class Watch:
            def __init__(self, deliver):
                self.deliver=deliver
                self.stop_requested=Event()
            def start(self):
                self.deliver(frozenset([3500]),time.monotonic())
        with tempfile.TemporaryDirectory() as temp, FakeDiscord(str(Path(temp)/"ipc")) as fake:
            opt=Options(automatic=False)
            app=Engine(opt,rpc=Publisher(transport=fake.transport_factory),watcher=Watch)
            app.detector.JOIN_DELAY=.02
            app.detector.LEAVE_DELAY=.03
            def advance(mode):
                for _ in range(120):
                    if app.step().mode==mode:return
                    time.sleep(.02)
                self.fail(app.view.mode)
            advance("hidden")
            self.assertEqual(fake.activities,[])
            app.share_current(True)
            advance("accepted")
            app.share_current(False)
            advance("hidden")
            self.assertIsNone(fake.wait_for_activity(2))
            app.monitor.deliver(frozenset(),time.monotonic())
            advance("idle")
            opt.automatic=True
            app.monitor.deliver(frozenset([3500]),time.monotonic())
            advance("accepted")
            self.assertEqual(len(fake.activities),3)
            app.close()

if __name__=="__main__":
    unittest.main(verbosity=2)
