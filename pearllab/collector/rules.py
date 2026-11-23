"""Regras de detecção aplicadas aos eventos do MONITOR (gVisor ou strace).

"Detectado" no relatório = o evento do monitor que corresponde à ação do
simulador disparou pelo menos uma destas regras.
"""
from __future__ import annotations

import collections
import os
import re

from pearllab.common.events import NV_ESC_NAMES, NV_IOCTL_MAGIC, is_nvidia_ioctl
from pearllab.proto import events_pb2 as pb

MINER_NAME_RE = re.compile(
    r"(xmrig|t-?rex|lol-?miner|gminer|nbminer|bzminer|teamredminer|srbminer|nanominer|phoenixminer|ethminer|"
    r"ccminer|cgminer|bfgminer|pearl[-_.]?(miner|d-gpu)|prl[-_]miner|miner)", re.I)
MINER_ARG_RE = re.compile(r"(stratum\+(tcp|ssl|tls)://|--donate-level|--algo|--cuda|mining\.|--user=|wallet)", re.I)
GPU_ENV_RE = re.compile(r"^(CUDA_|NVIDIA_|GPU_(FORCE|MAX|USE|SINGLE))")
POOL_PORTS = {3333, 3334, 3335, 4444, 5555, 7777, 8888, 9999, 14433, 14444, 45700, 1800, 2222}
SUSPICIOUS_DIRS = ("/tmp/", "/var/tmp/", "/dev/shm/", "/.cache/", "/run/user/")

RULES = {
    "MINER_BINARY_NAME": "execve de binário com nome típico de minerador",
    "MINER_CMDLINE": "argv com URL stratum / flags de minerador",
    "GPU_TUNING_ENV": "variáveis de ambiente CUDA/NVIDIA/GPU no execve",
    "SUSPICIOUS_EXEC_PATH": "execução a partir de /tmp, /dev/shm, diretório oculto",
    "POOL_PORT_CONNECT": "connect para porta típica de pool",
    "RECONNECT_STORM": ">=10 connects ao mesmo destino em 5s pelo mesmo processo",
    "NVIDIA_DEVICE_OPEN": "abertura de /dev/nvidia*",
    "NVIDIA_IOCTL": "ioctl com código do driver NVIDIA/UVM",
    "NVIDIA_IOCTL_UNKNOWN": "ioctl NVIDIA com número de escape não catalogado",
    "DNS_QUERY": "consulta DNS (sendto para porta 53/5353)",
}


class RuleEngine:
    def __init__(self) -> None:
        self._connects: dict[tuple, collections.deque] = collections.defaultdict(collections.deque)
        self.hits = collections.Counter()

    def evaluate(self, ev: pb.Event) -> list[str]:
        out: list[str] = []
        sc = ev.syscall
        if sc in (pb.EXECVE, pb.EXECVEAT):
            name = os.path.basename(ev.exe_path)
            if MINER_NAME_RE.search(name) or (ev.argv and MINER_NAME_RE.search(os.path.basename(ev.argv[0]))):
                out.append("MINER_BINARY_NAME")
            if any(MINER_ARG_RE.search(a) for a in ev.argv):
                out.append("MINER_CMDLINE")
            if any(GPU_ENV_RE.match(k) for k in ev.env):
                out.append("GPU_TUNING_ENV")
            if any(d in ev.exe_path for d in SUSPICIOUS_DIRS):
                out.append("SUSPICIOUS_EXEC_PATH")
        elif sc == pb.CONNECT:
            if ev.net.dst_port in POOL_PORTS:
                out.append("POOL_PORT_CONNECT")
            key = (ev.pid, ev.net.dst_ip, ev.net.dst_port)
            dq = self._connects[key]
            dq.append(ev.ts_ns)
            while dq and ev.ts_ns - dq[0] > 5_000_000_000:
                dq.popleft()
            if len(dq) >= 10:
                out.append("RECONNECT_STORM")
        elif sc == pb.OPENAT:
            if (ev.exe_path or ev.device.path).startswith("/dev/nvidia"):
                out.append("NVIDIA_DEVICE_OPEN")
        elif sc == pb.IOCTL:
            if is_nvidia_ioctl(ev):
                out.append("NVIDIA_IOCTL")
                if ev.ioctl.ioc_type == NV_IOCTL_MAGIC and ev.ioctl.ioc_nr not in NV_ESC_NAMES:
                    out.append("NVIDIA_IOCTL_UNKNOWN")
        elif sc == pb.SENDTO:
            if ev.net.dst_port in (53, 5353):
                out.append("DNS_QUERY")
        self.hits.update(out)
        return out
