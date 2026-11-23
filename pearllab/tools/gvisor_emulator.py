"""Emulador do *remote sink* do gVisor para validação local do coletor.

Executa um comando sob strace e, para cada syscall, produz a(s) mensagem(ns)
que os pontos do seccheck do gVisor gerariam (segundo um pod_init.json),
enviando-as no protocolo de wire (SEQPACKET + handshake + cabeçalho de 8
bytes) para o coletor. Inclui injeção de falhas para os testes 8–10:

  --drop-rate     descarta mensagens e reporta no DroppedCount (como o runsc
                  faz quando o socket está cheio);
  --silent-drop   descarta SEM reportar (perda invisível);
  --dup-rate      duplica mensagens;  --reorder N  embaralha janelas de N;
  --kill-after N  derruba a conexão após N mensagens (sink indisponível).

É um MODELO: o formato dos dados segue os protos de pontos do seccheck (ex.:
pontos crus `syscall/sysno/N` carregam apenas os 6 argumentos inteiros), mas
não substitui o teste com runsc real (scripts/run_gvisor.sh).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading

from pearllab.collector.gvisor_sink import HEADER, GVisorDecoder
from pearllab.monitors.strace_bridge import tail
from pearllab.monitors.strace_parser import STRACE_TRACE_SET, StraceState
from pearllab.proto import events_pb2 as pb


def load_points(path: str | None) -> set[str]:
    if not path:
        return {"*"}
    cfg = json.load(open(path))
    return {p["name"] for p in cfg["trace_session"]["points"]}


class Emitter:
    def __init__(self, dec: GVisorDecoder, sock_path: str, points: set[str], a):
        self.dec, self.points, self.a = dec, points, a
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.s.connect(sock_path)
        self.s.send(dec.common.Handshake(version=1).SerializeToString())
        self.s.recv(1024)
        self.type_num = {name: num for num, (name, _) in dec.types.items()}
        self.cls = {name: cls for _, (name, cls) in dec.types.items()}
        self.dropped = 0
        self.sent = 0
        self.dead = False
        self.pending: list[bytes] = []
        self.rng = random.Random(a.seed)
        self.stats = {"generated": 0, "dropped_reported": 0, "dropped_silent": 0, "duplicated": 0}

    def enabled(self, point: str) -> bool:
        return "*" in self.points or point in self.points

    def _ctx(self, ev: pb.Event, msg) -> None:
        cd = msg.context_data
        cd.time_ns, cd.thread_id, cd.thread_group_id = ev.ts_ns, ev.tid, ev.pid
        cd.container_id = "emulated"

    def _exit(self, ev: pb.Event, msg) -> None:
        if ev.result.known:
            msg.exit.result = ev.result.retval if not ev.result.err else -ev.result.err
            msg.exit.errorno = ev.result.err

    def build(self, ev: pb.Event) -> list[tuple[str, object]]:
        out = []
        sc, name = ev.syscall, ev.syscall_name
        sysno = self.dec.sysno

        def sysmsg(tname: str, point: str, phase_exit: bool = True):
            if not self.enabled(point):
                return None
            m = self.cls[tname]()
            self._ctx(ev, m)
            if phase_exit:
                self._exit(ev, m)
            if "sysno" in m.DESCRIPTOR.fields_by_name:
                m.sysno = sysno.get(name, 0)
            out.append((tname, m))
            return m

        if sc in (pb.EXECVE, pb.EXECVEAT):
            m = sysmsg("MESSAGE_SYSCALL_EXECVE", f"syscall/{name}/exit")
            if m is not None:
                m.pathname = ev.exe_path
                m.argv.extend(ev.argv)
                m.envv.extend(f"{k}={v}" for k, v in ev.env.items())
            if ev.result.known and ev.result.err == 0 and self.enabled("sentry/execve"):
                m = self.cls["MESSAGE_SENTRY_EXEC"]()
                self._ctx(ev, m)
                m.binary_path = ev.exe_path
                m.argv.extend(ev.argv)
                m.env.extend(f"{k}={v}" for k, v in ev.env.items())
                out.append(("MESSAGE_SENTRY_EXEC", m))
        elif sc == pb.CLONE and ev.labels.get("child_pid") and self.enabled("sentry/clone"):
            m = self.cls["MESSAGE_SENTRY_CLONE"]()
            self._ctx(ev, m)
            child = int(ev.labels["child_pid"])
            m.created_thread_id = child
            m.created_thread_group_id = ev.pid if ev.labels.get("thread") else child
            out.append(("MESSAGE_SENTRY_CLONE", m))
        elif sc == pb.SOCKET:
            m = sysmsg("MESSAGE_SYSCALL_SOCKET", "syscall/socket/exit")
            if m is not None:
                m.domain, m.type, m.protocol = ev.net.domain, ev.net.sock_type, ev.net.protocol
        elif sc == pb.CONNECT:
            m = sysmsg("MESSAGE_SYSCALL_CONNECT", "syscall/connect/exit")
            if m is not None:
                m.fd = ev.net.fd
                m.address = sockaddr(ev.net.domain, ev.net.dst_ip, ev.net.dst_port)
        elif sc == pb.OPENAT:
            m = sysmsg("MESSAGE_SYSCALL_OPEN", f"syscall/{name}/exit")
            if m is not None:
                m.pathname = ev.exe_path
        elif sc == pb.CLOSE:
            m = sysmsg("MESSAGE_SYSCALL_CLOSE", "syscall/close/enter", phase_exit=False)
            if m is not None:
                m.fd = ev.device.fd if ev.device.fd else 0
        elif sc == pb.IOCTL:
            m = sysmsg("MESSAGE_SYSCALL_RAW", f"syscall/sysno/{sysno['ioctl']}/exit")
            if m is not None:
                m.sysno = sysno["ioctl"]
                m.arg1, m.arg2 = ev.device.fd, ev.ioctl.request
        elif sc == pb.SENDTO:
            n = sysno.get(name, sysno["sendto"])
            m = sysmsg("MESSAGE_SYSCALL_RAW", f"syscall/sysno/{n}/exit")
            if m is not None:
                m.sysno, m.arg1 = n, ev.net.fd  # ponto cru: só argumentos inteiros/ponteiros
        return out

    def send(self, ev: pb.Event) -> None:
        for tname, msg in self.build(ev):
            self.stats["generated"] += 1
            r = self.rng.random()
            if r < self.a.drop_rate:
                if self.a.silent_drop:
                    self.stats["dropped_silent"] += 1
                else:
                    self.dropped += 1
                    self.stats["dropped_reported"] += 1
                continue
            data = HEADER.pack(HEADER.size, self.type_num[tname], self.dropped & 0xFFFFFFFF) + msg.SerializeToString()
            self.pending.append(data)
            if self.rng.random() < self.a.dup_rate:
                self.pending.append(data)
                self.stats["duplicated"] += 1
            if len(self.pending) >= max(1, self.a.reorder):
                self.flush()

    def flush(self) -> None:
        if self.a.reorder > 1:
            self.rng.shuffle(self.pending)
        for data in self.pending:
            if self.dead:
                break
            if self.a.kill_after and self.sent >= self.a.kill_after:
                self.s.close()
                self.dead = True
                break
            try:
                self.s.send(data)
                self.sent += 1
            except OSError as exc:  # ex.: EMSGSIZE para argv/env gigantes em SEQPACKET
                self.stats[f"send_error_{exc.errno}"] = self.stats.get(f"send_error_{exc.errno}", 0) + 1
                self.dropped += 1
        self.pending = []


def sockaddr(domain: int, ip: str, port: int) -> bytes:
    if domain == socket.AF_INET6:
        return struct.pack("<H", domain) + struct.pack(">H", port) + b"\0" * 4 + socket.inet_pton(socket.AF_INET6, ip or "::") + b"\0" * 4
    if domain == socket.AF_INET:
        return struct.pack("<H", domain) + struct.pack(">H", port) + socket.inet_aton(ip or "0.0.0.0") + b"\0" * 8
    return struct.pack("<H", domain)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--socket", required=True)
    ap.add_argument("--protos", required=True, help="protos do gVisor compilados (oficiais ou stub de teste)")
    ap.add_argument("--pod-config", help="pod_init.json: só emite pontos habilitados")
    ap.add_argument("--drop-rate", type=float, default=0.0)
    ap.add_argument("--silent-drop", action="store_true")
    ap.add_argument("--dup-rate", type=float, default=0.0)
    ap.add_argument("--reorder", type=int, default=1)
    ap.add_argument("--kill-after", type=int, default=0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    dec = GVisorDecoder(a.protos)
    em = Emitter(dec, a.socket, load_points(a.pod_config), a)
    st = StraceState(keep_argv=1 << 30, keep_arg_len=1 << 30)  # gVisor envia o argv completo
    log = tempfile.mktemp(prefix="pearllab-emu-", suffix=".log")
    open(log, "w").close()
    lock = threading.Lock()

    def on_line(line: str) -> None:
        ev = st.feed(line)
        if ev is not None and not em.dead:
            with lock:
                em.send(ev)

    proc = subprocess.Popen([shutil.which("strace") or "strace", "-f", "-qq", "-ttt", "-v", "-s", "200000", "-e",
                             f"trace={STRACE_TRACE_SET}", "-e", "raw=ioctl", "-e", "signal=none", "-o", log, "--", *cmd])
    t = threading.Thread(target=tail, args=(log, proc, on_line), daemon=True)
    t.start()
    rc = proc.wait()
    t.join()
    with lock:
        em.flush()
    os.unlink(log)
    print(f"[gvisor-emu] rc={rc} enviados={em.sent} {em.stats} conexão_derrubada={em.dead}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
