"""Audio I/O helpers using sounddevice."""
import sounddevice as sd
import numpy as np

SAMPLE_RATE = 48000
CHANNELS = 1
BLOCK_SIZE = 480  # 10ms @ 48kHz
DTYPE = 'int16'

VIRTUAL_MIC_KEYWORDS = ["CABLE Input", "VB-Audio", "VoiceMeeter Input"]


def list_input_devices():
    devices = sd.query_devices()
    result = []
    for i, d in enumerate(devices):
        if d['max_input_channels'] > 0:
            result.append((i, d['name']))
    return result


def list_output_devices():
    devices = sd.query_devices()
    result = []
    for i, d in enumerate(devices):
        if d['max_output_channels'] > 0:
            result.append((i, d['name']))
    return result


def find_virtual_mic_output():
    """Find VB-Cable Input (output device that feeds virtual mic)."""
    devices = sd.query_devices()
    for i, d in enumerate(devices):
        if d['max_output_channels'] > 0:
            for kw in VIRTUAL_MIC_KEYWORDS:
                if kw.lower() in d['name'].lower():
                    return i, d['name']
    return None, None


def virtual_mic_installed():
    return find_virtual_mic_output()[0] is not None


class InputStream:
    def __init__(self, device_index, callback):
        self.stream = sd.InputStream(
            device=device_index,
            channels=CHANNELS,
            samplerate=SAMPLE_RATE,
            dtype=DTYPE,
            blocksize=BLOCK_SIZE,
            callback=lambda indata, frames, time, status: callback(bytes(indata)),
        )

    def start(self):
        self.stream.start()

    def stop(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


class OutputStream:
    def __init__(self, device_index):
        self.stream = sd.RawOutputStream(
            device=device_index,
            channels=CHANNELS,
            samplerate=SAMPLE_RATE,
            dtype=DTYPE,
            blocksize=BLOCK_SIZE,
        )

    def start(self):
        self.stream.start()

    def write(self, data: bytes):
        try:
            self.stream.write(data)
        except Exception:
            pass

    def stop(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
