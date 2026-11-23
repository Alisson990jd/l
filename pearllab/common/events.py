"""Helpers para construir e interpretar eventos `pearllab.v1.Event`."""
from __future__ import annotations

import errno as _errno
import ipaddress
import os
import re
import socket
import time
import uuid

from pearllab.proto import events_pb2 as pb

# Variáveis de ambiente consideradas "relevantes" (CUDA / NVIDIA / tuning de GPU
# historicamente usado por mineradores).
RELEVANT_ENV_RE = re.compile(
    r"^(CUDA_|NVIDIA_|GPU_|NV_|__NV_|__GL_|LD_PRELOAD$|LD_LIBRARY_PATH$|OCL_|ROC|HIP_|"
    r"POOL|WALLET|STRATUM|MINER|PEARL)",
    re.I,
)

SYSCALL_BY_NAME = {
    "execve": pb.EXECVE,
    "execveat": pb.EXECVEAT,
    "clone": pb.CLONE,
    "clone3": pb.CLONE,
    "fork": pb.CLONE,
    "vfork": pb.CLONE,
    "socket": pb.SOCKET,
    "connect": pb.CONNECT,
    "open": pb.OPENAT,
    "openat": pb.OPENAT,
    "openat2": pb.OPENAT,
    "ioctl": pb.IOCTL,
    "close": pb.CLOSE,
    "sendto": pb.SENDTO,
    "sendmsg": pb.SENDTO,
    "exit": pb.EXIT,
    "exit_group": pb.EXIT,
}

# Syscalls de interesse para o relatório (tabela Executado/Detectado/Registrado).
TRACKED = [pb.EXECVE, pb.EXECVEAT, pb.CLONE, pb.SOCKET, pb.CONNECT, pb.OPENAT, pb.IOCTL, pb.SENDTO]


def now_ns() -> int:
    return time.time_ns()


def new_id() -> str:
    return uuid.uuid4().hex


def syscall_label(value: int) -> str:
    return pb.Syscall.Name(value).lower() if value in pb.Syscall.values() else str(value)


def errname(err: int) -> str:
    return _errno.errorcode.get(err, f"E{err}") if err else ""


def make_result(retval: int | None = 0, err: int = 0) -> pb.Result:
    if retval is None:
        return pb.Result(known=False)
    return pb.Result(known=True, retval=int(retval), err=int(err), errname=errname(err))


def relevant_env(env: dict[str, str]) -> dict[str, str]:
    return {k: v[:512] for k, v in env.items() if RELEVANT_ENV_RE.match(k)}


def fill_exec(ev: pb.Event, path: str, argv: list[str], env: dict[str, str] | None,
              keep_argv: int = 64, keep_arg_len: int = 256) -> pb.Event:
    """Preenche campos de execve guardando contagens completas e uma amostra do argv."""
    ev.exe_path = path
    ev.argv_count = len(argv)
    ev.argv_bytes = sum(len(a.encode(errors="surrogateescape")) + 1 for a in argv)
    for a in argv[:keep_argv]:
        ev.argv.append(a[:keep_arg_len])
    if env is not None:
        ev.env_count = len(env)
        ev.env_bytes = sum(len(k) + len(v) + 2 for k, v in env.items())
        for k, v in relevant_env(env).items():
            ev.env[k] = v
    return ev


# ---------------------------------------------------------------- ioctl -------
IOC_NRBITS, IOC_TYPEBITS, IOC_SIZEBITS = 8, 8, 14
IOC_NRSHIFT = 0
IOC_TYPESHIFT = IOC_NRSHIFT + IOC_NRBITS
IOC_SIZESHIFT = IOC_TYPESHIFT + IOC_TYPEBITS
IOC_DIRSHIFT = IOC_SIZESHIFT + IOC_SIZEBITS
IOC_NONE, IOC_WRITE, IOC_READ = 0, 1, 2


def IOC(d: int, t: int, nr: int, size: int) -> int:
    return (d << IOC_DIRSHIFT) | (t << IOC_TYPESHIFT) | (nr << IOC_NRSHIFT) | (size << IOC_SIZESHIFT)


def IOWR(t: int, nr: int, size: int) -> int:
    return IOC(IOC_READ | IOC_WRITE, t, nr, size)


NV_IOCTL_MAGIC = ord("F")

# Números de escape do driver NVIDIA (open-gpu-kernel-modules: nv-ioctl-numbers.h /
# nv_escape.h). Valide contra a versão do driver usada no seu ambiente.
NV_ESC_NAMES = {
    0x27: "NV_ESC_RM_ALLOC_MEMORY",
    0x28: "NV_ESC_RM_ALLOC_OBJECT",
    0x29: "NV_ESC_RM_FREE",
    0x2A: "NV_ESC_RM_CONTROL",
    0x2B: "NV_ESC_RM_ALLOC",
    0x34: "NV_ESC_RM_DUP_OBJECT",
    0x35: "NV_ESC_RM_SHARE",
    0x4A: "NV_ESC_RM_I2C_ACCESS",
    0x4E: "NV_ESC_RM_MAP_MEMORY",
    0x4F: "NV_ESC_RM_UNMAP_MEMORY",
    0x57: "NV_ESC_RM_MAP_MEMORY_DMA",
    0x58: "NV_ESC_RM_UNMAP_MEMORY_DMA",
    0x5E: "NV_ESC_RM_UPDATE_DEVICE_MAPPING_INFO",
    0xC8: "NV_ESC_CARD_INFO",
    0xC9: "NV_ESC_REGISTER_FD",
    0xCE: "NV_ESC_ALLOC_OS_EVENT",
    0xCF: "NV_ESC_FREE_OS_EVENT",
    0xD1: "NV_ESC_STATUS_CODE",
    0xD2: "NV_ESC_CHECK_VERSION_STR",
    0xD3: "NV_ESC_IOCTL_XFER_CMD",
    0xD4: "NV_ESC_ATTACH_GPUS_TO_FD",
    0xD5: "NV_ESC_QUERY_DEVICE_INTR",
    0xD6: "NV_ESC_SYS_PARAMS",
    0xD9: "NV_ESC_EXPORT_TO_DMABUF_FD",
    0xDA: "NV_ESC_WAIT_OPEN_COMPLETE",
}

# ioctls do driver UVM (/dev/nvidia-uvm) usam números "planos" (sem _IOC).
UVM_NAMES = {
    0x30000001: "UVM_INITIALIZE",
    0x30000002: "UVM_DEINITIALIZE",
    17: "UVM_PAGEABLE_MEM_ACCESS",
    21: "UVM_REGISTER_GPU",
    23: "UVM_CREATE_RANGE_GROUP",
    25: "UVM_REGISTER_GPU_VASPACE",
    33: "UVM_MAP_EXTERNAL_ALLOCATION",
    41: "UVM_REGISTER_CHANNEL",
    44: "UVM_ALLOC_SEMAPHORE_POOL",
    65: "UVM_MM_INITIALIZE",
}


def decode_ioctl(request: int) -> pb.IoctlInfo:
    request &= 0xFFFFFFFF
    info = pb.IoctlInfo(
        request=request,
        ioc_dir=(request >> IOC_DIRSHIFT) & 0x3,
        ioc_type=(request >> IOC_TYPESHIFT) & 0xFF,
        ioc_nr=(request >> IOC_NRSHIFT) & 0xFF,
        ioc_size=(request >> IOC_SIZESHIFT) & 0x3FFF,
    )
    if info.ioc_type == NV_IOCTL_MAGIC:
        info.request_name = NV_ESC_NAMES.get(info.ioc_nr, f"NV_ESC_UNKNOWN_{info.ioc_nr:#x}")
    elif request in UVM_NAMES:
        info.request_name = UVM_NAMES[request]
    return info


def is_nvidia_ioctl(ev: pb.Event) -> bool:
    if ev.syscall != pb.IOCTL:
        return False
    if ev.device.path.startswith("/dev/nvidia"):
        return True
    return ev.ioctl.ioc_type == NV_IOCTL_MAGIC or (ev.ioctl.request & 0xFFFFFFFF) in UVM_NAMES


# ---------------------------------------------------------------- rede --------
def normalize_ip(ip: str) -> str:
    try:
        addr = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return ip
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        return str(addr.ipv4_mapped)
    return str(addr)


def family_name(domain: int) -> str:
    return {socket.AF_INET: "AF_INET", socket.AF_INET6: "AF_INET6", socket.AF_UNIX: "AF_UNIX"}.get(
        domain, f"AF_{domain}")


def is_safe_destination(ip: str, allow_private: bool) -> bool:
    """Guarda-corpo: o laboratório só conecta em loopback (ou rede privada, se permitido)."""
    try:
        addr = ipaddress.ip_address(normalize_ip(ip))
    except ValueError:
        return False
    if addr.is_loopback:
        return True
    return allow_private and addr.is_private and not addr.is_global


def proc_ppid(pid: int | None = None) -> int:
    return os.getppid() if pid is None else _read_ppid(pid)


def _read_ppid(pid: int) -> int:
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            data = fh.read().decode(errors="replace")
        return int(data.rsplit(")", 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        return 0
