#!/usr/bin/env bash
# Install udev rules so the AGV's serial peripherals show up as /dev/agv_*
# instead of unpredictable /dev/ttyUSB[0-9]+ assignments.
set -e
cd "$(dirname "$0")"
sudo cp 99-agv-serial.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger
echo "Installed. After replugging adapters you should see:"
ls -l /dev/agv_* 2>/dev/null || echo "  (no /dev/agv_* yet — update VID/PID in the rules file to match your adapters)"
echo
echo "To find your adapter's IDs:"
echo "  udevadm info -a -n /dev/ttyUSB0 | grep -E 'idVendor|idProduct|serial'"
