"""Parser da saída de `strace -f -ttt -v -s N -e raw=ioctl` para eventos normalizados."""
from __future__ import annotations

import re
import socket

from pearllab.common.events import SYSCALL_BY_NAME, decode_ioctl, errname, family_name, normalize_ip
from pearllab.proto import events_pb2 as pb

STRACE_TRACE_SET = ("execve,execveat,clone,clone3,fork,vfork,socket,connect,open,openat,openat2,"
                    "ioctl,sendto,sendmsg,close")

_LINE = re.compile(r"^(?P<tid>\d+)\s+(?P<ts>\d+\.\d+)\s+(?P<rest>.*)$")
_RESUMED = re.compile(r"^<\.\.\. (?P<name>\w+) resumed>(?P<tail>.*)$")
_CALL = re.compile(r"^(?P<name>\w+)\((?P<tail>.*)$")
_RET = re.compile(r"^\s*=\s*(?P<ret>-?\d+|0x[0-9a-f]+|\?)(?:\s+(?P<err>E[A-Z0-9]+))?")
_EXIT = re.compile(r"^\+\+\+ (exited with (?P<code>\d+)|killed by (?P<sig>\w+)).*\+\+\+$")

_ESC = {"n": b"\n", "t": b"\t", "r": b"\r", "v": b"\v", "f": b"\f", '"': b'"', "\\": b"\\", "a": b"\a",
        "b": b"\b"}


def unescape(s: str) -> str:
    out = bytearray()
    i = 0
    while i < len(s):
        c = s[i]
        if c != "\\" or i + 1 >= len(s):
            out += c.encode("utf-8", "surrogateescape")
            i += 1
            continue
        n = s[i + 1]
        if n == "x":
            out.append(int(s[i + 2:i + 4], 16))
            i += 4
        elif n.isdigit():
            j = i + 1
            while j < len(s) and j < i + 4 and s[j] in "01234567":
                j += 1
            out.append(int(s[i + 1:j], 8) & 0xFF)
            i = j
        else:
            out += _ESC.get(n, n.encode())
            i += 2
    return out.decode("utf-8", "surrogateescape")


def split_args(s: str) -> tuple[list[str], str]:
    """Divide argumentos de topo até o ')' de fechamento. Retorna (args, resto)."""
    args, depth, cur, i, inq = [], 0, [], 0, False
    while i < len(s):
        c = s[i]
        if inq:
            cur.append(c)
            if c == "\\":
                cur.append(s[i + 1] if i + 1 < len(s) else "")
                i += 2
                continue
            if c == '"':
                inq = False
        elif c == '"':
            inq = True
            cur.append(c)
        elif c == "/" and s.startswith("/*", i):
            j = s.find("*/", i)
            j = len(s) if j < 0 else j + 2
            cur.append(s[i:j])
            i = j
            continue
        elif c in "[{(":
            depth += 1
            cur.append(c)
        elif c in "]})":
            if depth == 0 and c == ")":
                args.append("".join(cur).strip())
                return [a for a in args if a != ""], s[i + 1:]
            depth -= 1
            cur.append(c)
        elif c == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    if cur:
        args.append("".join(cur).strip())
    return args, ""


_STR = re.compile(r'"((?:[^"\\]|\\.)*)"(\.\.\.)?')


def parse_string(tok: str) -> str:
    m = _STR.search(tok)
    return unescape(m.group(1)) if m else tok


def parse_str_array(tok: str) -> tuple[list[str], int | None]:
    tok = tok.strip()
    m = re.match(r"^0x[0-9a-f]+ /\* (\d+) vars? \*/$", tok)
    if m:
        return [], int(m.group(1))
    if not tok.startswith("["):
        return [], None
    items = [unescape(x.group(1)) for x in _STR.finditer(tok)]
    more = re.search(r"\.\.\. /\* (\d+) entries", tok)
    return items, len(items) + (int(more.group(1)) if more else 0)


def _const(tok: str, mod=socket) -> int:
    tok = tok.strip()
    total = 0
    for part in tok.split("|"):
        part = part.strip()
        if part.startswith(("0x", "-")) or part.isdigit():
            try:
                total |= int(part, 0)
            except ValueError:
                pass
        elif hasattr(mod, part):
            total |= int(getattr(mod, part))
    return total


def parse_sockaddr(tok: str) -> tuple[str, str, int]:
    fam = re.search(r"sa_family=(AF_\w+)", tok)
    port = re.search(r"sin6?_port=htons\((\d+)\)", tok)
    ip = re.search(r'inet_addr\("([^"]+)"\)', tok) or re.search(r'inet_pton\(AF_INET6?,\s*"([^"]+)"', tok)
    path = re.search(r'sun_path="([^"]*)"', tok)
    return (fam.group(1) if fam else "", (ip.group(1) if ip else (path.group(1) if path else "")),
            int(port.group(1)) if port else 0)


class StraceState:
    """Mantém estado entre linhas: chamadas inacabadas, tid->tgid, ppid e fd->caminho."""

    def __init__(self, keep_argv: int = 64, keep_arg_len: int = 256) -> None:
        self.keep_argv, self.keep_arg_len = keep_argv, keep_arg_len
        self.unfinished: dict[int, tuple[str, str]] = {}
        self.tgid: dict[int, int] = {}
        self.ppid: dict[int, int] = {}
        self.fds: dict[tuple[int, int], str] = {}

    def group(self, tid: int) -> int:
        return self.tgid.get(tid, tid)

    def feed(self, line: str) -> pb.Event | None:
        m = _LINE.match(line.rstrip("\n"))
        if not m:
            return None
        tid, ts, rest = int(m["tid"]), m["ts"], m["rest"]
        ts_ns = int(ts.split(".")[0]) * 1_000_000_000 + int(ts.split(".")[1].ljust(9, "0")[:9])
        if rest.endswith("<unfinished ...>"):
            cm = _CALL.match(rest)
            if cm:
                self.unfinished[tid] = (cm["name"], cm["tail"][: -len("<unfinished ...>")])
            return None
        rm = _RESUMED.match(rest)
        if rm:
            name, head = self.unfinished.pop(tid, (rm["name"], ""))
            tail = head + rm["tail"]
        else:
            em = _EXIT.match(rest)
            if em:
                ev = pb.Event(syscall=pb.EXIT, syscall_name="exit", ts_ns=ts_ns, tid=tid, pid=self.group(tid))
                ev.result.CopyFrom(pb.Result(known=True, retval=int(em["code"] or -1)))
                return ev
            cm = _CALL.match(rest)
            if not cm:
                return None
            name, tail = cm["name"], cm["tail"]
        return self._build(name, tail, tid, ts_ns)

    def _build(self, name: str, tail: str, tid: int, ts_ns: int) -> pb.Event | None:
        sc = SYSCALL_BY_NAME.get(name)
        if sc is None:
            return None
        args, rest = split_args(tail)
        rm = _RET.match(rest)
        res = pb.Result(known=False)
        retval = None
        if rm and rm["ret"] != "?":
            retval = int(rm["ret"], 0)
            err = 0
            if rm["err"]:
                import errno as _e
                err = getattr(_e, rm["err"], 0)
            res = pb.Result(known=True, retval=retval, err=err, errname=errname(err) if err else "")
        pid = self.group(tid)
        ev = pb.Event(syscall=sc, syscall_name=name, phase=pb.COMPLETE, ts_ns=ts_ns, tid=tid, pid=pid,
                      ppid=self.ppid.get(pid, 0))
        ev.result.CopyFrom(res)
        try:
            self._fill(ev, name, args, retval, pid)
        except (IndexError, ValueError):
            ev.labels["parse_error"] = "1"
        return ev

    def _fill(self, ev: pb.Event, name: str, a: list[str], retval: int | None, pid: int) -> None:
        if name in ("execve", "execveat"):
            off = 1 if name == "execveat" else 0
            ev.exe_path = parse_string(a[off])
            argv, argc = parse_str_array(a[off + 1])
            env_list, envc = parse_str_array(a[off + 2]) if len(a) > off + 2 else ([], None)
            ev.argv_count = argc if argc is not None else len(argv)
            ev.argv_bytes = sum(len(x.encode("utf-8", "surrogateescape")) + 1 for x in argv)
            for x in argv[:self.keep_argv]:
                ev.argv.append(x[:self.keep_arg_len])
            ev.env_count = envc if envc is not None else len(env_list)
            from pearllab.common.events import relevant_env
            env = dict(e.split("=", 1) for e in env_list if "=" in e)
            ev.env_bytes = sum(len(e) + 1 for e in env_list)
            for k, v in relevant_env(env).items():
                ev.env[k] = v
            if name == "execveat":
                ev.labels["dirfd"] = a[0]
        elif name in ("clone", "clone3", "fork", "vfork"):
            flags = " ".join(a)
            if retval is not None and retval > 0:
                ev.labels["child_pid"] = str(retval)
                if "CLONE_THREAD" in flags:
                    self.tgid[retval] = pid
                    ev.labels["thread"] = "1"
                else:
                    self.tgid[retval] = retval
                    self.ppid[retval] = pid
        elif name == "socket":
            dom, typ, proto = _const(a[0]), _const(a[1]), _const(a[2]) if len(a) > 2 else 0
            ev.net.CopyFrom(pb.NetInfo(family=family_name(dom), domain=dom, sock_type=typ & 0xF, protocol=proto,
                                       fd=retval if retval is not None else -1))
        elif name in ("connect", "sendto", "sendmsg"):
            fd = int(a[0], 0)
            sa = a[1] if name == "connect" else (a[4] if name == "sendto" and len(a) > 4 else a[1])
            fam, ip, port = parse_sockaddr(sa)
            ev.net.CopyFrom(pb.NetInfo(family=fam, domain=getattr(socket, fam, 0) if fam else 0,
                                       dst_ip=normalize_ip(ip) if ip else "", dst_port=port, fd=fd))
        elif name in ("open", "openat", "openat2"):
            path = parse_string(a[1] if name != "open" else a[0])
            ev.exe_path = path
            ev.device.path = path
            if retval is not None and retval >= 0:
                ev.device.fd = retval
                self.fds[(pid, retval)] = path
        elif name == "close":
            fd = int(a[0], 0)
            ev.device.fd = fd
            self.fds.pop((pid, fd), None)
        elif name == "ioctl":
            fd, req = int(a[0].split()[0], 0), int(a[1].split()[0], 0)
            ev.ioctl.CopyFrom(decode_ioctl(req))
            ev.device.fd = fd
            ev.device.path = self.fds.get((pid, fd), "")
