import socket

from pearllab.monitors.strace_parser import StraceState
from pearllab.proto import events_pb2 as pb

LINES = """\
100  1700000000.000001 execve("/tmp/pearllab/bin/xmrig", ["xmrig", "--url", "stratum+tcp://p:3333", "a\\303\\247"], ["PATH=/bin", "CUDA_VISIBLE_DEVICES=0"]) = 0
100  1700000000.000002 clone3({flags=CLONE_VM|CLONE_FS|CLONE_THREAD|CLONE_SIGHAND, child_tid=0x1, exit_signal=0, stack=0x7f, stack_size=0x7fff00}, 88) = 101
100  1700000000.000003 vfork( <unfinished ...>
102  1700000000.000004 execve("/bin/true", ["true"], 0x7ffd /* 3 vars */) = 0
100  1700000000.000005 <... vfork resumed>) = 102
101  1700000000.000006 socket(AF_INET6, SOCK_STREAM|SOCK_CLOEXEC, IPPROTO_IP) = 5
101  1700000000.000007 connect(5, {sa_family=AF_INET6, sin6_port=htons(3333), sin6_flowinfo=htonl(0), inet_pton(AF_INET6, "::ffff:127.0.0.1", &sin6_addr), sin6_scope_id=0}, 28) = -1 ECONNREFUSED (Connection refused)
100  1700000000.000008 openat(AT_FDCWD, "/dev/nvidiactl", O_RDWR|O_CLOEXEC) = 7
100  1700000000.000009 ioctl(0x7, 0xc04846d2, 0x7ffc) = -1 ENOTTY (Inappropriate ioctl for device)
100  1700000000.000010 sendto(6, "\\x12\\x34", 2, 0, {sa_family=AF_INET, sin_port=htons(5353), sin_addr=inet_addr("127.0.0.1")}, 16) = 2
"""


def test_parse_all_shapes():
    st = StraceState()
    evs = [e for e in (st.feed(l) for l in LINES.splitlines()) if e is not None]
    by = {e.syscall_name: e for e in evs}
    ex = evs[0]
    assert ex.exe_path.endswith("xmrig") and ex.argv_count == 4 and ex.argv[3] == "aç"
    assert ex.env["CUDA_VISIBLE_DEVICES"] == "0" and ex.env_count == 2
    assert by["clone3"].labels["thread"] == "1"
    assert by["vfork"].labels["child_pid"] == "102"
    sock = by["socket"]
    assert sock.pid == 100 and sock.tid == 101  # thread mapeada para o tgid
    assert sock.net.domain == socket.AF_INET6 and sock.net.sock_type == socket.SOCK_STREAM
    con = by["connect"]
    assert con.net.dst_ip == "127.0.0.1" and con.net.dst_port == 3333 and con.result.errname == "ECONNREFUSED"
    io = by["ioctl"]
    assert io.device.path == "/dev/nvidiactl" and io.ioctl.request_name == "NV_ESC_CHECK_VERSION_STR"
    assert io.ioctl.ioc_size == 72
    assert by["sendto"].net.dst_port == 5353
    assert by["execve"].syscall == pb.EXECVE
