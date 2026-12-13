#!/usr/bin/env bash
set -euo pipefail
if [[ "$(uname -m)" != "x86_64" ]]; then
  echo 'Этот установщик закреплён для WSL x86_64. Для ARM используйте официальную инструкцию k6.' >&2
  exit 1
fi
temporary_dir="$(mktemp -d)"
trap 'rm -rf -- "$temporary_dir"' EXIT
curl -fL --retry 2 \
  https://github.com/grafana/k6/releases/download/v2.4.0/k6-v2.4.0-linux-amd64.tar.gz \
  -o "$temporary_dir/k6.tar.gz"
echo '5a5ecf23529ccf93135bc7e5b0c1cd5126ecf5f2672e22eed1556a0ab74abb87  k6.tar.gz' > "$temporary_dir/checksum.txt"
(cd "$temporary_dir" && sha256sum -c checksum.txt)
tar -xzf "$temporary_dir/k6.tar.gz" -C "$temporary_dir"
mkdir -p "$HOME/.local/bin"
install -m 755 "$temporary_dir/k6-v2.4.0-linux-amd64/k6" "$HOME/.local/bin/k6"
"$HOME/.local/bin/k6" version
echo 'Для текущего терминала выполните: export PATH="$HOME/.local/bin:$PATH"'
