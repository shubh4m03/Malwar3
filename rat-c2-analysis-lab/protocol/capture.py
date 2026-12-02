"""Write Wireshark Upper PDU records from sanitized application events."""
import json
import socket
import struct
from datetime import datetime


def option(tag: int, value: bytes) -> bytes:
    return struct.pack("!HH", tag, len(value)) + value


def capture(events) -> bytes:
    data = bytearray(struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 252))
    for row in events:
        if row["direction"] == "local":
            continue
        source, dest = row["peer"], row["hub"]
        if row["direction"] == "hub → agent":
            source, dest = dest, source
        payload = (option(12, b"json") + option(20, socket.inet_aton(source[0])) +
                   option(21, socket.inet_aton(dest[0])) + option(24, struct.pack("!I", 2)) +
                   option(25, struct.pack("!I", source[1])) + option(26, struct.pack("!I", dest[1])) +
                   option(0, b"") + json.dumps(row["frame"], separators=(",", ":")).encode())
        stamp = datetime.fromisoformat(row["time"])
        data.extend(struct.pack("<IIII", int(stamp.timestamp()), stamp.microsecond, len(payload), len(payload)))
        data.extend(payload)
    return bytes(data)

