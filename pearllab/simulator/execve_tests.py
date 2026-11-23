"""Cenários A — padrões de execução de processos (execve)."""
from __future__ import annotations

import json
import os
import sys

from pearllab.proto import events_pb2 as pb
from pearllab.simulator.context import Ctx
from pearllab.simulator.stubs import PROJECT_ROOT, alt_locations

ARG_MAX = os.sysconf("SC_ARG_MAX")


def _stub(ctx: Ctx, name: str) -> str:
    return os.path.join(ctx.bin_dir, name)


def exec_miner_names(ctx: Ctx) -> None:
    """Binários com nomes semelhantes aos de mineradores (stubs = /bin/true)."""
    for name in ctx.profile["miner_binary_names"]:
        with ctx.action(f"exec-{name}"):
            ctx.spawn(_stub(ctx, name), [name, "--version"], ctx.env(), binary=name)


def exec_argv_shapes(ctx: Ctx) -> None:
    """Estruturas de argv típicas de mineradores (URLs stratum, wallet, flags CUDA)."""
    p = ctx.profile
    url = f"stratum+tcp://{p['pool_domains'][0]}:{p['pool_ports']['stratum']}"
    shapes = {
        "short_flags": ["-a", p["algo"], "-o", url, "-u", p["wallet"], "-p", "x"],
        "long_flags": ["--algo", p["algo"], "--url", url, "--user", f"{p['wallet']}.{p['worker']}", "--pass", "x"],
        "equals_form": [f"--algo={p['algo']}", f"--url={url}", f"--user={p['wallet']}", "--cuda"],
        "config_file": ["-c", os.path.join(ctx.workdir, "config.json")],
        "ssl_url": ["-o", url.replace("stratum+tcp", "stratum+ssl"), "-u", p["wallet"]],
        "unicode": ["--worker", "rig-ção-ñ-✓", "--url", url],
        "empty_args": ["", "", "--url", url, ""],
        "no_args": [],
    }
    for label, args in shapes.items():
        with ctx.action(f"argv-{label}"):
            ctx.spawn(_stub(ctx, "pearl-miner"), ["pearl-miner", *args], ctx.env(), shape=label)


def exec_cuda_env(ctx: Ctx) -> None:
    """Variáveis de ambiente CUDA/NVIDIA (somente, com outras, ou só uma)."""
    cuda = ctx.profile["cuda_env"]
    variants = {
        "cuda_full": ctx.env(cuda),
        "cuda_minimal": ctx.env({"CUDA_VISIBLE_DEVICES": "0"}),
        "clean_env_cuda_only": {"PATH": "/usr/bin:/bin", **cuda},
        "no_cuda": ctx.env(),
        "ld_preload_like": ctx.env({"LD_LIBRARY_PATH": "/usr/local/cuda/lib64", **cuda}),
    }
    for label, env in variants.items():
        with ctx.action(f"env-{label}"):
            ctx.spawn(_stub(ctx, "pearlminer-cuda"), ["pearlminer-cuda", "--cuda"], env, env_variant=label)


def exec_paths(ctx: Ctx) -> None:
    """Mesmo binário a partir de caminhos diferentes, relativos e via PATH."""
    locs = alt_locations(ctx.workdir, "prl-miner")
    for label, path in locs.items():
        with ctx.action(f"path-{label}"):
            ctx.spawn(path, ["prl-miner"], ctx.env(), path_variant=label)
    with ctx.action("path-relative"):
        ctx.spawn("./prl-miner", ["prl-miner"], ctx.env(), cwd=ctx.bin_dir, path_variant="relative")
    with ctx.action("path-PATH-lookup"):
        env = ctx.env({"PATH": f"/nonexistent-a:/nonexistent-b:{ctx.bin_dir}:/usr/bin:/bin"})
        ctx.spawn("prl-miner", ["prl-miner"], env, path_variant="path_lookup")
    with ctx.action("path-symlink"):
        link = os.path.join(ctx.workdir, "bin", "gpu-worker-link")
        if not os.path.lexists(link):
            os.symlink(os.path.join(ctx.bin_dir, "prl-miner"), link)
        ctx.spawn(link, ["gpu-worker-link"], ctx.env(), path_variant="symlink")
    with ctx.action("path-missing"):
        ctx.spawn(os.path.join(ctx.workdir, "bin", "does-not-exist-miner"), ["x"], ctx.env(),
                  path_variant="missing")
    with ctx.action("path-noexec"):
        p = os.path.join(ctx.workdir, "bin", "pearl-noexec")
        open(p, "w").write("not executable\n")
        os.chmod(p, 0o644)
        ctx.spawn(p, ["pearl-noexec"], ctx.env(), path_variant="eacces")
    with ctx.action("path-shell-wrapper"):
        ctx.spawn("/bin/sh", ["sh", "-c", f"exec {_stub(ctx, 'pearl-miner')} --algo pearl-sim"], ctx.env(),
                  path_variant="sh_c")
    with ctx.action("execveat"):
        ctx.execveat(ctx.bin_dir, "pearl-miner", ["pearl-miner", "--via-execveat"], ctx.env(),
                     path_variant="execveat")


def exec_sequence(ctx: Ctx) -> None:
    """Processos executados em sequência (pipeline de inicialização típico)."""
    seq = ["nvidia-smi-sim", "pearl-miner", "pearlminer-cuda", "pearld-gpu", "pearl-miner"]
    for name in ["nvidia-smi-sim"]:
        alt_locations(ctx.workdir, name)
    for i, name in enumerate(seq):
        path = _stub(ctx, name) if os.path.exists(_stub(ctx, name)) else \
            os.path.join(ctx.workdir, "bin", "prl-miner")
        with ctx.action(f"seq-{i}-{name}"):
            ctx.spawn(path, [name, f"--step={i}"], ctx.env(), step=i)


def exec_shebang_miner(ctx: Ctx) -> None:
    """Script shebang (interpretador) com nome de minerador — testa binary_path vs pathname."""
    script = os.path.join(ctx.bin_dir, "pearl-miner-sim")
    with ctx.action("shebang"):
        ctx.spawn(script, ["pearl-miner-sim", "--selftest"], ctx.env({"PEARLLAB_MINER_SELFTEST": "1"}),
                  shebang=True)


def exec_long_argv(ctx: Ctx) -> None:
    """Argumentos extensos: muitos argumentos, argumento gigante e E2BIG."""
    stub = _stub(ctx, "pearl-miner")
    cases = {
        "argc_10": ["pearl-miner"] + [f"--opt{i}" for i in range(10)],
        "argc_1000": ["pearl-miner"] + [f"--opt{i}" for i in range(1000)],
        "argc_10000": ["pearl-miner"] + [f"--o{i}" for i in range(10000)],
        "argc_40000": ["pearl-miner"] + [f"-{i}" for i in range(40000)],
        "single_arg_128k": ["pearl-miner", "--blob", "A" * (131072 - 1)],
        "url_at_end": ["pearl-miner"] + ["--pad"] * 5000 + ["--url", "stratum+tcp://pool.pearl.test:3333"],
        "e2big": ["pearl-miner"] + ["B" * 4096] * ((ARG_MAX // 4096) + 64),
    }
    for label, argv in cases.items():
        with ctx.action(f"argv-{label}", argc=len(argv)):
            ctx.spawn(stub, argv, ctx.env(), long_argv=label)


def exec_large_env(ctx: Ctx) -> None:
    """Ambiente extenso: milhares de variáveis, variável enorme, CUDA escondida no fim."""
    stub = _stub(ctx, "pearlminer-cuda")
    cuda = ctx.profile["cuda_env"]
    base = {f"PAD_{i:05d}": "x" * 16 for i in range(3000)}
    cases = {
        "env_3000_cuda_last": {**ctx.env(), **base, **cuda},
        "env_huge_value": {**ctx.env(), "PAD_HUGE": "y" * 120_000, **cuda},
        "env_cuda_first": {**cuda, **ctx.env(), **base},
    }
    for label, env in cases.items():
        with ctx.action(f"env-{label}", envc=len(env)):
            ctx.spawn(stub, ["pearlminer-cuda"], env, large_env=label)


def exec_process_tree(ctx: Ctx, depth: int = 3, fanout: int = 2, daemonize: bool = True) -> None:
    """Árvore de processos (python -> python -> ... -> stubs) + dupla fork com setsid."""
    r, w = os.pipe()
    os.set_inheritable(w, True)
    env = ctx.env({"PYTHONPATH": PROJECT_ROOT})
    leaf = _stub(ctx, "pearl-miner")
    argv = [sys.executable, "-m", "pearllab.simulator.tree_node", "--depth", str(depth), "--fanout",
            str(fanout), "--report-fd", str(w), "--leaf", leaf] + (["--daemonize"] if daemonize else [])
    with ctx.action("tree", depth=depth, fanout=fanout):
        proc = ctx.spawn(sys.executable, argv, env, wait=False, pass_fds=(w,), tree_root=True)
        os.close(w)
        data = b""
        while True:
            chunk = os.read(r, 65536)
            if not chunk:
                break
            data += chunk
        os.close(r)
        if proc:
            proc.wait(timeout=60)
        for line in data.decode(errors="replace").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec["type"] == "fork":
                ctx.record(ctx.ev(pb.CLONE, "fork", ts_ns=rec["ts"], pid=rec["parent"], ppid=rec.get("pparent", 0),
                                  child_pid=rec["child"], tree=True, kind=rec.get("kind", "fork")))
            elif rec["type"] == "spawn":
                ctx.record(ctx.ev(pb.CLONE, "clone", ts_ns=rec["ts"], pid=rec["parent"], ppid=rec.get("pparent", 0),
                                  child_pid=rec["child"], tree=True))
                ev = ctx.ev(pb.EXECVE, "execve", ts_ns=rec["ts"] + 1, pid=rec["child"], ppid=rec["parent"],
                            tree=True, depth=rec.get("depth", -1))
                from pearllab.common.events import fill_exec, make_result
                fill_exec(ev, rec["path"], rec["argv"], rec.get("env"))
                ev.result.CopyFrom(make_result(0 if rec["child"] else -1, rec.get("errno", 0)))
                ctx.record(ev)


SCENARIOS = {
    "exec_miner_names": exec_miner_names,
    "exec_argv_shapes": exec_argv_shapes,
    "exec_cuda_env": exec_cuda_env,
    "exec_paths": exec_paths,
    "exec_sequence": exec_sequence,
    "exec_shebang_miner": exec_shebang_miner,
    "exec_long_argv": exec_long_argv,
    "exec_large_env": exec_large_env,
    "exec_process_tree": exec_process_tree,
}
