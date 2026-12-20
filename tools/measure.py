"""Measure what the GE100 Pro's knobs do in real units, by playing a test signal into it over USB and recording what comes back.
Needs server.js running (it owns the HID pipe) and ffmpeg.  Library + small CLI:  python3 tools/measure.py probe"""
import json, subprocess, sys, time, urllib.request, wave, tempfile, os
import numpy as np

SR = 44100
OUT_DEV, IN_DEV = "1", ":2"      # ffmpeg audiotoolbox / avfoundation indexes of "GE100Pro" (see ffmpeg -list_devices)
URL = "http://localhost:4100"
TMP = tempfile.mkdtemp(prefix="ge100-")

def http(path, body=None):
    req = urllib.request.Request(URL + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()

def slots():
    return {int(k): bytearray.fromhex(v) for k, v in json.loads(http("/slots")).items()}

def write_slot(b):
    http("/send", {"cmd": 37, "data": list(b)}); time.sleep(0.25)

def set_params(b, on=None, serial=None, **params):
    """b: 51-byte slot. params: p0=..,p1=.. raw u16 values."""
    b = bytearray(b)
    if on is not None: b[5:7] = int(on).to_bytes(2, "little")
    if serial is not None: b[7:9] = serial.to_bytes(2, "little")
    for k, v in params.items():
        i = int(k[1:]); b[9 + 2*i: 11 + 2*i] = int(v).to_bytes(2, "little")
    return b

def play_record(sig, seconds):
    """Play mono float signal into the pedal's USB playback, record its USB output. Returns mono float array."""
    src, dst = os.path.join(TMP, "in.wav"), os.path.join(TMP, "out.wav")
    pcm = (np.clip(sig, -1, 1) * 32767).astype("<i2")
    with wave.open(src, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.repeat(pcm, 2).tobytes())
    rec = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "avfoundation", "-i", IN_DEV, "-t", str(seconds), "-ar", str(SR), "-ac", "2", dst])
    time.sleep(0.8)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-re", "-i", src, "-f", "audiotoolbox", "-audio_device_index", OUT_DEV, "-"], check=False)
    rec.wait()
    with wave.open(dst, "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
    return x.reshape(-1, 2)[:, 0]        # left only: summing L+R would cancel panners and rotary speakers

def burst(ms=30, lead=0.3, amp=0.5):
    rng = np.random.default_rng(1)
    return np.concatenate([np.zeros(int(lead * SR)), amp * rng.uniform(-1, 1, int(ms / 1000 * SR)), np.zeros(SR // 10)])

def env_db(x, win=0.02):
    n = int(win * SR); m = len(x) // n
    return 10 * np.log10((x[:m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)

if __name__ == "__main__" and sys.argv[1:] == ["probe"]:
    y = play_record(burst(), 4)
    e = env_db(y)
    print("peak dBFS %.1f  floor dBFS %.1f" % (e.max(), np.median(e)))
    print("envelope (every 100 ms):", " ".join("%.0f" % v for v in e[::5]))
