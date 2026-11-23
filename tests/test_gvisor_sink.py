import os
import socket
import struct
import threading

from conftest import wait_until
from pearllab.collector.gvisor_sink import HEADER, GVisorDecoder, GVisorSinkServer
from pearllab.proto import events_pb2 as pb


def _client(path, dec):
    c = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    c.connect(path)
    c.send(dec.common.Handshake(version=1).SerializeToString())
    reply = dec.common.Handshake()
    reply.ParseFromString(c.recv(64))
    assert reply.version >= 1
    return c


def test_wire_protocol_decode_and_accounting(stub_protos, tmp_path):
    dec = GVisorDecoder(stub_protos, "x86_64")
    got = []
    srv = GVisorSinkServer(str(tmp_path / "g.sock"), dec, got.append, threading.Event())
    srv.start()
    c = _client(srv.path, dec)
    num = {n: k for k, (n, _) in dec.types.items()}
    cls = {n: c_ for _, (n, c_) in dec.types.items()}

    def send(tname, msg, dropped=0):
        c.send(HEADER.pack(HEADER.size, num[tname], dropped) + msg.SerializeToString())

    clone = cls["MESSAGE_SENTRY_CLONE"]()
    clone.context_data.thread_group_id = 10; clone.context_data.time_ns = 1
    clone.created_thread_id = clone.created_thread_group_id = 11
    send("MESSAGE_SENTRY_CLONE", clone)
    ex = cls["MESSAGE_SENTRY_EXEC"]()
    ex.context_data.thread_group_id = 11; ex.context_data.time_ns = 2
    ex.binary_path = "/tmp/xmrig"; ex.argv.extend(["xmrig", "-o", "stratum+tcp://x:3333"]); ex.env.append("CUDA_VISIBLE_DEVICES=0")
    send("MESSAGE_SENTRY_EXEC", ex)
    op = cls["MESSAGE_SYSCALL_OPEN"]()
    op.context_data.thread_group_id = 11; op.context_data.time_ns = 3
    op.pathname = "/dev/nvidiactl"; op.exit.result = 5
    send("MESSAGE_SYSCALL_OPEN", op)
    raw = cls["MESSAGE_SYSCALL_RAW"]()
    raw.context_data.thread_group_id = 11; raw.context_data.time_ns = 4
    raw.sysno = 16; raw.arg1 = 5; raw.arg2 = 0xC04846D2; raw.exit.result = 0
    send("MESSAGE_SYSCALL_RAW", raw, dropped=3)
    co = cls["MESSAGE_SYSCALL_CONNECT"]()
    co.context_data.thread_group_id = 11; co.context_data.time_ns = 5
    co.fd = 6; co.address = struct.pack("<H", 2) + struct.pack(">H", 3333) + socket.inet_aton("127.0.0.1") + b"\0" * 8
    send("MESSAGE_SYSCALL_CONNECT", co, dropped=2)  # contador cumulativo andou p/ trás => reordenação
    send("MESSAGE_SYSCALL_CONNECT", co, dropped=2)  # duplicata exata
    c.send(HEADER.pack(HEADER.size, 999, 3) + b"\x01\x02")  # tipo desconhecido
    assert wait_until(lambda: len(got) >= 6)
    by = {e.syscall: e for e in got}
    assert by[pb.EXECVE].exe_path == "/tmp/xmrig" and by[pb.EXECVE].ppid == 10
    assert by[pb.EXECVE].env["CUDA_VISIBLE_DEVICES"] == "0" and by[pb.EXECVE].phase == pb.SENTRY
    assert by[pb.IOCTL].device.path == "/dev/nvidiactl" and by[pb.IOCTL].ioctl.request_name == "NV_ESC_CHECK_VERSION_STR"
    assert by[pb.CONNECT].net.dst_ip == "127.0.0.1" and by[pb.CONNECT].net.dst_port == 3333
    assert srv.dropped_reported == 3
    assert srv.stats["dropped_counter_regressions"] == 1
    assert srv.stats["duplicates"] == 1
    assert srv.stats["undecoded_types"] == 1
    c.close()
