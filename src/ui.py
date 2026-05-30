"""Tkinter UI for Micpassthrough.

Uses customtkinter if available, otherwise falls back to ttk.
"""
import platform
import socket
import threading
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import customtkinter as ctk
    CTK = True
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    BaseTk = ctk.CTk
    BaseFrame = ctk.CTkFrame
    BaseButton = ctk.CTkButton
    BaseLabel = ctk.CTkLabel
    BaseEntry = ctk.CTkEntry
    BaseCombo = ctk.CTkOptionMenu
except ImportError:
    CTK = False
    BaseTk = tk.Tk
    BaseFrame = ttk.Frame
    BaseButton = ttk.Button
    BaseLabel = ttk.Label
    BaseEntry = ttk.Entry
    BaseCombo = ttk.Combobox

from . import audio_io
from . import host as host_mod
from . import client as client_mod


GITHUB_URL = "https://github.com/Michalsonix"
AUTHOR = "Michalsonix"


def AnimatedButton(master, **kw):
    """Factory returning a native (CTk)Button. Avoids fragile <Enter>/<Leave>
    rebinding that broke click handling under PyInstaller + Py3.14."""
    if CTK:
        # Built-in hover styling, reliable click handling
        kw.setdefault("corner_radius", 10)
        kw.setdefault("hover", True)
        return BaseButton(master, **kw)
    # ttk fallback: strip CTk-only kwargs
    for bad in ("height", "corner_radius", "hover", "hover_color", "fg_color", "font"):
        kw.pop(bad, None)
    return BaseButton(master, **kw)


class App(BaseTk):
    def __init__(self):
        super().__init__()
        self.title("Micpassthrough")
        self.geometry("780x560")
        self.minsize(720, 520)

        self.client: client_mod.Client | None = None
        self.host: host_mod.Host | None = None
        self.selected_mic_index: int | None = None
        self.selected_vmic_index: int | None = None

        self._build_main()

    # ---------- helpers ----------
    def _clear(self):
        for w in self.winfo_children():
            w.destroy()

    def _mic_list(self):
        return audio_io.list_input_devices()

    # ---------- main menu ----------
    def _build_main(self):
        self._clear()
        if self.client:
            self.client.stop(); self.client = None
        if self.host:
            self.host.stop(); self.host = None

        wrap = BaseFrame(self)
        wrap.pack(fill="both", expand=True, padx=20, pady=20)

        # top split: KLIENT | HOST
        split = BaseFrame(wrap)
        split.pack(fill="both", expand=True, pady=(20, 10))

        left = BaseFrame(split)
        right = BaseFrame(split)
        left.pack(side="left", expand=True, fill="both", padx=10, pady=10)
        right.pack(side="right", expand=True, fill="both", padx=10, pady=10)

        btn_kw = dict(font=("Segoe UI", 15, "bold"), height=120) if CTK else dict()
        AnimatedButton(left, text="KLIENT", command=self._build_client, **btn_kw).pack(
            expand=True, fill="both", padx=20, pady=20)
        AnimatedButton(right, text="HOST", command=self._build_host_check, **btn_kw).pack(
            expand=True, fill="both", padx=20, pady=20)

        # bottom: author + mic select
        bottom = BaseFrame(wrap)
        bottom.pack(fill="x", pady=(10, 0))

        info = BaseFrame(bottom)
        info.pack(side="left", fill="x", expand=True)
        BaseLabel(info, text=f"Program made by: {AUTHOR}").pack(anchor="w")
        BaseLabel(info, text=f"github: {GITHUB_URL}").pack(anchor="w")

        right_box = BaseFrame(bottom)
        right_box.pack(side="right")
        BaseLabel(right_box, text="Wybierz mikrofon:").pack(anchor="e")
        mics = self._mic_list()
        names = [n for _, n in mics] or ["(brak)"]
        if CTK:
            self._mic_var = tk.StringVar(value=names[0])
            menu = BaseCombo(right_box, values=names, variable=self._mic_var,
                             command=lambda v: self._set_mic(v, mics))
            menu.pack(anchor="e")
        else:
            self._mic_var = tk.StringVar(value=names[0])
            cb = ttk.Combobox(right_box, values=names, textvariable=self._mic_var, state="readonly")
            cb.pack(anchor="e")
            cb.bind("<<ComboboxSelected>>", lambda e: self._set_mic(self._mic_var.get(), mics))
        if mics:
            self.selected_mic_index = mics[0][0]

    def _set_mic(self, name, mics):
        for idx, n in mics:
            if n == name:
                self.selected_mic_index = idx
                return

    # ---------- client flow ----------
    def _build_client(self):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=30)
        BaseLabel(wrap, text="Tryb klienta", font=("Segoe UI", 18, "bold") if CTK else None).pack(anchor="w")
        BaseLabel(wrap, text="Podaj IP hosta (port wbudowany):").pack(anchor="w", pady=(20, 5))
        ip_var = tk.StringVar()
        entry = BaseEntry(wrap, textvariable=ip_var, width=320 if CTK else 40)
        entry.pack(anchor="w")

        pw_var = tk.StringVar()
        BaseLabel(wrap, text="Hasło (opcjonalnie, jeśli host wymaga):").pack(anchor="w", pady=(15, 5))
        BaseEntry(wrap, textvariable=pw_var, show="*", width=320 if CTK else 40).pack(anchor="w")

        btns = BaseFrame(wrap); btns.pack(anchor="w", pady=20)
        AnimatedButton(btns, text="Wróć", command=self._build_main).pack(side="left", padx=5)
        AnimatedButton(btns, text="Połącz",
                       command=lambda: self._try_connect(ip_var.get().strip(), pw_var.get())
                       ).pack(side="left", padx=5)

    def _try_connect(self, ip, password):
        if not ip:
            messagebox.showerror("Błąd", "Podaj adres IP.")
            return
        # naive non-RFC1918 warning
        if not self._is_private_ip(ip):
            if not messagebox.askyesno(
                "Ostrzeżenie",
                "Ten adres wygląda na publiczny (poza NAT). "
                "Łączenie się z publicznym IP bez VPN jest niezalecane.\n\nKontynuować?",
            ):
                return
        if self.selected_mic_index is None:
            messagebox.showerror("Błąd", "Wybierz mikrofon w menu głównym.")
            return

        # quick reachability test
        try:
            s = socket.create_connection((ip, 47813), timeout=3)
            s.close()
        except Exception:
            self._client_error(ip, password)
            return

        self._build_client_connected(ip, password)

    def _client_error(self, ip, password):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=30)
        BaseLabel(wrap, text="Nie znaleziono IP, sprawdź połączenie z serwerem.",
                  font=("Segoe UI", 14, "bold") if CTK else None).pack(anchor="w", pady=10)
        BaseLabel(wrap, text=f"Próbowano: {ip}:47813").pack(anchor="w")
        btns = BaseFrame(wrap); btns.pack(anchor="w", pady=20)
        AnimatedButton(btns, text="Wróć do menu", command=self._build_main).pack(side="left", padx=5)
        AnimatedButton(btns, text="Spróbuj ponownie",
                       command=lambda: self._try_connect(ip, password)).pack(side="left", padx=5)

    def _build_client_connected(self, ip, password):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=20)

        state_var = tk.StringVar(value="Łączenie...")
        mic_var = tk.StringVar(value="-")
        comp_var = tk.StringVar(value=platform.node())
        host_ip_var = tk.StringVar(value=ip)
        my_ip_var = tk.StringVar(value=", ".join(host_mod.list_local_ipv4()) or "-")
        lat_var = tk.StringVar(value="-")

        rows = [
            ("Stan:", state_var),
            ("Nazwa mikrofonu input:", mic_var),
            ("Nazwa komputera input:", comp_var),
            ("IP HOST:", host_ip_var),
            ("IP KLIENT:", my_ip_var),
            ("Opóźnienie:", lat_var),
        ]
        for label, var in rows:
            row = BaseFrame(wrap); row.pack(fill="x", pady=4)
            BaseLabel(row, text=label, width=200 if CTK else 25).pack(side="left")
            BaseLabel(row, textvariable=var).pack(side="left")

        # mic selector
        mics = self._mic_list()
        names = [n for _, n in mics]
        if self.selected_mic_index is not None:
            for idx, n in mics:
                if idx == self.selected_mic_index:
                    mic_var.set(n)
                    break

        ctrl = BaseFrame(wrap); ctrl.pack(anchor="w", pady=20)
        AnimatedButton(ctrl, text="Rozłącz", command=self._build_main).pack(side="left", padx=5)

        def refresh():
            if self.client:
                self.client.stop()
                self.client = None
            start_client()
        AnimatedButton(ctrl, text="Odśwież połączenie", command=refresh).pack(side="left", padx=5)

        # mic chooser
        BaseLabel(ctrl, text="  Mikrofon:").pack(side="left", padx=(15, 5))
        chosen = tk.StringVar(value=mic_var.get())
        if CTK:
            BaseCombo(ctrl, values=names, variable=chosen,
                      command=lambda v: on_mic(v)).pack(side="left")
        else:
            cb = ttk.Combobox(ctrl, values=names, textvariable=chosen, state="readonly")
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda e: on_mic(chosen.get()))

        def on_mic(name):
            for idx, n in mics:
                if n == name:
                    self.selected_mic_index = idx
                    mic_var.set(n)
                    refresh()
                    return

        def start_client():
            def on_state(s): self.after(0, lambda: state_var.set(s))
            def on_stats(d):
                if "latency_ms" in d:
                    self.after(0, lambda: lat_var.set(f"{d['latency_ms']} ms"))
            self.client = client_mod.Client(
                ip, password or None, self.selected_mic_index,
                on_state=on_state, on_stats=on_stats,
            )
            self.client.start()
        start_client()

    @staticmethod
    def _is_private_ip(ip: str) -> bool:
        try:
            parts = [int(x) for x in ip.split(".")]
            if len(parts) != 4: return False
            if parts[0] == 10: return True
            if parts[0] == 192 and parts[1] == 168: return True
            if parts[0] == 172 and 16 <= parts[1] <= 31: return True
            if parts[0] == 127: return True
            if parts[0] == 100 and 64 <= parts[1] <= 127: return True  # Tailscale CGNAT
            if parts[0] == 169 and parts[1] == 254: return True
            return False
        except Exception:
            return False

    # ---------- host flow ----------
    def _build_host_check(self):
        """Auto-wykrycie VB-Cable. Jeśli jest -> hasło. Jeśli nie -> wybór z listy."""
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=30)
        BaseLabel(wrap, text="Sprawdzam wirtualny mikrofon...",
                  font=("Segoe UI", 16, "bold") if CTK else None).pack(pady=20)
        self.update_idletasks()

        def check():
            idx, name = audio_io.find_virtual_mic_output()
            self.after(300, lambda: self._after_check(idx, name))
        threading.Thread(target=check, daemon=True).start()

    def _after_check(self, idx, name):
        if idx is not None:
            self.selected_vmic_index = idx
            self._ask_password()
            return
        # Nie znaleziono -> pozwól wybrać ręcznie z listy outputów
        self._pick_output_device()

    def _pick_output_device(self):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=30)
        BaseLabel(wrap, text="Nie wykryto VB-Audio Cable automatycznie.",
                  font=("Segoe UI", 14, "bold") if CTK else None).pack(anchor="w", pady=(0, 5))
        BaseLabel(wrap, text="Wybierz urządzenie wyjściowe, które ma pełnić rolę wirtualnego mikrofonu:"
                  ).pack(anchor="w", pady=(0, 10))

        outs = audio_io.list_output_devices()
        names = [n for _, n in outs] or ["(brak urządzeń)"]
        var = tk.StringVar(value=names[0])
        if CTK:
            BaseCombo(wrap, values=names, variable=var, width=420).pack(anchor="w", pady=5)
        else:
            cb = ttk.Combobox(wrap, values=names, textvariable=var, state="readonly", width=60)
            cb.pack(anchor="w", pady=5)

        BaseLabel(wrap, text="Wskazówka: jeśli zainstalowałeś VB-Cable wybierz pozycję 'CABLE Input (VB-Audio Virtual Cable)'.",
                  ).pack(anchor="w", pady=(10, 0))

        btns = BaseFrame(wrap); btns.pack(anchor="w", pady=20)
        AnimatedButton(btns, text="Wróć", command=self._build_main).pack(side="left", padx=5)

        def go():
            sel = var.get()
            for i, n in outs:
                if n == sel:
                    self.selected_vmic_index = i
                    self._ask_password()
                    return
            messagebox.showerror("Błąd", "Wybierz prawidłowe urządzenie.")
        AnimatedButton(btns, text="Dalej", command=go).pack(side="left", padx=5)

    def _ask_password(self):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=30)
        BaseLabel(wrap, text="Czy chcesz zabezpieczyć komunikację hasłem?",
                  font=("Segoe UI", 14, "bold") if CTK else None).pack(pady=20)
        row = BaseFrame(wrap); row.pack()
        AnimatedButton(row, text="Tak", command=self._password_entry).pack(side="left", padx=10)
        AnimatedButton(row, text="Nie", command=lambda: self._start_host(None)).pack(side="left", padx=10)

    def _password_entry(self):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=30)
        BaseLabel(wrap, text="Podaj hasło (minimum 6 znaków):").pack(anchor="w", pady=10)
        pw_var = tk.StringVar()
        BaseEntry(wrap, textvariable=pw_var, show="*", width=320 if CTK else 40).pack(anchor="w")
        btns = BaseFrame(wrap); btns.pack(anchor="w", pady=20)
        AnimatedButton(btns, text="Wróć", command=self._ask_password).pack(side="left", padx=5)

        def go():
            pw = pw_var.get()
            if len(pw) < 6:
                messagebox.showerror("Błąd", "Hasło musi mieć co najmniej 6 znaków.")
                return
            self._start_host(pw)
        AnimatedButton(btns, text="Uruchom hosting", command=go).pack(side="left", padx=5)

    def _start_host(self, password):
        try:
            self.host = host_mod.Host(password, output_device_index=self.selected_vmic_index)
            self.host.start()
        except Exception as e:
            messagebox.showerror("Błąd hosta", str(e))
            self._build_main()
            return
        self._build_host_running()

    def _build_host_running(self):
        self._clear()
        wrap = BaseFrame(self); wrap.pack(fill="both", expand=True, padx=30, pady=20)

        BaseLabel(wrap, text="Wszystkie IPv4 do których można się podpiąć:",
                  font=("Segoe UI", 12, "bold") if CTK else None).pack(anchor="w")
        ips = host_mod.list_local_ipv4()
        port = 47813
        BaseLabel(wrap, text=", ".join(f"{ip}:{port}" for ip in ips) or "-").pack(anchor="w", pady=(0, 15))

        BaseLabel(wrap, text="Przyłączone urządzenia:",
                  font=("Segoe UI", 12, "bold") if CTK else None).pack(anchor="w")
        list_box = tk.Listbox(wrap, height=10)
        list_box.pack(fill="both", expand=True, pady=10)

        ctrl = BaseFrame(wrap); ctrl.pack(anchor="w", pady=10)
        AnimatedButton(ctrl, text="Rozłącz wszystkie urządzenia",
                       command=lambda: self.host and self.host.disconnect_all()
                       ).pack(side="left", padx=5)
        AnimatedButton(ctrl, text="Wyłącz hostowanie", command=self._build_main).pack(side="left", padx=5)

        def refresh():
            if not self.host:
                return
            try:
                sessions = self.host.sessions_snapshot()
                list_box.delete(0, "end")
                for s in sessions:
                    list_box.insert("end", f"{s.name}@{s.addr[0]}  ms:{s.latency_ms}")
            except Exception:
                pass
            self.after(1000, refresh)
        refresh()


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
