"""Valida um pod_init.json contra os pontos que o SEU runsc expõe.

    runsc trace metadata > /tmp/points.txt
    python -m pearllab.tools.check_points config/pod_init.json /tmp/points.txt

Lista: pontos configurados que não existem (erro de setup), pontos de interesse
disponíveis mas não configurados, e se o ioctl está coberto (só existe via
ponto cru syscall/sysno/16 em x86_64 / 29 em arm64).
"""
from __future__ import annotations

import json
import re
import sys

INTEREST = re.compile(r"^(sentry/(clone|execve|exit_notify_parent|task_exit)|container/start|"
                      r"syscall/(execve|execveat|socket|connect|open|openat|creat|close|clone|fork|vfork|bind|accept|"
                      r"socketpair|write|read)/(enter|exit))$")


def main() -> int:
    cfg_path, meta_path = sys.argv[1], sys.argv[2]
    cfg = json.load(open(cfg_path))
    configured = {p["name"] for p in cfg["trace_session"]["points"]}
    text = open(meta_path).read()
    available = set(re.findall(r"\b((?:syscall|sentry|container)/[\w/]+)", text))
    raw_ok = any(n.startswith("syscall/sysno/") for n in available) or "sysno" in text
    missing = sorted(n for n in configured if not n.startswith("syscall/sysno/") and n not in available)
    unconfigured = sorted(n for n in available if INTEREST.match(n) and n not in configured)
    print(f"configurados: {len(configured)}  disponíveis no runsc: {len(available)}")
    print("\n[ERRO] configurados mas inexistentes nesta versão do runsc:" if missing else "\n[OK] todos os pontos nomeados existem")
    for n in missing:
        print("  -", n)
    print("\n[ATENÇÃO] pontos de interesse disponíveis e NÃO configurados:" if unconfigured else "\n[OK] nenhum ponto de interesse faltando")
    for n in unconfigured:
        print("  -", n)
    ioctl = {"syscall/sysno/16/enter", "syscall/sysno/16/exit", "syscall/sysno/29/enter", "syscall/sysno/29/exit"}
    print("\nioctl:", "coberto via ponto cru" if configured & ioctl else "NÃO coberto (adicione syscall/sysno/16/exit)",
          "(pontos crus suportados)" if raw_ok else "(não foi possível confirmar suporte a pontos crus)")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
