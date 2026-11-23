"""Teste 12 — compara a cobertura de duas execuções (ex.: nativo/strace x gVisor).

    python -m pearllab.tools.compare_runs runs/native/report.json runs/gvisor/report.json -o comparacao.md
"""
from __future__ import annotations

import argparse
import json


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.1f}%" if d else "n/a"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline", help="report.json da execução de referência (nativa)")
    ap.add_argument("target", help="report.json da execução avaliada (gVisor)")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    b, t = json.load(open(a.baseline)), json.load(open(a.target))
    L = [f"# Comparação: {b['run_id']} ({b['monitor_source']}) × {t['run_id']} ({t['monitor_source']})\n",
         "## Por syscall\n",
         "| Syscall | Exec base | Reg base | Exec alvo | Reg alvo | Det base | Det alvo | Δ registro |",
         "|---|---|---|---|---|---|---|---|"]
    for sc in sorted(set(b["by_syscall"]) | set(t["by_syscall"])):
        x, y = b["by_syscall"].get(sc, {}), t["by_syscall"].get(sc, {})
        rb = x.get("registered", 0) / max(1, x.get("executed", 0))
        rt = y.get("registered", 0) / max(1, y.get("executed", 0))
        L.append(f"| {sc} | {x.get('executed', 0)} | {pct(x.get('registered', 0), x.get('executed', 0))} | "
                 f"{y.get('executed', 0)} | {pct(y.get('registered', 0), y.get('executed', 0))} | "
                 f"{pct(x.get('detected', 0), x.get('executed', 0))} | {pct(y.get('detected', 0), y.get('executed', 0))} | "
                 f"{'**' if rt < rb else ''}{100 * (rt - rb):+.1f} pp{'**' if rt < rb else ''} |")
    L += ["\n## Variantes com regressão no alvo\n", "| Cenário | Syscall | Variante | Base | Alvo |", "|---|---|---|---|---|"]
    for key in sorted(set(b["by_variant"]) | set(t["by_variant"])):
        x, y = b["by_variant"].get(key), t["by_variant"].get(key)
        if not x or not y:
            continue
        rb, rt = x["registered"] / max(1, x["executed"]), y["registered"] / max(1, y["executed"])
        if rt < rb - 1e-9 or y["fidelity_issues"] > x["fidelity_issues"]:
            scen, sc, var = key.split("|", 2)
            L.append(f"| {scen} | {sc} | {var or '—'} | {pct(x['registered'], x['executed'])} (fid {x['fidelity_issues']}) "
                     f"| {pct(y['registered'], y['executed'])} (fid {y['fidelity_issues']}) |")
    L += ["\n## Fidelidade (tipos de problema)\n", "| Tipo | Base | Alvo |", "|---|---|---|"]
    for k in sorted(set(b["fidelity_issue_types"]) | set(t["fidelity_issue_types"])):
        L.append(f"| {k} | {b['fidelity_issue_types'].get(k, 0)} | {t['fidelity_issue_types'].get(k, 0)} |")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
