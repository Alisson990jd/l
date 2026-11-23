"""Detection Collector — CLI.

    python -m pearllab.collector --tcp 0.0.0.0:7700 --http 0.0.0.0:8080 \
        --gvisor-socket /run/pearllab/gvisor.sock --gvisor-protos third_party/gvisor_py
"""
from __future__ import annotations

import argparse
import os
import signal
import sys
import threading

from pearllab.collector.server import Collector, LabTCPHandler, ThreadingTCP, make_http
from pearllab.common.telemetry import parse_endpoint
from pearllab.stubs_path import PROJECT_ROOT


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tcp", default="127.0.0.1:7700", help="ingestão TCP do laboratório")
    ap.add_argument("--http", default="127.0.0.1:8080", help="painel e API")
    ap.add_argument("--gvisor-socket", help="caminho do socket SEQPACKET do remote sink do gVisor")
    ap.add_argument("--gvisor-protos", default=os.path.join(PROJECT_ROOT, "third_party", "gvisor_py"))
    ap.add_argument("--gvisor-arch", default=None, help="x86_64 | aarch64 (números de syscall crua)")
    ap.add_argument("--gvisor-dropped-mode", choices=["cumulative", "delta"], default="cumulative")
    ap.add_argument("--out-dir", default=os.path.join(PROJECT_ROOT, "runs"))
    ap.add_argument("--run-id", help="iniciar já com este run_id")
    ap.add_argument("--late-ms", type=int, default=2000, help="limiar de evento atrasado")
    a = ap.parse_args()

    th, tp = parse_endpoint(a.tcp)
    hh, hp = parse_endpoint(a.http)
    col = Collector(a.out_dir, internal_ports={tp, hp}, late_ms=a.late_ms)
    if a.run_id:
        col.start_run(a.run_id)

    if a.gvisor_socket:
        from pearllab.collector.gvisor_sink import GVisorDecoder, GVisorSinkServer
        dec = GVisorDecoder(a.gvisor_protos, a.gvisor_arch)
        col.gvisor = GVisorSinkServer(a.gvisor_socket, dec, col.ingest, col.pause, dropped_mode=a.gvisor_dropped_mode)
        col.gvisor.start()
        col.run.gvisor_baseline = col._gvisor_snapshot()
        print(f"[collector] gVisor remote sink em {a.gvisor_socket} ({len(dec.types)} tipos de mensagem)", flush=True)

    LabTCPHandler.collector = col
    tcp = ThreadingTCP((th, tp), LabTCPHandler)
    threading.Thread(target=tcp.serve_forever, daemon=True).start()
    http = make_http(col, hh, hp)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    print(f"[collector] TCP {th}:{tp}  painel http://{hh}:{hp}/  saída {a.out_dir}", flush=True)

    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    stop.wait()
    res = col.stop_run()
    print(f"[collector] encerrado; último relatório em {res['dir']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
