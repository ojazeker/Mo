# Deploying to Raspberry Pi

The Pi serves Mo and runs incremental set imports, including downloading and
dithering images. Vue builds and full-library rebuilds stay on the desktop.
See [update.md](update.md) for both library workflows.

## Pi Details

| Item | Value |
|---|---|
| SSH hostname | `mo.local` |
| App URL | `http://mo.local` (via nginx on port 80) |
| User | `<your-pi-user>` |
| Flask service | `momir` (systemd) |
| Printer | `/dev/usb/lp0` |

---

## One-time Pi Setup

### 1. Clone and install Python dependencies (run on Pi)

Start with home Wi-Fi and SSH configured in Pi Imager; see [setup.md](setup.md).
Log in as the account that will run Mo, not as root:

```bash
ssh <your-pi-user>@mo.local
git clone https://github.com/ojazeker/Mo.git ~/Mo
cd ~/Mo
python3 -m venv momir_env
./momir_env/bin/python3 -m pip install -r requirements.txt
```

Install `git` and `python3-venv` with the OS package manager first if missing.
The network setup requires NetworkManager (`nmcli`) and Raspberry Pi's
`pinctrl`. Built Vue assets are included in Git; the Pi does not need Node.
An empty library can be populated through Admin after setup.

### 2. Install services (run on Pi as your normal account)

Wire the switch and LED as described in [hardware.md](hardware.md). Then:

```bash
cd ~/Mo
./scripts/deploy/install_momir_service.sh
```

This installs:
- `momir-netswitch.service` — reads GPIO14 switch at boot, selects WiFi mode, drives GPIO15 LED
- `momir.service` — Flask app, starts after network is up, auto-restarts on crash
- The restricted Wi-Fi setup helper and nginx reverse proxy

The installer prompts for a hotspot password and disables UART on GPIO14/15.
Set the physical switch to home Wi-Fi and reboot after installation. The
installer creates the hotspot profile, but **does not create your home Wi-Fi
profile**; that must come from Pi Imager, Admin Wi-Fi setup, or `nmtui`.

### 3. Set the admin password (run on Pi)

```bash
cd ~/Mo
./momir_env/bin/python3 -m app.importer.cli set-admin-password
```

Enter a private password twice, then open `http://mo.local/admin`.
Run the command from `~/Mo`, not your home directory; otherwise Python cannot
find the `app` module. Home Wi-Fi with internet is required to download sets.
Browsing and printing already-imported cards work offline.

nginx proxies port 80 to Flask port 8000. Its config is at
`/etc/nginx/sites-available/momir`. The Vue app is served at `/`, Admin at
`/admin`; old `/v2` URLs redirect.

---

## Deploying Updates from Mac

Copy `config.example.sh` to `config.sh` and fill in your Pi username and path (it's gitignored):

```bash
cp config.example.sh config.sh
# edit config.sh: set PI_USER to your Pi username
```

Then deploy:

```bash
npm ci --prefix frontend  # first time, or after frontend dependencies change
source config.sh && scripts/deploy/deploy_pi.sh
```

SSH key authentication must already work for the configured Pi user; the
deployment script checks connections non-interactively. The Pi account also
needs permission to restart the `momir` service with sudo. For a different
address, use `--target <hostname-or-IP>`.

What it does:
1. Builds the Vue frontend locally, then rsyncs the app to the Pi over SSH.
2. Preserves Pi-side library files, runtime data, and configuration by default.
3. Restarts the `momir` systemd service after a successful transfer.

Do not deploy while an import is running. A restart interrupts it; see
[import recovery](v2-importer.md#state-and-observability).

### Options

```bash
source config.sh && scripts/deploy/deploy_pi.sh --dry-run      # preview only
source config.sh && scripts/deploy/deploy_pi.sh --target mo.local
source config.sh && scripts/deploy/deploy_pi.sh --publish-library  # intentional full library replacement
```

The script auto-tries multiple targets: `mo.local`, `10.42.0.1`, `192.168.4.1`.
Use `--publish-library` when seeding from a desktop-built library or making an
intentional desktop-library replacement; it can delete Pi-side imports. A
fresh Pi populated entirely through Admin does not need this option. Back up the Pi
first. `--protect-library` remains available for compatibility and is now
the default. The `data/`, `config.sh`, and `instance/` paths are always
excluded. `--dry-run` skips the frontend build and previews the current files.

You can set up a shell alias for convenience:
```bash
alias deploy-momir='bash /path/to/Mo/scripts/deploy/deploy_pi.sh'
```

---

## Backup, restore and recovery

Back up to a separate device regularly. The archive contains the library,
saved decklists, import state, admin password hash and session key; keep it
private and encrypted when stored elsewhere. It excludes the Python
environment, Git history and Node dependencies. Wi-Fi profiles and system
service configuration live outside `~/Mo` and must be backed up separately.

On the Pi, wait for imports to finish and ensure no CLI import is running.
Check available disk space (`df -h`), then stop the service and create an
archive outside the project:

```bash
sudo systemctl stop momir
umask 077
tar -czpf "$HOME/mo-backup-$(date +%Y%m%d-%H%M%S).tar.gz" \
  --exclude='Mo/momir_env' --exclude='Mo/.git' --exclude='Mo/node_modules' \
  --exclude='Mo/frontend/node_modules' \
  -C "$HOME" Mo
sudo systemctl start momir
```

If archiving fails, start the service manually and correct the error before
relying on the backup. Verify the archive with `tar -tzf <backup-file> > /dev/null`
and copy it off the Pi. NetworkManager profiles may contain Wi-Fi passwords;
back them up securely as root, or reconfigure Wi-Fi after a restore.

To restore, use an archive you verified, ensure the Pi has enough free space,
and extract it into a **new** temporary directory. The following preview shows
the files that will be replaced or deleted before restoring to `~/Mo`:

```bash
mkdir "$HOME/mo-restore"
tar -xzpf /path/to/verified-backup.tar.gz -C "$HOME/mo-restore"
sudo systemctl stop momir
rsync -ani --delete --exclude /momir_env --exclude /.git --exclude /node_modules --exclude /frontend/node_modules \
  "$HOME/mo-restore/Mo/" "$HOME/Mo/"
```

If the preview is correct, repeat the `rsync` command with `-ai` instead of
`-ani`, then run `sudo systemctl start momir`. This intentionally replaces
the current app, library and runtime state with the backup and deletes newer
files in those paths; it does not restore system services or Wi-Fi profiles.
Reinstall dependencies or services separately if restoring onto a new Pi.

For a failed deployment, the script returns an error and does not restart the
service after a failed transfer. Delayed rsync updates reduce partial changes,
but a deployment is **not atomic**: some app files may already have changed.
Retry the deploy from the same source; if it still fails, deploy a verified
known-good version or restore a backup. Check the service and open `/`
afterward. Never use `--publish-library` as a routine rollback.

---

## Network Modes

The Pi supports two WiFi modes, selected by a physical GPIO14 switch at boot:

| Switch | Mode | LED (GPIO15) |
|---|---|---|
| Open | Hotspot (SSID: `MomirPrinter`) | Off |
| Closed → GND | Home WiFi (`momir-home` profile) | On |

Home mode uses the Admin-managed `mo-admin-home` profile if present, otherwise
the first saved Wi-Fi profile other than `momir-ap`. If no profile exists or
activation fails, it falls back to hotspot mode with the LED off. Changing the
physical switch takes effect on the next boot, not immediately.

### Manual network switch (run on Pi)

```bash
./scripts/deploy/switch_pi_network_mode.sh home
./scripts/deploy/switch_pi_network_mode.sh ap
```

The manual helper requires NetworkManager profiles `momir-home` and `momir-ap`.
The boot-time switch also recognizes the admin-managed profile described below.
To activate that profile manually, use
`HOME_CONN=mo-admin-home ./scripts/deploy/switch_pi_network_mode.sh home`.
Activating another network will disconnect a hotspot SSH session.

### Setting up a home network in Mo Admin

After deploying to an existing Pi, install the restricted Wi-Fi setup helper:

```bash
cd ~/Mo
bash scripts/deploy/install_wifi_setup.sh
```

The full service installer also installs it. In hotspot mode, connect to
`MomirPrinter`, open Mo Admin, log in,
and use **Wi-Fi setup** to scan or enter the network name manually. Scanning
can interrupt the hotspot on some adapters. WPA/WPA2 personal and open
networks are supported; enterprise and WPA3-only networks are not.

The admin page uses HTTP: Wi-Fi passwords can be intercepted by others on the
network. Only use this setup on a trusted network. The password is saved in a
root-only NetworkManager profile, not passed on the command line.

Saving does not switch networks or verify the password. Set the physical switch
to home Wi-Fi and reboot; then reconnect your device to that network and open
`http://mo.local/admin`. If the connection fails, the Pi falls back to its
hotspot. Switch back to hotspot mode before rebooting to change the settings.
The new admin-managed profile takes precedence over existing home profiles.

### Headless recovery when home Wi-Fi is missing

Boot with the switch in hotspot mode. Connect your computer to `MomirPrinter`
(temporarily losing normal Wi-Fi internet), then use `http://10.42.0.1/admin`
or SSH to `<your-pi-user>@10.42.0.1`. Some installations use `192.168.4.1`
instead.

If Admin setup is unavailable, run `sudo nmtui` over SSH, choose **Edit a
connection**, and create or edit a Wi-Fi profile named `momir-home`. Enter the
SSID, personal WPA security and password, save, and quit **without activating**
it. Set the switch to home Wi-Fi and reboot, then reconnect your computer to
home Wi-Fi and open `http://mo.local`.

Avoid `nmcli device wifi connect --ask` over hotspot SSH: it can disconnect the
hotspot before prompting for credentials. If SSH reports a changed host key,
verify the Pi's host-key fingerprint through a trusted channel before updating
`known_hosts`; do not disable host-key checking.

### Auto switch at boot

`momir-netswitch.service` calls `app/netswitch.py` on boot.
GPIO wiring:
- GPIO14 (pin 8) → switch middle; other leg → GND
- GPIO15 (pin 10) → LED anode via 330Ω → GND

---

## Service Management (on Pi)

```bash
sudo systemctl status momir
sudo systemctl restart momir
sudo systemctl stop momir
journalctl -u momir -f       # live logs
```

---

## Troubleshooting

### Pi becomes unreachable after idle (WiFi power management)

**Symptom:** App works fine during active use but stops responding after sitting idle for a while. SSH also times out.

**Possible cause:** Wi-Fi power saving. Also check power, signal strength, the
saved home profile, and `journalctl -u momir-netswitch -b --no-pager` before
assuming this is the cause.

**Workaround:** A periodic ping to your actual router address may help. Replace
`<router-IP>` below with the gateway shown by `ip route`:

```bash
# Check current cron (on Pi)
crontab -l

# Add keepalive if missing
(crontab -l 2>/dev/null; echo '* * * * * ping -c 1 <router-IP> > /dev/null 2>&1') | crontab -
```

This does not repair missing Wi-Fi credentials or a misread physical switch.