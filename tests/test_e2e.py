"""Ponta a ponta: pool + coletor + simulador sob strace (nativo) e sob o emulador do gVisor."""
import json
import os
import shutil
import subprocess
import sys

import pytest

from conftest import ROOT, free_port

pytestmark = pytest.mark.skipif(shutil.which("strace") is None, reason="strace ausente")


def _run(tmp_path, monitor_args, scen="smoke"):
    env = {**os.environ, "PYTHONPATH": ROOT}
    tcp, http = free_port(), free_port()
    env.update(LAB_TCP=f"127.0.0.1:{tcp}", LAB_HTTP=f"127.0.0.1:{http}", OUT_DIR=str(tmp_path / "runs"),
               RUN_ID="e2e", SETTLE_S="1.5")
    return env


def _report(tmp_path):
    return json.load(open(tmp_path / "runs" / "e2e" / "report.json"))


def test_native_smoke_full_registration(tmp_path):
    env = _run(tmp_path, [])
    subprocess.check_call([os.path.join(ROOT, "scripts", "run_local.sh"), "smoke", "0.3"], env=env,
                          stdout=subprocess.DEVNULL, timeout=300)
    rep = _report(tmp_path)
    t = rep["totals"]
    assert t["tracked_syscalls_executed"] > 20
    assert t["registered"] == t["tracked_syscalls_executed"]
    assert rep["by_syscall"]["execve"]["detected"] > 0
    assert all(s["lost"] == 0 for s in rep["streams"])


def test_emulated_minimal_config_misses_ioctl(tmp_path):
    env = _run(tmp_path, [])
    subprocess.check_call([os.path.join(ROOT, "scripts", "run_emulated.sh"),
                           os.path.join(ROOT, "config", "pod_init.minimal.json"), "smoke", "0.3"],
                          env=env, stdout=subprocess.DEVNULL, timeout=300)
    rep = _report(tmp_path)
    assert rep["monitor_source"] == "GVISOR_SINK"
    assert rep["by_syscall"]["execve"]["registered"] > 0
    assert rep["by_syscall"]["ioctl"]["registered"] == 0      # sem ponto cru sysno/16
    assert rep["by_syscall"]["openat"]["registered"] == 0     # sem syscall/openat


def test_emulated_reported_drops_are_counted(tmp_path):
    env = _run(tmp_path, [])
    subprocess.check_call([os.path.join(ROOT, "scripts", "run_emulated.sh"),
                           os.path.join(ROOT, "config", "pod_init.json"), "adv_protobuf_loss", "0.2",
                           "--", "--drop-rate", "0.1"], env=env, stdout=subprocess.DEVNULL, timeout=300)
    rep = _report(tmp_path)
    sock = rep["by_syscall"]["socket"]
    missing = sock["executed"] - sock["registered"]
    assert missing > 0 and rep["gvisor_sink"]["dropped_reported"] > 0
