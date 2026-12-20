// Local bridge: browser UI <-> GE100 Pro HID pipe.  node server.js  ->  http://localhost:4100
// Quit Mooer Studio first (macOS gives the HID interface to one app at a time).
const http = require('http'), fs = require('fs'), path = require('path')
const { open } = require('./tools/ge.js')

const PORT = 4100
// Only what the UI needs. Firmware/file/backup/reset commands are deliberately not reachable from here.
const ALLOWED = new Set([17 /*get globals*/, 19 /*switch preset*/, 35 /*get slot*/, 37 /*set slot*/, 41 /*preset names*/, 47 /*save preset*/, 101 /*list IR/sample files (read-only)*/, 65 /*show screen page*/, 49 /*get current preset incl. pedal setup*/, 77 /*volume pedal: on, min, max*/, 83 /*expression pedal: module, param, on*/])

let ge = null
const clients = new Set()
const emit = obj => clients.forEach(r => r.write(`data: ${JSON.stringify(obj)}\n\n`))

// ---- foot tap tempo lives here, not in the browser: one brain however many tabs are open, and it works with no tab at all ----
const SUB_FACTOR = [0, 1, 2 / 3, 1.5, .5, 1 / 3, .75, .25, 1 / 6, .375]   // delay time as a fraction of a quarter note
const slots = {}          // slot index -> 51-byte module, as last seen on the wire
let globals = null, taps = [], slotTimer
const later = (i, f) => setTimeout(() => { try { ge && f() } catch {} }, i * 40)   // the pedal drops bursts
// Right after a preset change the pedal is busy and silently drops some requests, so ask again for whatever didn't come back.
let pending = new Set()
const loadSlots = () => { pending = new Set(Array(10).keys()); askSlots(4) }
function askSlots(tries) {
  [...pending].forEach((i, n) => later(n + 1, () => ge.send(35, [i])))
  if (tries > 1) setTimeout(() => { if (pending.size) askSlots(tries - 1) }, 1000)
}

function onPacket(p) {
  emit({ cmd: p.cmd, hex: p.data.toString('hex') })
  if (p.cmd === 36 && p.data.length >= 51) { slots[p.data[0]] = Buffer.from(p.data.subarray(0, 51)); pending.delete(p.data[0]) }
  else if ((p.cmd === 18 || p.cmd === 21) && p.data.length === 44) {
    // Pressing the footswitch of the preset you are already on makes the pedal re-announce it byte for byte: that is the tap.
    // (A volume-knob turn also sends 21, but with different bytes, so it never counts.)
    if (p.cmd === 21 && globals && globals.equals(p.data)) return tap()
    const switched = !globals || globals.readUInt16LE(0) !== p.data.readUInt16LE(0)
    globals = Buffer.from(p.data)
    if (switched) { taps = []; loadSlots() }
  } else if (p.cmd >= 4 && p.cmd <= 11) { clearTimeout(slotTimer); slotTimer = setTimeout(loadSlots, 150) }   // edited on the pedal itself
}

function tap() {
  const now = performance.now()
  if (taps.length && now - taps.at(-1) > 2000) taps = []
  taps = [...taps, now].slice(-5)
  if (taps.length < 2) return emit({ tap: 1 })
  const beat = (taps.at(-1) - taps[0]) / (taps.length - 1)
  let n = 0
  for (const b of Object.values(slots)) {
    if (b.readUInt16LE(1) !== 1 || b.readUInt16LE(3) !== 7) continue          // present delay modules only
    const pairs = b.readUInt16LE(7) === 8 ? [[2, 3], [4, 5]] : [[2, 3]]        // [time, subdivision] params; Dual Delay has two
    let hit = false
    for (const [t, sub] of pairs) {
      if (!b.readUInt16LE(9 + sub * 2)) continue                                // Sub-D OFF: free time, tap leaves it alone
      const old = b.readUInt16LE(9 + t * 2)
      const ms = Math.max(40, Math.min(2500, Math.round(beat * (SUB_FACTOR[b.readUInt16LE(9 + sub * 2)] || 1))))
      b.writeUInt16LE(ms, 9 + t * 2); hit = true
      // assumption: some delays mirror Time in param 7; keep the mirror in step. Remove if it misbehaves.
      if (t === 2 && b.readUInt16LE(21) === old) b.writeUInt16LE(ms, 21)
    }
    if (!hit) continue
    later(n++, () => ge.send(37, [...b]))
    emit({ cmd: 36, hex: b.toString('hex') })     // let open tabs redraw their sliders
  }
  if (n) later(n, () => ge.send(65, [5]))          // writes make the pedal open the delay page; go back to the play screen
  emit({ tap: taps.length, bpm: Math.round(60000 / beat) })
}

function connect() {
  if (ge) return
  try {
    ge = open(() => { ge = null; emit({ status: 'disconnected' }) })
    ge.on(onPacket)
    emit({ status: 'connected' })
    ge.send(17); loadSlots()
  } catch (e) { ge = null; emit({ status: 'disconnected', why: e.message }) }
}
setInterval(connect, 2000)

const FILES = { '/': ['web/mobile.html', 'text/html'], '/m': ['web/mobile.html', 'text/html'], '/classic': ['web/index.html', 'text/html'], '/effects.json': ['web/effects.json', 'application/json'], '/measured.json': ['web/measured.json', 'application/json'] }

http.createServer((req, res) => {
  // Same-machine pages only: blocks DNS-rebinding and cross-site POSTs from other websites.
  if (!/^(localhost|127\.0\.0\.1):/.test(req.headers.host || '')) return res.writeHead(403).end()
  if (req.method === 'GET' && FILES[req.url]) {
    if (!fs.existsSync(path.join(__dirname, FILES[req.url][0]))) return res.writeHead(404).end()
    res.writeHead(200, { 'content-type': FILES[req.url][1], 'cache-control': 'no-store' })
    return fs.createReadStream(path.join(__dirname, FILES[req.url][0])).pipe(res)
  }
  if (req.method === 'GET' && req.url === '/events') {
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-store' })
    clients.add(res); req.on('close', () => clients.delete(res))
    connect()
    return res.write(`data: ${JSON.stringify({ status: ge ? 'connected' : 'disconnected' })}\n\n`)
  }
  if (req.method === 'GET' && req.url === '/slots') {   // for tools/measure.py
    res.writeHead(200, { 'content-type': 'application/json' })
    return res.end(JSON.stringify(Object.fromEntries(Object.entries(slots).map(([k, v]) => [k, v.toString('hex')]))))
  }
  if (req.method === 'POST' && req.url === '/tap') { if (ge) tap(); return res.writeHead(204).end() }
  if (req.method === 'POST' && req.url === '/send' && req.headers['content-type'] === 'application/json') {
    let body = ''
    req.on('data', c => { body += c; if (body.length > 4096) req.destroy() })
    return req.on('end', () => {
      try {
        const { cmd, data = [] } = JSON.parse(body)
        if (!ALLOWED.has(cmd) || !Array.isArray(data) || data.length > 64 || !data.every(b => Number.isInteger(b) && b >= 0 && b <= 255)) return res.writeHead(400).end('bad command')
        if (!ge) return res.writeHead(503).end('device not connected')
        if (cmd === 37 && data.length === 51) slots[data[0]] = Buffer.from(data)
        ge.send(cmd, data)
        res.writeHead(204).end()
      } catch (e) { res.writeHead(400).end(String(e.message)) }
    })
  }
  res.writeHead(404).end()
}).listen(PORT, '127.0.0.1', () => console.log(`GE100 Pro control: http://localhost:${PORT}`))
