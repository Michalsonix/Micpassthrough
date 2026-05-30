"""Client side: captures local mic and sends audio to host over TCP."""
import socket
import threading
import time
import json
import struct
import platform

from . import protocol as P
from . import audio_io


class Client:
    def __init__(self, host_ip: str, password: str | None, mic_device_index: int,
                 on_state=None, on_stats=None):
        self.host_ip = host_ip
        self.password = password
        self.mic_device_index = mic_device_index
        self.on_state = on_state or (lambda s: None)
        self.on_stats = on_stats or (lambda d: None)

        self._sock: socket.socket | None = None
        self._stream: audio_io.InputStream | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._latency_ms = 0
        self._connected = False

    # ---------- public ----------
    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._teardown()

    @property
    def connected(self):
        return self._connected

    @property
    def latency_ms(self):
        return self._latency_ms

    # ---------- internals ----------
    def _teardown(self):
        if self._stream:
            self._stream.stop()
            self._stream = None
        if self._sock:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        self._connected = False
        self.on_state("Rozłączony")

    def _run(self):
        backoff = 1.0
        while not self._stop.is_set():
            try:
                self._connect_once()
                backoff = 1.0
            except Exception as e:
                self.on_state(f"Rozłączony ({e})")
                self._teardown()
                # auto-reconnect
                for _ in range(int(backoff * 10)):
                    if self._stop.is_set():
                        return
                    time.sleep(0.1)
                backoff = min(backoff * 1.5, 5.0)

    def _connect_once(self):
        self.on_state("Łączenie...")
        s = socket.create_connection((self.host_ip, P.PORT), timeout=5)
        s.settimeout(None)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._sock = s

        hello = {
            "name": platform.node(),
            "password_hash": P.hash_password(self.password) if self.password else None,
        }
        s.sendall(P.pack(P.T_HELLO, json.dumps(hello).encode("utf-8")))

        t, payload = P.read_frame(s)
        if t == P.T_REJECT:
            reason = json.loads(payload.decode("utf-8")).get("reason", "rejected")
            raise ConnectionError(reason)
        if t != P.T_ACCEPT:
            raise ConnectionError("bad handshake")

        self._connected = True
        self.on_state("Połączony")

        # audio capture -> send
        def on_audio(data: bytes):
            try:
                if self._sock:
                    self._sock.sendall(P.pack(P.T_AUDIO, data))
            except Exception:
                pass

        self._stream = audio_io.InputStream(self.mic_device_index, on_audio)
        self._stream.start()

        # ping loop in background
        threading.Thread(target=self._ping_loop, daemon=True).start()

        # read loop (pongs / bye)
        while not self._stop.is_set():
            t, payload = P.read_frame(s)
            if t == P.T_PONG and len(payload) == 8:
                sent_ms = struct.unpack(">Q", payload)[0]
                self._latency_ms = max(0, int(time.time() * 1000) - sent_ms)
                self.on_stats({"latency_ms": self._latency_ms})
            elif t == P.T_BYE:
                raise ConnectionError("host closed")

    def _ping_loop(self):
        while not self._stop.is_set() and self._sock:
            try:
                ts = int(time.time() * 1000)
                self._sock.sendall(P.pack(P.T_PING, struct.pack(">Q", ts)))
            except Exception:
                return
            time.sleep(1.0)
