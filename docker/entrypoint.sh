#!/bin/sh
# Sobe o pool falso em loopback dentro do sandbox e executa o simulador.
set -e
python -m pearllab.pool.server --profile /opt/pearllab/config/pearl_profile.json --host 127.0.0.1 >/tmp/pool.log 2>&1 &
POOL=$!
sleep 1
python -m pearllab.simulator --workdir /tmp/pearllab "$@"
RC=$?
kill $POOL 2>/dev/null || true
exit $RC
