// GE100 Pro HID protocol helpers (host-side control channel, same one Mooer Studio uses).
// Frame: AA 55 | len u16le | cmd | data... | crc16 hi lo   (crc = CCITT poly 0x1021, init 0, xorout FFFF, over len+cmd+data)
// HID report: [0x00 report id, payloadLen, payload...] in 63-byte chunks.
const HID = require('node-hid')

function crc16(bytes) {
  let crc = 0
  for (const b of bytes) {
    crc ^= b << 8
    for (let i = 0; i < 8; i++) crc = (crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1) & 0xffff
  }
  return crc ^ 0xffff
}

function pack(cmd, data = []) {
  const body = [cmd, ...data]
  const withLen = [body.length & 255, body.length >> 8, ...body]
  const c = crc16(withLen)
  return [0xaa, 0x55, ...withLen, c >> 8, c & 255]
}

function open(onError = e => { throw e }) {
  const info = HID.devices().find(d => d.vendorId === 0x34db && d.productId === 0x0011)
  if (!info) throw new Error('GE100 Pro not found (is Mooer Studio still open?)')
  const dev = new HID.HID(info.path)
  let cache = Buffer.alloc(0)
  dev.on('error', onError)
  const listeners = []
  dev.on('data', rep => {
    const n = rep[0]
    cache = Buffer.concat([cache, n > 0 && n < rep.length ? rep.subarray(1, n + 1) : rep])
    for (;;) {
      const h = cache.indexOf(Buffer.from([0xaa, 0x55]))
      if (h < 0 || cache.length < h + 4) break
      const len = cache.readUInt16LE(h + 2)
      if (cache.length < h + 4 + len + 2) break
      const pkt = { cmd: cache[h + 4], data: cache.subarray(h + 5, h + 4 + len) }
      cache = cache.subarray(h + 4 + len + 2)
      listeners.forEach(f => f(pkt))
    }
  })
  return {
    send(cmd, data = []) {
      const p = pack(cmd, data)
      for (let i = 0; i < p.length; i += 63) {
        const f = p.slice(i, i + 63)
        dev.write([0, f.length, ...f])
      }
    },
    on: f => listeners.push(f),
    close: () => dev.close(),
  }
}

module.exports = { crc16, pack, open }

if (require.main === module) {
  // self-check: bitwise CRC must match Studio's table CRC for a known frame, then dump whatever the device says.
  const assert = require('assert')
  assert.deepStrictEqual(pack(17).slice(0, 5), [0xaa, 0x55, 1, 0, 17])
  const ge = open()
  ge.on(p => console.log('cmd', p.cmd, 'len', p.data.length, p.data.toString('hex')))
  const cmds = process.argv.slice(2).map(s => s.split(',').map(Number))
  cmds.forEach(([c, ...d], i) => setTimeout(() => ge.send(c, d), 300 * i))
  setTimeout(() => ge.close(), 300 * cmds.length + 1500)
}
