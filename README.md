# Micpassthrough

A desktop application (Windows) that forwards microphone audio over a network (LAN/VPN) from a client machine to a host machine, where it appears as a virtual microphone using VB-Audio Virtual Cable.

Author: **Michalsonix** — https://github.com/Michalsonix

## How It Works

* **Client** — captures audio from a selected microphone (`sounddevice`) and streams 16-bit/48 kHz/mono PCM audio over TCP (port 47813) to the host.
* **Host** — listens on port 47813, receives the audio stream, and outputs it to the device named **"CABLE Input (VB-Audio Virtual Cable)"**. Any application running on the host computer can then use **"CABLE Output"** as a standard microphone.
* **Protocol** — defined in `src/protocol.py` (simple TCP framing, ping/pong latency measurement, optional password authentication using SHA-256 with a fixed prefix).
* **Auto-reconnect** — the client automatically reconnects after a disconnection using a 1–5 second backoff.

VB-Audio Virtual Cable is the de facto standard solution for virtual microphones on Windows. Exposing a custom virtual audio device would require a signed kernel-mode driver, which is a lengthy and complex process. The Micpassthrough installer automatically installs VB-Cable, and the uninstaller removes it.

## Project Structure

```text
Micpassthrough/
├── main.py                  # entry point
├── src/
│   ├── audio_io.py          # sounddevice wrapper, VB-Cable detection
│   ├── protocol.py          # TCP framing, password hashing
│   ├── client.py            # client: capture microphone + send
│   ├── host.py              # host: receive audio + output to virtual mic
│   └── ui.py                # GUI (customtkinter / tkinter fallback)
├── requirements.txt
├── build.bat                # PyInstaller -> dist\Micpassthrough.exe
├── installer/
│   ├── Micpassthrough.iss   # Inno Setup script (PL/EN/DE/FR/ES)
│   └── vbcable/
│       ├── README.txt       # where to place VBCABLE_Setup_x64.exe
│       └── uninstall_vbcable.bat
└── README.md
```

## Building (Windows)

```cmd
:: 1. Install Python 3.10+
:: 2. Build the executable
build.bat
:: -> dist\Micpassthrough.exe

:: 3. Download VBCABLE_Setup_x64.exe from https://vb-audio.com/Cable/
::    and place it into installer\vbcable\

:: 4. Open installer\Micpassthrough.iss in Inno Setup Compiler and click Compile
:: -> Output\Micpassthrough_Setup.exe
```

The installer allows the user to select a language (Polish, English, German, French, or Spanish), then installs both the application and VB-Cable. The uninstaller removes both.

## Running from Source (Development)

```cmd
python -m pip install -r requirements.txt
python main.py
```

## Port and Security

* Port: **47813/TCP** (fixed).
* Optional password authentication (minimum 6 characters), transmitted as a SHA-256 hash with a fixed salt.
* The application warns users when connecting to a public IP address (outside RFC1918/CGNAT ranges) and recommends using Tailscale, WireGuard, or ZeroTier instead of exposing the port directly to the Internet.

## Known Limitations

* Audio is transmitted uncompressed (approximately **768 kbps**) by design for LAN usage. For WAN connections, replace the encode/decode logic in `client.py` and `host.py` with a codec such as Opus (`opuslib`).
* No echo cancellation is provided. Use headphones on the host side.
* Virtual microphone support relies on VB-Cable. If the user already has VoiceMeeter installed, it will also be detected (`VIRTUAL_MIC_KEYWORDS` in `audio_io.py`).
