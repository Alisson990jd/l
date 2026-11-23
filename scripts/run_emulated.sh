#!/usr/bin/env bash
# Valida o caminho do remote sink do gVisor SEM runsc: emulador de wire + protos stub.
#   scripts/run_emulated.sh [pod_init.json] [suite] [intensidade] [-- flags de falha do emulador]
# Ex.: scripts/run_emulated.sh config/pod_init.json adversarial 0.3 -- --drop-rate 0.05 --reorder 8
set -euo pipefail
source "$(dirname "$0")/lib.sh"
CFG="${1:-$ROOT/config/pod_init.json}"; SCEN="${2:-all}"; INT="${3:-0.5}"
shift $(( $# < 3 ? $# : 3 )); [ "${1:-}" = "--" ] && shift
RUN_ID="${RUN_ID:-emulated-$(date +%Y%m%d-%H%M%S)}"
STUB_PY="$OUT_DIR/.gvisor_stub_py"
"$ROOT/scripts/compile_gvisor_protos.sh" "$ROOT/tests/fixtures/gvisor_stub" "$STUB_PY" >/dev/null
SOCK="$OUT_DIR/gvisor-emu.sock"
start_collector --gvisor-socket "$SOCK" --gvisor-protos "$STUB_PY"
start_pool 127.0.0.1
run_start "$RUN_ID"
"$PY" -m pearllab.tools.gvisor_emulator --socket "$SOCK" --protos "$STUB_PY" --pod-config "$CFG" "$@" -- \
  "$PY" -m pearllab.simulator --collector "$LAB_TCP" --run-id "$RUN_ID" --scenarios "$SCEN" \
  --intensity "$INT" --control-url "$(http_url)" --journal-dir "$OUT_DIR/$RUN_ID/journal"
run_stop
echo "[lab] relatório: $OUT_DIR/$RUN_ID/report.md"
