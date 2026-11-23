#!/usr/bin/env bash
# Teste 12: nativo x gVisor.  scripts/compare.sh runs/<native>/ runs/<gvisor>/
set -euo pipefail
source "$(dirname "$0")/lib.sh"
"$PY" -m pearllab.tools.compare_runs "$1/report.json" "$2/report.json" -o "$2/compare_vs_$(basename "$1").md"
