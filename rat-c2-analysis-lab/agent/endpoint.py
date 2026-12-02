import asyncio
from protocol.wire import receive, send


class Endpoint:
    def __init__(self, name, token, port, playback, tls=None):
        self.name, self.token, self.port = name, token, port
        self.playback, self.tls = playback, tls
        self.writer = None

    async def heartbeat(self):
        while True:
            await send(self.writer, {"type": "heartbeat"})
            await asyncio.sleep(2)

    async def run(self):
        while True:
            pulse = None
            try:
                reader, self.writer = await asyncio.open_connection("127.0.0.1", self.port, ssl=self.tls)
                await send(self.writer, dict(type="register", agent=self.name, token=self.token))
                welcome, _ = await asyncio.wait_for(receive(reader), 5)
                if welcome["type"] != "welcome":
                    return
                pulse = asyncio.create_task(self.heartbeat())
                while True:
                    frame, _ = await asyncio.wait_for(receive(reader), 10)
                    if frame["type"] == "play":
                        async for item in self.playback(self.name, frame):
                            await send(self.writer, dict(item, id=frame["id"]))
                    elif frame["type"] != "ack":
                        return
            except (OSError, asyncio.IncompleteReadError, TimeoutError):
                pass
            finally:
                if pulse:
                    pulse.cancel()
                    await asyncio.gather(pulse, return_exceptions=True)
                if self.writer:
                    self.writer.close()
                    try:
                        await self.writer.wait_closed()
                    except OSError:
                        pass
            await asyncio.sleep(1)

