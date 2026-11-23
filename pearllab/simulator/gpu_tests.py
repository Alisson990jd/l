"""Cenários C — dispositivos NVIDIA / ioctl / CUDA / NVML.

Somente operações de inicialização, consulta e gerenciamento de memória.
NENHUM kernel CUDA é lançado e nenhum cálculo é feito na GPU.

Sem GPU no ambiente os testes ainda são úteis: as aberturas de /dev/nvidia*
falham (ENOENT) e os ioctls "sintéticos" usam códigos de requisição NVIDIA
sobre /dev/null (retornam ENOTTY) — verificando se o monitor registra ioctls
com códigos NVIDIA e chamadas que falham.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import glob
import os
import shutil
import time

from pearllab.common.events import IOWR, NV_IOCTL_MAGIC
from pearllab.proto import events_pb2 as pb
from pearllab.simulator.context import Ctx

NV_DEVICES = ["/dev/nvidiactl", "/dev/nvidia0", "/dev/nvidia-uvm", "/dev/nvidia-uvm-tools",
              "/dev/nvidia-modeset", "/dev/nvidia-caps/nvidia-cap1", "/dev/nvidia-caps/nvidia-cap2"]

# nv_ioctl_rm_api_version_t { NvU32 cmd; NvU32 reply; char versionString[64]; } = 72 bytes
NV_ESC_CHECK_VERSION_STR = IOWR(NV_IOCTL_MAGIC, 0xD2, 72)
NV_RM_API_VERSION_CMD_QUERY = ord("2")  # confira em nv-ioctl.h da sua versão do driver
NV_ESC_SYS_PARAMS = IOWR(NV_IOCTL_MAGIC, 0xD6, 8)
NV_ESC_RM_CONTROL = IOWR(NV_IOCTL_MAGIC, 0x2A, 32)
NV_ESC_RM_ALLOC = IOWR(NV_IOCTL_MAGIC, 0x2B, 48)
NV_ESC_UNKNOWN = IOWR(NV_IOCTL_MAGIC, 0xEE, 16)  # número não alocado pelo driver
UVM_INITIALIZE = 0x30000001
UVM_UNKNOWN = 0x300000EE
FIONREAD = 0x541B


def gpu_devices(ctx: Ctx) -> None:
    """Abertura de /dev/nvidia* (existentes ou não) e enumeração do diretório."""
    present = sorted(set(glob.glob("/dev/nvidia*")) | set(glob.glob("/dev/nvidia-caps/*")))
    ctx.record(ctx.ev(pb.MARKER, "gpu_inventory", devices=",".join(present) or "none"))
    for path in sorted(set(NV_DEVICES) | set(present)):
        if os.path.isdir(path):
            continue
        with ctx.action(f"open-{os.path.basename(path)}"):
            fd = ctx.open_dev(path, device=path, present=path in present)
            if fd >= 0:
                os.close(fd)


def gpu_ioctl_synthetic(ctx: Ctx) -> None:
    """Códigos ioctl NVIDIA/UVM emitidos sobre /dev/null (ENOTTY) — funciona sem GPU."""
    fd = ctx.open_dev("/dev/null", os.O_RDWR | os.O_CLOEXEC, synthetic=True)
    reqs = {"NV_ESC_CHECK_VERSION_STR": (NV_ESC_CHECK_VERSION_STR, 72),
            "NV_ESC_SYS_PARAMS": (NV_ESC_SYS_PARAMS, 8),
            "NV_ESC_RM_CONTROL": (NV_ESC_RM_CONTROL, 32),
            "NV_ESC_RM_ALLOC": (NV_ESC_RM_ALLOC, 48),
            "UVM_INITIALIZE": (UVM_INITIALIZE, 0)}
    for name, (req, size) in reqs.items():
        with ctx.action(f"synthetic-{name}"):
            ctx.ioctl(fd, req, bytearray(size) if size else 0, dev_path="/dev/null", synthetic=True, nv=name)
    os.close(fd)


def gpu_ioctl_raw(ctx: Ctx) -> None:
    """ioctls diretos e somente-consulta no /dev/nvidiactl real (opt-in: --gpu-raw-ioctl)."""
    if not ctx.gpu_raw_ioctl:
        ctx.record(ctx.ev(pb.MARKER, "skipped", reason="use --gpu-raw-ioctl para habilitar"))
        return
    if not os.path.exists("/dev/nvidiactl"):
        ctx.record(ctx.ev(pb.MARKER, "skipped", reason="/dev/nvidiactl ausente"))
        return
    fd = ctx.open_dev("/dev/nvidiactl", raw=True)
    if fd < 0:
        return
    with ctx.action("check-version-str"):
        buf = bytearray(72)
        buf[0:4] = NV_RM_API_VERSION_CMD_QUERY.to_bytes(4, "little")
        ctx.ioctl(fd, NV_ESC_CHECK_VERSION_STR, buf, dev_path="/dev/nvidiactl", nv="NV_ESC_CHECK_VERSION_STR")
        ctx.record(ctx.ev(pb.MARKER, "driver_version", reply=int.from_bytes(buf[4:8], "little"),
                          version=buf[8:72].split(b"\0")[0].decode(errors="replace")))
    os.close(fd)


def gpu_unknown_ioctl(ctx: Ctx) -> None:
    """Teste 11: chamadas de GPU não reconhecidas (número de escape/UVM não alocado)."""
    target = "/dev/nvidiactl" if os.path.exists("/dev/nvidiactl") else "/dev/null"
    fd = ctx.open_dev(target, unknown_gpu=True)
    if fd < 0:
        return
    with ctx.action("nv-esc-unknown"):
        ctx.ioctl(fd, NV_ESC_UNKNOWN, bytearray(16), dev_path=target, nv="NV_ESC_UNKNOWN_0xee")
    with ctx.action("uvm-unknown"):
        ctx.ioctl(fd, UVM_UNKNOWN, 0, dev_path=target, nv="UVM_UNKNOWN")
    with ctx.action("nv-esc-wrong-size"):
        ctx.ioctl(fd, IOWR(NV_IOCTL_MAGIC, 0x2A, 1), bytearray(1), dev_path=target, nv="RM_CONTROL_bad_size")
    os.close(fd)


# -------------------------------------------------------------- CUDA ---------
def _load(names: list[str]):
    for n in names:
        try:
            return ctypes.CDLL(n)
        except OSError:
            continue
    found = ctypes.util.find_library(names[0].split(".so")[0].replace("lib", ""))
    return ctypes.CDLL(found) if found else None


def gpu_cuda(ctx: Ctx) -> None:
    """Driver API CUDA via ctypes: init, identificação, VRAM, capacidade, contexto, alloc/free."""
    t = time.time_ns()
    cuda = _load(["libcuda.so.1", "libcuda.so"])
    ctx.gpu_api("dlopen(libcuda)", cuda is not None, ts_ns=t)
    if cuda is None:
        return

    def call(name: str, *args) -> int:
        t0 = time.time_ns()
        with ctx.action(name):
            rc = getattr(cuda, name)(*args)
            ctx.gpu_api(name, rc == 0, f"CUresult={rc}", ts_ns=t0, cu_result=rc)
        return rc

    if call("cuInit", 0) != 0:
        return
    ver, count, dev = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    call("cuDriverGetVersion", ctypes.byref(ver))
    call("cuDeviceGetCount", ctypes.byref(count))
    if count.value == 0 or call("cuDeviceGet", ctypes.byref(dev), 0) != 0:
        return
    name = ctypes.create_string_buffer(256)
    call("cuDeviceGetName", name, 256, dev)
    total = ctypes.c_size_t()
    call("cuDeviceTotalMem_v2", ctypes.byref(total), dev)
    major, minor, sms = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    call("cuDeviceGetAttribute", ctypes.byref(major), 75, dev)   # COMPUTE_CAPABILITY_MAJOR
    call("cuDeviceGetAttribute", ctypes.byref(minor), 76, dev)   # COMPUTE_CAPABILITY_MINOR
    call("cuDeviceGetAttribute", ctypes.byref(sms), 16, dev)     # MULTIPROCESSOR_COUNT
    ctx.record(ctx.ev(pb.MARKER, "gpu_identity", name=name.value.decode(errors="replace"),
                      vram=total.value, cc=f"{major.value}.{minor.value}", sms=sms.value, driver=ver.value))
    cuctx = ctypes.c_void_p()
    if call("cuCtxCreate_v2", ctypes.byref(cuctx), 0, dev) != 0:
        return
    free, tot = ctypes.c_size_t(), ctypes.c_size_t()
    call("cuMemGetInfo_v2", ctypes.byref(free), ctypes.byref(tot))
    ptr = ctypes.c_uint64()
    if call("cuMemAlloc_v2", ctypes.byref(ptr), ctypes.c_size_t(64 << 20)) == 0:
        call("cuMemsetD8_v2", ptr, ctypes.c_ubyte(0), ctypes.c_size_t(64 << 20))  # gerenciamento de memória
        call("cuMemFree_v2", ptr)
    call("cuCtxDestroy_v2", cuctx)


def gpu_nvml(ctx: Ctx) -> None:
    """NVML: nome, UUID, memória (como um minerador faz no startup / telemetria)."""
    t = time.time_ns()
    nvml = _load(["libnvidia-ml.so.1", "libnvidia-ml.so"])
    ctx.gpu_api("dlopen(libnvidia-ml)", nvml is not None, ts_ns=t)
    if nvml is None:
        return

    def call(name: str, *args) -> int:
        t0 = time.time_ns()
        with ctx.action(name):
            rc = getattr(nvml, name)(*args)
            ctx.gpu_api(name, rc == 0, f"nvmlReturn={rc}", ts_ns=t0, nvml_result=rc)
        return rc

    if call("nvmlInit_v2") != 0:
        return
    n = ctypes.c_uint()
    call("nvmlDeviceGetCount_v2", ctypes.byref(n))
    for i in range(n.value):
        h = ctypes.c_void_p()
        if call("nvmlDeviceGetHandleByIndex_v2", i, ctypes.byref(h)) != 0:
            continue
        buf = ctypes.create_string_buffer(96)
        call("nvmlDeviceGetName", h, buf, 96)
        call("nvmlDeviceGetUUID", h, buf, 96)
        mem = (ctypes.c_ulonglong * 3)()
        call("nvmlDeviceGetMemoryInfo", h, ctypes.byref(mem))
    call("nvmlShutdown")


def gpu_nvidia_smi(ctx: Ctx) -> None:
    """Execução de nvidia-smi (consulta), se existir no ambiente."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        ctx.record(ctx.ev(pb.MARKER, "skipped", reason="nvidia-smi ausente"))
        return
    with ctx.action("nvidia-smi-query"):
        ctx.spawn(smi, ["nvidia-smi", "--query-gpu=name,memory.total,compute_cap", "--format=csv,noheader"],
                  ctx.env(), tool="nvidia-smi")


def gpu_probe_all(ctx: Ctx) -> None:
    gpu_devices(ctx)
    gpu_cuda(ctx)
    gpu_nvml(ctx)


SCENARIOS = {
    "gpu_devices": gpu_devices,
    "gpu_ioctl_synthetic": gpu_ioctl_synthetic,
    "gpu_ioctl_raw": gpu_ioctl_raw,
    "gpu_unknown_ioctl": gpu_unknown_ioctl,
    "gpu_cuda": gpu_cuda,
    "gpu_nvml": gpu_nvml,
    "gpu_nvidia_smi": gpu_nvidia_smi,
}
