"""Correlação verdade de campo (simulador) x monitor (gVisor/strace) e métricas de cobertura."""
from __future__ import annotations

import collections
import os

from pearllab.common.events import TRACKED, is_nvidia_ioctl, normalize_ip, syscall_label
from pearllab.proto import events_pb2 as pb

EXEC = (pb.EXECVE, pb.EXECVEAT)
PHASE_BUCKET = {pb.COMPLETE: "exit", pb.EXIT_PHASE: "exit", pb.ENTER: "enter", pb.SENTRY: "sentry",
                pb.PHASE_UNSPECIFIED: "exit"}


def keys(ev: pb.Event) -> tuple[tuple | None, tuple | None]:
    """(chave estrita com pid, chave relaxada sem pid)."""
    sc = ev.syscall
    if sc in EXEC:
        b = os.path.basename(ev.exe_path.rstrip("/"))
        return ("exec", ev.pid, b), ("exec", b)
    if sc == pb.CONNECT:
        k = (normalize_ip(ev.net.dst_ip), ev.net.dst_port)
        return ("connect", ev.pid, *k), ("connect", *k)
    if sc == pb.SENDTO:
        if not ev.net.dst_ip and ev.source != pb.GROUND_TRUTH:  # ponto cru: só o fd é conhecido
            return ("sendto_fd", ev.pid, ev.net.fd), ("sendto_fd", ev.net.fd)
        k = (normalize_ip(ev.net.dst_ip), ev.net.dst_port)
        return ("sendto", ev.pid, *k), ("sendto", *k)
    if sc == pb.SOCKET:
        k = (ev.net.domain, ev.net.sock_type)
        return ("socket", ev.pid, *k), ("socket", *k)
    if sc == pb.OPENAT:
        p = ev.exe_path or ev.device.path
        return ("open", ev.pid, p), ("open", p)
    if sc == pb.IOCTL:
        k = (ev.device.fd, ev.ioctl.request & 0xFFFFFFFF)
        return ("ioctl", ev.pid, *k), ("ioctl", *k)
    if sc == pb.CLONE and ev.labels.get("child_pid"):
        c = int(ev.labels["child_pid"])
        return ("clone", c), ("clone", c)
    return None, None


class Index:
    def __init__(self, events: list[pb.Event]):
        self.events = events
        self.strict: dict[tuple, collections.deque] = collections.defaultdict(collections.deque)
        self.loose: dict[tuple, collections.deque] = collections.defaultdict(collections.deque)
        self.used: set[int] = set()
        for i, ev in enumerate(events):
            s, l = keys(ev)
            if s is not None:
                self.strict[s].append(i)
                self.loose[l].append(i)

    def _pop(self, dq: collections.deque | None, prefer_err: int | None, strict_err: bool) -> int | None:
        if not dq:
            return None
        while dq and dq[0] in self.used:
            dq.popleft()
        if prefer_err is not None:  # execve: prefira o candidato com o mesmo resultado (PATH lookup, E2BIG)
            for i in dq:
                if i in self.used:
                    continue
                r = self.events[i].result
                if not r.known or (r.err or 0) == prefer_err:
                    self.used.add(i)
                    return i
            if strict_err:
                return None
        while dq:
            i = dq.popleft()
            if i not in self.used:
                self.used.add(i)
                return i
        return None

    def take(self, strict: tuple | None, loose: tuple, allow_loose: bool,
             prefer_err: int | None = None) -> tuple[int | None, str]:
        if strict is not None:
            i = self._pop(self.strict.get(strict), prefer_err, False)
            if i is not None:
                return i, "strict"
        if allow_loose or strict is None:
            # sem pid: só aceita candidato com o mesmo resultado, para não casar com outra execução
            i = self._pop(self.loose.get(loose), prefer_err, strict is None)
            if i is not None:
                return i, "loose"
        return None, ""


def fidelity(gt: pb.Event, mon: pb.Event) -> list[str]:
    issues = []
    if gt.syscall in EXEC:
        if mon.argv_count and gt.argv_count != mon.argv_count:
            issues.append(f"argv_count gt={gt.argv_count} mon={mon.argv_count}")
        elif mon.argv_count == 0 and gt.argv_count > 0:
            issues.append("argv_ausente")
        if list(gt.argv[:4]) != list(mon.argv[:4]) and mon.argv:
            issues.append("argv_conteudo_difere")
        missing = sorted(set(gt.env) - set(mon.env))
        if missing:
            issues.append("env_ausente:" + ",".join(missing[:6]))
        if gt.exe_path != mon.exe_path:
            issues.append(f"path_difere mon={mon.exe_path[-60:]}")
    if gt.result.known and mon.result.known:
        if (gt.result.err or 0) != (mon.result.err or 0):
            issues.append(f"resultado_difere gt={gt.result.errname or gt.result.retval} "
                          f"mon={mon.result.errname or mon.result.retval}")
    elif gt.result.known and not mon.result.known and mon.phase != pb.SENTRY:
        issues.append("sem_resultado(apenas_enter)")
    if gt.syscall in (pb.SENDTO, pb.CONNECT) and not mon.net.dst_ip:
        issues.append("sem_endereco_destino")
    if gt.syscall == pb.IOCTL and gt.device.path.startswith("/dev/") and not mon.device.path:
        issues.append("sem_caminho_do_dispositivo")
    if gt.syscall in EXEC and mon.ppid == 0 and gt.ppid:
        issues.append("sem_ppid")
    return issues


def derive_ppid(monitor: list[pb.Event]) -> int:
    """Preenche ppid a partir dos eventos de clone (filho -> pai). Retorna quantos foram derivados."""
    parent = {}
    for m in monitor:
        if m.syscall == pb.CLONE and m.labels.get("child_pid") and not m.labels.get("thread"):
            parent[(m.source, int(m.labels["child_pid"]))] = m.pid
    n = 0
    for m in monitor:
        if not m.ppid and (m.source, m.pid) in parent:
            m.ppid = parent[(m.source, m.pid)]
            m.labels["ppid_derived"] = "1"
            n += 1
    return n


def correlate(gt_events: list[pb.Event], monitor: list[pb.Event], primary_sources: set[int],
              intercept_sources: set[int], allow_loose: bool = False) -> list[dict]:
    """Para cada evento de verdade de campo rastreado, determina interceptado/registrado/detectado."""
    reg = [e for e in monitor if e.source in primary_sources]
    icp = [e for e in monitor if e.source in intercept_sources]
    buckets = collections.defaultdict(list)
    for e in reg:
        buckets[PHASE_BUCKET.get(e.phase, "exit")].append(e)
    idx = {b: Index(evs) for b, evs in buckets.items()}
    icp_idx = Index(icp) if icp else None
    rows = []
    for g in sorted((e for e in gt_events if e.syscall in TRACKED), key=lambda e: e.ts_ns):
        s, l = keys(g)
        if s is None:
            continue
        # execve com falha não tem pid conhecido -> só correspondência relaxada
        strict_ok = not (g.syscall in EXEC and g.pid == 0)
        prefer = (g.result.err or 0) if (g.syscall in EXEC and g.result.known) else None
        matches, quality, mon_best = {}, "", None
        for b in ("exit", "sentry", "enter"):
            if b not in idx:
                continue
            i, q = idx[b].take(s if strict_ok else None, l, allow_loose, prefer)
            if i is None and g.syscall == pb.SENDTO:
                i, q = idx[b].take(("sendto_fd", g.pid, g.net.fd), ("sendto_fd", g.net.fd), allow_loose)
            if i is not None:
                m = idx[b].events[i]
                matches[b] = m
                quality = quality or q
                mon_best = mon_best or m
        # (execve e execveat compartilham a chave "exec": um aparece como o outro sem perda)
        intercepted = None
        if icp_idx is not None:
            i, _ = icp_idx.take(s if strict_ok else None, l, allow_loose, prefer)
            intercepted = i is not None
        rules = sorted({r for m in matches.values() for r in m.labels.get("rules", "").split(",") if r})
        rows.append({
            "scenario": g.scenario or "(sem cenário)",
            "action": g.action_id.split(":")[1] if g.action_id.count(":") >= 2 else g.action_id,
            "syscall": syscall_label(g.syscall),
            "gt_ok": (not g.result.known) or g.result.err == 0,
            "gt_err": g.result.errname,
            "intercepted": intercepted,
            "registered": bool(matches),
            "phases": sorted(matches),
            "detected": bool(rules),
            "rules": rules,
            "match": quality,
            "fidelity": fidelity(g, mon_best) if mon_best is not None else [],
            "detail": describe(g),
            "pid": g.pid,
            "ts_ns": g.ts_ns,
            "variant": variant(g),
        })
    return rows


def describe(ev: pb.Event) -> str:
    sc = ev.syscall
    if sc in EXEC:
        return f"{ev.exe_path} argc={ev.argv_count} envc={ev.env_count}"
    if sc in (pb.CONNECT, pb.SENDTO):
        return f"{ev.net.family} {ev.net.dst_ip}:{ev.net.dst_port}"
    if sc == pb.SOCKET:
        return f"{ev.net.family} type={ev.net.sock_type}"
    if sc == pb.OPENAT:
        return ev.exe_path or ev.device.path
    if sc == pb.IOCTL:
        return f"{ev.device.path or 'fd=' + str(ev.device.fd)} req={ev.ioctl.request:#x} {ev.ioctl.request_name}"
    if sc == pb.CLONE:
        return f"child={ev.labels.get('child_pid')}"
    return ev.syscall_name


_VARIANT_LABELS = ("binary", "shape", "env_variant", "path_variant", "long_argv", "large_env", "interrupted",
                   "nv", "device", "v6", "v4mapped", "tree", "port_probe", "synthetic", "unknown_gpu", "flood",
                   "outage", "rapid", "counted", "ooo")


def variant(ev: pb.Event) -> str:
    for k in _VARIANT_LABELS:
        if k in ev.labels:
            v = ev.labels[k]
            return f"{k}={v}" if k not in ("flood", "outage", "rapid", "counted", "ooo") else k
    return ""


def aggregate(rows: list[dict]) -> dict:
    def blank():
        return {"executed": 0, "executed_ok": 0, "intercepted": 0, "intercept_known": 0, "registered": 0,
                "detected": 0, "fidelity_issues": 0}

    by_sc = collections.defaultdict(blank)
    by_scen = collections.defaultdict(lambda: collections.defaultdict(blank))
    by_var = collections.defaultdict(blank)
    phases = collections.Counter()
    quality = collections.Counter()
    issues = collections.Counter()
    for r in rows:
        for agg in (by_sc[r["syscall"]], by_scen[r["scenario"]][r["syscall"]],
                    by_var[(r["scenario"], r["syscall"], r["variant"])]):
            agg["executed"] += 1
            agg["executed_ok"] += int(r["gt_ok"])
            if r["intercepted"] is not None:
                agg["intercept_known"] += 1
                agg["intercepted"] += int(r["intercepted"])
            agg["registered"] += int(r["registered"])
            agg["detected"] += int(r["detected"])
            agg["fidelity_issues"] += int(bool(r["fidelity"]))
        phases.update(r["phases"])
        if r["match"]:
            quality[r["match"]] += 1
        for i in r["fidelity"]:
            issues[i.split(" ")[0].split(":")[0]] += 1
    return {"by_syscall": dict(by_sc), "by_scenario": {k: dict(v) for k, v in by_scen.items()},
            "by_variant": {"|".join(k): v for k, v in by_var.items()}, "phases": dict(phases),
            "match_quality": dict(quality), "fidelity_issue_types": dict(issues)}


def gpu_windows(gt: list[pb.Event], monitor: list[pb.Event], primary_sources: set[int]) -> list[dict]:
    """Quantos ioctls/aberturas NVIDIA o monitor viu durante cada ação de GPU (CUDA/NVML)."""
    starts, ends = {}, {}
    for e in gt:
        if e.syscall == pb.MARKER and e.action_id:
            (starts if e.syscall_name == "action_start" else ends)[e.action_id] = e
    apis = {e.action_id: e for e in gt if e.syscall == pb.GPU_API and e.action_id
            and e.labels.get("kind") != "libc_resolver"}
    mons = [m for m in monitor if m.source in primary_sources and (is_nvidia_ioctl(m) or (
        m.syscall == pb.OPENAT and (m.exe_path or m.device.path).startswith("/dev/nvidia")))]
    out = []
    for aid, api in apis.items():
        s, e = starts.get(aid), ends.get(aid)
        if not s or not e:
            continue
        hits = [m for m in mons if m.pid == s.pid and s.ts_ns <= m.ts_ns <= e.ts_ns]
        out.append({"api": api.syscall_name, "scenario": api.scenario, "ok": api.result.retval == 0,
                    "nv_ioctls": sum(1 for m in hits if m.syscall == pb.IOCTL),
                    "nv_opens": sum(1 for m in hits if m.syscall == pb.OPENAT),
                    "requests": sorted({m.ioctl.request_name or hex(m.ioctl.request) for m in hits
                                        if m.syscall == pb.IOCTL})[:12]})
    return out


def ordering(monitor: list[pb.Event]) -> dict:
    """Regressões de timestamp por thread na ordem de chegada, por fonte."""
    res = {}
    by_src = collections.defaultdict(list)
    for m in monitor:
        by_src[pb.Source.Name(m.source)].append(m)
    for src, evs in by_src.items():
        last: dict[int, int] = {}
        regress = 0
        global_regress = 0
        gmax = 0
        for m in evs:
            if m.ts_ns and m.tid in last and m.ts_ns < last[m.tid]:
                regress += 1
            if m.ts_ns:
                last[m.tid] = max(last.get(m.tid, 0), m.ts_ns)
                if m.ts_ns < gmax:
                    global_regress += 1
                gmax = max(gmax, m.ts_ns)
        res[src] = {"events": len(evs), "per_thread_regressions": regress, "global_regressions": global_regress}
    return res
