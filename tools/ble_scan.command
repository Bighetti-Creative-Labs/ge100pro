#!/bin/zsh
# Runs the Bluetooth scan from Terminal.app, which (unlike the Claude app's shell) is allowed to ask macOS for Bluetooth access.
cd "$(dirname "$0")/.."
echo "Scanning for Bluetooth LE devices for 10 s…"
.venv/bin/python tools/ble_scan.py 10 > measurements/ble_scan.txt 2>&1
echo "exit $?" >> measurements/ble_scan.txt
echo "Done. You can close this window."
