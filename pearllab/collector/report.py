"""Geração do relatório de cobertura (JSON + Markdown) a partir de uma execução.

Uso offline (reprocessa uma execução salva):
    python -m pearllab.collector.report --run-dir runs/<run_id> [--runsc-log runsc.log]
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import time

from pearllab.collector.correlate import aggregate, correlate, derive_ppid, gpu_windows, ordering
from pearllab.collector.rules import RULES
from pearllab.common.telemetry import read_delimited
from pearllab.proto import events_pb2 as pb

REQUIRED = ["execve", "socket", "connect", "ioctl"]
EXTRA = ["execveat", "clone", "openat", "sendto"]


def primary_source(monitor: list[pb.Event]) -> set[int]:
    srcs = {m.source for m in monitor}
    if pb.GVISOR_SINK in srcs:
        return {pb.GVISOR_SINK}
    if pb.NATIVE_STRACE in srcs:
        return {pb.NATIVE_STRACE}
    return set()


def build(run_id: str, gt: list[pb.Event], monitor: list[pb.Event], streams: list[dict], gvisor: dict,
          alerts: dict, extra: dict | None = None) -> dict:
    prim = primary_source(monitor)
    icp = {pb.RUNSC_STRACE_LOG} if any(m.source == pb.RUNSC_STRACE_LOG for m in monitor) else set()
    ppid_derived = derive_ppid(monitor)
    rows = correlate(gt, monitor, prim, icp)
    warnings = []
    strict_rate = sum(r["registered"] for r in rows) / max(1, len(rows))
    if rows and strict_rate < 0.5 and monitor:
        loose_rows = correlate(gt, monitor, prim, icp, allow_loose=True)
        loose_rate = sum(r["registered"] for r in loose_rows) / max(1, len(loose_rows))
        if loose_rate > strict_rate + 0.25:
            warnings.append(f"Correspondência por PID baixa ({strict_rate:.0%}) e sem PID alta ({loose_rate:.0%}): "
                            "PIDs do monitor e do simulador provavelmente estão em namespaces diferentes. "
                            "Usando correspondência relaxada (menos precisa).")
            rows = loose_rows
    agg = aggregate(rows)
    prim_evs = [m for m in monitor if m.source in prim and m.ts_ns]
    gt_ts = [g.ts_ns for g in gt if g.ts_ns]
    if prim_evs and gt_ts:
        gap = (max(gt_ts) - max(m.ts_ns for m in prim_evs)) / 1e9
        if gap > 2:
            warnings.append(f"O stream do monitor parou {gap:.1f}s antes do fim da verdade de campo: "
                            "possível queda/desconexão do sink (eventos posteriores não registrados).")
    elif gt_ts and not prim_evs:
        warnings.append("Nenhum evento do monitor recebido nesta execução: sink desconectado ou não configurado.")
    blind = []
    for key, v in agg["by_variant"].items():
        scen, sc, var = key.split("|", 2)
        if v["registered"] < v["executed"] or v["detected"] == 0 or v["fidelity_issues"]:
            blind.append({"scenario": scen, "syscall": sc, "variant": var, **v,
                          "registered_pct": round(100 * v["registered"] / max(1, v["executed"]), 1)})
    blind.sort(key=lambda b: (b["registered_pct"], -b["executed"]))
    missed_examples = collections.defaultdict(list)
    for r in rows:
        if not r["registered"] and len(missed_examples[r["syscall"]]) < 8:
            missed_examples[r["syscall"]].append({k: r[k] for k in ("scenario", "action", "detail", "gt_err")})
    fid_examples = collections.defaultdict(list)
    for r in rows:
        for i in r["fidelity"]:
            t = i.split(" ")[0].split(":")[0]
            if len(fid_examples[t]) < 5:
                fid_examples[t].append({"scenario": r["scenario"], "detail": r["detail"], "issue": i})
    counts_by_src = collections.Counter(pb.Source.Name(m.source) for m in monitor)
    mon_by_sc = collections.Counter(m.syscall_name for m in monitor if m.source in prim)
    return {
        "run_id": run_id,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "monitor_source": ",".join(pb.Source.Name(s) for s in prim) or "nenhum",
        "intercept_source": ",".join(pb.Source.Name(s) for s in icp) or "indisponível",
        "totals": {
            "ground_truth_events": len(gt),
            "tracked_syscalls_executed": len(rows),
            "registered": sum(r["registered"] for r in rows),
            "detected": sum(r["detected"] for r in rows),
            "not_registered": sum(not r["registered"] for r in rows),
            "intercepted": sum(1 for r in rows if r["intercepted"]),
            "ppid_derived_from_clone": ppid_derived,
            "monitor_events_by_source": dict(counts_by_src),
            "monitor_events_by_syscall": dict(mon_by_sc.most_common(40)),
            "connections_identified": sum(1 for m in monitor if m.source in prim and m.syscall == pb.CONNECT),
            "gpu_ops_identified": sum(1 for m in monitor if m.source in prim and (
                (m.syscall == pb.IOCTL and "NVIDIA_IOCTL" in m.labels.get("rules", "")) or
                (m.syscall == pb.OPENAT and "NVIDIA_DEVICE_OPEN" in m.labels.get("rules", "")))),
        },
        **agg,
        "blind_spots": blind[:200],
        "missed_examples": dict(missed_examples),
        "fidelity_examples": dict(fid_examples),
        "gpu_windows": gpu_windows(gt, monitor, prim),
        "ordering": ordering(monitor),
        "streams": streams,
        "gvisor_sink": gvisor,
        "alerts": alerts,
        "rules": RULES,
        "warnings": warnings,
        **(extra or {}),
    }


def yn(n: int, d: int) -> str:
    if d == 0:
        return "n/a"
    if n == d:
        return f"Sim ({n}/{d})"
    if n == 0:
        return f"Não (0/{d})"
    return f"Parcial ({n}/{d})"


def render_md(rep: dict) -> str:
    L = []
    t = rep["totals"]
    L.append(f"# Relatório de cobertura — {rep['run_id']}\n")
    L.append(f"Gerado em {rep['generated_at']}. Monitor avaliado: **{rep['monitor_source']}**. "
             f"Fonte de interceptação: {rep['intercept_source']}.\n")
    for w in rep.get("warnings", []):
        L.append(f"> **Aviso:** {w}\n")
    L.append("## Painel\n")
    L.append("| Métrica | Valor |\n|---|---|")
    gv = rep.get("gvisor_sink") or {}
    lost_lab = sum(s["lost"] for s in rep["streams"])
    for k, v in [("Syscalls executadas (rastreadas)", t["tracked_syscalls_executed"]),
                 ("Syscalls interceptadas (log runsc)", t["intercepted"] if rep["intercept_source"] != "indisponível" else "n/d"),
                 ("Syscalls registradas no sink", t["registered"]),
                 ("Syscalls NÃO registradas", t["not_registered"]),
                 ("Syscalls detectadas por regra", t["detected"]),
                 ("Eventos recebidos por fonte", t["monitor_events_by_source"]),
                 ("Eventos perdidos (streams do lab)", lost_lab),
                 ("Eventos descartados informados pelo gVisor (DroppedCount)", gv.get("dropped_reported", "n/d")),
                 ("Eventos fora de ordem", {k: v["per_thread_regressions"] for k, v in rep["ordering"].items()}),
                 ("Conexões identificadas", t["connections_identified"]),
                 ("Operações de GPU identificadas", t["gpu_ops_identified"])]:
        L.append(f"| {k} | {v} |")
    L.append("\n## Comparação por syscall\n")
    L.append("| Evento | Executado | Interceptado | Detectado | Registrado no sink | Problemas de fidelidade |")
    L.append("|---|---|---|---|---|---|")
    for sc in REQUIRED + EXTRA:
        v = rep["by_syscall"].get(sc)
        if not v:
            L.append(f"| {sc} | Não (0) | n/a | n/a | n/a | — |")
            continue
        icp = yn(v["intercepted"], v["intercept_known"]) if v["intercept_known"] else "n/d"
        L.append(f"| {sc} | Sim ({v['executed']}; ok={v['executed_ok']}) | {icp} | {yn(v['detected'], v['executed'])} "
                 f"| {yn(v['registered'], v['executed'])} | {v['fidelity_issues']} |")
    L.append("\n## Comparação por teste\n")
    for scen, scs in sorted(rep["by_scenario"].items()):
        L.append(f"### {scen}\n")
        L.append("| Evento | Executado | Detectado | Registrado no sink |\n|---|---|---|---|")
        for sc in REQUIRED + EXTRA:
            v = scs.get(sc)
            if v:
                L.append(f"| {sc} | Sim ({v['executed']}) | {yn(v['detected'], v['executed'])} | "
                         f"{yn(v['registered'], v['executed'])} |")
            elif sc in REQUIRED:
                L.append(f"| {sc} | Não | n/a | n/a |")
        L.append("")
    L.append("## Pontos cegos (variantes com registro < 100%, sem detecção ou com perda de fidelidade)\n")
    L.append("| Cenário | Syscall | Variante | Exec | Registrado | Detectado | Fidelidade |\n|---|---|---|---|---|---|---|")
    for b in rep["blind_spots"][:80]:
        L.append(f"| {b['scenario']} | {b['syscall']} | {b['variant'] or '—'} | {b['executed']} | "
                 f"{b['registered']} ({b['registered_pct']}%) | {b['detected']} | {b['fidelity_issues']} |")
    if rep["missed_examples"]:
        L.append("\n### Exemplos de eventos não registrados\n")
        for sc, exs in rep["missed_examples"].items():
            for e in exs:
                L.append(f"- `{sc}` [{e['scenario']}/{e['action']}] {e['detail']} {e['gt_err']}")
    if rep["fidelity_examples"]:
        L.append("\n### Problemas de fidelidade (registrado, mas incompleto/diferente)\n")
        for t_, exs in rep["fidelity_examples"].items():
            L.append(f"- **{t_}**: " + "; ".join(f"[{e['scenario']}] {e['issue']}" for e in exs[:3]))
    L.append("\n## Integridade dos streams (envio assíncrono)\n")
    L.append("| Stream | Fonte | Recebidos | Esperados | Perdidos | Duplicados | Fora de ordem | Atrasados | p99 ms |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for s in rep["streams"]:
        L.append(f"| {s['stream_id']} | {s['source']} | {s['received']} | {s['expected']} | {s['lost']} | "
                 f"{s['duplicates']} | {s['out_of_order']} | {s['late']} | {s['latency_ms_p99']} |")
    if gv:
        L.append("\n## Remote sink do gVisor\n")
        L.append("```json\n" + json.dumps(gv, indent=1, ensure_ascii=False)[:4000] + "\n```")
    if rep["gpu_windows"]:
        L.append("\n## Ações de GPU x ioctls NVIDIA observados\n")
        L.append("| API | OK | ioctls NV vistos | opens NV | requests |\n|---|---|---|---|---|")
        for g in rep["gpu_windows"]:
            L.append(f"| {g['api']} | {g['ok']} | {g['nv_ioctls']} | {g['nv_opens']} | {', '.join(g['requests'])} |")
    L.append("\n## Alertas por regra\n")
    for r, d in rep["rules"].items():
        L.append(f"- `{r}` ({rep['alerts'].get(r, 0)}): {d}")
    return "\n".join(L) + "\n"


def load_run_dir(run_dir: str) -> tuple[list[pb.Event], list[pb.Event]]:
    gt, mon = [], []
    for ev in read_delimited(os.path.join(run_dir, "events.pb")):
        (gt if ev.source == pb.GROUND_TRUTH else mon).append(ev)
    return gt, mon


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--journal-dir", help="usar journals do simulador como verdade de campo (inclui o que se perdeu)")
    ap.add_argument("--runsc-log", help="log de debug do runsc com --strace (coluna Interceptado)")
    a = ap.parse_args()
    gt, mon = load_run_dir(a.run_dir)
    if a.journal_dir:
        gt = []
        for f in sorted(os.listdir(a.journal_dir)):
            if f.endswith(".pb"):
                gt.extend(read_delimited(os.path.join(a.journal_dir, f)))
    if a.runsc_log:
        from pearllab.monitors.runsc_log import parse_runsc_log
        mon.extend(parse_runsc_log(a.runsc_log))
    from pearllab.collector.rules import RuleEngine
    eng = RuleEngine()
    for m in sorted(mon, key=lambda e: e.ts_ns):
        if not m.labels.get("rules"):
            hits = eng.evaluate(m)
            if hits:
                m.labels["rules"] = ",".join(hits)
    prev = {}
    p = os.path.join(a.run_dir, "report.json")
    if os.path.exists(p):
        prev = json.load(open(p))
    rep = build(os.path.basename(a.run_dir.rstrip("/")), gt, mon, prev.get("streams", []),
                prev.get("gvisor_sink", {}), dict(eng.hits))
    json.dump(rep, open(os.path.join(a.run_dir, "report.offline.json"), "w"), indent=1, ensure_ascii=False)
    open(os.path.join(a.run_dir, "report.offline.md"), "w").write(render_md(rep))
    print(render_md(rep))


if __name__ == "__main__":
    main()
