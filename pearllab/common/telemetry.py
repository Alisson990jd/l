"""Envio assíncrono de eventos Protobuf para o coletor (sink).

`AsyncSink` nunca bloqueia o chamador: `emit()` atribui seq/ID, coloca o evento
numa fila limitada e retorna. Uma thread de fundo agrupa, envia via TCP com
enquadramento por tamanho, reconecta com backoff exponencial e, quando o
coletor está indisponível, faz spool em disco e reenvia depois (gerando
eventos *atrasados*, que o coletor contabiliza).

Contadores locais: enqueued, sent, dropped_queue_full, send_errors, reconnects,
spooled, replayed. Ao fechar, um evento STATS com `last_seq` permite ao
coletor calcular exatamente quantos eventos se perderam.
"""
from __future__ import annotations

import os
import queue
import socket
import struct
import threading
import time
from typing import Iterator

from pearllab.common.events import new_id, now_ns
from pearllab.proto import events_pb2 as pb

_LEN = struct.Struct(">I")
MAX_FRAME = 64 * 1024 * 1024


def encode_frame(batch: pb.EventBatch) -> bytes:
    data = batch.SerializeToString()
    return _LEN.pack(len(data)) + data


def read_frames(sock: socket.socket) -> Iterator[bytes]:
    buf = b""
    while True:
        chunk = sock.recv(1 << 20)
        if not chunk:
            return
        buf += chunk
        while len(buf) >= 4:
            (n,) = _LEN.unpack_from(buf)
            if n > MAX_FRAME:
                raise ValueError(f"frame grande demais: {n}")
            if len(buf) < 4 + n:
                break
            yield buf[4:4 + n]
            buf = buf[4 + n:]


def write_delimited(fh, ev: pb.Event) -> None:
    data = ev.SerializeToString()
    fh.write(_LEN.pack(len(data)) + data)


def read_delimited(path: str) -> Iterator[pb.Event]:
    with open(path, "rb") as fh:
        while True:
            hdr = fh.read(4)
            if len(hdr) < 4:
                return
            (n,) = _LEN.unpack(hdr)
            data = fh.read(n)
            if len(data) < n:
                return  # registro parcial no fim do arquivo
            ev = pb.Event()
            ev.ParseFromString(data)
            yield ev


def parse_endpoint(ep: str) -> tuple[str, int]:
    host, _, port = ep.rpartition(":")
    return host.strip("[]") or "127.0.0.1", int(port)


class AsyncSink:
    def __init__(self, endpoint: str | None, stream_id: str, source: int, run_id: str = "",
                 journal_path: str | None = None, spool_path: str | None = None,
                 queue_max: int = 200_000, batch_max: int = 512, flush_interval: float = 0.05,
                 connect_timeout: float = 2.0, max_backoff: float = 5.0):
        self.endpoint = endpoint
        self.stream_id = stream_id
        self.source = source
        self.run_id = run_id
        self.batch_max = batch_max
        self.flush_interval = flush_interval
        self.connect_timeout = connect_timeout
        self.max_backoff = max_backoff
        self._q: queue.Queue[pb.Event | None] = queue.Queue(maxsize=queue_max)
        self._seq = 0
        self._seq_lock = threading.Lock()
        self._sock: socket.socket | None = None
        self._journal = open(journal_path, "ab") if journal_path else None
        self._spool_path = spool_path or (f"{journal_path}.spool" if journal_path else None)
        self.counters = dict(enqueued=0, sent=0, dropped_queue_full=0, send_errors=0,
                             reconnects=0, spooled=0, replayed=0)
        self._closed = False
        self._thread = threading.Thread(target=self._run, name=f"sink-{stream_id}", daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ API --
    def emit(self, ev: pb.Event) -> pb.Event:
        if not ev.event_id:
            ev.event_id = new_id()
        ev.stream_id = self.stream_id
        ev.source = self.source
        if self.run_id:
            ev.run_id = self.run_id
        if not ev.ts_ns:
            ev.ts_ns = now_ns()
        # seq + journal + fila sob o mesmo lock: a ordem de seq é a ordem de envio
        with self._seq_lock:
            ev.seq = self._seq
            self._seq += 1
            ev.emit_ts_ns = now_ns()
            if self._journal:
                write_delimited(self._journal, ev)
            try:
                self._q.put_nowait(ev)
                self.counters["enqueued"] += 1
            except queue.Full:
                self.counters["dropped_queue_full"] += 1
        return ev

    @property
    def last_seq(self) -> int:
        return self._seq - 1

    def close(self, timeout: float = 15.0) -> dict:
        if self._closed:
            return self.counters
        stats = pb.Event(syscall=pb.STATS, syscall_name="__stats__")
        stats.labels["last_seq"] = str(self._seq)  # o próprio STATS recebe seq=_seq
        for k, v in self.counters.items():
            stats.labels[k] = str(v)
        self.emit(stats)
        self._closed = True
        self._q.put(None)
        self._thread.join(timeout)
        if self._journal:
            self._journal.close()
        return dict(self.counters)

    # ------------------------------------------------------------- interno --
    def _connect(self) -> bool:
        if not self.endpoint:
            return False
        host, port = parse_endpoint(self.endpoint)
        try:
            s = socket.create_connection((host, port), timeout=self.connect_timeout)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(10)
            self._sock = s
            self.counters["reconnects"] += 1
            return True
        except OSError:
            self._sock = None
            return False

    def _send(self, events: list[pb.Event]) -> bool:
        if self._sock is None and not self._connect():
            return False
        batch = pb.EventBatch(stream_id=self.stream_id, events=events)
        try:
            self._sock.sendall(encode_frame(batch))  # type: ignore[union-attr]
            return True
        except OSError:
            self.counters["send_errors"] += 1
            try:
                self._sock.close()  # type: ignore[union-attr]
            except OSError:
                pass
            self._sock = None
            return False

    def _spool(self, events: list[pb.Event]) -> None:
        if not self._spool_path or not self.endpoint:
            return
        with open(self._spool_path, "ab") as fh:
            for ev in events:
                write_delimited(fh, ev)
        self.counters["spooled"] += len(events)

    def _replay_spool(self) -> None:
        if not self._spool_path or not os.path.exists(self._spool_path):
            return
        pending = list(read_delimited(self._spool_path))
        for i in range(0, len(pending), self.batch_max):
            chunk = pending[i:i + self.batch_max]
            if not self._send(chunk):
                return
            self.counters["replayed"] += len(chunk)
        os.unlink(self._spool_path)

    def _run(self) -> None:
        backoff = 0.1
        stop = False
        while not stop:
            batch: list[pb.Event] = []
            deadline = time.monotonic() + self.flush_interval
            while len(batch) < self.batch_max:
                try:
                    item = self._q.get(timeout=max(0.0, deadline - time.monotonic()))
                except queue.Empty:
                    break
                if item is None:
                    stop = True
                    break
                batch.append(item)
            if not batch:
                continue
            if self._spool_path and os.path.exists(self._spool_path) and self._sock is not None:
                self._replay_spool()
            attempts = 0
            while True:
                if self._send(batch):
                    self.counters["sent"] += len(batch)
                    backoff = 0.1
                    if self._spool_path and os.path.exists(self._spool_path):
                        self._replay_spool()
                    break
                attempts += 1
                if attempts >= 3 or stop or not self.endpoint:
                    self._spool(batch)
                    break
                time.sleep(backoff)
                backoff = min(backoff * 2, self.max_backoff)
        # tentativa final de esvaziar o spool
        if self._spool_path and os.path.exists(self._spool_path):
            for _ in range(3):
                if self._sock is not None or self._connect():
                    self._replay_spool()
                    break
                time.sleep(0.5)
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
