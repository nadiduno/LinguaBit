#!/usr/bin/env bash
# Installs or updates the Telegram bot on an Ubuntu server (ADR-0011). Safe to run again.
# Usage: sudo bash setup.sh [git-ref]      (default: main)
# First run: put the .env in ~/linguabit.env before (it is moved, never copied around).
set -euo pipefail

REPO=https://github.com/nadiduno/LinguaBit.git
REF=${1:-main}
BASE=/opt/linguabit
APP=$BASE/app
DATA=/var/lib/linguabit
CACHE=/var/cache/linguabit
UV_VERSION=0.13.15
ENV_UPLOAD=$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)/linguabit.env

[ "$(id -u)" -eq 0 ] || { echo "Rode com sudo."; exit 1; }

apt-get update -q
apt-get install -yq git curl ca-certificates python3-venv unattended-upgrades

id linguabit >/dev/null 2>&1 ||
  useradd --system --home-dir "$BASE" --shell /usr/sbin/nologin linguabit
install -d -o linguabit -g linguabit -m 0755 "$BASE"
install -d -o linguabit -g linguabit -m 0700 "$DATA" "$CACHE"

# cd first: the service user cannot read the admin's home directory.
as_bot() { (cd "$BASE" && sudo -u linguabit -H env "HF_HOME=$CACHE" "$@"); }

[ -d "$APP/.git" ] || as_bot git clone -q "$REPO" "$APP"
as_bot git -C "$APP" fetch -q origin "$REF"
as_bot git -C "$APP" checkout -q --detach FETCH_HEAD

[ -x "$BASE/tools/bin/uv" ] || as_bot python3 -m venv "$BASE/tools"
as_bot "$BASE/tools/bin/pip" install -q "uv==$UV_VERSION"

if [ -f "$ENV_UPLOAD" ]; then
  install -o linguabit -g linguabit -m 0600 "$ENV_UPLOAD" "$APP/.env"
  rm -f "$ENV_UPLOAD"
fi
[ -f "$APP/.env" ] || { echo "Falta o .env: envie para $ENV_UPLOAD e rode de novo."; exit 1; }

as_bot "$BASE/tools/bin/uv" sync --project "$APP" --locked --no-dev --extra audio

# Download the transcription model now, so the first audio does not wait for it.
MODEL=$(sed -n 's/^WHISPER_MODEL=//p' "$APP/.env" | tr -d '\r ' | tail -n 1)
as_bot "$APP/.venv/bin/python" -c \
  'import sys; from faster_whisper import download_model; download_model(sys.argv[1])' \
  "${MODEL:-small}"

# Admin commands on the server's data: sudo linguabit-admin invite | costs
cat > /usr/local/bin/linguabit-admin <<'WRAPPER'
#!/bin/sh
cd /opt/linguabit/app || exit 1
exec sudo -u linguabit env LINGUABIT_DATA_DIR=/var/lib/linguabit .venv/bin/linguabit admin "$@"
WRAPPER
chmod 0755 /usr/local/bin/linguabit-admin

install -m 0644 "$APP/deploy/linguabit-bot.service" /etc/systemd/system/linguabit-bot.service
systemctl daemon-reload
systemctl enable -q linguabit-bot
systemctl restart linguabit-bot
sleep 8
if ! systemctl is-active -q linguabit-bot; then
  journalctl -u linguabit-bot -n 30 --no-pager
  echo "O bot não ligou: veja as linhas acima."
  exit 1
fi
journalctl -u linguabit-bot -n 10 --no-pager
echo "Bot ligado ($(as_bot git -C "$APP" rev-parse --short HEAD)). Convite: sudo linguabit-admin invite"
