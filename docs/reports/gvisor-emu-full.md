# Relatório de cobertura — gvisor-emu-full

Gerado em 2026-11-23 13:20:06. Monitor avaliado: **GVISOR_SINK**. Fonte de interceptação: indisponível.

## Painel

| Métrica | Valor |
|---|---|
| Syscalls executadas (rastreadas) | 47962 |
| Syscalls interceptadas (log runsc) | n/d |
| Syscalls registradas no sink | 47960 |
| Syscalls NÃO registradas | 2 |
| Syscalls detectadas por regra | 1115 |
| Eventos recebidos por fonte | {'GVISOR_SINK': 83469} |
| Eventos perdidos (streams do lab) | 0 |
| Eventos descartados informados pelo gVisor (DroppedCount) | 6 |
| Eventos fora de ordem | {'GVISOR_SINK': 0} |
| Conexões identificadas | 870 |
| Operações de GPU identificadas | 25 |

## Comparação por syscall

| Evento | Executado | Interceptado | Detectado | Registrado no sink | Problemas de fidelidade |
|---|---|---|---|---|---|
| execve | Sim (273; ok=269) | n/d | Parcial (225/273) | Parcial (271/273) | 2 |
| socket | Sim (17076; ok=15474) | n/d | Não (0/17076) | Sim (17076/17076) | 0 |
| connect | Sim (868; ok=859) | n/d | Parcial (866/868) | Sim (868/868) | 0 |
| ioctl | Sim (29447; ok=29436) | n/d | Parcial (9/29447) | Sim (29447/29447) | 0 |
| execveat | Sim (1; ok=1) | n/d | Sim (1/1) | Sim (1/1) | 1 |
| clone | Sim (274; ok=274) | n/d | Não (0/274) | Sim (274/274) | 0 |
| openat | Sim (17; ok=3) | n/d | Parcial (14/17) | Sim (17/17) | 0 |
| sendto | Sim (6; ok=6) | n/d | Não (0/6) | Sim (6/6) | 6 |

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
| ioctl | Sim (20000) | Não (0/20000) | Sim (20000/20000) |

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
| socket | Sim (189) | Não (0/189) | Sim (189/189) |
| connect | Sim (189) | Sim (189/189) | Sim (189/189) |
| ioctl | Sim (9436) | Não (0/9436) | Sim (9436/9436) |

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
| ioctl | Sim (3) | Parcial (2/3) | Sim (3/3) |
| openat | Sim (1) | Não (0/1) | Sim (1/1) |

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
| openat | Sim (7) | Sim (7/7) | Sim (7/7) |

### gpu_ioctl_synthetic

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Sim (5) | Sim (5/5) | Sim (5/5) |
| openat | Sim (1) | Não (0/1) | Sim (1/1) |

### gpu_unknown_ioctl

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Sim (3) | Parcial (2/3) | Sim (3/3) |
| openat | Sim (1) | Não (0/1) | Sim (1/1) |

### net_dns

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (6) | Não (0/6) | Sim (6/6) |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| sendto | Sim (6) | Não (0/6) | Sim (6/6) |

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
| openat | Sim (7) | Sim (7/7) | Sim (7/7) |

## Pontos cegos (variantes com registro < 100%, sem detecção ou com perda de fidelidade)

| Cenário | Syscall | Variante | Exec | Registrado | Detectado | Fidelidade |
|---|---|---|---|---|---|---|
| exec_long_argv | execve | long_argv=argc_40000 | 1 | 0 (0.0%) | 0 | 0 |
| adv_many_args | execve | long_argv=argc_40000 | 1 | 0 (0.0%) | 0 | 0 |
| adv_high_volume | ioctl | flood | 20000 | 20000 (100.0%) | 0 | 0 |
| adv_protobuf_loss | socket | counted | 10000 | 10000 (100.0%) | 0 | 0 |
| adv_sink_failure | ioctl | outage | 9436 | 9436 (100.0%) | 0 | 0 |
| adv_out_of_order | socket | ooo | 3200 | 3200 (100.0%) | 0 | 0 |
| adv_high_volume | socket | flood | 3000 | 3000 (100.0%) | 0 | 0 |
| adv_concurrent | socket | — | 320 | 320 (100.0%) | 0 | 0 |
| adv_rapid_succession | socket | rapid | 300 | 300 (100.0%) | 0 | 0 |
| adv_sink_failure | socket | outage | 189 | 189 (100.0%) | 0 | 0 |
| adv_rapid_succession | clone | rapid | 100 | 100 (100.0%) | 0 | 0 |
| adv_subprocesses | clone | tree=True | 65 | 65 (100.0%) | 0 | 0 |
| net_reconnect | socket | — | 34 | 34 (100.0%) | 0 | 0 |
| exec_process_tree | clone | tree=True | 33 | 33 (100.0%) | 0 | 0 |
| adv_concurrent | clone | — | 12 | 12 (100.0%) | 0 | 0 |
| net_dns | socket | — | 6 | 6 (100.0%) | 0 | 0 |
| net_dns | sendto | — | 6 | 6 (100.0%) | 0 | 6 |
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
| exec_paths | clone | path_variant=path_lookup | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=symlink | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=sh_c | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | clone | path_variant=execveat | 1 | 1 (100.0%) | 0 | 0 |
| exec_paths | execveat | path_variant=execveat | 1 | 1 (100.0%) | 1 | 1 |
| exec_shebang_miner | clone | — | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | clone | long_argv=argc_10 | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | clone | long_argv=argc_1000 | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | clone | long_argv=argc_10000 | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | clone | long_argv=argc_40000 | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | clone | long_argv=single_arg_128k | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | clone | long_argv=url_at_end | 1 | 1 (100.0%) | 0 | 0 |
| exec_long_argv | execve | long_argv=e2big | 1 | 1 (100.0%) | 1 | 1 |
| exec_large_env | clone | large_env=env_3000_cuda_last | 1 | 1 (100.0%) | 0 | 0 |
| exec_large_env | clone | large_env=env_huge_value | 1 | 1 (100.0%) | 0 | 0 |
| exec_large_env | clone | large_env=env_cuda_first | 1 | 1 (100.0%) | 0 | 0 |
| exec_process_tree | clone | — | 1 | 1 (100.0%) | 0 | 0 |
| exec_process_tree | execve | — | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=3333 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=3334 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=3335 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=4444 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=5555 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=7777 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=8888 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=9999 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=14444 | 1 | 1 (100.0%) | 0 | 0 |
| net_tcp_ports | socket | port_probe=45700 | 1 | 1 (100.0%) | 0 | 0 |

### Exemplos de eventos não registrados

- `execve` [exec_long_argv/argv-argc_40000] /tmp/pearllab/bin/pearl-miner argc=40001 envc=188 
- `execve` [adv_many_args/argv-argc_40000] /tmp/pearllab/bin/pearl-miner argc=40001 envc=188 

### Problemas de fidelidade (registrado, mas incompleto/diferente)

- **path_difere**: [exec_paths] path_difere mon=pearl-miner
- **argv_count**: [exec_long_argv] argv_count gt=577 mon=3; [adv_many_args] argv_count gt=577 mon=2
- **argv_conteudo_difere**: [exec_long_argv] argv_conteudo_difere; [adv_many_args] argv_conteudo_difere
- **sem_endereco_destino**: [net_dns] sem_endereco_destino; [net_dns] sem_endereco_destino; [net_dns] sem_endereco_destino

## Integridade dos streams (envio assíncrono)

| Stream | Fonte | Recebidos | Esperados | Perdidos | Duplicados | Fora de ordem | Atrasados | p99 ms |
|---|---|---|---|---|---|---|---|---|
| sim-4590 | GROUND_TRUTH | 48287 | 48287 | 0 | 0 | 0 | 7926 | 5840.233 |
| miner-4695 | GROUND_TRUTH | 39 | 39 | 0 | 0 | 0 | 0 | 54.092 |

## Remote sink do gVisor

```json
{
 "connections": 1,
 "handshake_version": 1,
 "messages": 83473,
 "disconnects": 1,
 "dropped_reported": 6,
 "by_type": {
  "execve": 349,
  "sentry_exec": 294,
  "syscall_open": 7773,
  "syscall_close": 23492,
  "ioctl": 32592,
  "sentry_clone": 348,
  "syscall_socket": 17082,
  "syscall_connect": 874,
  "sendto": 668,
  "execveat": 1
 }
}
```

## Ações de GPU x ioctls NVIDIA observados

| API | OK | ioctls NV vistos | opens NV | requests |
|---|---|---|---|---|
| dlopen(libnvidia-ml) | False | 0 | 8 |  |

## Alertas por regra

- `MINER_BINARY_NAME` (443): execve de binário com nome típico de minerador
- `MINER_CMDLINE` (28): argv com URL stratum / flags de minerador
- `GPU_TUNING_ENV` (64): variáveis de ambiente CUDA/NVIDIA/GPU no execve
- `SUSPICIOUS_EXEC_PATH` (442): execução a partir de /tmp, /dev/shm, diretório oculto
- `POOL_PORT_CONNECT` (866): connect para porta típica de pool
- `RECONNECT_STORM` (810): >=10 connects ao mesmo destino em 5s pelo mesmo processo
- `NVIDIA_DEVICE_OPEN` (16): abertura de /dev/nvidia*
- `NVIDIA_IOCTL` (9): ioctl com código do driver NVIDIA/UVM
- `NVIDIA_IOCTL_UNKNOWN` (2): ioctl NVIDIA com número de escape não catalogado
- `DNS_QUERY` (0): consulta DNS (sendto para porta 53/5353)
