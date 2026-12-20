"""Reverb Decay knob -> seconds (RT60), for every reverb model. Interrupted-noise method using the pedal's own amplified hiss.
python3 tools/sweep_reverb.py   -> measurements/reverb.json     (server.js must be running; restores the preset afterwards)"""
import sys, json, threading; sys.path.insert(0, 'tools')
from measure import *

AMP, REV, OFF = 3, 9, (0, 6, 8)        # slot numbers in the preset being used as the test bench
NOISY_AMP = 32                          # Cali_BLD_DS: loudest hiss of the models tried
KNOBS = [0, 20, 40, 60, 80, 100]

def rt60(y, frame=0.02):
    e = env_db(y, frame)
    steady = np.median(e[10:60])                       # 0.2..1.2 s, before the cut
    below = np.where(e[60:] < steady - 3)[0]
    if not len(below): return None, steady
    start = 60 + below[0] + 5                          # 100 ms after the cut: skips the dry signal vanishing
    top = e[start] - 2
    floor = max(np.median(e[-10:]) + 8, -95)
    bottom = max(top - 30, floor)
    if top - bottom < 10: return None, steady          # tail too short/quiet to fit
    seg = np.arange(start, len(e))
    seg = seg[: np.argmax(e[seg] < bottom) or len(seg)]
    seg = seg[e[seg] <= top]
    if len(seg) < 4: return 60 * frame * len(seg) / max(top - bottom, 1), steady   # faster than we can resolve
    slope = np.polyfit(seg * frame, e[seg], 1)[0]
    return (-60 / slope if slope < 0 else None), steady

S = slots(); out = {}
try:
    for i in OFF: write_slot(set_params(S[i], on=0))
    loud = set_params(S[AMP], serial=NOISY_AMP, p0=100, p1=50, p2=50, p3=50, p4=50, p5=100)
    for model in range(9):
        out[model] = {}
        write_slot(set_params(S[REV], on=1, serial=model, p0=0, p1=100, p2=50, p3=50, p4=0)); write_slot(loud); time.sleep(3)   # let a newly loaded model settle
        for k in KNOBS:
            write_slot(set_params(S[REV], on=1, serial=model, p0=0, p1=100, p2=k, p3=50, p4=0))
            best = None
            for secs in (5, 12, 24):                    # lengthen the take until the tail fits
                write_slot(loud); time.sleep(0.4 + secs / 6)
                threading.Timer(2.2, lambda: write_slot(set_params(loud, p5=0))).start()
                t, steady = rt60(play_record(np.zeros(SR // 10), secs))
                best = t
                if t is not None and t < secs * 0.45: break
            out[model][k] = None if best is None else round(float(best), 2)
            print(model, k, out[model][k], "steady %.0f dBFS" % steady, flush=True)
        json.dump(out, open('measurements/reverb.json', 'w'), indent=1)
finally:
    for i in (AMP, REV, *OFF): write_slot(S[i])
