# Funções comuns dos scripts do laboratório (source scripts/lib.sh).
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
PY="${PYTHON:-python3}"
LAB_TCP="${LAB_TCP:-127.0.0.1:7700}"
LAB_HTTP="${LAB_HTTP:-127.0.0.1:8080}"
OUT_DIR="${OUT_DIR:-$ROOT/runs}"
LOG_DIR="${LOG_DIR:-$OUT_DIR/logs}"
PIDS=()
mkdir -p "$OUT_DIR" "$LOG_DIR"

http_url() { echo "http://${LAB_HTTP/0.0.0.0/127.0.0.1}"; }

cleanup() { for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT

wait_http() { for _ in $(seq 1 50); do curl -sf "$(http_url)/api/health" >/dev/null && return 0; sleep 0.2; done; echo "coletor não respondeu" >&2; return 1; }

start_collector() { # args extras repassados
  "$PY" -m pearllab.collector --tcp "$LAB_TCP" --http "$LAB_HTTP" --out-dir "$OUT_DIR" "$@" \
     >"$LOG_DIR/collector.log" 2>&1 &
  PIDS+=($!); wait_http
  echo "[lab] coletor pronto: painel $(http_url)/"
}

start_pool() { # host
  "$PY" -m pearllab.pool.server --profile "$ROOT/config/pearl_profile.json" --host "${1:-127.0.0.1}" \
     >"$LOG_DIR/pool.log" 2>&1 &
  PIDS+=($!); sleep 1
  echo "[lab] pool falso pronto"
}

run_start() { curl -sf -XPOST "$(http_url)/api/run/start?run_id=$1" >/dev/null; echo "[lab] run $1 iniciado"; }
run_stop()  { sleep "${SETTLE_S:-2}"; curl -sf -XPOST "$(http_url)/api/run/stop"; echo; }
