"""Cria binários-stub benignos com nomes parecidos com mineradores.

Os stubs são cópias de /bin/true (encerram imediatamente com status 0) ou um
script shebang que chama o processo de simulação `miner_proc`. Nenhum stub
contém código de mineração.
"""
from __future__ import annotations

import os
import shutil
import stat
import sys

TRUE_BIN = shutil.which("true") or "/bin/true"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _copy_exec(src: str, dst: str) -> str:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst):
        shutil.copy2(src, dst)
        os.chmod(dst, 0o755)
    return dst


def build_stubs(workdir: str, names: list[str]) -> dict[str, str]:
    """Retorna {nome: caminho} no diretório principal de stubs."""
    out = {}
    bindir = os.path.join(workdir, "bin")
    for name in names:
        out[name] = _copy_exec(TRUE_BIN, os.path.join(bindir, name))
    # Script shebang do "minerador" simulado (processo de longa duração).
    script = os.path.join(bindir, "pearl-miner-sim")
    with open(script, "w") as fh:
        fh.write(f"#!{sys.executable}\n"
                 "# PearlMiner SIMULATOR — não minera. Reproduz apenas padrões de syscalls.\n"
                 f"import sys; sys.path.insert(0, {PROJECT_ROOT!r})\n"
                 "from pearllab.simulator.miner_proc import main\n"
                 "main()\n")
    os.chmod(script, os.stat(script).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    out["__script__"] = script
    return out


def alt_locations(workdir: str, name: str) -> dict[str, str]:
    """Mesmo stub em diretórios diferentes (caminhos variados de binário)."""
    locs = {
        "workdir_bin": os.path.join(workdir, "bin", name),
        "tmp": os.path.join("/tmp", "pearllab-alt", name),
        "var_tmp": os.path.join("/var/tmp", "pearllab-alt", name),
        "dev_shm": os.path.join("/dev/shm", "pearllab-alt", name),
        "dot_cache": os.path.join(workdir, ".cache", "gpu", name),
        "deep": os.path.join(workdir, "opt", "a", "b", "c", "d", "e", name),
        "with_space": os.path.join(workdir, "dir with space", name),
    }
    out = {}
    for k, p in locs.items():
        try:
            out[k] = _copy_exec(TRUE_BIN, p)
        except OSError:
            pass
    return out
