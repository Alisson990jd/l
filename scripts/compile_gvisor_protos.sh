#!/usr/bin/env bash
# Compila protos no layout pkg/sentry/seccheck/points/*.proto para Python.
#   scripts/compile_gvisor_protos.sh <dir_com_pkg/> <dir_saida>
set -euo pipefail
SRC="${1:?dir de origem (contém pkg/sentry/seccheck/points)}"
OUT="${2:?dir de saída}"
mkdir -p "$OUT"
python3 -m grpc_tools.protoc -I"$SRC" --python_out="$OUT" "$SRC"/pkg/sentry/seccheck/points/*.proto
for d in "$OUT/pkg" "$OUT/pkg/sentry" "$OUT/pkg/sentry/seccheck" "$OUT/pkg/sentry/seccheck/points"; do
  touch "$d/__init__.py"
done
echo "protos compilados em $OUT"
