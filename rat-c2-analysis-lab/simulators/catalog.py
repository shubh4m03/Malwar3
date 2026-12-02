import asyncio
import base64
import hashlib
import io
import math
import struct
import wave
import zlib
from datetime import datetime, timezone
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "observation.txt"
ACTIONS = {
    "identity": "Endpoint identity", "processes": "Process list", "ping": "TCP round trip",
    "console": "Console output", "denied": "Rejected instruction", "normal": "Normal input summary",
    "keys": "Buffered keyboard", "camera": "Camera fixture", "mic": "Microphone fixture",
    "av": "Camera + audio", "screen": "Screenshot", "record": "Screen recording",
    "startup": "Startup artifact", "restart": "Restart", "shutdown": "Shutdown",
    "terminate": "Session termination", "upload": "Upload fixture", "download": "Download fixture",
}


def frame_image(index: int, desktop: bool) -> str:
    """Encode one frame of a synthetic 96x54 RGB test animation."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))
    rows = bytearray()
    for y in range(54):
        rows.append(0)
        for x in range(96):
            cursor = abs(x-12-index*12) + abs(y-28) < 6
            if desktop:
                color = (255, 183, 70) if cursor else ((40, 125, 143) if 10<x<80 and 8<y<40 else (17, 31, 48))
            else:
                color = ((x//16*40 + index*20)%256, 170-y*2, 60+x)
            rows.extend(color)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",96,54,8,2,0,0,0))
    data += chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    return base64.b64encode(data).decode()


def tone() -> str:
    out = io.BytesIO()
    with wave.open(out, "wb") as audio:
        audio.setparams((1, 1, 8000, 0, "NONE", ""))
        audio.writeframes(bytes(int(128+36*math.sin(i*2*math.pi*440/8000)) for i in range(2000)))
    return base64.b64encode(out.getvalue()).decode()


FRAMES = {desktop: [frame_image(i, desktop) for i in range(5)] for desktop in (True, False)}
TONE = tone()


def download_fixture():
    data = FIXTURE.read_bytes()
    parts = [base64.b64encode(data[i:i+80]).decode() for i in range(0, len(data), 80)]
    return dict(filename=FIXTURE.name, chunks=parts, sha256=hashlib.sha256(data).hexdigest())


async def playback(name: str, request: dict):
    action = request.get("action")
    result = {"status": "completed", "mode": "fixture"}
    if action not in ACTIONS or action == "denied":
        result = {"status": "rejected", "reason": "Only named demonstrations are supported"}
    elif action in ("upload", "download"):
        fixture = download_fixture()
        if action == "download" and request.get("fixture") != fixture:
            yield dict(type="result", status="rejected", reason="Unknown fixture")
            return
        for i, part in enumerate(fixture["chunks"], 1):
            sample = dict(filename=FIXTURE.name, part=i, total=len(fixture["chunks"]))
            if action == "upload":
                sample["data"] = part
            yield dict(type="sample", **sample)
            await asyncio.sleep(.12)
        result.update(filename=FIXTURE.name, sha256=fixture["sha256"], size=FIXTURE.stat().st_size)
    elif action == "keys":
        for batch in ("DEMO ", "ONLY"):
            yield dict(type="sample", events=[dict(key=k, time=datetime.now(timezone.utc).isoformat())
                                               for k in batch], source="synthetic buffer")
            await asyncio.sleep(.25)
    elif action in ("camera", "screen", "record", "mic", "av"):
        for i in range(1 if action == "screen" else 5):
            sample = dict(type="sample", offset_ms=i*250, sequence=i+1)
            if action != "mic":
                sample["png"] = FRAMES[action in ("screen", "record")][i]
            if action in ("mic", "av"):
                sample["wav"] = TONE
            yield sample
            await asyncio.sleep(.25)
    else:
        output = {
            "identity": {"hostname": name, "os": "LabOS fixture"},
            "processes": [{"pid": 407, "image": "demo-agent.fixture", "role": "telemetry source"}],
            "ping": "Agent acknowledged this TCP request", "console": "training-user @ DEMO",
            "normal": {"focus_changes": 1, "buffered_keys": 0},
            "startup": {"key": r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run",
                        "value": "TrainingAgent", "data": "training-agent.fixture"},
            "restart": ["stopping", "booting", "online"], "shutdown": ["online", "powered off"],
            "terminate": ["session open", "session ended"],
        }
        result["output"] = output[action]
        if action in ("restart", "shutdown", "terminate"):
            for state in output[action]:
                yield dict(type="sample", simulated_state=state)
                await asyncio.sleep(.4)
        if action == "ping":
            result["mode"] = "live transport"
    yield dict(type="result", **result)

