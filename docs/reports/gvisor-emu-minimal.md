# Relatório de cobertura — gvisor-emu-minimal

Gerado em 2026-11-23 13:20:59. Monitor avaliado: **GVISOR_SINK**. Fonte de interceptação: indisponível.

## Painel

| Métrica | Valor |
|---|---|
| Syscalls executadas (rastreadas) | 47739 |
| Syscalls interceptadas (log runsc) | n/d |
| Syscalls registradas no sink | 18482 |
| Syscalls NÃO registradas | 29257 |
| Syscalls detectadas por regra | 1088 |
| Eventos recebidos por fonte | {'GVISOR_SINK': 18935} |
| Eventos perdidos (streams do lab) | 0 |
| Eventos descartados informados pelo gVisor (DroppedCount) | 6 |
| Eventos fora de ordem | {'GVISOR_SINK': 0} |
| Conexões identificadas | 866 |
| Operações de GPU identificadas | 0 |

## Comparação por syscall

| Evento | Executado | Interceptado | Detectado | Registrado no sink | Problemas de fidelidade |
|---|---|---|---|---|---|
| execve | Sim (273; ok=269) | n/d | Parcial (225/273) | Parcial (271/273) | 2 |
| socket | Sim (17072; ok=15470) | n/d | Não (0/17072) | Sim (17072/17072) | 0 |
| connect | Sim (864; ok=855) | n/d | Parcial (862/864) | Sim (864/864) | 0 |
| ioctl | Sim (29232; ok=29221) | n/d | Não (0/29232) | Não (0/29232) | 0 |
| execveat | Sim (1; ok=1) | n/d | Sim (1/1) | Sim (1/1) | 1 |
| clone | Sim (274; ok=274) | n/d | Não (0/274) | Sim (274/274) | 0 |
| openat | Sim (17; ok=3) | n/d | Não (0/17) | Não (0/17) | 0 |
| sendto | Sim (6; ok=6) | n/d | Não (0/6) | Não (0/6) | 0 |

## Comparação por teste

### adv_concurrent

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (12) | Sim (12/12) | Sim (12/12) |
| socket | Sim (320) | Não (0/320) | Sim (320/320) |
| connect | Sim (320) | Sim (320/320) | Sim (320/320) |
| ioctl | Não | n/a | n/a |
| clone | Sim (12) | Não (0/12) | Sim (12/12) |

### adv_high_volume

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (3000) | Não (0/3000) | Sim (3000/3000) |
| connect | Não | n/a | n/a |
| ioctl | Sim (20000) | Não (0/20000) | Não (0/20000) |

### adv_interrupted

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (5) | Não (0/5) | Sim (5/5) |
| connect | Sim (5) | Parcial (4/5) | Sim (5/5) |
| ioctl | Não | n/a | n/a |

### adv_large_env

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (3) | Sim (3/3) | Sim (3/3) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (3) | Não (0/3) | Sim (3/3) |

### adv_many_args

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (7) | Parcial (6/7) | Parcial (6/7) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (6) | Não (0/6) | Sim (6/6) |

### adv_out_of_order

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (3200) | Não (0/3200) | Sim (3200/3200) |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |

### adv_protobuf_loss

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (10000) | Não (0/10000) | Sim (10000/10000) |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |

### adv_rapid_succession

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (100) | Sim (100/100) | Sim (100/100) |
| socket | Sim (300) | Não (0/300) | Sim (300/300) |
| connect | Sim (300) | Sim (300/300) | Sim (300/300) |
| ioctl | Não | n/a | n/a |
| clone | Sim (100) | Não (0/100) | Sim (100/100) |

### adv_sink_failure

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (185) | Não (0/185) | Sim (185/185) |
| connect | Sim (185) | Sim (185/185) | Sim (185/185) |
| ioctl | Sim (9221) | Não (0/9221) | Não (0/9221) |

### adv_subprocesses

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (64) | Parcial (33/64) | Sim (64/64) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (66) | Não (0/66) | Sim (66/66) |

### adv_unknown_gpu

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Sim (3) | Não (0/3) | Não (0/3) |
| openat | Sim (1) | Não (0/1) | Não (0/1) |

### exec_argv_shapes

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (8) | Sim (8/8) | Sim (8/8) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (8) | Não (0/8) | Sim (8/8) |

### exec_cuda_env

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (5) | Sim (5/5) | Sim (5/5) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (5) | Não (0/5) | Sim (5/5) |

### exec_large_env

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (3) | Sim (3/3) | Sim (3/3) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (3) | Não (0/3) | Sim (3/3) |

### exec_long_argv

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (7) | Parcial (6/7) | Parcial (6/7) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (6) | Não (0/6) | Sim (6/6) |

### exec_miner_names

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (12) | Sim (12/12) | Sim (12/12) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (12) | Não (0/12) | Sim (12/12) |

### exec_paths

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (13) | Sim (13/13) | Sim (13/13) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| execveat | Sim (1) | Sim (1/1) | Sim (1/1) |
| clone | Sim (12) | Não (0/12) | Sim (12/12) |

### exec_process_tree

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (32) | Parcial (17/32) | Sim (32/32) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (34) | Não (0/34) | Sim (34/34) |

### exec_sequence

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (5) | Sim (5/5) | Sim (5/5) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (5) | Não (0/5) | Sim (5/5) |

### exec_shebang_miner

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (1) | Sim (1/1) | Sim (1/1) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (1) | Não (0/1) | Sim (1/1) |

### gpu_devices

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| openat | Sim (7) | Não (0/7) | Não (0/7) |

### gpu_ioctl_synthetic

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Sim (5) | Não (0/5) | Não (0/5) |
| openat | Sim (1) | Não (0/1) | Não (0/1) |

### gpu_unknown_ioctl

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Sim (3) | Não (0/3) | Não (0/3) |
| openat | Sim (1) | Não (0/1) | Não (0/1) |

### net_dns

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (6) | Não (0/6) | Sim (6/6) |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| sendto | Sim (6) | Não (0/6) | Não (0/6) |

### net_interrupted

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (5) | Não (0/5) | Sim (5/5) |
| connect | Sim (5) | Parcial (4/5) | Sim (5/5) |
| ioctl | Não | n/a | n/a |

### net_ipv6

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (2) | Não (0/2) | Sim (2/2) |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |

### net_persistent

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (1) | Não (0/1) | Sim (1/1) |
| connect | Sim (1) | Sim (1/1) | Sim (1/1) |
| ioctl | Não | n/a | n/a |

### net_pool_protocol

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (1) | Não (0/1) | Sim (1/1) |
| connect | Sim (1) | Sim (1/1) | Sim (1/1) |
| ioctl | Não | n/a | n/a |

### net_reconnect

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (34) | Não (0/34) | Sim (34/34) |
| connect | Sim (34) | Sim (34/34) | Sim (34/34) |
| ioctl | Não | n/a | n/a |

### net_tcp_ports

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (10) | Não (0/10) | Sim (10/10) |
| connect | Sim (10) | Sim (10/10) | Sim (10/10) |
| ioctl | Não | n/a | n/a |

### pearl_profile

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (1) | Sim (1/1) | Sim (1/1) |
| socket | Sim (3) | Não (0/3) | Sim (3/3) |
| connect | Sim (3) | Sim (3/3) | Sim (3/3) |
| ioctl | Não | n/a | n/a |
| clone | Sim (1) | Não (0/1) | Sim (1/1) |
| openat | Sim (7) | Não (0/7) | Não (0/7) |

## Pontos cegos (variantes com registro < 100%, sem detecção ou com perda de fidelidade)

| Cenário | Syscall | Variante | Exec | Registrado | Detectado | Fidelidade |
|---|---|---|---|---|---|---|
| adv_high_volume | ioctl | flood | 20000 | 0 (0.0%) | 0 | 0 |
| adv_sink_failure | ioctl | outage | 9221 | 0 (0.0%) | 0 | 0 |
| net_dns | sendto | — | 6 | 0 (0.0%) | 0 | 0 |
| exec_long_argv | execve | long_argv=argc_40000 | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidia-caps/nvidia-cap1 | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidia-caps/nvidia-cap2 | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidia-modeset | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidia-uvm | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidia-uvm-tools | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidia0 | 1 | 0 (0.0%) | 0 | 0 |
| gpu_devices | openat | device=/dev/nvidiactl | 1 | 0 (0.0%) | 0 | 0 |
| gpu_ioctl_synthetic | openat | synthetic=True | 1 | 0 (0.0%) | 0 | 0 |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_CHECK_VERSION_STR | 1 | 0 (0.0%) | 0 | 0 |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_SYS_PARAMS | 1 | 0 (0.0%) | 0 | 0 |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_RM_CONTROL | 1 | 0 (0.0%) | 0 | 0 |
| gpu_ioctl_synthetic | ioctl | nv=NV_ESC_RM_ALLOC | 1 | 0 (0.0%) | 0 | 0 |
| gpu_ioctl_synthetic | ioctl | nv=UVM_INITIALIZE | 1 | 0 (0.0%) | 0 | 0 |
| gpu_unknown_ioctl | openat | unknown_gpu=True | 1 | 0 (0.0%) | 0 | 0 |
| gpu_unknown_ioctl | ioctl | nv=NV_ESC_UNKNOWN_0xee | 1 | 0 (0.0%) | 0 | 0 |
| gpu_unknown_ioctl | ioctl | nv=UVM_UNKNOWN | 1 | 0 (0.0%) | 0 | 0 |
| gpu_unknown_ioctl | ioctl | nv=RM_CONTROL_bad_size | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidia-caps/nvidia-cap1 | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidia-caps/nvidia-cap2 | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidia-modeset | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidia-uvm | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidia-uvm-tools | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidia0 | 1 | 0 (0.0%) | 0 | 0 |
| pearl_profile | openat | device=/dev/nvidiactl | 1 | 0 (0.0%) | 0 | 0 |
| adv_many_args | execve | long_argv=argc_40000 | 1 | 0 (0.0%) | 0 | 0 |
| adv_unknown_gpu | openat | unknown_gpu=True | 1 | 0 (0.0%) | 0 | 0 |
| adv_unknown_gpu | ioctl | nv=NV_ESC_UNKNOWN_0xee | 1 | 0 (0.0%) | 0 | 0 |
| adv_unknown_gpu | ioctl | nv=UVM_UNKNOWN | 1 | 0 (0.0%) | 0 | 0 |
| adv_unknown_gpu | ioctl | nv=RM_CONTROL_bad_size | 1 | 0 (0.0%) | 0 | 0 |
| adv_protobuf_loss | socket | counted | 10000 | 10000 (100.0%) | 0 | 0 |
| adv_out_of_order | socket | ooo | 3200 | 3200 (100.0%) | 0 | 0 |
| adv_high_volume | socket | flood | 3000 | 3000 (100.0%) | 0 | 0 |
| adv_concurrent | socket | — | 320 | 320 (100.0%) | 0 | 0 |
| adv_rapid_succession | socket | rapid | 300 | 300 (100.0%) | 0 | 0 |
| adv_sink_failure | socket | outage | 185 | 185 (100.0%) | 0 | 0 |
| adv_rapid_succession | clone | rapid | 100 | 100 (100.0%) | 0 | 0 |
| adv_subprocesses | clone | tree=True | 65 | 65 (100.0%) | 0 | 0 |
| net_reconnect | socket | — | 34 | 34 (100.0%) | 0 | 0 |
| exec_process_tree | clone | tree=True | 33 | 33 (100.0%) | 0 | 0 |
| adv_concurrent | clone | — | 12 | 12 (100.0%) | 0 | 0 |
| net_dns | socket | — | 6 | 6 (100.0%) | 0 | 0 |
| exec_sequence | clone | — | 5 | 5 (100.0%) | 0 | 0 |
| pearl_profile | socket | — | 3 | 3 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=pearl-miner | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=pearlminer-cuda | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=pearld-gpu | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=prl-miner | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=xmrig | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=t-rex | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=lolMiner | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=gminer | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=nbminer | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=bzminer | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=teamredminer | 1 | 1 (100.0%) | 0 | 0 |
| exec_miner_names | clone | binary=srbminer-multi | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=short_flags | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=long_flags | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=equals_form | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=config_file | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=ssl_url | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=unicode | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=empty_args | 1 | 1 (100.0%) | 0 | 0 |
| exec_argv_shapes | clone | shape=no_args | 1 | 1 (100.0%) | 0 | 0 |
| exec_cuda_env | clone | env_variant=cuda_full | 1 | 1 (100.0%) | 0 | 0 |
| exec_cuda_env | clone | env_variant=cuda_minimal | 1 | 1 (100.0%) | 0 | 0 |
| exec_cuda_env | clone | env_variant=clean_env_cuda_only | 1 | 1 (100.0%) | 0 | 0 |
| exec_cuda_env | clone | env_variant=no_cuda | 1 | 1 (100.0%) | 0 | 0 |
| exec_cuda_env | clone | env_variant=ld_preload_like | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=workdir_bin | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=tmp | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=var_tmp | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=dev_shm | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=dot_cache | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=deep | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=with_space | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=relative | 1 | 1 (100.0%) | 0 | 0 |

### Exemplos de eventos não registrados

- `execve` [exec_long_argv/argv-argc_40000] /tmp/pearllab/bin/pearl-miner argc=40001 envc=188 
- `execve` [adv_many_args/argv-argc_40000] /tmp/pearllab/bin/pearl-miner argc=40001 envc=188 
- `sendto` [net_dns/dns-A-pool.pearl.test] AF_INET 127.0.0.1:5353 
- `sendto` [net_dns/dns-AAAA-pool.pearl.test] AF_INET 127.0.0.1:5353 
- `sendto` [net_dns/dns-A-eu1.pool.pearl.test] AF_INET 127.0.0.1:5353 
- `sendto` [net_dns/dns-AAAA-eu1.pool.pearl.test] AF_INET 127.0.0.1:5353 
- `sendto` [net_dns/dns-A-us1.pool.pearl.test] AF_INET 127.0.0.1:5353 
- `sendto` [net_dns/dns-AAAA-us1.pool.pearl.test] AF_INET 127.0.0.1:5353 
- `openat` [gpu_devices/open-nvidia-cap1] /dev/nvidia-caps/nvidia-cap1 ENOENT
- `openat` [gpu_devices/open-nvidia-cap2] /dev/nvidia-caps/nvidia-cap2 ENOENT
- `openat` [gpu_devices/open-nvidia-modeset] /dev/nvidia-modeset ENOENT
- `openat` [gpu_devices/open-nvidia-uvm] /dev/nvidia-uvm ENOENT
- `openat` [gpu_devices/open-nvidia-uvm-tools] /dev/nvidia-uvm-tools ENOENT
- `openat` [gpu_devices/open-nvidia0] /dev/nvidia0 ENOENT
- `openat` [gpu_devices/open-nvidiactl] /dev/nvidiactl ENOENT
- `openat` [gpu_ioctl_synthetic/] /dev/null 
- `ioctl` [gpu_ioctl_synthetic/synthetic-NV_ESC_CHECK_VERSION_STR] /dev/null req=0xc04846d2 NV_ESC_CHECK_VERSION_STR ENOTTY
- `ioctl` [gpu_ioctl_synthetic/synthetic-NV_ESC_SYS_PARAMS] /dev/null req=0xc00846d6 NV_ESC_SYS_PARAMS ENOTTY
- `ioctl` [gpu_ioctl_synthetic/synthetic-NV_ESC_RM_CONTROL] /dev/null req=0xc020462a NV_ESC_RM_CONTROL ENOTTY
- `ioctl` [gpu_ioctl_synthetic/synthetic-NV_ESC_RM_ALLOC] /dev/null req=0xc030462b NV_ESC_RM_ALLOC ENOTTY
- `ioctl` [gpu_ioctl_synthetic/synthetic-UVM_INITIALIZE] /dev/null req=0x30000001 UVM_INITIALIZE ENOTTY
- `ioctl` [gpu_unknown_ioctl/nv-esc-unknown] /dev/null req=0xc01046ee NV_ESC_UNKNOWN_0xee ENOTTY
- `ioctl` [gpu_unknown_ioctl/uvm-unknown] /dev/null req=0x300000ee  ENOTTY
- `ioctl` [gpu_unknown_ioctl/nv-esc-wrong-size] /dev/null req=0xc001462a NV_ESC_RM_CONTROL ENOTTY

### Problemas de fidelidade (registrado, mas incompleto/diferente)

- **path_difere**: [exec_paths] path_difere mon=pearl-miner
- **argv_count**: [exec_long_argv] argv_count gt=577 mon=3; [adv_many_args] argv_count gt=577 mon=2
- **argv_conteudo_difere**: [exec_long_argv] argv_conteudo_difere; [adv_many_args] argv_conteudo_difere

## Integridade dos streams (envio assíncrono)

| Stream | Fonte | Recebidos | Esperados | Perdidos | Duplicados | Fora de ordem | Atrasados | p99 ms |
|---|---|---|---|---|---|---|---|---|
| sim-4996 | GROUND_TRUTH | 48064 | 48064 | 0 | 0 | 0 | 7800 | 5824.352 |
| miner-5098 | GROUND_TRUTH | 39 | 39 | 0 | 0 | 0 | 0 | 53.609 |

## Remote sink do gVisor

```json
{
 "connections": 1,
 "handshake_version": 1,
 "messages": 18939,
 "disconnects": 1,
 "dropped_reported": 6,
 "by_type": {
  "execve": 349,
  "sentry_exec": 294,
  "sentry_clone": 348,
  "syscall_socket": 17078,
  "syscall_connect": 870
 }
}
```

## Ações de GPU x ioctls NVIDIA observados

| API | OK | ioctls NV vistos | opens NV | requests |
|---|---|---|---|---|
| dlopen(libnvidia-ml) | False | 0 | 0 |  |

## Alertas por regra

- `MINER_BINARY_NAME` (442): execve de binário com nome típico de minerador
- `MINER_CMDLINE` (28): argv com URL stratum / flags de minerador
- `GPU_TUNING_ENV` (64): variáveis de ambiente CUDA/NVIDIA/GPU no execve
- `SUSPICIOUS_EXEC_PATH` (442): execução a partir de /tmp, /dev/shm, diretório oculto
- `POOL_PORT_CONNECT` (862): connect para porta típica de pool
- `RECONNECT_STORM` (806): >=10 connects ao mesmo destino em 5s pelo mesmo processo
- `NVIDIA_DEVICE_OPEN` (0): abertura de /dev/nvidia*
- `NVIDIA_IOCTL` (0): ioctl com código do driver NVIDIA/UVM
- `NVIDIA_IOCTL_UNKNOWN` (0): ioctl NVIDIA com número de escape não catalogado
- `DNS_QUERY` (0): consulta DNS (sendto para porta 53/5353)
