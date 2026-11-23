"""Processo "minerador" SIMULADO (executado via script shebang com nome de minerador).

Reproduz o ciclo de vida operacional de um minerador GPU de Pearl:
  1. leitura do ambiente CUDA;  2. identificação da GPU / VRAM / capacidade;
  3. inicialização de contexto; 4. sessão com o pool (subscribe/authorize);
  5. heartbeats, recebimento de jobs fictícios e submissão de shares fictícias;
  6. reconexões.

SEPARAÇÃO RIGOROSA: não há laço de hashing, não há kernel CUDA, os "jobs" são
bytes aleatórios e as "shares" são nonces aleatórios. O pool é local e falso.
"""
from __future__ import annotations

import argparse
import json
import os

from pearllab.proto import events_pb2 as pb
from pearllab.common.telemetry import AsyncSink
from pearllab.simulator.context import Ctx
from pearllab.simulator.gpu_tests import gpu_probe_all
from pearllab.simulator.net_tests import run_pool_session


def main() -> None:
    ap = argparse.ArgumentParser(prog="pearl-miner-sim", add_help=True)
    ap.add_argument("--algo")
    ap.add_argument("--url", default="")
    ap.add_argument("--user")
    ap.add_argument("--pass", dest="password")
    ap.add_argument("--cuda", action="store_true")
    ap.add_argument("--devices")
    ap.add_argument("--api-bind")
    ap.add_argument("--no-watchdog", action="store_true")
    ap.add_argument("--donate-level")
    ap.add_argument("--selftest", action="store_true")
    a, _ = ap.parse_known_args()
    if a.selftest or os.environ.get("PEARLLAB_MINER_SELFTEST"):
        return  # usado só para testar a execução via shebang
    cfg = json.loads(os.environ.get("PEARLLAB_MINER_CFG", "{}"))
    profile = json.load(open(cfg["profile"]))
    sink = AsyncSink(cfg.get("collector"), f"miner-{os.getpid()}", pb.GROUND_TRUTH, run_id=cfg.get("run_id", ""),
                     journal_path=os.path.join(cfg["journal_dir"], f"gt-miner-{os.getpid()}.pb"))
    ctx = Ctx(sink, profile, cfg["workdir"], allow_private=cfg.get("allow_private", False),
              pool_host=cfg["pool_host"], pool_host6=cfg.get("pool_host6", "::1"))
    ctx.scenario = "pearl_profile"
    try:
        with ctx.action("miner-env"):
            env = {k: v for k, v in os.environ.items() if k.startswith(("CUDA_", "NVIDIA_", "GPU_"))}
            ctx.record(ctx.ev(pb.MARKER, "cuda_env_seen", vars=",".join(sorted(env))))
        with ctx.action("miner-gpu-init"):
            gpu_probe_all(ctx)
        host_port = a.url.rsplit("//", 1)[-1]
        host, _, port = host_port.rpartition(":")
        sess = profile["session"]
        with ctx.action("miner-pool-session"):
            st = run_pool_session(ctx, cfg["pool_host"] if host.endswith(".test") else host, int(port),
                                  duration=sess["duration_s"], hb=sess["heartbeat_interval_s"],
                                  share=sess["share_interval_s"], reconnects=sess["reconnects"])
            ctx.record(ctx.ev(pb.MARKER, "miner_session_stats", **st))
    finally:
        sink.close()


if __name__ == "__main__":
    main()
