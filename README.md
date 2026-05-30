# Micpassthrough

Aplikacja desktopowa (Windows) przesyłająca mikrofon przez sieć (LAN/VPN) z klienta
na host, gdzie pojawia się jako wirtualny mikrofon (VB-Audio Virtual Cable).

Autor: **Michalsonix** — https://github.com/Michalsonix

## Jak to działa

- **Klient** — przechwytuje wybrany mikrofon (sounddevice) i strumieniuje PCM
  16-bit/48 kHz/mono przez TCP (port 47813) do hosta.
- **Host** — nasłuchuje na porcie 47813, odbiera audio i wypycha je do urządzenia
  „CABLE Input (VB-Audio Virtual Cable)”. Każda aplikacja na komputerze hosta
  widzi wtedy „CABLE Output” jako zwykły mikrofon.
- Protokół: opisany w `src/protocol.py` (proste ramki TCP, ping/pong dla latency,
  opcjonalne hasło — SHA-256 z prefiksem).
- Auto-reconnect: klient sam wraca po zerwaniu połączenia (1–5 s backoff).

VB-Audio Virtual Cable to standard de-facto na Windows do wirtualnych mikrofonów
— samodzielne wystawienie wirtualnego urządzenia audio wymagałoby podpisanego
sterownika kernel-mode (długi proces). Instalator Micpassthrough automatycznie
instaluje VB-Cable, a deinstalator go usuwa.

## Struktura

```
Micpassthrough/
├── main.py                  # entry point
├── src/
│   ├── audio_io.py          # sounddevice wrapper, detekcja VB-Cable
│   ├── protocol.py          # ramki TCP, hashowanie hasła
│   ├── client.py            # klient: capture mic + send
│   ├── host.py              # host: accept + write to virtual mic
│   └── ui.py                # GUI (customtkinter / tkinter fallback)
├── requirements.txt
├── build.bat                # PyInstaller -> dist\Micpassthrough.exe
├── installer/
│   ├── Micpassthrough.iss   # Inno Setup script (PL/EN/DE/FR/ES)
│   └── vbcable/
│       ├── README.txt       # gdzie wrzucić VBCABLE_Setup_x64.exe
│       └── uninstall_vbcable.bat
└── README.md
```

## Budowanie (Windows)

```cmd
:: 1. zainstaluj Python 3.10+
:: 2. zbuduj exe
build.bat
:: -> dist\Micpassthrough.exe

:: 3. pobierz VBCABLE_Setup_x64.exe z https://vb-audio.com/Cable/
::    i wrzuć do installer\vbcable\

:: 4. otwórz installer\Micpassthrough.iss w Inno Setup Compiler -> Compile
:: -> Output\Micpassthrough_Setup.exe
```

Instalator pyta o język (polski, angielski, niemiecki, francuski, hiszpański),
instaluje aplikację + VB-Cable. Deinstalator usuwa oba.

## Uruchomienie z kodu (dev)

```cmd
python -m pip install -r requirements.txt
python main.py
```

## Port i bezpieczeństwo

- Port: **47813/TCP**, na stałe.
- Hasło opcjonalne (min. 6 znaków), wysyłane jako SHA-256 z solą stałą.
- Aplikacja ostrzega przy łączeniu się z publicznym IP (poza RFC1918/CGNAT) —
  zalecane Tailscale/WireGuard/ZeroTier zamiast wystawiania portu na świat.

## Znane ograniczenia

- Audio bez kompresji (≈ 768 kbps) — zamierzone dla LAN. Dla WAN podmień
  encode/decode w `client.py`/`host.py` na np. Opus (`opuslib`).
- Brak echo cancellation — używaj słuchawek po stronie hosta.
- Wirtualny mikrofon = VB-Cable. Jeśli użytkownik ma już zainstalowane
  VoiceMeeter, też zostanie wykryte (`VIRTUAL_MIC_KEYWORDS` w `audio_io.py`).
