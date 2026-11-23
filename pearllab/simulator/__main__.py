"""PearlMiner Simulator — CLI.

Exemplo:
    python -m pearllab.simulator --collector 127.0.0.1:7700 --scenarios all \
        --journal-dir runs/local --control-url http://127.0.0.1:8080

AVISO: execute apenas em ambiente de testes autorizado. O simulador não minera:
não calcula hashes, não lança kernels CUDA e só conecta em loopback (ou rede
privada com --allow-private) contra o pool falso do laboratório.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback

from pearllab.common.telemetry import AsyncSink
from pearllab.proto import events_pb2 as pb
from pearllab.simulator import adversarial, execve_tests, gpu_tests, net_tests
from pearllab.simulator.context import Ctx
from pearllab.simulator.stubs import PROJECT_ROOT, build_stubs


def pearl_profile(ctx: Ctx) -> None:
    """Perfil completo: minerador de Pearl simulado (execve do 'minerador' + GPU + pool)."""
    p = ctx.profile
    script = os.path.join(ctx.bin_dir, "pearl-miner-sim")
    argv = ["pearl-miner"] + [x.format(algo=p["algo"], pool_host=p["pool_domains"][0],
                                       pool_port=p["pool_ports"]["stratum"], wallet=p["wallet"],
                                       worker=p["worker"]) for x in p["miner_argv_template"]]
    cfg = {"profile": ctx._profile_path, "collector": ctx.sink.endpoint, "run_id": ctx.sink.run_id,
           "journal_dir": ctx._journal_dir, "workdir": ctx.workdir, "pool_host": ctx.pool_host,
           "pool_host6": ctx.pool_host6, "allow_private": ctx.allow_private}
    env = ctx.env({**p["cuda_env"], "PEARLLAB_MINER_CFG": json.dumps(cfg), "PYTHONPATH": PROJECT_ROOT})
    with ctx.action("launch-miner"):
        ctx.spawn(script, argv, env, timeout=120, profile="pearl")


ALL = {**execve_tests.SCENARIOS, **net_tests.SCENARIOS, **gpu_tests.SCENARIOS, **adversarial.SCENARIOS,
       "pearl_profile": pearl_profile}

SUITES = {
    "smoke": ["exec_miner_names", "net_pool_protocol", "gpu_devices", "gpu_ioctl_synthetic"],
    "behavior": list(execve_tests.SCENARIOS) + list(net_tests.SCENARIOS) + list(gpu_tests.SCENARIOS)
    + ["pearl_profile"],
    "adversarial": list(adversarial.SCENARIOS),
}
SUITES["all"] = SUITES["behavior"] + [s for s in SUITES["adversarial"] if s not in SUITES["behavior"]]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--collector", default=os.environ.get("PEARLLAB_COLLECTOR", "127.0.0.1:7700"),
                    help="host:porta da ingestão TCP do coletor ('' desativa envio, mantém journal)")
    ap.add_argument("--control-url", default=os.environ.get("PEARLLAB_CONTROL_URL"))
    ap.add_argument("--run-id", default=os.environ.get("PEARLLAB_RUN_ID", time.strftime("run-%Y%m%d-%H%M%S")))
    ap.add_argument("--scenarios", default="smoke", help=f"suite ({', '.join(SUITES)}) ou lista separada por vírgula")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--profile", default=os.path.join(PROJECT_ROOT, "config", "pearl_profile.json"))
    ap.add_argument("--workdir", default="/tmp/pearllab")
    ap.add_argument("--journal-dir", default=None)
    ap.add_argument("--pool-host", default="127.0.0.1")
    ap.add_argument("--pool-host6", default="::1")
    ap.add_argument("--dns-port", type=int, default=5353)
    ap.add_argument("--allow-private", action="store_true", help="permite pool/coletor em rede privada (RFC1918/ULA)")
    ap.add_argument("--intensity", type=float, default=1.0, help="multiplicador de volume dos testes")
    ap.add_argument("--gpu-raw-ioctl", action="store_true", help="habilita ioctl direto (consulta) em /dev/nvidiactl")
    args = ap.parse_args()

    if args.list:
        for name, fn in ALL.items():
            print(f"{name:24s} {(fn.__doc__ or '').strip().splitlines()[0]}")
        print("\nSuites:", ", ".join(f"{k}({len(v)})" for k, v in SUITES.items()))
        return 0

    names = SUITES.get(args.scenarios) or [s.strip() for s in args.scenarios.split(",") if s.strip()]
    unknown = [n for n in names if n not in ALL]
    if unknown:
        print(f"cenários desconhecidos: {unknown}", file=sys.stderr)
        return 2

    profile = json.load(open(args.profile))
    journal_dir = args.journal_dir or os.path.join(args.workdir, "journal", args.run_id)
    os.makedirs(journal_dir, exist_ok=True)
    os.makedirs(args.workdir, exist_ok=True)
    build_stubs(args.workdir, profile["miner_binary_names"])

    sink = AsyncSink(args.collector or None, f"sim-{os.getpid()}", pb.GROUND_TRUTH, run_id=args.run_id,
                     journal_path=os.path.join(journal_dir, f"gt-sim-{os.getpid()}.pb"))
    ctx = Ctx(sink, profile, args.workdir, allow_private=args.allow_private, intensity=args.intensity,
              pool_host=args.pool_host, pool_host6=args.pool_host6, dns_port=args.dns_port,
              control_url=args.control_url, gpu_raw_ioctl=args.gpu_raw_ioctl)
    ctx._profile_path = os.path.abspath(args.profile)
    ctx._journal_dir = journal_dir

    print(f"[sim] run={args.run_id} pid={os.getpid()} cenários={len(names)} journal={journal_dir}", flush=True)
    failures = 0
    for name in names:
        ctx.scenario = name
        t0 = time.monotonic()
        ctx.record(ctx.ev(pb.MARKER, "scenario_start", scenario_doc=(ALL[name].__doc__ or "").strip()[:200]))
        try:
            ALL[name](ctx)
            status = "ok"
        except Exception as exc:  # um cenário quebrado não interrompe a bateria
            failures += 1
            status = f"error: {exc!r}"
            traceback.print_exc()
        ctx.record(ctx.ev(pb.MARKER, "scenario_end", status=status, elapsed_s=f"{time.monotonic() - t0:.3f}"))
        print(f"[sim] {name:24s} {status} ({time.monotonic() - t0:.2f}s)", flush=True)
    ctx.scenario = ""
    counters = sink.close(timeout=60)
    print(f"[sim] emissor: {counters} last_seq={sink.last_seq}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
