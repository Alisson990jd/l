"""Armazenamento por execução (run) + contabilidade de integridade dos streams."""
from __future__ import annotations

import collections
import ipaddress
import os
import random
import threading
import time

from pearllab.common.events import normalize_ip
from pearllab.common.telemetry import write_delimited
from pearllab.proto import events_pb2 as pb


class StreamStats:
    """Contadores por emissor: recebidos, duplicados, fora de ordem, atrasados e perdidos."""

    def __init__(self, stream_id: str, source: int, late_ns: int):
        self.stream_id, self.source, self.late_ns = stream_id, source, late_ns
        self.received = 0
        self.seqs: set[int] = set()
        self.duplicates = 0
        self.out_of_order = 0
        self.late = 0
        self.max_seq = -1
        self.declared_total: int | None = None
        self.sender_counters: dict[str, str] = {}
        self.latencies: list[int] = []
        self._lat_seen = 0

    def add(self, ev: pb.Event, recv_ns: int) -> bool:
        """Retorna False se o evento for duplicado."""
        self.received += 1
        if ev.seq in self.seqs:
            self.duplicates += 1
            return False
        if ev.seq < self.max_seq:
            self.out_of_order += 1
        self.seqs.add(ev.seq)
        self.max_seq = max(self.max_seq, ev.seq)
        if ev.syscall == pb.STATS:
            self.declared_total = int(ev.labels.get("last_seq", ev.seq)) + 1
            self.sender_counters = dict(ev.labels)
        lat = recv_ns - (ev.emit_ts_ns or ev.ts_ns)
        if lat > self.late_ns:
            self.late += 1
        self._lat_seen += 1
        if len(self.latencies) < 20000:
            self.latencies.append(lat)
        else:
            j = random.randrange(self._lat_seen)
            if j < 20000:
                self.latencies[j] = lat
        return True

    @property
    def expected(self) -> int:
        return self.declared_total if self.declared_total is not None else self.max_seq + 1

    @property
    def lost(self) -> int:
        return max(0, self.expected - len(self.seqs))

    def summary(self) -> dict:
        lat = sorted(self.latencies)
        pct = (lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] / 1e6 if lat else 0.0)
        return {"stream_id": self.stream_id, "source": pb.Source.Name(self.source), "received": self.received,
                "unique": len(self.seqs), "expected": self.expected, "lost": self.lost,
                "duplicates": self.duplicates, "out_of_order": self.out_of_order, "late": self.late,
                "closed_cleanly": self.declared_total is not None, "latency_ms_p50": round(pct(0.5), 3),
                "latency_ms_p99": round(pct(0.99), 3), "latency_ms_max": round(lat[-1] / 1e6, 3) if lat else 0.0,
                "sender_counters": self.sender_counters}


class Run:
    def __init__(self, run_id: str, out_dir: str, late_ns: int):
        self.run_id = run_id
        self.started_ns = time.time_ns()
        self.stopped_ns = 0
        self.late_ns = late_ns
        self.gt: list[pb.Event] = []
        self.monitor: list[pb.Event] = []
        self.streams: dict[str, StreamStats] = {}
        self.internal_filtered = 0
        self.alerts = collections.Counter()
        self.lock = threading.RLock()
        self.dir = os.path.join(out_dir, run_id)
        os.makedirs(self.dir, exist_ok=True)
        self._fh = open(os.path.join(self.dir, "events.pb"), "wb")
        self.gvisor_baseline: dict = {}
        self.version = 0

    def persist(self, ev: pb.Event) -> None:
        write_delimited(self._fh, ev)

    def close(self) -> None:
        self.stopped_ns = time.time_ns()
        try:
            self._fh.close()
        except OSError:
            pass


def is_internal(ev: pb.Event, internal_ports: set[int]) -> bool:
    """Tráfego do próprio laboratório (telemetria para o coletor) não conta como cobertura."""
    if ev.syscall not in (pb.CONNECT, pb.SENDTO) or ev.net.dst_port not in internal_ports:
        return False
    try:
        ip = ipaddress.ip_address(normalize_ip(ev.net.dst_ip))
        return ip.is_loopback or ip.is_private
    except ValueError:
        return False
