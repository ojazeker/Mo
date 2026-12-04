#!/usr/bin/env bash
set -euo pipefail

# Deploy MomirPrinter from macOS/Linux host to a Raspberry Pi over SSH.
# Tries multiple targets so the same command works in home-WiFi and AP mode.

PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PI_USER="${PI_USER:-$(id -un)}"
PI_TARGETS=(
  "mo.local"
  "10.42.0.1"
  "192.168.4.1"
)
PI_DEST="${PI_DEST:-~/Mo}"
SERVICE_NAME="${SERVICE_NAME:-momir}"
SSH_OPTS=(
  -o BatchMode=yes
  -o ConnectTimeout=4
  -o StrictHostKeyChecking=accept-new
)

EXCLUDES=(
  --exclude momir_env
  --exclude node_modules
  --exclude /images
  --exclude /cards_json
  --exclude /data
  --exclude raw_cards
  --exclude AtomicCards.json
  --exclude .git
  --exclude .DS_Store
)

# When the Pi runs its own set imports, its library is the source of truth:
# deploy with --protect-library so rsync --delete can't wipe Pi-side additions.
PROTECT_LIBRARY=0

usage() {
  cat <<'EOF'
Usage: scripts/deploy_pi.sh [--target <host>] [--dry-run] [--protect-library]

Environment overrides:
  PI_USER=<user>           Default: pi
  PI_DEST=<remote_path>    Default: ~/MomirPrinter
  SERVICE_NAME=<name>      Default: momir

Examples:
  scripts/deploy_pi.sh
  PI_USER=pi scripts/deploy_pi.sh --target momirpi.local
  scripts/deploy_pi.sh --dry-run
EOF
}

DRY_RUN=0
FORCED_TARGET=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      FORCED_TARGET="${2:-}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --protect-library)
      PROTECT_LIBRARY=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

pick_target() {
  local target rc
  TARGET=""
  AUTH_FAILED_TARGET=""

  if [[ -n "$FORCED_TARGET" ]]; then
    TARGET="$FORCED_TARGET"
    return 0
  fi

  for target in "${PI_TARGETS[@]}"; do
    if ssh "${SSH_OPTS[@]}" "${PI_USER}@${target}" "echo ok" >/dev/null 2>&1; then
      TARGET="$target"
      return 0
    fi
    rc=$?
    # ssh exits 255 on connection/auth errors. Distinguish "host reachable but
    # auth refused" (255 + TCP port open) from "host unreachable" so we can give
    # an accurate message instead of blaming the network.
    if [[ "$rc" -eq 255 ]] && nc -z -G 2 "$target" 22 >/dev/null 2>&1; then
      AUTH_FAILED_TARGET="$target"
    fi
  done

  return 1
}

pick_target || true
if [[ -z "$TARGET" ]]; then
  if [[ -n "${AUTH_FAILED_TARGET:-}" ]]; then
    echo "Reached ${AUTH_FAILED_TARGET} but SSH auth failed for user '${PI_USER}'." >&2
    echo "Fix: set the right user/key, e.g. PI_USER=<user> scripts/deploy/deploy_pi.sh" >&2
    echo "Or copy your key first: ssh-copy-id ${PI_USER}@${AUTH_FAILED_TARGET}" >&2
  else
    echo "Could not reach Pi via any target: ${PI_TARGETS[*]}" >&2
    echo "Connect your Mac to the right network and retry." >&2
  fi
  exit 2
fi

echo "Deploy target: ${PI_USER}@${TARGET}:${PI_DEST}"

RSYNC_FLAGS=(-av --delete)
if [[ "$PROTECT_LIBRARY" -eq 1 ]]; then
  EXCLUDES+=(--exclude /images_dithered --exclude /app/data --exclude /deck_lists)
  echo "Library protected: images_dithered/, app/data/ and deck_lists/ untouched on Pi"
fi
if [[ "$DRY_RUN" -eq 1 ]]; then
  RSYNC_FLAGS+=(--dry-run)
  echo "Running in dry-run mode"
fi

rsync "${RSYNC_FLAGS[@]}" \
  "${EXCLUDES[@]}" \
  "$PROJECT_ROOT/" "${PI_USER}@${TARGET}:${PI_DEST}/"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "Dry-run complete"
  exit 0
fi

# Restart service if present, otherwise print manual run command.
if ssh "${PI_USER}@${TARGET}" "systemctl list-unit-files | grep -q '^${SERVICE_NAME}.service'"; then
  ssh "${PI_USER}@${TARGET}" "sudo systemctl restart ${SERVICE_NAME} && sudo systemctl --no-pager --full status ${SERVICE_NAME} | sed -n '1,15p'"
else
  echo "Service '${SERVICE_NAME}' not installed on Pi yet."
  echo "Install it with scripts/install_momir_service.sh on the Pi, or run Flask manually."
fi

echo "Deploy complete."
echo "Try: http://${TARGET}:8000"
