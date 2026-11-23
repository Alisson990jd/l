"""Detection Collector — sink externo ao sandbox.

Entradas:
  * TCP (lab):   quadros EventBatch (verdade de campo, strace bridge, relays);
  * UNIX SEQPACKET (gVisor remote sink): stream nativo do `runsc trace`.
Saídas:
  * painel HTTP + API JSON;  * runs/<run_id>/{events.pb, report.json, report.md}.
"""
from __future__ import annotations

import json
import os
import socketserver
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pearllab.collector import report as report_mod
from pearllab.collector.rules import RuleEngine
from pearllab.collector.store import Run, StreamStats, is_internal
from pearllab.common.telemetry import read_frames
from pearllab.proto import events_pb2 as pb

STATIC = os.path.join(os.path.dirname(__file__), "static")


class Collector:
    def __init__(self, out_dir: str, internal_ports: set[int], late_ms: int = 2000):
        self.out_dir = out_dir
        self.internal_ports = internal_ports
        self.late_ns = late_ms * 1_000_000
        self.lock = threading.RLock()
        self.pause = threading.Event()
        self.gvisor = None  # GVisorSinkServer
        self.run = self._new_run(time.strftime("adhoc-%Y%m%d-%H%M%S"))
        self.history: list[str] = []
        self._report_cache: tuple[int, dict] | None = None

    def _new_run(self, run_id: str) -> Run:
        run = Run(run_id, self.out_dir, self.late_ns)
        run.engine = RuleEngine()
        if self.__dict__.get("gvisor") is not None:
            run.gvisor_baseline = self._gvisor_snapshot()
        return run

    # ------------------------------------------------------------ ingest --
    def ingest(self, ev: pb.Event, recv_ns: int | None = None) -> None:
        recv_ns = recv_ns or time.time_ns()
        if not ev.recv_ts_ns:
            ev.recv_ts_ns = recv_ns
        with self.lock:
            run = self.run
        with run.lock:
            if ev.stream_id and ev.source in (pb.GROUND_TRUTH, pb.NATIVE_STRACE):
                st = run.streams.get(ev.stream_id)
                if st is None:
                    st = run.streams[ev.stream_id] = StreamStats(ev.stream_id, ev.source, self.late_ns)
                if not st.add(ev, recv_ns):
                    return
            if ev.syscall == pb.STATS:
                return
            if ev.source == pb.GROUND_TRUTH:
                run.gt.append(ev)
            else:
                if is_internal(ev, self.internal_ports):
                    run.internal_filtered += 1
                    return
                hits = run.engine.evaluate(ev)
                if hits:
                    ev.labels["rules"] = ",".join(hits)
                    run.alerts.update(hits)
                run.monitor.append(ev)
            run.persist(ev)
            run.version += 1

    # --------------------------------------------------------------- runs --
    def start_run(self, run_id: str) -> dict:
        with self.lock:
            old = self.run
            self.finish(old)
            self.run = self._new_run(run_id)
            return {"run_id": run_id, "previous": old.run_id}

    def finish(self, run: Run) -> dict:
        rep = self.report(run)
        run.close()
        json.dump(rep, open(os.path.join(run.dir, "report.json"), "w"), indent=1, ensure_ascii=False)
        open(os.path.join(run.dir, "report.md"), "w").write(report_mod.render_md(rep))
        if run.run_id not in self.history:
            self.history.append(run.run_id)
        return rep

    def stop_run(self) -> dict:
        with self.lock:
            run = self.run
            rep = self.finish(run)
            self.run = self._new_run(time.strftime("adhoc-%Y%m%d-%H%M%S"))
        return {"run_id": run.run_id, "dir": run.dir, "totals": rep["totals"]}

    def _gvisor_snapshot(self) -> dict:
        g = self.gvisor
        if g is None:
            return {}
        return {**dict(g.stats), "dropped_reported": g.dropped_reported, "by_type": dict(g.by_type)}

    def gvisor_delta(self, run: Run) -> dict:
        now, base = self._gvisor_snapshot(), run.gvisor_baseline
        if not now:
            return {}
        out = {}
        for k, v in now.items():
            if isinstance(v, dict):
                b = base.get(k, {})
                out[k] = {kk: vv - b.get(kk, 0) for kk, vv in v.items() if vv - b.get(kk, 0)}
            elif k == "handshake_version":
                out[k] = v
            else:
                out[k] = v - base.get(k, 0)
        return out

    def report(self, run: Run | None = None) -> dict:
        run = run or self.run
        with run.lock:
            if self._report_cache and self._report_cache[0] == (id(run), run.version):
                return self._report_cache[1]
            gt, mon = list(run.gt), list(run.monitor)
            streams = [s.summary() for s in run.streams.values()]
            alerts = dict(run.alerts)
            ver = (id(run), run.version)
        rep = report_mod.build(run.run_id, gt, mon, streams, self.gvisor_delta(run), alerts,
                               {"internal_filtered": run.internal_filtered, "paused": self.pause.is_set(),
                                "history": self.history[-20:]})
        self._report_cache = (ver, rep)
        return rep


class LabTCPHandler(socketserver.BaseRequestHandler):
    collector: Collector

    def handle(self) -> None:
        try:
            for frame in read_frames(self.request):
                while self.collector.pause.is_set():
                    time.sleep(0.05)
                recv = time.time_ns()
                batch = pb.EventBatch()
                batch.ParseFromString(frame)
                for ev in batch.events:
                    self.collector.ingest(ev, recv)
        except (OSError, ValueError):
            pass


class ThreadingTCP(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_http(collector: Collector, host: str, port: int) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencioso
            pass

        def _json(self, obj, code=200):
            data = json.dumps(obj, ensure_ascii=False, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            if u.path in ("/", "/index.html"):
                data = open(os.path.join(STATIC, "index.html"), "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(data)
            elif u.path == "/api/report":
                rid = q.get("run_id")
                if rid and rid != collector.run.run_id:
                    p = os.path.join(collector.out_dir, rid, "report.json")
                    return self._json(json.load(open(p)) if os.path.exists(p) else {"error": "not found"})
                self._json(collector.report())
            elif u.path == "/api/report.md":
                rep = collector.report()
                data = report_mod.render_md(rep).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.end_headers()
                self.wfile.write(data)
            elif u.path == "/api/events":
                n = int(q.get("limit", 100))
                src = q.get("source")
                with collector.run.lock:
                    evs = (collector.run.monitor if src != "GROUND_TRUTH" else collector.run.gt)[-n:]
                from google.protobuf.json_format import MessageToDict
                self._json([MessageToDict(e) for e in evs])
            elif u.path == "/api/health":
                self._json({"ok": True, "run_id": collector.run.run_id, "paused": collector.pause.is_set(),
                            "gvisor": collector._gvisor_snapshot()})
            else:
                self._json({"error": "not found"}, 404)

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            if u.path == "/api/run/start":
                self._json(collector.start_run(q.get("run_id") or time.strftime("run-%Y%m%d-%H%M%S")))
            elif u.path == "/api/run/stop":
                self._json(collector.stop_run())
            elif u.path == "/api/control/pause":
                secs = float(q.get("seconds", 5))
                collector.pause.set()
                threading.Timer(secs, collector.pause.clear).start()
                self._json({"paused_for": secs})
            elif u.path == "/api/control/resume":
                collector.pause.clear()
                self._json({"paused": False})
            elif u.path == "/api/import/runsc-log":
                from pearllab.monitors.runsc_log import parse_runsc_log
                evs = parse_runsc_log(q["path"])
                for e in evs:
                    collector.ingest(e)
                self._json({"imported": len(evs)})
            else:
                self._json({"error": "not found"}, 404)

    return ThreadingHTTPServer((host, port), H)
