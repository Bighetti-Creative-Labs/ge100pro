"""Fold measurements/*.json into web/measured.json for the UI:  {type: {serial: {paramLabel: {unit, pts:[[knob, value],...]}}}}"""
import json, os
out = {}
def put(typ, serial, label, unit, table):
    pts = sorted((int(k), v) for k, v in table.items() if v is not None)
    if any(b[1] < a[1] * 0.97 for a, b in zip(pts, pts[1:])): return print('skip (not rising with the knob, so not trustworthy):', typ, serial, label, pts)
    if len(pts) >= 3: out.setdefault(typ, {}).setdefault(str(serial), {})[label] = {"unit": unit, "pts": pts}
if os.path.exists('measurements/reverb.json'):
    for serial, t in json.load(open('measurements/reverb.json')).items():
        if serial != '7': put('REV', serial, 'Decay', 's', t)      # REVERSE has no decay tail in the RT60 sense; its numbers are meaningless
if os.path.exists('measurements/modrate.json'):
    # Rate knobs turned out linear in Hz (checked point by point on Tremolo and Phaser from knob 10 to 100).
    # The first sweep's detector misread slow rates (knob 0) and anything above ~15 Hz, so: fit a line through the
    # trustworthy points only, and keep it only if every one of them sits within 5% of that line.
    FX = json.load(open('web/effects.json'))
    for key, t in json.load(open('measurements/modrate.json')).items():
        typ, serial, name = key.split(':', 2)
        pts = [(int(k), v) for k, v in t.items() if v is not None and int(k) >= 25 and 0.8 < v < 15]
        if len(pts) < 3: print('skip (too few solid points):', key); continue
        n = len(pts); sx = sum(k for k, _ in pts); sy = sum(v for _, v in pts)
        m = (n * sum(k * v for k, v in pts) - sx * sy) / (n * sum(k * k for k, _ in pts) - sx * sx); c = (sy - m * sx) / n
        if c <= 0 or any(abs(m * k + c - v) > 0.05 * v for k, v in pts): print('skip (not a clean line):', key, pts); continue
        fx = next(x for x in FX['types'] if x['type'] == typ)['effects'][int(serial)]
        label = next(p['name'] for p in fx['params'] if p['name'] in ('Rate', 'Speed'))
        out.setdefault(typ, {}).setdefault(serial, {})[label] = {"unit": "Hz", "pts": [[k, round(m * k + c, 2)] for k in (0, 50, 100)]}
        print('ok  %-22s %.2f .. %.2f Hz' % (name, c, m * 100 + c))
json.dump(out, open('web/measured.json', 'w'))
print({k: len(v) for k, v in out.items()})
