#!/usr/bin/env bash
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo 'Ejecuta con sudo solo si decides instalar el servicio del sistema.' >&2
  exit 1
fi
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
getent passwd immune-local >/dev/null || useradd --system --home-dir /var/lib/immune-local --shell /usr/sbin/nologin immune-local
install -d -m 0755 /opt/immune-local /opt/immune-local/immune_local
install -m 0644 "$project_dir/immune.py" /opt/immune-local/immune.py
for source_file in "$project_dir"/immune_local/*.py; do
  install -m 0644 "$source_file" /opt/immune-local/immune_local/
done
install -d -o immune-local -g immune-local -m 0700 /var/lib/immune-local
install -m 0644 "$project_dir/deploy/immune-local.service" /etc/systemd/system/immune-local.service
systemctl daemon-reload
systemctl enable --now immune-local.service
systemctl --no-pager --full status immune-local.service
