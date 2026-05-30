"""Wire protocol for Micpassthrough.

Simple length-prefixed TCP frames:
  [1 byte type][4 byte big-endian length][payload...]

Types:
  0x01 HELLO    payload: json {name, password_hash?}
  0x02 ACCEPT   payload: json {ok:true}
  0x03 REJECT   payload: json {reason}
  0x10 AUDIO    payload: int16 PCM mono @ 48kHz
  0x20 PING     payload: 8 bytes (client timestamp ms, big-endian)
  0x21 PONG     payload: echo of PING payload
  0x30 BYE      payload: empty
"""
import struct
import hashlib

PORT = 47813
MAGIC = b"MPT1"

T_HELLO = 0x01
T_ACCEPT = 0x02
T_REJECT = 0x03
T_AUDIO = 0x10
T_PING = 0x20
T_PONG = 0x21
T_BYE = 0x30

HEADER = struct.Struct(">BI")


def pack(msg_type: int, payload: bytes = b"") -> bytes:
    return HEADER.pack(msg_type, len(payload)) + payload


def read_exact(sock, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("socket closed")
        buf.extend(chunk)
    return bytes(buf)


def read_frame(sock):
    head = read_exact(sock, HEADER.size)
    t, length = HEADER.unpack(head)
    payload = read_exact(sock, length) if length else b""
    return t, payload


def hash_password(pw: str) -> str:
    return hashlib.sha256(("micpassthrough::" + pw).encode("utf-8")).hexdigest()
