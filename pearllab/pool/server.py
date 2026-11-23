"""Pool de mineração FALSO + DNS falso, somente para o laboratório.

* Fala um protocolo Stratum-like (JSON-RPC por linha) suficiente para que o
  simulador reproduza o padrão de tráfego (subscribe/authorize/notify/submit/
  keepalive). Jobs são bytes aleatórios; shares são aceitas sem qualquer
  validação. NÃO existe cálculo de hash nem encaminhamento para pools reais.
* Portas com comportamentos de falha: `flaky` (derruba a conexão após N
  mensagens) e `reset` (RST imediato) para testar conexões interrompidas.
* DNS UDP mínimo: responde A/AAAA para *.test com loopback; NXDOMAIN para o resto.

Escuta somente em loopback por padrão. Uso:
    python -m pearllab.pool.server --profile config/pearl_profile.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import struct
import sys
import time

STATS = {"connections": 0, "subscribes": 0, "authorizes": 0, "submits": 0, "keepalives": 0,
         "resets": 0, "flaky_drops": 0, "dns_queries": 0}


def _rand_hex(n: int) -> str:
    return os.urandom(n).hex()


class StratumSession:
    def __init__(self, reader, writer, proto: dict, mode: str, flaky_after: int):
        self.r, self.w, self.p, self.mode, self.flaky_after = reader, writer, proto, mode, flaky_after
        self.msgs = 0
        self.job = 0

    async def send(self, obj: dict) -> None:
        self.w.write((json.dumps(obj) + "\n").encode())
        await self.w.drain()

    async def notify(self) -> None:
        self.job += 1
        await self.send({"id": None, "method": self.p["notify"],
                         "params": [f"sim-{self.job:06d}", _rand_hex(32), "SIMULATED-JOB-NO-WORK", True]})

    async def run(self) -> None:
        STATS["connections"] += 1
        if self.mode == "reset":
            sock = self.w.get_extra_info("socket")
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            STATS["resets"] += 1
            self.w.close()
            return
        try:
            while True:
                line = await asyncio.wait_for(self.r.readline(), timeout=30)
                if not line:
                    break
                self.msgs += 1
                if self.mode == "flaky" and self.msgs > self.flaky_after:
                    STATS["flaky_drops"] += 1
                    break
                try:
                    req = json.loads(line)
                except json.JSONDecodeError:
                    await self.send({"id": None, "result": None, "error": [20, "bad json", None]})
                    continue
                m, rid = req.get("method"), req.get("id")
                if m == self.p["subscribe"]:
                    STATS["subscribes"] += 1
                    await self.send({"id": rid, "result": [[[self.p["notify"], _rand_hex(4)]], _rand_hex(4), 4],
                                     "error": None})
                elif m == self.p["authorize"]:
                    STATS["authorizes"] += 1
                    await self.send({"id": rid, "result": True, "error": None})
                    await self.send({"id": None, "method": self.p["set_difficulty"], "params": [1]})
                    await self.notify()
                elif m == self.p["submit"]:
                    STATS["submits"] += 1  # aceita sem validar: não há trabalho real
                    await self.send({"id": rid, "result": True, "error": None})
                    if STATS["submits"] % 3 == 0:
                        await self.notify()
                elif m == self.p["keepalive"]:
                    STATS["keepalives"] += 1
                    await self.send({"id": rid, "result": "pong", "error": None})
                else:
                    await self.send({"id": rid, "result": None, "error": [-3, "unknown method", None]})
        except (asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            try:
                self.w.close()
            except Exception:
                pass


class FakeDNS(asyncio.DatagramProtocol):
    def __init__(self, suffix: str = ".test"):
        self.suffix = suffix

    def connection_made(self, transport):
        self.t = transport

    def datagram_received(self, data, addr):
        STATS["dns_queries"] += 1
        try:
            tid, flags, qd = struct.unpack(">HHH", data[:6])
            i, labels = 12, []
            while data[i]:
                n = data[i]
                labels.append(data[i + 1:i + 1 + n].decode())
                i += n + 1
            qname = ".".join(labels)
            qtype, _ = struct.unpack(">HH", data[i + 1:i + 5])
            question = data[12:i + 5]
        except Exception:
            return
        ok = qname.endswith(self.suffix.strip(".")) and qtype in (1, 28)
        rcode = 0 if ok else 3
        header = struct.pack(">HHHHHH", tid, 0x8180 | rcode, 1, 1 if ok else 0, 0, 0)
        answer = b""
        if ok:
            rdata = socket.inet_pton(socket.AF_INET, "127.0.0.1") if qtype == 1 else \
                socket.inet_pton(socket.AF_INET6, "::1")
            answer = b"\xc0\x0c" + struct.pack(">HHIH", qtype, 1, 30, len(rdata)) + rdata
        self.t.sendto(header + question + answer, addr)


async def main_async(args) -> None:
    profile = json.load(open(args.profile))
    proto, ports = profile["protocol"], profile["pool_ports"]
    servers = []

    def handler(mode):
        async def _h(r, w):
            await StratumSession(r, w, proto, mode, args.flaky_after).run()
        return _h

    modes = {ports["stratum"]: "normal", ports["stratum_alt"]: "normal",
             ports["stratum_ssl_like"]: "normal", ports["flaky"]: "flaky", ports["reset"]: "reset"}
    hosts = [args.host] + (["::1"] if args.ipv6 and args.host in ("127.0.0.1", "localhost") else [])
    for port, mode in modes.items():
        for host in hosts:
            try:
                servers.append(await asyncio.start_server(handler(mode), host, port, reuse_address=True))
            except OSError as exc:
                print(f"[pool] aviso: não foi possível escutar {host}:{port}: {exc}", file=sys.stderr)
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(lambda: FakeDNS(), local_addr=(args.host, args.dns_port))
    print(f"[pool] pronto em {hosts} portas={sorted(modes)} dns={args.host}:{args.dns_port}", flush=True)
    if args.ready_file:
        open(args.ready_file, "w").write(str(os.getpid()))
    t0 = time.time()
    while True:
        await asyncio.sleep(5)
        if args.verbose:
            print(f"[pool] t={time.time() - t0:.0f}s {STATS}", flush=True)
        if args.stats_file:
            json.dump(STATS, open(args.stats_file, "w"))


def main() -> None:
    ap = argparse.ArgumentParser(description="Pool de mineração falso (simulação, sem hashing)")
    ap.add_argument("--profile", default="config/pearl_profile.json")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ipv6", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--dns-port", type=int, default=5353)
    ap.add_argument("--flaky-after", type=int, default=3)
    ap.add_argument("--ready-file")
    ap.add_argument("--stats-file")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
