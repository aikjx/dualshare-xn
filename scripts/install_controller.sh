#!/bin/bash
# Conservative installation helper; NO formatting; NO firmware flashing.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ACTION="$1"
if [[ -z "$ACTION" ]]; then ACTION="check"; fi
if [[ "$ACTION" == "check" ]]; then
  echo "DualShare XN dry-run. Use 'sudo bash scripts/install_controller.sh apply' to copy files."
  echo "Will create a dedicated user, copy source, create venv, copy template service."
  echo "Does not modify fstab, USB disk, radio settings or any credentials."
  exit 0
fi
[[ "$ACTION" == "apply" ]] || { echo "usage: install_controller.sh check|apply" >&2; exit 2; }
[[ $EUID -eq 0 ]] || { echo "run via sudo" >&2; exit 2; }
id -u dualshare >/dev/null 2>&1 || useradd --system --home /nonexistent --shell /usr/sbin/nologin --user-group dualshare
install -d -m 0755 /opt/dualshare /mnt/dualshare
install -d -m 0700 -o dualshare -g dualshare /etc/dualshare
cp -a "$ROOT/src/dualshare" /opt/dualshare/
cp "$ROOT/requirements.txt" /opt/dualshare/
python3 -m venv /opt/dualshare/venv
/opt/dualshare/venv/bin/pip install --disable-pip-version-check 'pyserial==3.5'
install -m 0644 "$ROOT/configs/dualshare.service" /etc/systemd/system/dualshare.service
if [[ ! -e /var/log/dualshare-audit.jsonl ]]; then install -m 0600 -o dualshare -g dualshare /dev/null /var/log/dualshare-audit.jsonl; fi
systemctl daemon-reload
printf '\nInstalled file service. NOT STARTED.\n'
printf 'NEXT: mount test U disk by UUID to /mnt/dualshare, generate provisioning keys,\n'
printf 'copy server.json to /etc/dualshare/server.json, check serial ports, then\n'
printf 'sudo systemctl enable --now dualshare.\n'
