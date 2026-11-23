"""Parser (best-effort) do log de debug do runsc com `--strace` -> eventos RUNSC_STRACE_LOG.

Usado para a coluna "Interceptado": prova de que o Sentry viu a syscall,
independentemente de o evento ter chegado ao sink. Formato típico (pode variar
entre versões; ajuste as regex se necessário):

  I1123 10:00:00.123456  1 strace.go:567] [   2:   2] python3 E connect(0x3 socket:[5], 0x7f.. {Family: AF_INET, Addr: 127.0.0.1, Port: 3333}, 0x10)
  I1123 10:00:00.123500  1 strace.go:605] [   2:   2] python3 X connect(0x3 ...) = 0 (0x0) (25µs)
"""
from __future__ import annotations

import datetime as _dt
import re

from pearllab.common.events import SYSCALL_BY_NAME, decode_ioctl, normalize_ip
from pearllab.proto import events_pb2 as pb

_RE = re.compile(r"^[IWED](?P<md>\d{4}) (?P<hms>\d\d:\d\d:\d\d\.\d+)\s+\d+\s+\S+\]\s+\[\s*(?P<tid>\d+):\s*(?P<tgid>\d+)\]"
                 r"\s+(?P<comm>\S+)\s+(?P<ex>[EX])\s+(?P<name>\w+)\((?P<args>.*)$")
_RET = re.compile(r"\)\s*=\s*(?P<ret>-?\w+)(?:\s*\((?P<hex>0x[0-9a-f]+)\))?(?:\s+errno=(?P<errno>\d+))?")


def parse_runsc_log(path: str, year: int | None = None) -> list[pb.Event]:
    year = year or _dt.datetime.now().year
    out = []
    with open(path, errors="replace") as fh:
        for line in fh:
            m = _RE.match(line)
            if not m or m["ex"] != "X":  # usa a saída (tem resultado); a entrada é redundante
                continue
            sc = SYSCALL_BY_NAME.get(m["name"])
            if sc is None:
                continue
            try:
                ts = _dt.datetime.strptime(f"{year}{m['md']} {m['hms']}", "%Y%m%d %H:%M:%S.%f").timestamp()
            except ValueError:
                ts = 0
            ev = pb.Event(source=pb.RUNSC_STRACE_LOG, syscall=sc, syscall_name=m["name"], phase=pb.COMPLETE,
                          ts_ns=int(ts * 1e9), tid=int(m["tid"]), pid=int(m["tgid"]), process_name=m["comm"])
            args = m["args"]
            rm = _RET.search(args)
            if rm:
                err = int(rm["errno"]) if rm["errno"] else 0
                try:
                    ret = int(rm["ret"], 0)
                except ValueError:
                    ret = 0
                ev.result.CopyFrom(pb.Result(known=True, retval=ret, err=err))
            if sc in (pb.EXECVE, pb.EXECVEAT, pb.OPENAT):
                pm = re.search(r'"([^"]*)"', args) or re.search(r"\s(/\S+)", args)
                if pm:
                    ev.exe_path = pm.group(1)
                    ev.device.path = pm.group(1)
                if sc == pb.OPENAT and ev.result.known and ev.result.retval >= 0:
                    ev.device.fd = ev.result.retval
            elif sc in (pb.CONNECT, pb.SENDTO):
                am = re.search(r"Addr:\s*\[?([0-9a-fA-F:.]+)\]?,\s*Port:\s*(\d+)", args)
                if am:
                    ev.net.dst_ip, ev.net.dst_port = normalize_ip(am.group(1)), int(am.group(2))
            elif sc == pb.SOCKET:
                fm = re.match(r"\s*(AF_\w+)", args)
                if fm:
                    import socket as _s
                    ev.net.domain = int(getattr(_s, fm.group(1), 0))
                tm = re.search(r"(SOCK_\w+)", args)
                if tm:
                    import socket as _s
                    ev.net.sock_type = int(getattr(_s, tm.group(1), 0)) & 0xF
            elif sc == pb.IOCTL:
                im = re.match(r"\s*(0x[0-9a-f]+)\s*(\S*)\s*,\s*(0x[0-9a-f]+)", args)
                if im:
                    ev.device.fd = int(im.group(1), 16)
                    ev.device.path = im.group(2) if im.group(2).startswith("/") else ""
                    ev.ioctl.CopyFrom(decode_ioctl(int(im.group(3), 16)))
            elif sc == pb.CLONE and ev.result.known and ev.result.retval > 0:
                ev.labels["child_pid"] = str(ev.result.retval)
            out.append(ev)
    return out
