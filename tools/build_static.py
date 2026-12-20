"""Make dist/index.html: the phone UI as ONE file (effect tables and measured curves inlined), for hosting on any https
static host and opening in a Web-Bluetooth browser. No server needed.   python3 tools/build_static.py"""
import json, os, re
s = open('web/mobile.html').read()
fx, ms = open('web/effects.json').read(), open('web/measured.json').read()
a = "fetch('/measured.json').then(r => r.ok ? r.json() : {}).catch(() => ({})).then(m => MEASURED = m)\nfetch('/effects.json').then(r => r.json()).then(j => { FX = j;"
assert a in s
s = s.replace(a, f"MEASURED = {ms}\nPromise.resolve({fx}).then(j => {{ FX = j;")
# no USB bridge on a static host: don't even try it
b = "  BLE.es = new EventSource('/events')"
assert b in s
s = s.replace(b, "  onMsg({ status:'disconnected' }); return\n" + b)
os.makedirs('dist', exist_ok=True)
open('dist/index.html', 'w').write(s)
print('dist/index.html', len(s) // 1024, 'KB')
