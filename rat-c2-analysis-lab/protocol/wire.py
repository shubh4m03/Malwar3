"""Length-prefixed, bounded JSON frames over a connected stream."""
import asyncio
import json
import struct
from typing import Any

LIMIT = 32768
Frame = dict[str, Any]


def encode(frame: Frame) -> bytes:
    payload = json.dumps(frame, separators=(",", ":"), allow_nan=False).encode()
    if len(payload) > LIMIT:
        raise ValueError("oversized message")
    return struct.pack("!I", len(payload)) + payload


async def receive(reader: asyncio.StreamReader) -> tuple[Frame, int]:
    size, = struct.unpack("!I", await reader.readexactly(4))
    if not 0 < size <= LIMIT:
        raise ValueError("invalid frame size")
    frame = json.loads(await reader.readexactly(size))
    if not isinstance(frame, dict) or not isinstance(frame.get("type"), str):
        raise ValueError("invalid envelope")
    return frame, size + 4


async def send(writer: asyncio.StreamWriter, frame: Frame) -> int:
    data = encode(frame)
    writer.write(data)
    await writer.drain()
    return len(data)

