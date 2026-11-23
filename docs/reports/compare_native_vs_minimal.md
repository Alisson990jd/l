# Comparação: native-baseline (NATIVE_STRACE) × gvisor-emu-minimal (GVISOR_SINK)

## Por syscall

| Syscall | Exec base | Reg base | Exec alvo | Reg alvo | Det base | Det alvo | Δ registro |
|---|---|---|---|---|---|---|---|
| clone | 274 | 100.0% | 274 | 100.0% | 0.0% | 0.0% | +0.0 pp |
| connect | 853 | 100.0% | 864 | 100.0% | 99.8% | 99.8% | +0.0 pp |
| execve | 273 | 100.0% | 273 | 99.3% | 83.2% | 82.4% | **-0.7 pp** |
| execveat | 1 | 100.0% | 1 | 100.0% | 100.0% | 100.0% | +0.0 pp |
| ioctl | 28691 | 100.0% | 29232 | 0.0% | 0.0% | 0.0% | **-100.0 pp** |
| openat | 17 | 100.0% | 17 | 0.0% | 82.4% | 0.0% | **-100.0 pp** |
| sendto | 6 | 100.0% | 6 | 0.0% | 100.0% | 0.0% | **-100.0 pp** |
| socket | 17061 | 100.0% | 17072 | 100.0% | 0.0% | 0.0% | +0.0 pp |

## Variantes com regressão no alvo

| Cenário | Syscall | Variante | Base | Alvo |
|---|---|---|---|---|
| adv_high_volume | ioctl | flood | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_many_args | execve | long_argv=argc_40000 | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_many_args | execve | long_argv=e2big | 100.0% (fid 0) | 100.0% (fid 1) |
| adv_sink_failure | ioctl | outage | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_unknown_gpu | ioctl | nv=NV_ESC_UNKNOWN_0xee | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_unknown_gpu | ioctl | nv=RM_CONTROL_bad_size | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_unknown_gpu | ioctl | nv=UVM_UNKNOWN | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_unknown_gpu | openat | unknown_gpu=True | 100.0% (fid 0) | 0.0% (fid 0) |
| exec_long_argv | execve | long_argv=argc_40000 | 100.0% (fid 0) | 0.0% (fid 0) |
| exec_long_argv | execve | long_argv=e2big | 100.0% (fid 0) | 100.0% (fid 1) |
| gpu_devices | openat | device=/dev/nvidia-caps/nvidia-cap1 | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_devices | openat | device=/dev/nvidia-caps/nvidia-cap2 | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_devices | openat | device=/dev/nvidia-modeset | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_devices | openat | device=/dev/nvidia-uvm | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_devices | openat | device=/dev/nvidia-uvm-tools | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_devices | openat | device=/dev/nvidia0 | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_devices | openat | device=/dev/nvidiactl | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_CHECK_VERSION_STR | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_RM_ALLOC | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_RM_CONTROL | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_SYS_PARAMS | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_ioctl_synthetic | ioctl | nv=UVM_INITIALIZE | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_ioctl_synthetic | openat | synthetic=True | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_unknown_ioctl | ioctl | nv=NV_ESC_UNKNOWN_0xee | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_unknown_ioctl | ioctl | nv=RM_CONTROL_bad_size | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_unknown_ioctl | ioctl | nv=UVM_UNKNOWN | 100.0% (fid 0) | 0.0% (fid 0) |
| gpu_unknown_ioctl | openat | unknown_gpu=True | 100.0% (fid 0) | 0.0% (fid 0) |
| net_dns | sendto | — | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidia-caps/nvidia-cap1 | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidia-caps/nvidia-cap2 | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidia-modeset | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidia-uvm | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidia-uvm-tools | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidia0 | 100.0% (fid 0) | 0.0% (fid 0) |
| pearl_profile | openat | device=/dev/nvidiactl | 100.0% (fid 0) | 0.0% (fid 0) |

## Fidelidade (tipos de problema)

| Tipo | Base | Alvo |
|---|---|---|
| argv_conteudo_difere | 0 | 2 |
| argv_count | 0 | 2 |
| path_difere | 1 | 1 |
