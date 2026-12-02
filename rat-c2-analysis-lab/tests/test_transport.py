import asyncio
import unittest
from protocol.wire import encode, receive, send
from server.hub import Hub


class Transport(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hub = Hub(["a", "b"], timeout=0.3)
        await self.hub.start()
        self.writers = []

    async def asyncTearDown(self):
        for writer in self.writers:
            writer.close()
        self.hub.listener.close()
        await self.hub.listener.wait_closed()

    async def join(self, name, key):
        r, w = await asyncio.open_connection("127.0.0.1", self.hub.port)
        self.writers.append(w)
        await send(w, dict(type="register", agent=name, token=key))
        return r, w

    async def test_concurrent_heartbeat_timeout(self):
        for n in "ab":
            r, w = await self.join(n, self.hub.keys[n])
            self.assertEqual((await receive(r))[0]["type"], "welcome")
            await send(w, {"type": "heartbeat"})
            self.assertEqual((await receive(r))[0]["type"], "ack")
        self.assertEqual(len(self.hub.sessions), 2)
        await asyncio.sleep(.45)
        self.assertFalse(self.hub.sessions)

    async def test_wrong_key(self):
        reader, _ = await self.join("a", "wrong")
        self.assertEqual(await reader.read(), b"")

    async def test_fragmented_and_oversize(self):
        r = asyncio.StreamReader()
        frame = encode({"type":"heartbeat"})
        for byte in frame:
            r.feed_data(bytes([byte]))
        self.assertEqual((await receive(r))[1], len(frame))
        r.feed_data(b"\xff"*4)
        with self.assertRaises(ValueError):
            await receive(r)

