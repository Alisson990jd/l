#!/usr/bin/env bash
# Baixa os .proto OFICIAIS do seccheck do gVisor (mesma versão do seu runsc) e
# compila para third_party/gvisor_py, usado por `pearllab.collector --gvisor-socket`.
#
#   scripts/fetch_gvisor_protos.sh [ref]
#
# ref = tag/branch do repositório google/gvisor. Use a release do seu runsc:
#   runsc --version   ->  ex.: "runsc version release-20251110.0"  => ref=release-20251110.0
set -euo pipefail
REF="${1:-master}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/third_party/gvisor_src"
OUT="$ROOT/third_party/gvisor_py"
BASE="https://raw.githubusercontent.com/google/gvisor/${REF}/pkg/sentry/seccheck/points"
mkdir -p "$SRC/pkg/sentry/seccheck/points"
for f in common container sentry syscall; do
  echo "baixando $f.proto ($REF)"
  curl -fsSL "$BASE/$f.proto" -o "$SRC/pkg/sentry/seccheck/points/$f.proto"
done
rm -rf "$OUT"
"$ROOT/scripts/compile_gvisor_protos.sh" "$SRC" "$OUT"
echo "$REF" > "$OUT/GVISOR_REF"
cd "$ROOT" && python3 - "$OUT" <<'PY'
import sys
sys.path.insert(0, ".")
from pearllab.collector.gvisor_sink import GVisorDecoder
d = GVisorDecoder(sys.argv[1])
print(f"{len(d.types)} tipos de mensagem decodificáveis:")
for num, (name, cls) in sorted(d.types.items()):
    print(f"  {num:3d} {name:40s} -> {cls.DESCRIPTOR.full_name}")
PY
