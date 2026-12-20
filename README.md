# GE100 Pro web control

Unofficial web UI for the Mooer GE100 Pro: edit the signal chain with real units, switch and save presets, tap tempo by foot.
Not affiliated with Mooer. Talks to the pedal's normal control protocol; the firmware is not touched.

- **Phone / any Web Bluetooth browser:** open `dist/index.html` (hosted at https://ge.bighetti.org) and press BLUETOOTH.
- **Mac over USB:** `npm i && node server.js`, open http://localhost:4100 (quit Mooer Studio first).
- Rebuild the single file after editing `web/mobile.html`: `python3 tools/build_static.py`.
