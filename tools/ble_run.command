#!/bin/zsh
# Runs a Bluetooth tool from Terminal.app (the Claude app's shell may not use Bluetooth). Args come from tools/.ble_args
cd "$(dirname "$0")/.."
.venv/bin/python $(cat tools/.ble_args) > measurements/ble_out.txt 2>&1
echo "exit $?" >> measurements/ble_out.txt
echo "Done. You can close this window."
