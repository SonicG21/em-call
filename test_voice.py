import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from contextlib import ExitStack
from threading import Event
from engine import Engine
from desktop import Options

from test_support import FakeDiscord
from voice import Call, Detector, read_desktop, voice_processes
from rpc import Publisher, TITLE, NAME, payload


def stream(name="playStream", process="Discord", engine="WEBRTC VoiceEngine", mute=False,
           corked=False, pid="200"):
    return SimpleNamespace(corked=corked, mute=mute,
                           proplist={"application.process.binary":process,
                                     "application.process.id":pid,
                                     "application.name":engine, "media.name":name})


class VoiceDetection(unittest.TestCase):
    def test_discord_only(self):
        self.assertEqual(voice_processes([stream(),stream(process="chromium",pid="212")],
                                      [stream("recStream")]),{200})

    def test_no_notifications_music_or_paused_stream(self):
        ignored=[stream("notification"),stream(engine="discord"),stream(corked=True),
                 stream(engine="Firefox"),stream("recStream"),stream(pid="xx"),stream(process="vlc")]
        self.assertEqual(voice_processes(ignored, [stream()]), set())

    def test_muted(self):
        self.assertEqual(voice_processes([stream(mute=True)], []), {200})
        self.assertEqual(voice_processes([], [stream("recStream",mute=True)]), {200})

    def test_too_short(self):
        d=Detector()
        self.assertIsNone(d.update({400},0,1000))
        self.assertIsNone(d.update(set(),1,1001))
        self.assertIsNone(d.update(set(),3,1003))

    def test_switch_outputs(self):
        d=Detector()
        d.update({400},0,1000)
        self.assertEqual(d.update({400},2,1002),Call(400,1000))
        self.assertEqual(d.update(set(),3,1003),Call(400,1000))
        self.assertEqual(d.update({400},5,1005),Call(400,1000))
        self.assertEqual(d.update(set(),6,1006),Call(400,1000))
        self.assertIsNone(d.update(set(),9.1,1009))
        self.assertIsNone(d.update({400},10,1010))
        self.assertEqual(d.update({400},12,1012),Call(400,1010))

    def test_ambiguous_accounts(self):
        d=Detector()
        d.update({201,304},0,1000)
        self.assertIsNone(d.update({201,304},4,1004))
        d.update({201},5,1005)
        self.assertEqual(d.update({201},7,1007),Call(201,1005))
        self.assertIsNone(d.update({304},9,1009))

    def test_public_fields(self):
        self.assertEqual(payload(1750000000, True),
                         {"type":2,"status_display_type":0,"name":NAME,"details":TITLE,
                          "timestamps":{"start":1750000000000}})
        self.assertNotIn("timestamps",payload(1750000000,False))


class PhoenixVoice(unittest.TestCase):
    def setUp(self):
        # O PulseAudio expõe o cliente nativo por outro índice. A sessão de
        # áudio não traz o PID e o identificador nativo não é o índice Pulse.
        self.capture = SimpleNamespace(client=501, corked=False, mute=False, proplist={
            "application.name": "Discord", "node.name": "discord-capture",
            "media.name": "Discord capture", "media.category": "Capture",
            "media.class": "Stream/Input/Audio", "client.id": "42",
        })
        self.playback = SimpleNamespace(client=502, corked=False, mute=False, proplist={
            "application.name": "Discord", "node.name": "discord-playback",
            "media.name": "Discord playback", "media.category": "Playback",
            "media.class": "Stream/Output/Audio", "client.id": "43",
        })
        self.client = SimpleNamespace(index=501, proplist={
            "application.name": "discord-phoenix", "application.process.binary": "discord-phoenix",
            "application.process.id": "700", "pipewire.sec.pid": "700", "object.id": "42",
        })
        self.inputs = [self.capture]
        self.clients = [self.client]
        self.pulse = SimpleNamespace(
            sink_input_list=lambda: [self.playback],
            source_output_list=lambda: self.inputs,
            client_list=lambda: self.clients,
        )

    def test_native_join_mute_leave(self):
        self.assertEqual(read_desktop(self.pulse), {700})
        self.capture.mute = True
        self.assertEqual(read_desktop(self.pulse), {700})
        self.capture.corked = True
        self.assertEqual(read_desktop(self.pulse), set())
        self.inputs.clear()
        # Um som de saída que sobrevive ao fim da chamada não mantém o aviso.
        del self.pulse.client_list
        self.assertEqual(read_desktop(self.pulse), set())

    def test_reject_unrelated_client_or_pid(self):
        self.clients.clear()
        self.assertEqual(read_desktop(self.pulse), set())
        self.clients.append(self.client)
        self.client.index = 42
        self.assertEqual(read_desktop(self.pulse), set())
        self.client.index = 501
        self.client.proplist["pipewire.sec.pid"] = "701"
        self.assertEqual(read_desktop(self.pulse), set())
        self.client.proplist["pipewire.sec.pid"] = "700"
        self.client.proplist["application.process.binary"] = "discord-phoenix-helper"
        self.assertEqual(read_desktop(self.pulse), set())

    def test_no_screen_or_unrelated_input(self):
        self.capture.proplist["stream.capture.sink"] = "true"
        self.assertEqual(read_desktop(self.pulse), set())
        del self.capture.proplist["stream.capture.sink"]
        self.capture.proplist["node.name"] = "screen-share"
        self.assertEqual(read_desktop(self.pulse), set())

    def test_phoenix_with_classic_discord(self):
        self.assertEqual(voice_processes([stream()], self.inputs, self.clients), {200, 700})
        self.assertEqual(voice_processes([], [stream("recStream", process="discord-phoenix")]), {200})


class RPCTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        base = stack.enter_context(tempfile.TemporaryDirectory())
        self.fake = stack.enter_context(FakeDiscord(os.path.join(base,"test-ipc")))
        self.pub = Publisher(transport=self.fake.transport_factory)
        stack.callback(self.pub.stop)
        self.call = Call(401, int(time.time())-360)

    def advance(self, state, timer=True):
        until = time.monotonic()+4
        while time.monotonic() < until:
            if self.pub.tick(self.call,timer) == state:
                return
            time.sleep(.02)
        self.fail(self.pub.status)

    def test_show_timer_hide_quit(self):
        self.advance("accepted")
        self.assertTrue(self.pub.verified)
        self.assertEqual(self.fake.wait_for_activity(),payload(self.call.start,True))
        self.advance("accepted",False)
        self.assertEqual(self.fake.wait_for_activity(2),payload(self.call.start,False))
        self.pub.tick(None,False)
        self.assertIsNone(self.fake.wait_for_activity(3))
        self.assertEqual(self.pub.status,"idle")
        self.assertEqual(len(self.fake.activities),3)

    def test_reconnect(self):
        self.advance("accepted")
        self.fake.disconnect_clients()
        self.advance("retry")
        self.pub.retry_at = 0
        self.advance("accepted")
        self.assertEqual(self.fake.wait_for_activity(2),self.fake.activities[0])
        self.pub.stop()
        self.assertIsNone(self.fake.wait_for_activity(3))

    def test_rejected(self):
        self.fake.error = (4000,"ignored")
        self.advance("retry")
        self.assertEqual(self.pub.reason,4000)
        self.assertFalse(self.pub.verified)
        self.assertEqual(self.fake.activities,[])

    def test_no_activity_when_idle(self):
        self.pub.tick(None,True)
        self.assertIsNone(self.pub.client)
        self.assertEqual(self.fake.handshakes,[])


    def test_engine_from_arrival_to_exit(self):
        class Watch:
            def __init__(self, deliver):
                self.deliver=deliver
                self.stop_requested=Event()
            def start(self):
                self.deliver(frozenset([3500]),time.monotonic())
        opt=Options()
        app=Engine(opt,rpc=self.pub,watcher=Watch)
        self.addCleanup(app.close)
        app.detector.JOIN_DELAY=0.02
        app.detector.LEAVE_DELAY=0.04
        def wait_for(mode):
            end=time.monotonic()+3.0
            while time.monotonic()<end:
                state=app.step()
                if state.mode==mode:
                    return state
                time.sleep(.02)
            self.fail(str(state))
        self.assertTrue(wait_for("accepted").verified)
        app.monitor.deliver(frozenset(),time.monotonic())
        wait_for("idle")
        self.assertIsNone(self.fake.wait_for_activity(2))
        app.monitor.deliver(frozenset([3500]),time.monotonic())
        wait_for("accepted")
        opt.enabled=False
        wait_for("paused")
        self.assertIsNone(self.fake.wait_for_activity(4))
        self.assertIsNone(app.monitor)
        opt.enabled=True
        wait_for("accepted")
        app.monitor.deliver(None,time.monotonic())
        wait_for("unavailable")
        self.assertIsNone(self.fake.wait_for_activity(6))

if __name__=="__main__":
    unittest.main(verbosity=2)
