#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WIFI_SUDOERS="$(mktemp)"
trap 'rm -f "$WIFI_SUDOERS"' EXIT

sudo install -d -o root -g root -m 755 /usr/local/libexec
sudo install -o root -g root -m 755 "$SCRIPT_DIR/mo-wifi-setup.py" /usr/local/libexec/mo-wifi-setup
printf '%s ALL=(root) NOPASSWD: /usr/local/libexec/mo-wifi-setup ""\n' "$USER" > "$WIFI_SUDOERS"
sudo visudo -c -f "$WIFI_SUDOERS"
sudo install -o root -g root -m 440 "$WIFI_SUDOERS" /etc/sudoers.d/mo-wifi-setup
