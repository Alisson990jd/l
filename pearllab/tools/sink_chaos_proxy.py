"""Proxy SEQPACKET com injeção de falhas entre o runsc (remote sink) e o coletor.

    runsc --pod-init-config (endpoint=/run/pearllab/chaos.sock)
        -> sink_chaos_proxy --listen /run/pearllab/chaos.sock --upstream /run/pearllab/gvisor.sock
        -> coletor

Falhas: --drop-rate (perda silenciosa), --dup-rate, --delay-ms, --reorder N,
--outage-at N --outage-s S (para de repassar após N mensagens por S segundos,
com backpressure: o runsc passa a descartar e reportar DroppedCount),
--corrupt-rate (corrompe bytes do payload => decode_errors no coletor).
O handshake é sempre repassado intacto.
"""
from __future__ import annotations

import argparse
import os
import random
import socket
import threading
import time


def pump(src: socket.socket, dst: socket.socket, a, stats: dict, rng: random.Random, first: bool) -> None:
    buf: list[bytes] = []
    n = 0
    handshake_done = not first
    while True:
        try:
            data = src.recv(8 << 20)
        except OSError:
            break
        if not data:
            break
        if not handshake_done:
            dst.send(data)
            handshake_done = True
            continue
        n += 1
        if a.outage_at and n == a.outage_at:
            stats["outages"] += 1
            time.sleep(a.outage_s)  # não lê do runsc => socket enche => runsc descarta
        if rng.random() < a.drop_rate:
            stats["dropped"] += 1
            continue
        if rng.random() < a.corrupt_rate and len(data) > 12:
            b = bytearray(data)
            for _ in range(4):
                b[rng.randrange(8, len(b))] ^= 0xFF
            data = bytes(b)
            stats["corrupted"] += 1
        buf.append(data)
        if rng.random() < a.dup_rate:
            buf.append(data)
            stats["duplicated"] += 1
        if len(buf) >= max(1, a.reorder):
            if a.reorder > 1:
                rng.shuffle(buf)
            for d in buf:
                if a.delay_ms:
                    time.sleep(a.delay_ms / 1000)
                try:
                    dst.send(d)
                    stats["forwarded"] += 1
                except OSError:
                    stats["send_errors"] += 1
            buf = []
    for d in buf:
        try:
            dst.send(d)
        except OSError:
            pass
    for s in (src, dst):
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--listen", required=True)
    ap.add_argument("--upstream", required=True)
    ap.add_argument("--drop-rate", type=float, default=0.0)
    ap.add_argument("--dup-rate", type=float, default=0.0)
    ap.add_argument("--corrupt-rate", type=float, default=0.0)
    ap.add_argument("--delay-ms", type=float, default=0.0)
    ap.add_argument("--reorder", type=int, default=1)
    ap.add_argument("--outage-at", type=int, default=0)
    ap.add_argument("--outage-s", type=float, default=5.0)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    if os.path.exists(a.listen):
        os.unlink(a.listen)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    srv.bind(a.listen)
    os.chmod(a.listen, 0o666)
    srv.listen(8)
    print(f"[chaos] {a.listen} -> {a.upstream}", flush=True)
    while True:
        c, _ = srv.accept()
        up = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        up.connect(a.upstream)
        stats = {"dropped": 0, "duplicated": 0, "corrupted": 0, "forwarded": 0, "send_errors": 0, "outages": 0}
        rng = random.Random(a.seed)
        threading.Thread(target=pump, args=(c, up, a, stats, rng, True), daemon=True).start()
        threading.Thread(target=pump, args=(up, c, argparse.Namespace(**{**vars(a), "drop_rate": 0, "dup_rate": 0,
                         "corrupt_rate": 0, "reorder": 1, "outage_at": 0, "delay_ms": 0}), {**stats}, rng, False),
                         daemon=True).start()

        def report(st=stats):
            while True:
                time.sleep(10)
                print(f"[chaos] {st}", flush=True)
        threading.Thread(target=report, daemon=True).start()


if __name__ == "__main__":
    main()
