#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
for script in native/*/PKGBUILD build.sh ci/*.sh profile/profiledef.sh packages/ood-*/{PKGBUILD,install.sh} packages/ood-windows/ood-wininit; do
    bash -n -- "$script"
done
for script in packages/ood-*/*.js tests/*.js; do
    node --check --input-type=module < "$script"
done
python3 -B - <<'PY'
import json
from pathlib import Path
import xml.etree.ElementTree as ET

for source in [*Path("tests").glob("*.py"), *Path("packages").glob("ood-*/ood-*")]:
    if source.is_file() and source.read_bytes().startswith(b"#!/usr/bin/env bash"):
        continue
    if source.suffix in ("", ".py"):
        compile(source.read_bytes(), str(source), "exec")
for metadata in Path("packages").rglob("*.json"):
    json.loads(metadata.read_text())
for extension in ("*.xml", "*.svg"):
    for xml in Path("packages").rglob(extension):
        ET.parse(xml)
PY
python3 -B -m unittest discover -s tests -v
