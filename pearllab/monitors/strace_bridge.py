"""Monitor de referência NATIVO: executa um comando sob strace e envia eventos ao coletor.

Serve para (a) validar o laboratório ponta a ponta sem gVisor e (b) produzir a
linha de base "execução nativa" do teste 12 (nativo x gVisor).

    python -m pearllab.monitors.strace_bridge --collector 127.0.0.1:7700 -- \
        python -m pearllab.simulator --scenarios all
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from pearllab.common.telemetry import AsyncSink
from pearllab.monitors.strace_parser import STRACE_TRACE_SET, StraceState
from pearllab.proto import events_pb2 as pb


def tail(path: str, proc: subprocess.Popen, on_line) -> None:
    with open(path, "r", errors="surrogateescape") as fh:
        partial = ""
        while True:
            chunk = fh.readline()
            if chunk:
                partial += chunk
                if partial.endswith("\n"):
                    on_line(partial)
                    partial = ""
                continue
            if proc.poll() is not None:
                rest = fh.read()
                for line in (partial + rest).splitlines():
                    on_line(line)
                return
            time.sleep(0.02)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--collector", default="127.0.0.1:7700")
    ap.add_argument("--run-id", default=os.environ.get("PEARLLAB_RUN_ID", ""))
    ap.add_argument("--strace", default=shutil.which("strace") or "strace")
    ap.add_argument("--keep-log", help="salvar a saída crua do strace neste caminho")
    ap.add_argument("--strsize", type=int, default=4096)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        ap.error("informe o comando após --")

    log = a.keep_log or tempfile.mktemp(prefix="pearllab-strace-", suffix=".log")
    open(log, "w").close()
    sink = AsyncSink(a.collector, f"strace-{os.getpid()}", pb.NATIVE_STRACE, run_id=a.run_id)
    st = StraceState()
    counts = {"lines": 0, "events": 0}

    def on_line(line: str) -> None:
        counts["lines"] += 1
        ev = st.feed(line)
        if ev is not None:
            sink.emit(ev)
            counts["events"] += 1

    argv = [a.strace, "-f", "-qq", "-ttt", "-v", "-s", str(a.strsize), "-e", f"trace={STRACE_TRACE_SET}",
            "-e", "raw=ioctl", "-e", "signal=none", "-o", log, "--", *cmd]
    proc = subprocess.Popen(argv)
    t = threading.Thread(target=tail, args=(log, proc, on_line), daemon=True)
    t.start()
    rc = proc.wait()
    t.join()
    counters = sink.close(timeout=60)
    print(f"[strace-bridge] rc={rc} linhas={counts['lines']} eventos={counts['events']} emissor={counters}",
          file=sys.stderr, flush=True)
    if not a.keep_log:
        os.unlink(log)
    return rc


if __name__ == "__main__":
    sys.exit(main())
