// Listen to the GE100 Pro's raw 64-byte HID input pipe. Read-only: never writes.
// Mooer Studio must be quit first: macOS grants this HID interface exclusively.
const HID = require('node-hid')

const [VID, PID] = [0x34db, 0x0011]
const info = HID.devices().find(d => d.vendorId === VID && d.productId === PID)
if (!info) { console.error('GE100 Pro not found on HID bus'); process.exit(1) }
console.error(`open ${info.path}\nstomp the footswitches; ctrl-c to stop\n`)

const dev = new HID.HID(info.path)
let last = null
dev.on('data', buf => {
  const hex = buf.toString('hex')
  if (hex === last) return            // collapse repeats; the pipe idles chatty
  last = hex
  const n = buf.length
  let end = n
  while (end > 0 && buf[end - 1] === 0) end--   // trim trailing pad
  console.log(new Date().toISOString().slice(11, 23), buf.subarray(0, Math.max(end, 8)).toString('hex').replace(/(..)/g, '$1 ').trim())
})
dev.on('error', e => { console.error('error:', e.message); process.exit(1) })
