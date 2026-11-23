#!/usr/bin/env bash
# Execução REAL no gVisor: coletor no host recebe o remote sink do runsc; o
# simulador e o pool falso rodam DENTRO do sandbox (container com runtime runsc).
#
# Pré-requisitos (ver docs/GVISOR_SETUP.md):
#   1. scripts/fetch_gvisor_protos.sh <release do seu runsc>
#   2. runtime docker "runsc-pearllab" com --pod-init-config=config/pod_init.json
#      (endpoint = $GVISOR_SOCK) e, opcionalmente, --strace --debug-log=$RUNSC_LOG_DIR/
#   3. docker build -t pearllab-sim -f docker/Dockerfile.simulator .
#
# Uso: scripts/run_gvisor.sh [suite] [intensidade]
#   GPU=1       -> passa --gpus all (requer runsc com --nvproxy)
#   CHAOS="--drop-rate 0.01 --outage-at 20000"  -> insere o proxy de falhas entre runsc e coletor
set -euo pipefail
LAB_TCP="${LAB_TCP:-0.0.0.0:7700}"; LAB_HTTP="${LAB_HTTP:-0.0.0.0:8080}"
source "$(dirname "$0")/lib.sh"
SCEN="${1:-all}"; INT="${2:-1.0}"
RUN_ID="${RUN_ID:-gvisor-$(date +%Y%m%d-%H%M%S)}"
RUNTIME="${RUNTIME:-runsc-pearllab}"
IMAGE="${IMAGE:-pearllab-sim}"
GVISOR_SOCK="${GVISOR_SOCK:-/run/pearllab/gvisor.sock}"
GVISOR_PROTOS="${GVISOR_PROTOS:-$ROOT/third_party/gvisor_py}"
RUNSC_LOG_DIR="${RUNSC_LOG_DIR:-/var/log/runsc-pearllab}"
HOST_IP="${HOST_IP:-$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || echo 172.17.0.1)}"

[ -d "$GVISOR_PROTOS/pkg" ] || { echo "rode scripts/fetch_gvisor_protos.sh primeiro" >&2; exit 1; }
mkdir -p "$(dirname "$GVISOR_SOCK")"
COLLECTOR_SOCK="$GVISOR_SOCK"
if [ -n "${CHAOS:-}" ]; then
  COLLECTOR_SOCK="${GVISOR_SOCK%.sock}.collector.sock"
fi
start_collector --gvisor-socket "$COLLECTOR_SOCK" --gvisor-protos "$GVISOR_PROTOS"
if [ -n "${CHAOS:-}" ]; then
  # shellcheck disable=SC2086
  "$PY" -m pearllab.tools.sink_chaos_proxy --listen "$GVISOR_SOCK" --upstream "$COLLECTOR_SOCK" $CHAOS \
     >"$LOG_DIR/chaos.log" 2>&1 & PIDS+=($!); sleep 0.5
fi
run_start "$RUN_ID"
mkdir -p "$OUT_DIR/$RUN_ID/journal"
GPU_ARGS=(); [ "${GPU:-0}" = "1" ] && GPU_ARGS=(--gpus all -e NVIDIA_DRIVER_CAPABILITIES=compute,utility)
T0=$(date +%s)
docker run --rm --runtime="$RUNTIME" "${GPU_ARGS[@]}" \
  -v "$OUT_DIR/$RUN_ID/journal:/journal" \
  -e PEARLLAB_COLLECTOR="$HOST_IP:${LAB_TCP##*:}" \
  -e PEARLLAB_CONTROL_URL="http://$HOST_IP:${LAB_HTTP##*:}" \
  -e PEARLLAB_RUN_ID="$RUN_ID" \
  "$IMAGE" --scenarios "$SCEN" --intensity "$INT" --allow-private --journal-dir /journal \
  ${SIM_EXTRA:-}
SETTLE_S=4 run_stop
# coluna "Interceptado": log de debug do runsc (--strace), se habilitado
LOG=$(find "$RUNSC_LOG_DIR" -name '*boot*' -newermt "@$T0" 2>/dev/null | head -1 || true)
ARGS=(--run-dir "$OUT_DIR/$RUN_ID" --journal-dir "$OUT_DIR/$RUN_ID/journal")
[ -n "$LOG" ] && ARGS+=(--runsc-log "$LOG") && echo "[lab] usando log do runsc: $LOG"
"$PY" -m pearllab.collector.report "${ARGS[@]}" >/dev/null
echo "[lab] relatório (ao vivo):  $OUT_DIR/$RUN_ID/report.md"
echo "[lab] relatório (journal + runsc log): $OUT_DIR/$RUN_ID/report.offline.md"
