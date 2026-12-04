#!/usr/bin/python3
"""Save one NetworkManager Wi-Fi profile; input is JSON on stdin."""

import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

PROFILE = Path('/etc/NetworkManager/system-connections/mo-admin-home.nmconnection')
PROFILE_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, 'https://mo.local/admin/home-wifi'))


def keyfile_value(value):
    value = value.replace('\\', '\\\\')
    return '\\s' * (len(value) - len(value.lstrip(' '))) + value.lstrip(' ')


def save_profile(data):
    ssid = data.get('ssid')
    password = data.get('password')
    security = data.get('security')
    if not isinstance(ssid, str) or not ssid or len(ssid.encode('utf-8')) > 32 or any(ord(c) < 32 or ord(c) == 127 for c in ssid):
        raise ValueError('Network name must be 1–32 bytes and contain no control characters.')
    if security not in ('open', 'wpa-psk') or not isinstance(password, str):
        raise ValueError('Invalid Wi-Fi security settings.')
    if security == 'open' and password:
        raise ValueError('An open network must not have a password.')
    if security == 'wpa-psk' and not (
        8 <= len(password) <= 63 and all(32 <= ord(c) <= 126 for c in password)
        or re.fullmatch(r'[0-9a-fA-F]{64}', password)
    ):
        raise ValueError('Wi-Fi password must be 8–63 ASCII characters or 64 hexadecimal digits.')

    content = (
        '[connection]\n'
        f'id=mo-admin-home\nuuid={PROFILE_UUID}\ntype=wifi\ninterface-name=wlan0\nautoconnect=false\n'
        '[wifi]\nmode=infrastructure\nhidden=true\n'
        f"ssid={';'.join(str(byte) for byte in ssid.encode('utf-8'))};\n"
    )
    if security == 'wpa-psk':
        content += f'[wifi-security]\nkey-mgmt=wpa-psk\npsk={keyfile_value(password)}\n'
    content += '[ipv4]\nmethod=auto\n[ipv6]\nmethod=auto\n'

    previous = PROFILE.read_bytes() if PROFILE.exists() else None
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=PROFILE.parent, prefix='.mo-wifi-', delete=False) as temp:
            temp_name = temp.name
            os.fchmod(temp.fileno(), 0o600)
            temp.write(content)
        os.replace(temp_name, PROFILE)
        temp_name = None
        result = subprocess.run(['/usr/bin/nmcli', 'connection', 'load', str(PROFILE)], capture_output=True, timeout=15)
        if result.returncode:
            raise RuntimeError('NetworkManager could not load the Wi-Fi profile.')
    except (OSError, subprocess.SubprocessError, RuntimeError):
        if previous is None:
            PROFILE.unlink(missing_ok=True)
        else:
            PROFILE.write_bytes(previous)
            PROFILE.chmod(0o600)
        raise
    finally:
        if temp_name is not None:
            Path(temp_name).unlink(missing_ok=True)


def main():
    try:
        data = json.loads(sys.stdin.read(4096))
        if not isinstance(data, dict):
            raise ValueError('Invalid Wi-Fi settings.')
        save_profile(data)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, subprocess.SubprocessError, RuntimeError):
        print('Could not save the Wi-Fi profile. Check the Pi NetworkManager setup.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
