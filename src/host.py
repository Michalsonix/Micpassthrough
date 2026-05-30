"""Host side: accepts clients, writes received audio to virtual mic output."""
import socket
import threading
import time
import json
import struct

from . import protocol as P
from . import audio_io


class ClientSession:
    def __init__(self, sock: socket.socket, addr, name: str):
        self.sock = sock
        self.addr = addr
        self.name = name
        self.latency_ms = 0
        self.connected_at = time.time()


class Host:
    def __init__(self, password: str | None, output_device_index: int | None = None,
                 on_clients_change=None, on_state=None):
        self.password = password
        self.output_device_index = output_device_index
        self.on_clients_change = on_clients_change or (lambda lst: None)
        self.on_state = on_state or (lambda s: None)

        self._server: socket.socket | None = None
        self._stop = threading.Event()
        self._sessions: list[ClientSession] = []
        self._lock = threading.Lock()
        self._output: audio_io.OutputStream | None = None
        self._thread: threading.Thread | None = None

    # ---------- public ----------
    def start(self):
        if self.output_device_index is not None:
            vmic_index = self.output_device_index
            try:
                import sounddevice as sd
                vmic_name = sd.query_devices(vmic_index)['name']
            except Exception:
                vmic_name = f"device #{vmic_index}"
        else:
            vmic_index, vmic_name = audio_io.find_virtual_mic_output()
            if vmic_index is None:
                raise RuntimeError(
                    "Nie znaleziono wirtualnego mikrofonu (VB-Audio Virtual Cable). "
                    "Wybierz urządzenie wyjściowe ręcznie lub zainstaluj VB-Cable."
                )
        self._output = audio_io.OutputStream(vmic_index)
        self._output.start()
        self.on_state(f"Wysyłam dźwięk do: {vmic_name}")

        self._stop.clear()
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        with self._lock:
            for s in self._sessions:
                try:
                    s.sock.sendall(P.pack(P.T_BYE))
                except Exception:
                    pass
                try:
                    s.sock.close()
                except Exception:
                    pass
            self._sessions.clear()
        if self._server:
            try:
                self._server.close()
            except Exception:
                pass
            self._server = None
        if self._output:
            self._output.stop()
            self._output = None
        self.on_clients_change([])

    def disconnect_all(self):
        with self._lock:
            for s in self._sessions:
                try:
                    s.sock.sendall(P.pack(P.T_BYE))
                    s.sock.close()
                except Exception:
                    pass
            self._sessions.clear()
        self.on_clients_change([])

    def sessions_snapshot(self):
        with self._lock:
            return list(self._sessions)

    # ---------- internals ----------
    def _accept_loop(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", P.PORT))
        srv.listen(8)
        srv.settimeout(1.0)
        self._server = srv

        while not self._stop.is_set():
            try:
                sock, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self._handle_client, args=(sock, addr), daemon=True).start()

    def _handle_client(self, sock: socket.socket, addr):
        try:
            t, payload = P.read_frame(sock)
            if t != P.T_HELLO:
                sock.sendall(P.pack(P.T_REJECT, json.dumps({"reason": "bad hello"}).encode()))
                sock.close()
                return
            data = json.loads(payload.decode("utf-8"))
            if self.password:
                expected = P.hash_password(self.password)
                if data.get("password_hash") != expected:
                    sock.sendall(P.pack(P.T_REJECT, json.dumps({"reason": "bad password"}).encode()))
                    sock.close()
                    return
            sock.sendall(P.pack(P.T_ACCEPT, b"{}"))

            session = ClientSession(sock, addr, data.get("name", "?"))
            with self._lock:
                self._sessions.append(session)
            self.on_clients_change(self.sessions_snapshot())

            while not self._stop.is_set():
                t, payload = P.read_frame(sock)
                if t == P.T_AUDIO:
                    if self._output:
                        self._output.write(payload)
                elif t == P.T_PING:
                    sock.sendall(P.pack(P.T_PONG, payload))
                    if len(payload) == 8:
                        # measure server-side observed latency relative to last ping arrival
                        sent_ms = struct.unpack(">Q", payload)[0]
                        session.latency_ms = max(0, int(time.time() * 1000) - sent_ms)
                elif t == P.T_BYE:
                    break
        except Exception:
            pass
        finally:
            with self._lock:
                self._sessions = [s for s in self._sessions if s.sock is not sock]
            try:
                sock.close()
            except Exception:
                pass
            self.on_clients_change(self.sessions_snapshot())


def list_local_ipv4():
    ips = set()
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    # also probe outbound
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    ips.discard("127.0.0.1")
    return sorted(ips)
