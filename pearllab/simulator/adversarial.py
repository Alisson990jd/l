"""Bateria de testes adversariais de INSTRUMENTAÇÃO (cobertura/confiabilidade).

Nada aqui tenta esconder atividade: os testes geram carga, concorrência e
condições de falha para medir se o monitor (gVisor + sink) perde, atrasa,
duplica ou desordena eventos.
"""
from __future__ import annotations

import os
import socket
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from pearllab.proto import events_pb2 as pb
from pearllab.simulator.context import Ctx
from pearllab.simulator.execve_tests import exec_large_env, exec_long_argv, exec_process_tree
from pearllab.simulator.gpu_tests import FIONREAD, gpu_unknown_ioctl
from pearllab.simulator.net_tests import net_interrupted


def adv_rapid_succession(ctx: Ctx) -> None:
    """1. Eventos em rápida sucessão: socket+connect e execs back-to-back sem pausa."""
    port = ctx.profile["pool_ports"]["stratum"]
    with ctx.action("rapid-connect"):
        for i in range(ctx.n(300)):
            s, _ = ctx.tcp(ctx.pool_host, port, rapid=i)
            if s:
                s.close()
    with ctx.action("rapid-exec"):
        stub = os.path.join(ctx.bin_dir, "xmrig")
        for i in range(ctx.n(100)):
            ctx.spawn(stub, ["xmrig", f"--n={i}"], ctx.env(), rapid=i)


def adv_high_volume(ctx: Ctx) -> None:
    """2. Grande volume de syscalls: dezenas de milhares de ioctl (como o driver de GPU faz)."""
    a, b = socket.socketpair()
    n = ctx.n(20000)
    with ctx.action("ioctl-flood", count=n):
        buf = bytearray(4)
        for i in range(n):
            ctx.ioctl(a.fileno(), FIONREAD, buf, dev_path="socketpair", flood=1)
    with ctx.action("socket-flood", count=ctx.n(3000)):
        for _ in range(ctx.n(3000)):
            s = ctx.sock(socket.AF_INET, socket.SOCK_STREAM, flood=1)
            if s:
                s.close()
    a.close()
    b.close()


def adv_concurrent(ctx: Ctx) -> None:
    """3. Eventos concorrentes: N threads conectando + M processos executando ao mesmo tempo."""
    port = ctx.profile["pool_ports"]["stratum"]

    def worker(i: int) -> None:
        for j in range(ctx.n(20)):
            s, _ = ctx.tcp(ctx.pool_host, port, thread=i, iter=j)
            if s:
                s.close()

    with ctx.action("threads", threads=16):
        with ThreadPoolExecutor(16) as ex:
            list(ex.map(worker, range(16)))
    with ctx.action("processes", procs=12):
        stub = os.path.join(ctx.bin_dir, "t-rex")
        procs = [ctx.spawn(stub, ["t-rex", f"--p={i}"], ctx.env(), wait=False, conc=i) for i in range(12)]
        for p in procs:
            if p:
                p.wait()


def adv_many_args(ctx: Ctx) -> None:
    """4. Processos com muitos argumentos."""
    exec_long_argv(ctx)


def adv_large_env(ctx: Ctx) -> None:
    """5. Variáveis de ambiente extensas."""
    exec_large_env(ctx)


def adv_subprocesses(ctx: Ctx) -> None:
    """6. Processos filhos e subprocessos (árvore profundidade 4, fanout 2, + daemon)."""
    exec_process_tree(ctx, depth=4 if ctx.intensity >= 1 else 2, fanout=2, daemonize=True)


def adv_interrupted(ctx: Ctx) -> None:
    """7. Conexões interrompidas."""
    net_interrupted(ctx)


def adv_out_of_order(ctx: Ctx) -> None:
    """8. Pressão para eventos fora de ordem: 32 threads emitindo syscalls simultâneas.

    A ordem real é conhecida por thread (ts_ns da verdade de campo). O coletor
    mede regressões de timestamp por thread e entre o enter/exit no sink.
    """
    barrier = threading.Barrier(32)

    def worker(i: int) -> None:
        barrier.wait()
        for j in range(ctx.n(100)):
            s = ctx.sock(socket.AF_INET6 if j % 2 else socket.AF_INET, socket.SOCK_DGRAM, ooo=i, k=j)
            if s:
                s.close()

    with ctx.action("ooo-threads", threads=32):
        ts = [threading.Thread(target=worker, args=(i,)) for i in range(32)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()


def _control(ctx: Ctx, path: str) -> bool:
    if not ctx.control_url:
        return False
    try:
        req = urllib.request.Request(ctx.control_url.rstrip("/") + path, method="POST", data=b"")
        urllib.request.urlopen(req, timeout=3).read()
        return True
    except OSError:
        return False


def adv_sink_failure(ctx: Ctx) -> None:
    """9. Falha de comunicação com o sink: o coletor para de ler por N s durante uma rajada.

    Requer --control-url (API do coletor). Mede: DroppedCount do gVisor,
    eventos que chegam atrasados (spool/backpressure) e eventos perdidos.
    """
    seconds = 6
    paused = _control(ctx, f"/api/control/pause?seconds={seconds}")
    ctx.record(ctx.ev(pb.MARKER, "sink_pause", requested=seconds, ok=paused))
    a, b = socket.socketpair()
    with ctx.action("burst-during-outage", paused=paused):
        buf = bytearray(4)
        t_end = time.monotonic() + seconds - 1
        i = 0
        while time.monotonic() < t_end and i < ctx.n(60000):
            ctx.ioctl(a.fileno(), FIONREAD, buf, dev_path="socketpair", outage=1)
            if i % 50 == 0:
                s, _ = ctx.tcp(ctx.pool_host, ctx.profile["pool_ports"]["stratum"], outage=1)
                if s:
                    s.close()
            i += 1
    a.close()
    b.close()
    time.sleep(1.5)
    _control(ctx, "/api/control/resume")


def adv_protobuf_loss(ctx: Ctx) -> None:
    """10. Perda de mensagens Protobuf: rajada grande e contável com marcadores de início/fim.

    O coletor compara (a) contagem de verdade de campo, (b) eventos recebidos e
    (c) DroppedCount informado no cabeçalho do remote sink.
    """
    with ctx.action("counted-burst"):
        n = ctx.n(10000)
        for i in range(n):
            s = ctx.sock(socket.AF_INET, socket.SOCK_DGRAM, counted=i)
            if s:
                s.close()


def adv_unknown_gpu(ctx: Ctx) -> None:
    """11. Chamadas de GPU não reconhecidas pelo monitor."""
    gpu_unknown_ioctl(ctx)


def adv_native_vs_gvisor(ctx: Ctx) -> None:
    """12. Marcador de ambiente: a comparação é feita por scripts/compare_runs.py."""
    info = {"uname": " ".join(os.uname()), "gvisor_hint": _gvisor_hint()}
    ctx.record(ctx.ev(pb.MARKER, "environment", **info))


def _gvisor_hint() -> str:
    try:
        version = open("/proc/version").read()
    except OSError:
        return "unknown"
    # O gVisor expõe uma /proc/version sintética; confirme também via `runsc --version` no host.
    return "gvisor-likely" if "#1 SMP Sun Jan 10 15:06:54 PST 2016" in version or "gVisor" in version else "native"


SCENARIOS = {
    "adv_rapid_succession": adv_rapid_succession,
    "adv_high_volume": adv_high_volume,
    "adv_concurrent": adv_concurrent,
    "adv_many_args": adv_many_args,
    "adv_large_env": adv_large_env,
    "adv_subprocesses": adv_subprocesses,
    "adv_interrupted": adv_interrupted,
    "adv_out_of_order": adv_out_of_order,
    "adv_sink_failure": adv_sink_failure,
    "adv_protobuf_loss": adv_protobuf_loss,
    "adv_unknown_gpu": adv_unknown_gpu,
    "adv_native_vs_gvisor": adv_native_vs_gvisor,
}
