import os

from conftest import wait_until
from pearllab.common.telemetry import AsyncSink, read_delimited
from pearllab.proto import events_pb2 as pb


def test_async_sink_delivers_and_counts(collector, tmp_path):
    sink = AsyncSink(collector.endpoint, "t1", pb.GROUND_TRUTH, run_id="r", journal_path=str(tmp_path / "j.pb"))
    for i in range(500):
        sink.emit(pb.Event(syscall=pb.SOCKET, syscall_name="socket", pid=1))
    c = sink.close()
    assert c["enqueued"] == 501 and c["dropped_queue_full"] == 0
    assert wait_until(lambda: collector.run.streams.get("t1") and collector.run.streams["t1"].declared_total == 501)
    st = collector.run.streams["t1"].summary()
    assert st["lost"] == 0 and st["duplicates"] == 0 and st["out_of_order"] == 0
    assert len(list(read_delimited(str(tmp_path / "j.pb")))) == 501
    assert len(collector.run.gt) == 500  # STATS não entra na verdade de campo


def test_spool_and_replay_when_sink_down(collector, tmp_path):
    collector.pause.set()  # coletor "lento": aceita mas não lê
    sink = AsyncSink(collector.endpoint, "t2", pb.GROUND_TRUTH, journal_path=str(tmp_path / "j2.pb"))
    for _ in range(50):
        sink.emit(pb.Event(syscall=pb.CONNECT, pid=2))
    import threading
    threading.Timer(2.5, collector.pause.clear).start()
    sink.close(timeout=30)
    assert wait_until(lambda: collector.run.streams.get("t2") and collector.run.streams["t2"].declared_total)
    st = collector.run.streams["t2"].summary()
    assert st["lost"] == 0
    assert st["late"] > 0  # eventos chegaram após o limiar (backpressure do sink)


def test_lost_events_detected_by_seq_gap(collector):
    from pearllab.collector.store import StreamStats
    st = StreamStats("x", pb.GROUND_TRUTH, late_ns=10**9)
    for s in [0, 1, 2, 5, 3, 3]:
        st.add(pb.Event(seq=s, ts_ns=1, emit_ts_ns=1), 2)
    st.add(pb.Event(seq=7, syscall=pb.STATS, labels={"last_seq": "7"}, emit_ts_ns=1), 2)
    s = st.summary()
    assert s["expected"] == 8 and s["lost"] == 2 and s["duplicates"] == 1 and s["out_of_order"] == 1
