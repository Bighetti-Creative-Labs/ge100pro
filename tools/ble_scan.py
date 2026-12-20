"""List nearby Bluetooth LE devices, strongest first.  .venv/bin/python tools/ble_scan.py [seconds]"""
import asyncio, sys
from bleak import BleakScanner

async def main(secs):
    found = await BleakScanner.discover(timeout=secs, return_adv=True)
    for addr, (dev, adv) in sorted(found.items(), key=lambda kv: -kv[1][1].rssi):
        print(f"{adv.rssi:4d} dBm  {(adv.local_name or dev.name or '?'):28s} {addr}  services={adv.service_uuids}  mfr={ {k: v.hex() for k, v in adv.manufacturer_data.items()} }")

asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 8))
