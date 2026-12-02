import asyncio
import base64
import hashlib
import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from demo import Lab
from protocol.wire import encode
from server.web import serve
from simulators.catalog import ACTIONS, download_fixture, playback


class Integration(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.lab = Lab(["one", "two"])
        await self.lab.hub.start()
        for name in self.lab.hub.keys:
            self.lab.launch(name)
        await self.until(lambda: len(self.lab.hub.sessions) == 2)

    async def until(self, predicate):
        async with asyncio.timeout(8):
            while not predicate():
                await asyncio.sleep(.03)

    async def asyncTearDown(self):
        await self.lab.player.reset()
        await self.lab.stop(list(self.lab.tasks))
        self.lab.hub.listener.close()
        await self.lab.hub.listener.wait_closed()

    async def test_safe_actions_and_transfers(self):
        for action in ACTIONS:
            args = {"fixture":download_fixture()} if action == "download" else {}
            frames = [v async for v in playback("one", {"action":action, **args})]
            for frame in frames:
                self.assertLess(len(encode(frame)), 32768)
            self.assertEqual(frames[-1]["status"], "rejected" if action == "denied" else "completed")
        for request in [{"action":"<unrecognized>"}, {"action":"download","fixture":{"filename":"../other"}}]:
            self.assertEqual([v async for v in playback("one", request)][-1]["status"], "rejected")
        req = self.lab.player.issue("two","upload")
        await self.until(lambda: any(e.get("integrity") for e in self.lab.hub.events))
        rows = [e for e in self.lab.hub.events if e["frame"].get("id") == req]
        raw = b"".join(base64.b64decode(e["frame"]["data"]) for e in rows if "data" in e["frame"])
        self.assertEqual(hashlib.sha256(raw).hexdigest(), rows[-1]["frame"]["sha256"])
        self.assertEqual(rows[-1]["alert"]["technique"], "T1041")

    async def test_replay_reconnect_and_stop(self):
        original = self.lab.hub.sessions["one"].sid
        for _ in range(2):
            await self.lab.control(dict(op="start", scenario="A", targets=["one"]))
            await self.until(lambda: self.lab.player.state["status"] == "complete")
            self.assertNotEqual(original, self.lab.hub.sessions["one"].sid)
            original = self.lab.hub.sessions["one"].sid
        await self.lab.control(dict(op="stop", targets=["one"]))
        await self.until(lambda: "one" not in self.lab.hub.sessions)
        await asyncio.sleep(1.1)
        self.assertEqual(set(self.lab.hub.sessions), {"two"})
        self.assertNotIn("one", self.lab.tasks)

    async def test_dashboard_access(self):
        http, link = serve(self.lab, 0)
        base, token = link.split("/#")
        def exercise():
            for path in ("/", "/ui.js", "/style.css"):
                with urlopen(base+path) as r:
                    self.assertEqual(r.status,200)
            with self.assertRaises(HTTPError) as error:
                urlopen(base+"/export")
            self.assertEqual(error.exception.code,403)
            error.exception.close()
            headers={"Authorization":"Bearer "+token}
            with urlopen(Request(base+"/state", headers=headers)) as r:
                state=json.load(r)
            self.assertEqual(len(state["online"]),2)
            with urlopen(Request(base+"/pcap", headers=headers)) as r:
                capture = r.read()
            self.assertEqual(capture[:4], bytes.fromhex("d4c3b2a1"))
            self.assertIn(b"register", capture)
            self.assertNotIn(self.lab.hub.keys["one"].encode(), capture)
            payload=json.dumps(dict(op="action",targets=["two"],action="keys")).encode()
            with urlopen(Request(base+"/control",data=payload,headers=headers)) as r:
                self.assertTrue(json.load(r)["ok"])
        try:
            await asyncio.to_thread(exercise)
            await self.until(lambda: any(e.get("alert",{}).get("technique")=="T1056.001" for e in self.lab.hub.events))
        finally:
            await asyncio.to_thread(http.shutdown)
            http.server_close()

