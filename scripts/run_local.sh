#!/usr/bin/env bash
# Execução NATIVA (linha de base): simulador sob o monitor de referência strace.
#   scripts/run_local.sh [suite|cenários] [intensidade]
# Saída: runs/<run_id>/report.md|json  (+ painel em http://127.0.0.1:8080 enquanto roda)
set -euo pipefail
source "$(dirname "$0")/lib.sh"
SCEN="${1:-all}"; INT="${2:-1.0}"
RUN_ID="${RUN_ID:-native-$(date +%Y%m%d-%H%M%S)}"
command -v strace >/dev/null || { echo "strace é necessário para o modo nativo" >&2; exit 1; }
start_collector
start_pool 127.0.0.1
run_start "$RUN_ID"
"$PY" -m pearllab.monitors.strace_bridge --collector "$LAB_TCP" --run-id "$RUN_ID" -- \
  "$PY" -m pearllab.simulator --collector "$LAB_TCP" --run-id "$RUN_ID" --scenarios "$SCEN" \
  --intensity "$INT" --control-url "$(http_url)" --journal-dir "$OUT_DIR/$RUN_ID/journal"
run_stop
echo "[lab] relatório: $OUT_DIR/$RUN_ID/report.md"
