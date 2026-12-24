#!/usr/bin/env bash
set -euo pipefail

RULE_FILE="/etc/udev/rules.d/70-dualsense-leds.rules"
RUN_PREFIX=""
if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    RUN_PREFIX="sudo"
fi

$RUN_PREFIX tee "$RULE_FILE" > /dev/null <<'EOF'
# Allow user-space control of PlayStation DualSense & DualShock 4 RGB & Player LEDs via sysfs
SUBSYSTEM=="leds", KERNEL=="*rgb:indicator*", ACTION=="add|change", RUN+="/bin/chmod 0666 %S%p/brightness %S%p/multi_intensity"
SUBSYSTEM=="leds", KERNEL=="*white:player-*", ACTION=="add|change", RUN+="/bin/chmod 0666 %S%p/brightness"
SUBSYSTEM=="leds", KERNEL=="input*:red|input*:green|input*:blue|input*:global", ACTION=="add|change", RUN+="/bin/chmod 0666 %S%p/brightness"
EOF

$RUN_PREFIX udevadm control --reload-rules
$RUN_PREFIX udevadm trigger --subsystem-match=leds
echo "Installed $RULE_FILE and updated LED permissions."
