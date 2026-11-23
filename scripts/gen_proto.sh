#!/usr/bin/env bash
# Gera pearllab/proto/events_pb2.py a partir de proto/events.proto.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m grpc_tools.protoc -Iproto --python_out=pearllab/proto proto/events.proto
echo "ok: pearllab/proto/events_pb2.py"
