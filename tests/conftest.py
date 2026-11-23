import os
import socket
import subprocess
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="session")
def stub_protos(tmp_path_factory):
    out = tmp_path_factory.mktemp("gvisor_stub_py")
    subprocess.check_call([os.path.join(ROOT, "scripts", "compile_gvisor_protos.sh"),
                           os.path.join(ROOT, "tests", "fixtures", "gvisor_stub"), str(out)],
                          stdout=subprocess.DEVNULL)
    return str(out)


@pytest.fixture
def collector(tmp_path):
    """Coletor em processo, com ingestão TCP em porta efêmera."""
    import threading
    from pearllab.collector.server import Collector, LabTCPHandler, ThreadingTCP
    port = free_port()
    col = Collector(str(tmp_path / "runs"), internal_ports={port})
    LabTCPHandler.collector = col
    srv = ThreadingTCP(("127.0.0.1", port), LabTCPHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    col.endpoint = f"127.0.0.1:{port}"
    yield col
    srv.shutdown()


def wait_until(pred, timeout=10.0):
    t = time.time()
    while time.time() - t < timeout:
        if pred():
            return True
        time.sleep(0.05)
    return False
