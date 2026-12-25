#!/bin/sh
# Use disposable virtual screens, never a user's active display.
set -eu
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  echo "Run this check inside an isolated, headless Linux environment." >&2
  exit 2
fi
export XDG_RUNTIME_DIR="$(mktemp -d)"
XDG_SESSION_TYPE=x11 QT_QPA_PLATFORM=xcb xvfb-run -a -s '-screen 0 1360x900x24' \
  sh -ec 'openbox >/tmp/desk-rat-openbox.log 2>&1 & wm=$!
    trap "kill $wm 2>/dev/null || true" EXIT
    DESK_RAT_WAIT_FOR_WM=1 python tools/desktop_probe.py
    DESK_RAT_PRIVATE_XVFB="$DISPLAY" dbus-run-session -- python tools/x11_probe.py'
weston --backend=headless-backend.so --socket=desk-rat-test --idle-time=0 --no-config \
    --log="$XDG_RUNTIME_DIR/weston.log" &
weston_pid=$!
trap 'kill "$weston_pid" 2>/dev/null || true' EXIT
i=0
until [ -S "$XDG_RUNTIME_DIR/desk-rat-test" ]; do
  i=$((i+1))
  if [ "$i" -gt 100 ]; then cat "$XDG_RUNTIME_DIR/weston.log"; exit 1; fi
  sleep 0.1
done
XDG_SESSION_TYPE=wayland WAYLAND_DISPLAY=desk-rat-test QT_QPA_PLATFORM=wayland python tools/desktop_probe.py
