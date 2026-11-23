from pearllab.collector.correlate import correlate, derive_ppid
from pearllab.common.events import make_result
from pearllab.proto import events_pb2 as pb

GT, MON = pb.GROUND_TRUTH, pb.NATIVE_STRACE


def ev(src, sc, pid=1, **kw):
    e = pb.Event(source=src, syscall=sc, pid=pid, ts_ns=kw.pop("ts", 1))
    if "path" in kw:
        e.exe_path = kw.pop("path")
    if "res" in kw:
        e.result.CopyFrom(kw.pop("res"))
    if "ip" in kw:
        e.net.dst_ip, e.net.dst_port = kw.pop("ip"), kw.pop("port")
    if "fd" in kw:
        e.net.fd = kw.pop("fd")
    for k, v in kw.items():
        e.labels[k] = str(v)
    return e


def run(gt, mon):
    return correlate(gt, mon, {MON}, set())


def test_path_lookup_prefers_successful_exec():
    gt = [ev(GT, pb.EXECVE, 5, path="/w/bin/prl-miner", res=make_result(0))]
    mon = [ev(MON, pb.EXECVE, 5, path="/nonexistent-a/prl-miner", res=make_result(-1, 2)),
           ev(MON, pb.EXECVE, 5, path="/w/bin/prl-miner", res=make_result(0))]
    r = run(gt, mon)[0]
    assert r["registered"] and r["fidelity"] == []


def test_failed_exec_without_pid_does_not_steal_other_exec():
    gt = [ev(GT, pb.EXECVE, 0, path="/w/bin/pearl-miner", res=make_result(-1, 7))]  # E2BIG
    mon = [ev(MON, pb.EXECVE, 9, path="/w/bin/pearl-miner", res=make_result(0))]
    assert run(gt, mon)[0]["registered"] is False


def test_missing_connect_and_sendto_by_fd_fallback():
    gt = [ev(GT, pb.CONNECT, 3, ip="127.0.0.1", port=3333),
          ev(GT, pb.SENDTO, 3, ip="127.0.0.1", port=53, fd=9)]
    mon = [ev(MON, pb.SENDTO, 3, fd=9)]  # ponto cru: sem endereço
    rows = {r["syscall"]: r for r in run(gt, mon)}
    assert rows["connect"]["registered"] is False
    assert rows["sendto"]["registered"] and "sem_endereco_destino" in rows["sendto"]["fidelity"]


def test_ppid_derived_from_clone():
    mon = [ev(MON, pb.CLONE, 1, child_pid=2), ev(MON, pb.EXECVE, 2, path="/bin/x")]
    assert derive_ppid(mon) == 1 and mon[1].ppid == 1
