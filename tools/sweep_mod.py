"""Rate/Speed knob -> Hz for every modulation effect that has one. Hiss through the effect, then find the period at which
the spectrum repeats.  python3 tools/sweep_mod.py -> measurements/modrate.json   (server.js running; restores the preset)"""
import sys, json; sys.path.insert(0, 'tools')
from measure import *

FX = json.load(open('web/effects.json'))
AMP, OFF = 3, (0, 8, 9)
BENCH = {6: 6, 0: 1}                    # effect type -> slot holding that type in the test preset (MOD in slot 6, FX in slot 1)
KNOBS = [0, 25, 50, 75, 100]
FPS = 100

def period(X):
    """X: (time, features) at FPS. Returns (Hz, strength) of the dominant repetition, via autocorrelation summed over features."""
    X = X[50:] - X[50:].mean(axis=0)                                      # drop first 0.5 s, remove each feature's average
    T = len(X)
    r = np.fft.irfft(np.abs(np.fft.rfft(X, 2 * T, axis=0)) ** 2, axis=0)[:T // 2].sum(axis=1)
    r = r / r[0]
    lo = 6                                                                # lags inside one analysis window are meaningless
    while lo + 1 < len(r) and r[lo + 1] < r[lo]: lo += 1                  # slow LFOs: walk down to the first dip, else the
                                                                          # still-high short lags get mistaken for a ~17 Hz peak
    peak = r[lo:].max()
    lag = lo + int(np.argmax(r[lo:] >= 0.8 * peak))                       # first strong peak = fundamental, not a multiple
    while lag + 1 < len(r) and r[lag + 1] > r[lag]: lag += 1
    a, b, c = r[lag - 1], r[lag], r[min(lag + 1, len(r) - 1)]
    lag += 0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c else 0        # parabolic refinement
    return FPS / lag, peak

def lfo_hz(y):
    hop = SR // FPS
    def stft(win):
        n = (len(y) - win) // hop
        return np.abs(np.fft.rfft(np.stack([y[i * hop: i * hop + win] for i in range(n)]) * np.hanning(win), axis=1))
    # A: 30 broad bands, 200 Hz..8 kHz. Catches tremolo, phasers, filters, wahs (level or tone moving).
    P = stft(1024)[:, 5:185] ** 2
    a = period(np.log(P.reshape(len(P), 30, 6).mean(axis=2) + 1e-12))
    # B: cepstrum, 0.5..20 ms. Catches chorus/flanger: a moving short delay shows up as a moving cepstral peak.
    b = period(np.fft.irfft(np.log(stft(2048) + 1e-9), axis=1)[:, 22:880])
    hz, q = max(a, b, key=lambda t: t[1])
    return (hz if q >= 0.25 else None), q                                 # below that: nothing periodic (e.g. pure vibrato on noise)

S = slots(); out = {}
try:
    for i in OFF: write_slot(set_params(S[i], on=0))
    write_slot(set_params(S[AMP], serial=32, p0=100, p1=50, p2=50, p3=50, p4=50, p5=60))
    for typ, slot in BENCH.items():
        other = [s for t, s in BENCH.items() if t != typ][0]
        write_slot(set_params(S[other], on=0))
        for serial, fx in enumerate(FX['types'][typ]['effects']):
            ps = [p for p in fx['params'] if not p.get('hidden')]
            ri = next((i for i, p in enumerate(ps) if p['name'] in ('Rate', 'Speed')), None)
            if ri is None: continue
            base = {f"p{i}": (100 if p['name'] in ('Depth', 'Mix', 'Intensity', 'Range') else 60) for i, p in enumerate(ps) if p.get('kind') != 'pitch'}
            key = f"{FX['types'][typ]['type']}:{serial}:{fx['name']}"; out[key] = {}
            for k in KNOBS:
                base[f"p{ri}"] = k
                write_slot(set_params(S[slot], on=1, serial=serial, **base)); time.sleep(0.6)
                hz = None
                for secs in ((14,) if k < 50 else (6, 14)):                # slow LFOs need a long take
                    hz, q = lfo_hz(play_record(np.zeros(SR // 10), secs))
                    if hz and hz > 3 / secs: break
                out[key][k] = None if hz is None else round(float(hz), 3)
                print(key, k, out[key][k], "q %.2f" % q, flush=True)
            json.dump(out, open('measurements/modrate.json', 'w'), indent=1)
        write_slot(S[slot])
finally:
    for i in (AMP, 6, 1, *OFF): write_slot(S[i])
