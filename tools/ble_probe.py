"""Connect to the pedal over Bluetooth LE, list what it exposes, then (optionally) send read-only requests and print replies.
.venv/bin/python tools/ble_probe.py            -> list services
.venv/bin/python tools/ble_probe.py 17 35,0    -> also send cmd 17 and cmd 35 [0] to each writable characteristic of the custom service"""
import asyncio, sys
from bleak import BleakScanner, BleakClient

def crc16(bs):
    c = 0
    for b in bs:
        c ^= b << 8
        for _ in range(8): c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xffff
    return c ^ 0xffff

def pack(cmd, data=()):
    body = [cmd, *data]; wl = [len(body) & 255, len(body) >> 8, *body]; c = crc16(wl)
    return bytes([0xaa, 0x55, *wl, c >> 8, c & 255])

async def main(cmds):
    dev = await BleakScanner.find_device_by_filter(lambda d, a: "GE100" in (a.local_name or d.name or ""), timeout=10)
    if not dev: return print("pedal not found")
    async with BleakClient(dev) as c:
        print("connected:", dev.name, "mtu", c.mtu_size)
        writable = []
        for s in c.services:
            print("service", s.uuid)
            for ch in s.characteristics:
                print("   char", ch.uuid, ch.properties)
                if "notify" in ch.properties or "indicate" in ch.properties:
                    await c.start_notify(ch, lambda _, d, u=ch.uuid[4:8]: print(f"   <- [{u}] {len(d)}B {d.hex()}"))
                if ("write" in ch.properties or "write-without-response" in ch.properties) and s.uuid.startswith("0000fff0"):
                    writable.append(ch)
        await asyncio.sleep(1.5)                       # anything it says unprompted
        for cmd, *data in cmds:
            for ch in writable:
                p = pack(cmd, data)
                print(f"-> [{ch.uuid[4:8]}] cmd {cmd}: {p.hex()}")
                await c.write_gatt_char(ch, p, response="write" in ch.properties)
                await asyncio.sleep(1.2)

asyncio.run(main([[int(x) for x in a.split(",")] for a in sys.argv[1:]]))
