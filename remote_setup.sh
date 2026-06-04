#!/usr/bin/env bash
# AGV ws (P1) - one-shot remote setup for Ubuntu 22.04 + ROS 2 Humble.
#
# Usage:
#   ./remote_setup.sh                      full: deps + build
#   ./remote_setup.sh --no-deps            skip apt install
#   ./remote_setup.sh --clean              wipe build/install/log first
#   ./remote_setup.sh --no-build           env check only
#   ./remote_setup.sh --systemd            install + enable autostart unit
#   ./remote_setup.sh --help

set -eu
RED=$'\e[31m'; GRN=$'\e[32m'; YEL=$'\e[33m'; BLU=$'\e[36m'; DIM=$'\e[2m'; RST=$'\e[0m'
step() { echo; echo "${BLU}==> $*${RST}"; }
ok()   { echo "${GRN}OK${RST}    $*"; }
warn() { echo "${YEL}WARN${RST}  $*"; }
err()  { echo "${RED}ERR${RST}   $*" >&2; }
hr()   { printf '%s\n' "${DIM}--------------------------------------------------------${RST}"; }

DO_DEPS=1; DO_BUILD=1; DO_SYSTEMD=0; CLEAN=0
while [ $# -gt 0 ]; do
    case "$1" in
        --no-deps)  DO_DEPS=0 ;;
        --no-build) DO_BUILD=0 ;;
        --clean)    CLEAN=1 ;;
        --systemd)  DO_SYSTEMD=1 ;;
        -h|--help)  sed -n '4,12p' "$0" | sed 's/^# //; s/^#//'; exit 0 ;;
        *) err "unknown: $1"; exit 1 ;;
    esac
    shift
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

hr
echo "AGV Workspace - remote setup"
[ -f VERSION ] && echo "Version: $(grep '^revision:' VERSION | awk '{print $2}')"
echo "Project: $SCRIPT_DIR"
echo "User:    $USER"
echo "Host:    $(hostname)"
[ -f /etc/os-release ] && . /etc/os-release && echo "OS:      ${PRETTY_NAME:-?}"
hr

chmod +x scripts/*.sh 2>/dev/null || true

if [ "$DO_DEPS" = "1" ]; then
    step "1/3  Installing dependencies"
    bash "$SCRIPT_DIR/scripts/install_deps.sh"
    ok "Deps installed"
else
    step "1/3  Skip deps"
fi

step "2/3  Verifying ROS 2 Humble"
if [ ! -d /opt/ros/humble ]; then
    err "/opt/ros/humble not found - install ROS 2 Humble first."
    exit 1
fi
set +u
. /opt/ros/humble/setup.bash
set -u
ok "ROS 2 Humble sourced ($ROS_DISTRO)"

if [ "$DO_BUILD" = "1" ]; then
    if [ "$CLEAN" = "1" ]; then
        step "3/3  Cleaning build/install/log"
        rm -rf build install log
    fi
    step "3/3  colcon build"
    colcon build --symlink-install --event-handlers console_direct+ \
        --cmake-args -DCMAKE_BUILD_TYPE=Release
    ok "Build complete"
else
    step "3/3  Skip build"
fi

if [ "$DO_SYSTEMD" = "1" ]; then
    step "Installing systemd unit"
    SVC="/etc/systemd/system/agv-stack.service"
    sudo tee "$SVC" > /dev/null <<EOF
[Unit]
Description=AGV Full Stack (ROS 2 + UI)
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$SCRIPT_DIR
Environment=DISPLAY=:0
Environment=QT_QPA_PLATFORM=xcb
AmbientCapabilities=CAP_SYS_NICE
CapabilityBoundingSet=CAP_SYS_NICE
LimitRTPRIO=95
ExecStart=/bin/bash -lc 'source /opt/ros/humble/setup.bash && source $SCRIPT_DIR/install/setup.bash && ros2 launch agv_bringup agv_full.launch.py'
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable agv-stack.service
    ok "agv-stack.service installed and enabled"
fi

echo
hr
echo "${GRN}Setup completed.${RST}"
hr
echo
echo "${BLU}Run the full stack:${RST}"
echo "  source /opt/ros/humble/setup.bash"
echo "  source install/setup.bash"
echo "  ros2 launch agv_bringup agv_full.launch.py"
echo
echo "${BLU}Headless (no UI) for SSH:${RST}"
echo "  ros2 launch agv_bringup backend_only.launch.py"
echo "  ros2 topic list      # should show /scan /odom /battery_state /task_status ..."
echo "  ros2 service call /list_tasks agv_msgs/srv/ListTasks {}"
echo
echo "${BLU}UI only (windowed):${RST}"
echo "  ros2 run agv_ui agv_ui_node --windowed"
echo
