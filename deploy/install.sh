#!/usr/bin/env bash
set -euo pipefail

# Run from any directory. Keep application data alongside the checkout.
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
mkdir -p "$project_dir/data/collector" "$project_dir/data/history"
sudo chown 65532:65532 "$project_dir/data/history"

python3 - "$project_dir" <<'PY' | sudo tee /etc/systemd/system/diskwatch-collect.service > /dev/null
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
template = (root / "deploy/diskwatch-collect.service").read_text()
collector = str(root / "collector/collect.py").replace("%", "%%").replace("$", "$$")
print(template.replace("@COLLECTOR_PATH@", json.dumps(collector, ensure_ascii=False)), end="")
PY
sudo install -m 0644 "$project_dir/deploy/diskwatch-collect.timer" /etc/systemd/system/diskwatch-collect.timer
sudo systemctl daemon-reload
sudo systemctl enable --now diskwatch-collect.timer
sudo systemctl start diskwatch-collect.service
