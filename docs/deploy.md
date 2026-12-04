# Deploying to Raspberry Pi

The Pi is the **runtime machine**. All build steps happen on Mac first. See [update.md](update.md) for the build pipeline.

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

### 1. Install the systemd service (run on Pi)

```bash
cd ~/Mo
./scripts/deploy/install_momir_service.sh
```

This installs:
- `momir-netswitch.service` — reads GPIO14 switch at boot, selects WiFi mode, drives GPIO15 LED
- `momir.service` — Flask app, starts after network is up, auto-restarts on crash

### 2. nginx reverse proxy

nginx proxies port 80 → Flask port 8000. Config at `/etc/nginx/sites-available/momir`.

---

## Deploying Updates from Mac

Copy `config.example.sh` to `config.sh` and fill in your Pi username and path (it's gitignored):

```bash
cp config.example.sh config.sh
# edit config.sh: set PI_USER to your Pi username
```

Then deploy:

```bash
source config.sh && scripts/deploy/deploy_pi.sh
```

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
Use `--publish-library` for the first library deployment or an intentional
desktop-library replacement; it can delete Pi-side imports. Back up the Pi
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
  --exclude='Mo/momir_env' --exclude='Mo/.git' --exclude='Mo/frontend/node_modules' \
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
rsync -ani --delete --exclude /momir_env --exclude /.git --exclude /frontend/node_modules \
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
known-good version or restore a backup. Check the service and open `/v2`
afterward. Never use `--publish-library` as a routine rollback.

---

## Network Modes

The Pi supports two WiFi modes, selected by a physical GPIO14 switch at boot:

| Switch | Mode | LED (GPIO15) |
|---|---|---|
| Open | Hotspot (SSID: `MomirPrinter`) | Off |
| Closed → GND | Home WiFi (`momir-home` profile) | On |

### Manual network switch (run on Pi)

```bash
./scripts/deploy/switch_pi_network_mode.sh home
./scripts/deploy/switch_pi_network_mode.sh ap
```

The manual helper requires NetworkManager profiles `momir-home` and `momir-ap`.
The boot-time switch also recognizes the admin-managed profile described below.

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
`http://mo.local/v2/admin`. If the connection fails, the Pi falls back to its
hotspot. Switch back to hotspot mode before rebooting to change the settings.
The new admin-managed profile takes precedence over existing home profiles.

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

**Cause:** The Pi's WiFi chip enters power-save mode when traffic drops, causing the router to consider it disconnected.

**Fix:** A cron job on the Pi pings the router every minute to keep the radio awake:

```bash
# Check current cron (on Pi)
crontab -l

# Add keepalive if missing
(crontab -l 2>/dev/null; echo '* * * * * ping -c 1 192.168.1.1 > /dev/null 2>&1') | crontab -
```

In **hotspot mode** the Pi is the AP so its radio never sleeps — the ping simply fails silently and is harmless.