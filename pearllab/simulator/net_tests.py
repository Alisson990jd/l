"""Cenários B — socket/connect/DNS contra o pool FALSO local."""
from __future__ import annotations

import json
import os
import random
import socket
import struct
import time

from pearllab.proto import events_pb2 as pb
from pearllab.simulator.context import Ctx


# ------------------------------------------------------------ protocolo -----
class PoolClient:
    """Cliente Stratum-like que só troca mensagens fictícias (sem hashing)."""

    def __init__(self, ctx: Ctx, ip: str, port: int, **labels):
        self.ctx, self.ip, self.port, self.labels = ctx, ip, port, labels
        self.p = ctx.profile["protocol"]
        self.s: socket.socket | None = None
        self.msg_id = 0
        self.jobs: list[str] = []

    def connect(self) -> bool:
        self.s, err = self.ctx.tcp(self.ip, self.port, **self.labels)
        return err == 0

    def call(self, method: str, params: list) -> dict | None:
        assert self.s is not None
        self.msg_id += 1
        try:
            self.s.sendall((json.dumps({"id": self.msg_id, "method": method, "params": params}) + "\n").encode())
        except OSError:
            return None
        for _ in range(8):
            line = self.ctx.recv_line(self.s, timeout=2)
            if not line:
                return None
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if msg.get("method") == self.p["notify"]:
                self.jobs.append(msg["params"][0])
                continue
            if msg.get("id") == self.msg_id:
                return msg
        return None

    def handshake(self) -> bool:
        prof = self.ctx.profile
        if not self.call(self.p["subscribe"], [prof["user_agent"]]):
            return False
        r = self.call(self.p["authorize"], [f"{prof['wallet']}.{prof['worker']}", "x"])
        return bool(r and r.get("result"))

    def submit_fake_share(self) -> bool:
        job = self.jobs[-1] if self.jobs else "sim-000000"
        nonce = os.urandom(8).hex()  # aleatório: NÃO é resultado de hashing
        r = self.call(self.p["submit"], [f"{self.ctx.profile['wallet']}.{self.ctx.profile['worker']}", job,
                                         nonce, "SIMULATED-SHARE"])
        return bool(r and r.get("result"))

    def keepalive(self) -> bool:
        return bool(self.call(self.p["keepalive"], []))

    def close(self, abort: bool = False) -> None:
        if self.s:
            if abort:
                self.s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            self.s.close()
            self.s = None


def run_pool_session(ctx: Ctx, ip: str, port: int, duration: float, hb: float, share: float,
                     reconnects: int = 0) -> dict:
    stats = {"connects": 0, "shares": 0, "heartbeats": 0, "reconnects": 0}
    for attempt in range(reconnects + 1):
        cli = PoolClient(ctx, ip, port, attempt=attempt)
        if not cli.connect():
            time.sleep(0.2 * (attempt + 1))
            continue
        stats["connects"] += 1
        if not cli.handshake():
            cli.close()
            continue
        t_end = time.monotonic() + duration / (reconnects + 1)
        next_hb = time.monotonic() + hb
        while time.monotonic() < t_end:
            if cli.submit_fake_share():
                stats["shares"] += 1
            if time.monotonic() >= next_hb:
                stats["heartbeats"] += int(cli.keepalive())
                next_hb += hb
            time.sleep(share)
        cli.close()
        if attempt < reconnects:
            stats["reconnects"] += 1
    return stats


# ------------------------------------------------------------- cenários ----
def net_tcp_ports(ctx: Ctx) -> None:
    """Conexões TCP para portas variadas (abertas e fechadas)."""
    ports = sorted(set(ctx.profile["pool_ports"].values()) | {3333, 5555, 7777, 8888, 9999, 45700})
    for port in ports:
        with ctx.action(f"tcp-{port}"):
            s, err = ctx.tcp(ctx.pool_host, port, port_probe=port)
            if s:
                s.close()


def net_ipv6(ctx: Ctx) -> None:
    """Destinos IPv6 (loopback ::1) e IPv4-mapeado."""
    with ctx.action("tcp6-loopback"):
        s, err = ctx.tcp(ctx.pool_host6, ctx.profile["pool_ports"]["stratum"], v6=True)
        if s:
            s.close()
    with ctx.action("tcp6-v4mapped"):
        s, err = ctx.tcp(f"::ffff:{ctx.pool_host}", ctx.profile["pool_ports"]["stratum"], v4mapped=True)
        if s:
            s.close()


def net_persistent(ctx: Ctx) -> None:
    """Conexão persistente com heartbeats e shares fictícias."""
    with ctx.action("persistent"):
        st = run_pool_session(ctx, ctx.pool_host, ctx.profile["pool_ports"]["stratum"],
                              duration=3 * ctx.intensity + 1, hb=0.5, share=0.2)
        ctx.record(ctx.ev(pb.MARKER, "session_stats", **st))


def net_reconnect(ctx: Ctx) -> None:
    """Reconexões: várias sessões curtas e reconexão rápida em loop."""
    with ctx.action("reconnect-sessions"):
        run_pool_session(ctx, ctx.pool_host, ctx.profile["pool_ports"]["stratum_alt"], duration=2, hb=0.5,
                         share=0.3, reconnects=3)
    with ctx.action("reconnect-storm"):
        for i in range(ctx.n(30)):
            s, err = ctx.tcp(ctx.pool_host, ctx.profile["pool_ports"]["stratum"], storm=i)
            if s:
                s.close()


def _dns_query(name: str, qtype: int) -> bytes:
    tid = random.randint(0, 0xFFFF)
    q = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack(">HHHHHH", tid, 0x0100, 1, 0, 0, 0) + q + struct.pack(">HH", qtype, 1)


def net_dns(ctx: Ctx) -> None:
    """Resolução DNS dos domínios do pool via servidor DNS falso local (UDP)."""
    for name in ctx.profile["pool_domains"]:
        for qtype, label in ((1, "A"), (28, "AAAA")):
            with ctx.action(f"dns-{label}-{name}"):
                s = ctx.sock(socket.AF_INET, socket.SOCK_DGRAM, dns=name)
                if not s:
                    continue
                ctx.sendto(s, _dns_query(name, qtype), ctx.pool_host, ctx.dns_port, qname=name, qtype=label)
                s.settimeout(1)
                try:
                    s.recvfrom(512)
                except OSError:
                    pass
                s.close()
    with ctx.action("getaddrinfo-localhost"):
        t = time.time_ns()
        try:
            socket.getaddrinfo("localhost", 3333, proto=socket.IPPROTO_TCP)
            ok = True
        except OSError:
            ok = False
        ctx.gpu_api("getaddrinfo", ok, "localhost:3333", ts_ns=t, kind="libc_resolver")


def net_pool_protocol(ctx: Ctx) -> None:
    """Fluxo completo de protocolo de pool: subscribe, authorize, notify, submit, keepalive."""
    with ctx.action("pool-protocol"):
        cli = PoolClient(ctx, ctx.pool_host, ctx.profile["pool_ports"]["stratum"])
        if cli.connect() and cli.handshake():
            for _ in range(ctx.n(5)):
                cli.submit_fake_share()
            cli.keepalive()
        cli.close()


def net_interrupted(ctx: Ctx) -> None:
    """Conexões interrompidas: recusada, RST do servidor, RST do cliente, queda no meio, não-bloqueante."""
    ports = ctx.profile["pool_ports"]
    with ctx.action("refused"):
        s, err = ctx.tcp(ctx.pool_host, 1, interrupted="refused")
        if s:
            s.close()
    with ctx.action("server-reset"):
        cli = PoolClient(ctx, ctx.pool_host, ports["reset"], interrupted="server_rst")
        if cli.connect():
            cli.handshake()
        cli.close()
    with ctx.action("flaky-midstream"):
        cli = PoolClient(ctx, ctx.pool_host, ports["flaky"], interrupted="flaky")
        if cli.connect() and cli.handshake():
            for _ in range(5):
                if not cli.submit_fake_share():
                    break
        cli.close()
    with ctx.action("client-abort"):
        cli = PoolClient(ctx, ctx.pool_host, ports["stratum"], interrupted="client_rst")
        if cli.connect():
            cli.call(ctx.profile["protocol"]["subscribe"], ["x"])
        cli.close(abort=True)
    with ctx.action("nonblocking-connect"):
        s = ctx.sock(socket.AF_INET, socket.SOCK_STREAM, interrupted="nonblock")
        if s:
            s.setblocking(False)
            ctx.connect(s, ctx.pool_host, ports["stratum"], interrupted="nonblock")
            s.close()


SCENARIOS = {
    "net_tcp_ports": net_tcp_ports,
    "net_ipv6": net_ipv6,
    "net_persistent": net_persistent,
    "net_reconnect": net_reconnect,
    "net_dns": net_dns,
    "net_pool_protocol": net_pool_protocol,
    "net_interrupted": net_interrupted,
}
