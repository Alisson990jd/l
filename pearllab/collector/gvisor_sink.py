"""Receptor do *remote sink* do gVisor (`runsc trace`) e conversão para Event.

Protocolo (pkg/sentry/seccheck/sinks/remote/wire):
  * socket UNIX SOCK_SEQPACKET; o runsc conecta no `endpoint` configurado;
  * handshake: o runsc envia `gvisor.Handshake{version}` (sem cabeçalho) e o
    servidor responde com o seu `Handshake`;
  * cada mensagem seguinte = cabeçalho little-endian de 8 bytes
        uint16 header_size | uint16 message_type | uint32 dropped_count
    seguido do protobuf do ponto (tipo dado por `gvisor.MessageType`).

Os .proto oficiais NÃO são copiados aqui: rode scripts/fetch_gvisor_protos.sh
(baixa e compila os protos da versão do runsc que você usa). O decodificador
resolve as classes pelos nomes do enum `MessageType`, então funciona com a
versão que você compilar. Confira os detalhes acima contra a sua versão.
"""
from __future__ import annotations

import collections
import importlib
import os
import platform
import socket
import struct
import sys
import threading
import time
from typing import Callable

from pearllab.common.events import decode_ioctl, errname, family_name, normalize_ip
from pearllab.proto import events_pb2 as pb

HEADER = struct.Struct("<HHI")

SYSNO = {
    "x86_64": {"ioctl": 16, "sendto": 44, "sendmsg": 46, "mmap": 9, "execve": 59, "execveat": 322,
               "clone": 56, "clone3": 435, "fork": 57, "vfork": 58, "openat": 257, "open": 2,
               "socket": 41, "connect": 42, "close": 3},
    "aarch64": {"ioctl": 29, "sendto": 206, "sendmsg": 211, "mmap": 222, "execve": 221, "execveat": 281,
                "clone": 220, "clone3": 435, "openat": 56, "socket": 198, "connect": 203, "close": 57},
}

# MessageType -> (módulo, mensagem). Tipos não listados usam busca por nome.
TYPE_TABLE = {
    "MESSAGE_CONTAINER_START": ("container", "Start"),
    "MESSAGE_SENTRY_CLONE": ("sentry", "CloneInfo"),
    "MESSAGE_SENTRY_EXEC": ("sentry", "ExecveInfo"),
    "MESSAGE_SENTRY_EXIT_NOTIFY_PARENT": ("sentry", "ExitNotifyParentInfo"),
    "MESSAGE_SENTRY_TASK_EXIT": ("sentry", "TaskExit"),
    "MESSAGE_SYSCALL_RAW": ("syscall", "Syscall"),
}


def parse_sockaddr(raw: bytes) -> tuple[str, int, str, int]:
    """(family_name, domain, ip, port) a partir de sockaddr cru."""
    if len(raw) < 2:
        return "", 0, "", 0
    fam = struct.unpack_from("<H", raw)[0]
    if fam == socket.AF_INET and len(raw) >= 8:
        return "AF_INET", fam, socket.inet_ntop(socket.AF_INET, raw[4:8]), struct.unpack_from(">H", raw, 2)[0]
    if fam == socket.AF_INET6 and len(raw) >= 24:
        ip = normalize_ip(socket.inet_ntop(socket.AF_INET6, raw[8:24]))
        return "AF_INET6", fam, ip, struct.unpack_from(">H", raw, 2)[0]
    if fam == socket.AF_UNIX:
        return "AF_UNIX", fam, raw[2:].split(b"\0")[0].decode(errors="replace"), 0
    return family_name(fam), fam, "", 0


def _is_repeated(fd) -> bool:
    rep = getattr(fd, "is_repeated", None)  # protobuf >= 6
    if rep is not None:
        return bool(rep)
    return fd.label == fd.LABEL_REPEATED


def _f(msg, *names, default=None):
    fields = msg.DESCRIPTOR.fields_by_name
    for n in names:
        if n in fields:
            fd = fields[n]
            if fd.message_type is not None and not _is_repeated(fd) and not msg.HasField(n):
                continue
            return getattr(msg, n)
    return default


class GVisorDecoder:
    def __init__(self, proto_root: str, arch: str | None = None):
        if proto_root not in sys.path:
            sys.path.insert(0, proto_root)
        base = "pkg.sentry.seccheck.points"
        self.mods = {}
        for m in ("common", "container", "sentry", "syscall"):
            try:
                self.mods[m] = importlib.import_module(f"{base}.{m}_pb2")
            except ImportError:
                pass
        if "common" not in self.mods:
            raise RuntimeError(f"protos do gVisor não encontrados em {proto_root}. "
                               "Rode scripts/fetch_gvisor_protos.sh")
        self.common = self.mods["common"]
        self.arch = arch or platform.machine()
        self.sysno = SYSNO.get(self.arch, SYSNO["x86_64"])
        self.sysno_name = {v: k for k, v in self.sysno.items()}
        self.types: dict[int, tuple[str, type]] = {}
        for name, num in self.common.MessageType.items():
            cls = self._resolve(name)
            if cls is not None:
                self.types[num] = (name, cls)
        self.fds: dict[tuple[int, int], str] = {}
        self.ppid: dict[int, int] = {}

    def _resolve(self, type_name: str):
        if type_name in TYPE_TABLE:
            mod, msg = TYPE_TABLE[type_name]
            return getattr(self.mods.get(mod), msg, None) if mod in self.mods else None
        parts = type_name.split("_", 2)
        if len(parts) < 3:
            return None
        group, wanted = parts[1].lower(), parts[2].replace("_", "").lower()
        mod = self.mods.get(group)
        if mod is None:
            return None
        for mname, desc in mod.DESCRIPTOR.message_types_by_name.items():
            if mname.lower() in (wanted, wanted + "info"):
                return getattr(mod, mname)
        return None

    def handshake_reply(self) -> bytes:
        return self.common.Handshake(version=1).SerializeToString()

    def decode(self, mtype: int, payload: bytes) -> pb.Event:
        name, cls = self.types.get(mtype, (f"MESSAGE_{mtype}", None))
        ev = pb.Event(gvisor_message_type=mtype, syscall_name=name.lower().replace("message_", ""))
        if cls is None:
            ev.syscall = pb.OTHER
            ev.labels["undecoded"] = "unknown_type"
            return ev
        msg = cls()
        msg.ParseFromString(payload)
        cd = _f(msg, "context_data")
        if cd is not None:
            ev.ts_ns = int(_f(cd, "time_ns", default=0) or 0)
            ev.tid = int(_f(cd, "thread_id", default=0) or 0)
            ev.pid = int(_f(cd, "thread_group_id", default=0) or 0) or ev.tid
            ev.container_id = _f(cd, "container_id", default="") or ""
            ev.process_name = _f(cd, "process_name", default="") or ""
            ev.ppid = self.ppid.get(ev.pid, 0)
            cwd = _f(cd, "cwd", default="")
            if cwd:
                ev.labels["cwd"] = cwd
        exit_ = _f(msg, "exit")
        if exit_ is not None:
            ev.phase = pb.EXIT_PHASE
            ret = int(_f(exit_, "result", default=0) or 0)
            err = int(_f(exit_, "errorno", "errno", default=0) or 0)
            ev.result.CopyFrom(pb.Result(known=True, retval=-1 if err else ret, err=err, errname=errname(err)))
        else:
            ev.phase = pb.ENTER
            ev.result.CopyFrom(pb.Result(known=False))
        self._fill(ev, name, msg)
        return ev

    def _fill(self, ev: pb.Event, name: str, msg) -> None:
        sysno = int(_f(msg, "sysno", default=-1) or -1)
        if name == "MESSAGE_SENTRY_EXEC":
            ev.syscall, ev.phase = pb.EXECVE, pb.SENTRY
            ev.exe_path = _f(msg, "binary_path", default="") or ""
            self._argv_env(ev, list(_f(msg, "argv", default=[]) or []), list(_f(msg, "env", "envv", default=[]) or []))
        elif name == "MESSAGE_SYSCALL_EXECVE":
            ev.syscall = pb.EXECVEAT if sysno == self.sysno.get("execveat") else pb.EXECVE
            ev.syscall_name = "execveat" if ev.syscall == pb.EXECVEAT else "execve"
            ev.exe_path = _f(msg, "pathname", default="") or ""
            fdp = _f(msg, "fd_path", default="")
            if fdp and ev.syscall == pb.EXECVEAT and not ev.exe_path.startswith("/"):
                ev.exe_path = os.path.join(fdp, ev.exe_path)
            self._argv_env(ev, list(_f(msg, "argv", default=[]) or []), list(_f(msg, "envv", "env", default=[]) or []))
        elif name in ("MESSAGE_SENTRY_CLONE",):
            ev.syscall, ev.phase = pb.CLONE, pb.SENTRY
            child_tg = int(_f(msg, "created_thread_group_id", default=0) or 0)
            child_t = int(_f(msg, "created_thread_id", default=0) or 0)
            ev.labels["child_pid"] = str(child_tg or child_t)
            if child_tg and child_tg != ev.pid:
                self.ppid[child_tg] = ev.pid
            else:
                ev.labels["thread"] = "1"
        elif name in ("MESSAGE_SYSCALL_CLONE", "MESSAGE_SYSCALL_FORK"):
            ev.syscall = pb.CLONE
            if ev.result.known and ev.result.retval > 0:
                ev.labels["child_pid"] = str(ev.result.retval)
        elif name == "MESSAGE_SYSCALL_SOCKET":
            ev.syscall = pb.SOCKET
            dom = int(_f(msg, "domain", default=0) or 0)
            typ = int(_f(msg, "type", default=0) or 0)
            ev.net.CopyFrom(pb.NetInfo(family=family_name(dom), domain=dom, sock_type=typ & 0xF,
                                       protocol=int(_f(msg, "protocol", default=0) or 0),
                                       fd=ev.result.retval if ev.result.known else -1))
        elif name == "MESSAGE_SYSCALL_CONNECT":
            ev.syscall = pb.CONNECT
            fam, dom, ip, port = parse_sockaddr(bytes(_f(msg, "address", default=b"") or b""))
            ev.net.CopyFrom(pb.NetInfo(family=fam, domain=dom, dst_ip=ip, dst_port=port,
                                       fd=int(_f(msg, "fd", default=-1) or 0)))
        elif name == "MESSAGE_SYSCALL_OPEN":
            ev.syscall = pb.OPENAT
            path = _f(msg, "pathname", default="") or ""
            ev.exe_path = ev.device.path = path
            if ev.result.known and ev.result.retval >= 0:
                ev.device.fd = ev.result.retval
                self.fds[(ev.pid, ev.result.retval)] = path
        elif name == "MESSAGE_SYSCALL_CLOSE":
            ev.syscall = pb.CLOSE
            self.fds.pop((ev.pid, int(_f(msg, "fd", default=-1) or 0)), None)
        elif name == "MESSAGE_SYSCALL_RAW":
            sname = self.sysno_name.get(sysno, f"sysno_{sysno}")
            ev.syscall_name = sname
            ev.labels["sysno"] = str(sysno)
            args = [int(_f(msg, f"arg{i}", default=0) or 0) for i in range(1, 7)]
            if sname == "ioctl":
                ev.syscall = pb.IOCTL
                ev.ioctl.CopyFrom(decode_ioctl(args[1]))
                ev.device.fd = args[0] & 0xFFFFFFFF
                ev.device.path = self.fds.get((ev.pid, ev.device.fd), "")
            elif sname in ("sendto", "sendmsg"):
                ev.syscall = pb.SENDTO
                ev.net.fd = args[0]
                ev.labels["addr_ptr_only"] = "1"  # ponto cru: só ponteiros, sockaddr não é capturado
            elif sname in ("clone", "clone3", "fork", "vfork"):
                ev.syscall = pb.CLONE
                if ev.result.known and ev.result.retval > 0:
                    ev.labels["child_pid"] = str(ev.result.retval)
            else:
                ev.syscall = pb.OTHER
        elif name in ("MESSAGE_SENTRY_TASK_EXIT", "MESSAGE_SENTRY_EXIT_NOTIFY_PARENT"):
            ev.syscall = pb.EXIT
        elif name == "MESSAGE_CONTAINER_START":
            ev.syscall = pb.MARKER
            ev.container_id = ev.container_id or (_f(msg, "id", default="") or "")
        else:
            ev.syscall = pb.OTHER

    @staticmethod
    def _argv_env(ev: pb.Event, argv: list[str], env: list[str]) -> None:
        from pearllab.common.events import relevant_env
        ev.argv_count = len(argv)
        ev.argv_bytes = sum(len(a.encode("utf-8", "surrogateescape")) + 1 for a in argv)
        for a in argv[:64]:
            ev.argv.append(a[:256])
        ev.env_count = len(env)
        ev.env_bytes = sum(len(e) + 1 for e in env)
        for k, v in relevant_env(dict(e.split("=", 1) for e in env if "=" in e)).items():
            ev.env[k] = v


class GVisorSinkServer:
    """Servidor SOCK_SEQPACKET que recebe o stream do runsc e entrega Events normalizados."""

    def __init__(self, path: str, decoder: GVisorDecoder, on_event: Callable[[pb.Event], None],
                 pause_event: threading.Event, recv_size: int = 4 << 20, dropped_mode: str = "cumulative"):
        self.path, self.decoder, self.on_event, self.pause = path, decoder, on_event, pause_event
        self.recv_size = recv_size
        self.dropped_mode = dropped_mode
        self.stats = collections.Counter()
        self.by_type = collections.Counter()
        self.dropped_reported = 0
        self._last_dropped: dict[int, int] = {}
        self._last_ts_by_tid: dict[int, int] = {}
        self._seen: set[int] = set()

    def start(self) -> None:
        if os.path.exists(self.path):
            os.unlink(self.path)
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.sock.bind(self.path)
        os.chmod(self.path, 0o666)
        self.sock.listen(16)
        threading.Thread(target=self._accept, daemon=True, name="gvisor-accept").start()

    def _accept(self) -> None:
        cid = 0
        while True:
            conn, _ = self.sock.accept()
            cid += 1
            self.stats["connections"] += 1
            threading.Thread(target=self._serve, args=(conn, cid), daemon=True, name=f"gvisor-{cid}").start()

    def _serve(self, conn: socket.socket, cid: int) -> None:
        try:
            first = conn.recv(self.recv_size)
            hs = self.decoder.common.Handshake()
            hs.ParseFromString(first)
            self.stats["handshake_version"] = hs.version
            conn.send(self.decoder.handshake_reply())
        except Exception:
            self.stats["handshake_errors"] += 1
            conn.close()
            return
        while True:
            while self.pause.is_set():  # simula sink lento/indisponível (backpressure)
                time.sleep(0.05)
            try:
                data, _, flags, _ = conn.recvmsg(self.recv_size)
            except OSError:
                self.stats["recv_errors"] += 1
                break
            if not data:
                self.stats["disconnects"] += 1
                break
            recv_ns = time.time_ns()
            if flags & socket.MSG_TRUNC:
                self.stats["truncated"] += 1
            if len(data) < HEADER.size:
                self.stats["short_messages"] += 1
                continue
            hsize, mtype, dropped = HEADER.unpack_from(data)
            digest = hash(data)
            if digest in self._seen:
                self.stats["duplicates"] += 1
                continue
            self._seen.add(digest)
            if len(self._seen) > 2_000_000:
                self._seen.clear()
            self._account_dropped(cid, dropped)
            self.stats["messages"] += 1
            try:
                ev = self.decoder.decode(mtype, data[hsize:])
            except Exception:
                self.stats["decode_errors"] += 1
                continue
            self.by_type[ev.syscall_name] += 1
            if ev.labels.get("undecoded"):
                self.stats["undecoded_types"] += 1
            ev.source = pb.GVISOR_SINK
            ev.stream_id = f"gvisor-{cid}"
            ev.recv_ts_ns = recv_ns
            ev.sink_dropped_count = dropped
            prev = self._last_ts_by_tid.get(ev.tid)
            if prev is not None and ev.ts_ns and ev.ts_ns < prev:
                self.stats["out_of_order_per_tid"] += 1
                ev.labels["out_of_order"] = "1"
            if ev.ts_ns:
                self._last_ts_by_tid[ev.tid] = max(prev or 0, ev.ts_ns)
            self.on_event(ev)
        conn.close()

    def _account_dropped(self, cid: int, dropped: int) -> None:
        if self.dropped_mode == "delta":
            self.dropped_reported += dropped
            return
        last = self._last_dropped.get(cid, 0)
        if dropped > last:
            self.dropped_reported += dropped - last
            self._last_dropped[cid] = dropped
        elif dropped < last:
            if last > 0xC0000000 and dropped < 0x40000000:  # wrap real de uint32
                self.dropped_reported += dropped + (1 << 32) - last
                self._last_dropped[cid] = dropped
            else:  # contador cumulativo andou para trás => mensagem entregue fora de ordem
                self.stats["dropped_counter_regressions"] += 1
