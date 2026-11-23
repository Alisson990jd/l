"""Nó da árvore de processos usada nos testes de processos filhos.

Cada nó relata (via fd herdado, em JSON por linha) os filhos que cria, para que
o processo raiz registre a verdade de campo. Folhas executam stubs.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time


def report(fd: int, **rec) -> None:
    os.write(fd, (json.dumps(rec) + "\n").encode())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--fanout", type=int, default=2)
    ap.add_argument("--report-fd", type=int, required=True)
    ap.add_argument("--leaf", required=True)
    ap.add_argument("--daemonize", action="store_true")
    a = ap.parse_args()
    fd, me, parent = a.report_fd, os.getpid(), os.getppid()

    if a.daemonize:
        # dupla fork + setsid (padrão clássico de daemon): testa reparenting/ppid
        t = time.time_ns()
        c1 = os.fork()
        if c1 == 0:
            os.setsid()
            t2 = time.time_ns()
            c2 = os.fork()
            if c2 == 0:
                argv = ["pearl-miner", "--daemon-child"]
                t3 = time.time_ns()
                p = subprocess.Popen(argv, executable=a.leaf, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                report(fd, type="spawn", parent=os.getpid(), pparent=os.getppid(), child=p.pid, path=a.leaf,
                       argv=argv, ts=t3, depth=-1)
                p.wait()
                os._exit(0)
            report(fd, type="fork", parent=os.getpid(), pparent=me, child=c2, ts=t2, kind="daemon2")
            os._exit(0)
        report(fd, type="fork", parent=me, pparent=parent, child=c1, ts=t, kind="daemon1")
        os.waitpid(c1, 0)
        time.sleep(0.3)

    procs = []
    for i in range(a.fanout):
        t = time.time_ns()
        if a.depth > 0:
            argv = [sys.executable, "-m", "pearllab.simulator.tree_node", "--depth", str(a.depth - 1),
                    "--fanout", str(a.fanout), "--report-fd", str(fd), "--leaf", a.leaf]
            path = sys.executable
            p = subprocess.Popen(argv, executable=path, pass_fds=(fd,), stdout=subprocess.DEVNULL)
        else:
            argv = ["pearl-miner", f"--leaf={me}-{i}"]
            path = a.leaf
            p = subprocess.Popen(argv, executable=path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        report(fd, type="spawn", parent=me, pparent=parent, child=p.pid, path=path, argv=argv, ts=t,
               depth=a.depth)
        procs.append(p)
    for p in procs:
        p.wait()
    os.close(fd)


if __name__ == "__main__":
    main()
