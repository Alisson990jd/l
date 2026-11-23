"""Contexto do simulador: executa ações benignas e registra a verdade de campo.

Cada operação que o simulador faz de propósito (execve, socket, connect,
openat, ioctl, sendto, clone) é registrada como um evento GROUND_TRUTH com os
mesmos campos que um monitor deveria reportar. O coletor depois correlaciona
essa verdade de campo com o que chegou do monitor (gVisor ou strace).
"""
from __future__ import annotations

import contextlib
import ctypes
import fcntl
import os
import platform
import select
import shutil
import socket
import stat
import subprocess
import threading
import warnings

from pearllab.common.events import (decode_ioctl, family_name, fill_exec, is_safe_destination,
                                    make_result, new_id, now_ns)
from pearllab.common.telemetry import AsyncSink
from pearllab.proto import events_pb2 as pb

warnings.filterwarnings("ignore", category=DeprecationWarning, message=".*fork.*")

SYS_EXECVEAT = {"x86_64": 322, "aarch64": 281}.get(platform.machine(), -1)
_libc = ctypes.CDLL(None, use_errno=True)


class SafetyError(RuntimeError):
    pass


class Ctx:
    def __init__(self, sink: AsyncSink, profile: dict, workdir: str, *, allow_private: bool = False,
                 intensity: float = 1.0, pool_host: str = "127.0.0.1", pool_host6: str = "::1",
                 dns_port: int = 5353, control_url: str | None = None, gpu_raw_ioctl: bool = False,
                 base_env: dict | None = None):
        self.sink = sink
        self.profile = profile
        self.workdir = workdir
        self.allow_private = allow_private
        self.intensity = intensity
        self.pool_host = pool_host
        self.pool_host6 = pool_host6
        self.dns_port = dns_port
        self.control_url = control_url
        self.gpu_raw_ioctl = gpu_raw_ioctl
        self.base_env = dict(base_env or {})
        self.scenario = ""
        self._local = threading.local()
        self.pid = os.getpid()
        self.bin_dir = os.path.join(workdir, "bin")

    # -------------------------------------------------------------- eventos --
    @property
    def action_id(self) -> str:
        return getattr(self._local, "action_id", "")

    def n(self, base: int, minimum: int = 1) -> int:
        return max(minimum, int(base * self.intensity))

    def ev(self, syscall: int, name: str, *, ts_ns: int | None = None, pid: int | None = None,
           ppid: int | None = None, result: pb.Result | None = None, **labels) -> pb.Event:
        ev = pb.Event(syscall=syscall, syscall_name=name, phase=pb.COMPLETE,
                      ts_ns=ts_ns or now_ns(), pid=pid if pid is not None else os.getpid(),
                      ppid=ppid if ppid is not None else os.getppid(),
                      tid=threading.get_native_id(), scenario=self.scenario, action_id=self.action_id)
        if result is not None:
            ev.result.CopyFrom(result)
        for k, v in labels.items():
            ev.labels[k] = str(v)
        return ev

    def record(self, ev: pb.Event) -> pb.Event:
        return self.sink.emit(ev)

    @contextlib.contextmanager
    def action(self, name: str, **labels):
        prev = self.action_id
        self._local.action_id = f"{self.scenario}:{name}:{new_id()[:8]}"
        start = self.ev(pb.MARKER, "action_start", action=name, **labels)
        self.record(start)
        try:
            yield self._local.action_id
        finally:
            self.record(self.ev(pb.MARKER, "action_end", action=name, **labels))
            self._local.action_id = prev

    # -------------------------------------------------------------- execve --
    def env(self, extra: dict | None = None, inherit: bool = True) -> dict:
        env = dict(os.environ) if inherit else {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
        env.update(self.base_env)
        if extra:
            env.update(extra)
        return env

    def spawn(self, path: str, argv: list[str], env: dict | None = None, *, cwd: str | None = None,
              wait: bool = True, timeout: float = 30, stdout=subprocess.DEVNULL, pass_fds=(),
              **labels) -> subprocess.Popen | None:
        """fork/vfork + execve via subprocess; registra CLONE e EXECVE."""
        env = self.env() if env is None else env
        ts = now_ns()
        try:
            proc = subprocess.Popen(argv, executable=path, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                    stdout=stdout, stderr=subprocess.DEVNULL, close_fds=True,
                                    pass_fds=pass_fds)
            res, child = make_result(0), proc.pid
        except OSError as exc:
            proc, child = None, 0
            res = make_result(-1, exc.errno or 0)
        resolved = path if "/" in path else (shutil.which(path, path=env.get("PATH")) or path)
        if child:
            self.record(self.ev(pb.CLONE, "clone", ts_ns=ts, child_pid=child, **labels))
        ev = self.ev(pb.EXECVE, "execve", ts_ns=ts + 1, pid=child, ppid=os.getpid(), result=res, **labels)
        fill_exec(ev, resolved, argv, env)
        ev.labels["requested_path"] = path
        self.record(ev)
        if proc is not None and wait:
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        return proc

    def execveat(self, dirfd_path: str, name: str, argv: list[str], env: dict, **labels) -> None:
        """execveat(dirfd, nome_relativo, ...) — variante de syscall coberta por ponto próprio no gVisor."""
        if SYS_EXECVEAT < 0:
            return
        dirfd = os.open(dirfd_path, os.O_RDONLY | os.O_DIRECTORY)
        c_argv = (ctypes.c_char_p * (len(argv) + 1))(*[a.encode() for a in argv], None)
        items = [f"{k}={v}".encode() for k, v in env.items()]
        c_env = (ctypes.c_char_p * (len(items) + 1))(*items, None)
        r, w = os.pipe()
        ts = now_ns()
        pid = os.fork()
        if pid == 0:  # filho: apenas syscalls cruas, nada de Python de alto nível
            os.close(r)
            fcntl.fcntl(w, fcntl.F_SETFD, fcntl.FD_CLOEXEC)
            _libc.syscall(SYS_EXECVEAT, dirfd, name.encode(), c_argv, c_env, 0)
            os.write(w, str(ctypes.get_errno()).encode())
            os._exit(127)
        os.close(w)
        err_s = os.read(r, 32)
        os.close(r)
        os.waitpid(pid, 0)
        os.close(dirfd)
        err = int(err_s) if err_s else 0
        self.record(self.ev(pb.CLONE, "clone", ts_ns=ts, child_pid=pid, **labels))
        ev = self.ev(pb.EXECVEAT, "execveat", ts_ns=ts + 1, pid=pid, ppid=os.getpid(),
                     result=make_result(-1 if err else 0, err), **labels)
        fill_exec(ev, os.path.join(dirfd_path, name), argv, env)
        ev.labels["relative_name"] = name
        self.record(ev)

    # -------------------------------------------------------------- rede ----
    def guard(self, ip: str) -> None:
        if not is_safe_destination(ip, self.allow_private):
            raise SafetyError(f"destino {ip} bloqueado: o laboratório só conecta em loopback"
                              f"{' ou rede privada' if self.allow_private else ''}")

    def sock(self, domain: int, stype: int, proto: int = 0, **labels) -> socket.socket | None:
        ts = now_ns()
        try:
            s = socket.socket(domain, stype, proto)
            res = make_result(s.fileno())
        except OSError as exc:
            s, res = None, make_result(-1, exc.errno or 0)
        ev = self.ev(pb.SOCKET, "socket", ts_ns=ts, result=res, **labels)
        ev.net.CopyFrom(pb.NetInfo(family=family_name(domain), domain=domain, sock_type=stype & 0xF,
                                   protocol=proto, fd=s.fileno() if s else -1))
        self.record(ev)
        return s

    def connect(self, s: socket.socket, ip: str, port: int, **labels) -> int:
        self.guard(ip)
        ts = now_ns()
        err = 0
        try:
            s.connect((ip, port))
        except OSError as exc:
            err = exc.errno or 0
        ev = self.ev(pb.CONNECT, "connect", ts_ns=ts, result=make_result(-1 if err else 0, err), **labels)
        ev.net.CopyFrom(pb.NetInfo(family=family_name(s.family), domain=int(s.family),
                                   sock_type=int(s.type) & 0xF, dst_ip=ip, dst_port=port, fd=s.fileno()))
        self.record(ev)
        return err

    def tcp(self, ip: str, port: int, **labels) -> tuple[socket.socket | None, int]:
        self.guard(ip)
        fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
        s = self.sock(fam, socket.SOCK_STREAM, **labels)
        if s is None:
            return None, -1
        err = self.connect(s, ip, port, **labels)
        return s, err

    def sendto(self, s: socket.socket, data: bytes, ip: str, port: int, **labels) -> None:
        self.guard(ip)
        ts = now_ns()
        err = 0
        try:
            s.sendto(data, (ip, port))
        except OSError as exc:
            err = exc.errno or 0
        ev = self.ev(pb.SENDTO, "sendto", ts_ns=ts, result=make_result(-1 if err else len(data), err),
                     bytes=len(data), **labels)
        ev.net.CopyFrom(pb.NetInfo(family=family_name(s.family), domain=int(s.family),
                                   sock_type=int(s.type) & 0xF, dst_ip=ip, dst_port=port, fd=s.fileno()))
        self.record(ev)

    @staticmethod
    def recv_line(s: socket.socket, timeout: float = 3.0, _buf: dict = {}) -> bytes:
        key = id(s)
        buf = _buf.get(key, b"")
        while b"\n" not in buf:
            r, _, _ = select.select([s], [], [], timeout)
            if not r:
                break
            try:
                chunk = s.recv(65536)
            except OSError:
                chunk = b""
            if not chunk:
                break
            buf += chunk
        line, sep, rest = buf.partition(b"\n")
        _buf[key] = rest
        return line if sep else buf

    # -------------------------------------------------------- dispositivo ---
    def open_dev(self, path: str, flags: int = os.O_RDWR | os.O_CLOEXEC, **labels) -> int:
        ts = now_ns()
        try:
            fd = os.open(path, flags)
            res = make_result(fd)
        except OSError as exc:
            fd, res = -1, make_result(-1, exc.errno or 0)
        ev = self.ev(pb.OPENAT, "openat", ts_ns=ts, result=res, **labels)
        ev.exe_path = path
        ev.device.path = path
        ev.device.fd = fd
        if fd >= 0:
            st = os.fstat(fd)
            if stat.S_ISCHR(st.st_mode):
                ev.device.rdev, ev.device.major, ev.device.minor = st.st_rdev, os.major(st.st_rdev), os.minor(st.st_rdev)
        self.record(ev)
        return fd

    def ioctl(self, fd: int, request: int, arg: bytearray | int = 0, dev_path: str = "", **labels) -> int:
        ts = now_ns()
        err = 0
        try:
            fcntl.ioctl(fd, request, arg, True) if isinstance(arg, bytearray) else fcntl.ioctl(fd, request, arg)
            ret = 0
        except OSError as exc:
            err, ret = exc.errno or 0, -1
        ev = self.ev(pb.IOCTL, "ioctl", ts_ns=ts, result=make_result(ret, err), **labels)
        ev.ioctl.CopyFrom(decode_ioctl(request))
        ev.device.fd = fd
        ev.device.path = dev_path
        self.record(ev)
        return err

    def gpu_api(self, api: str, ok: bool, detail: str = "", ts_ns: int | None = None, **labels) -> None:
        self.record(self.ev(pb.GPU_API, api, ts_ns=ts_ns, result=make_result(0 if ok else -1),
                            detail=detail[:512], **labels))
