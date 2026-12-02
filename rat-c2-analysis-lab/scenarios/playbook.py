import asyncio
from simulators.catalog import download_fixture

SCENARIOS = {
    "A": ("Initial connection", ["identity", "ping"]),
    "B": ("Execution attempt", ["processes", "console", "denied"]),
    "C": ("Surveillance behavior", ["normal", "keys", "camera", "mic", "record", "av"]),
    "D": ("Persistence investigation", ["startup", "restart", "startup"]),
    "E": ("Complete incident", ["identity", "ping", "processes", "console", "denied", "keys",
                               "record", "startup", "restart", "upload", "download", "shutdown"]),
}


class Player:
    def __init__(self, hub):
        self.hub = hub
        self.task = None
        self.gate = asyncio.Event()
        self.state = {"status": "idle"}

    async def reset(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self.state = {"status": "idle"}

    def issue(self, name, action):
        extra = {"fixture": download_fixture()} if action == "download" else {}
        return self.hub.dispatch(name, action, **extra)

    async def run(self, code, names):
        try:
            for index, action in enumerate(SCENARIOS[code][1], 1):
                await self.gate.wait()
                self.state.update(step=index, action=action)
                requests = {self.issue(name, action) for name in names}
                async with asyncio.timeout(8):
                    while requests:
                        for row in reversed(self.hub.events):
                            frame = row["frame"]
                            if frame["type"] == "result":
                                requests.discard(frame["id"])
                        if requests:
                            await asyncio.sleep(.1)
                await asyncio.sleep(.6)
            self.state["status"] = "complete"
        except (TimeoutError, ValueError) as error:
            self.state.update(status="interrupted", reason=str(error) or "response timed out")

    async def start(self, code, names):
        await self.reset()
        self.gate.set()
        self.state = {"scenario": code, "targets": names, "status": "playing"}
        self.task = asyncio.create_task(self.run(code, names))

    def pause(self):
        if self.state["status"] == "playing":
            self.state["status"] = "paused"
            self.gate.clear()
        elif self.state["status"] == "paused":
            self.state["status"] = "playing"
            self.gate.set()

