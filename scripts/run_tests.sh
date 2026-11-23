#!/usr/bin/env bash
# Bateria automatizada: unitários + ponta a ponta (nativo e gVisor emulado).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pytest -q tests "$@"
