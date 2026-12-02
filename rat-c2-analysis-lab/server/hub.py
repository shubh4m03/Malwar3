import asyncio
import hmac
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from protocol.wire import Frame, receive, send


@dataclass
class Session:
    name: str
    writer: asyncio.StreamWriter
    peer: tuple
    sid: str = field(default_factory=lambda: uuid4().hex[:10])
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(32))
    pending: dict = field(default_factory=dict)


class Hub:
    def __init__(self, names: list[str], timeout: float = 8):
        self.keys = {name: secrets.token_urlsafe(32) for name in names}
        self.sessions: dict[str, Session] = {}
        self.events = deque(maxlen=3000)
        self.sequence = 0
        self.timeout = timeout
        self.listener = None
        self.port = 0

    async def start(self, tls=None):
        self.listener = await asyncio.start_server(self.connect, "127.0.0.1", 0, ssl=tls)
        self.port = self.listener.sockets[0].getsockname()[1]

    def record(self, session: Session, direction: str, frame: Frame, size=0, **details):
        self.sequence += 1
        event = dict(seq=self.sequence, time=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                     agent=session.name, session=session.sid, direction=direction,
                     peer=list(session.peer[:2]), hub=["127.0.0.1", self.port], bytes=size,
                     frame=frame, **details)
        self.events.append(event)
        return event

    async def transmit(self, session, frame):
        size = await send(session.writer, frame)
        self.record(session, "hub → agent", frame, size)

    async def pump(self, session):
        while True:
            frame = await session.queue.get()
            session.pending[frame["id"]] = (time.monotonic(), frame["action"])
            await self.transmit(session, frame)

    async def connect(self, reader, writer):
        session = None
        pump = None
        try:
            first, size = await asyncio.wait_for(receive(reader), self.timeout)
            name, token = first.get("agent"), first.get("token")
            if (first["type"] != "register" or not isinstance(name, str) or name not in self.keys
                    or not isinstance(token, str) or not hmac.compare_digest(token, self.keys[name])
                    or name in self.sessions):
                return
            session = Session(name, writer, writer.get_extra_info("peername"))
            self.sessions[name] = session
            self.record(session, "agent → hub", {"type": "register", "host": name, "os": "LabOS fixture"}, size)
            await self.transmit(session, {"type": "welcome", "session": session.sid})
            pump = asyncio.create_task(self.pump(session))
            while True:
                frame, size = await asyncio.wait_for(receive(reader), self.timeout)
                if frame == {"type": "heartbeat"}:
                    self.record(session, "agent → hub", frame, size)
                    await self.transmit(session, {"type": "ack"})
                elif frame["type"] in ("sample", "result") and frame.get("id") in session.pending:
                    start, action = session.pending[frame["id"]]
                    row = self.record(session, "agent → hub", frame, size, action=action,
                                      elapsed_ms=round((time.monotonic()-start)*1000, 1))
                    self.analyze(row)
                    if frame["type"] == "result":
                        del session.pending[frame["id"]]
                else:
                    raise ValueError("unexpected message")
        except (OSError, asyncio.IncompleteReadError, ValueError, TypeError, TimeoutError):
            pass
        finally:
            if pump:
                pump.cancel()
                await asyncio.gather(pump, return_exceptions=True)
            if session:
                self.sessions.pop(session.name, None)
                self.record(session, "local", {"type": "disconnected"})
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    def analyze(self, row):
        """Detection integration point."""

    def dispatch(self, name, action, **fixture):
        session = self.sessions.get(name)
        if session is None or session.queue.full():
            raise ValueError("endpoint unavailable or queue full")
        request = dict(type="play", id=uuid4().hex[:10], action=action, **fixture)
        session.queue.put_nowait(request)
        return request["id"]

