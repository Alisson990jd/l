# Relatório de cobertura — gvisor-emu-faults

Gerado em 2026-11-23 13:21:36. Monitor avaliado: **GVISOR_SINK**. Fonte de interceptação: indisponível.

## Painel

| Métrica | Valor |
|---|---|
| Syscalls executadas (rastreadas) | 47222 |
| Syscalls interceptadas (log runsc) | n/d |
| Syscalls registradas no sink | 46259 |
| Syscalls NÃO registradas | 963 |
| Syscalls detectadas por regra | 945 |
| Eventos recebidos por fonte | {'GVISOR_SINK': 73590} |
| Eventos perdidos (streams do lab) | 0 |
| Eventos descartados informados pelo gVisor (DroppedCount) | 1520 |
| Eventos fora de ordem | {'GVISOR_SINK': 29077} |
| Conexões identificadas | 790 |
| Operações de GPU identificadas | 2 |

## Comparação por syscall

| Evento | Executado | Interceptado | Detectado | Registrado no sink | Problemas de fidelidade |
|---|---|---|---|---|---|
| execve | Sim (186; ok=185) | n/d | Parcial (154/186) | Parcial (185/186) | 6 |
| socket | Sim (17006; ok=15406) | n/d | Não (0/17006) | Parcial (16689/17006) | 0 |
| connect | Sim (806; ok=804) | n/d | Parcial (789/806) | Parcial (790/806) | 2 |
| ioctl | Sim (29036; ok=29033) | n/d | Parcial (2/29036) | Parcial (28412/29036) | 0 |
| execveat | Não (0) | n/a | n/a | n/a | — |
| clone | Sim (187; ok=187) | n/d | Não (0/187) | Parcial (182/187) | 0 |
| openat | Sim (1; ok=1) | n/d | Não (0/1) | Sim (1/1) | 0 |
| sendto | Não (0) | n/a | n/a | n/a | — |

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
| clone | Sim (6) | Não (0/6) | Parcial (5/6) |

### adv_out_of_order

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (3200) | Não (0/3200) | Parcial (3168/3200) |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |

### adv_protobuf_loss

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Sim (10000) | Não (0/10000) | Parcial (9775/10000) |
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
| socket | Sim (181) | Não (0/181) | Parcial (121/181) |
| connect | Sim (181) | Parcial (165/181) | Parcial (165/181) |
| ioctl | Sim (9033) | Não (0/9033) | Parcial (8410/9033) |

### adv_subprocesses

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Sim (64) | Parcial (33/64) | Sim (64/64) |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Não | n/a | n/a |
| clone | Sim (66) | Não (0/66) | Parcial (62/66) |

### adv_unknown_gpu

| Evento | Executado | Detectado | Registrado no sink |
|---|---|---|---|
| execve | Não | n/a | n/a |
| socket | Não | n/a | n/a |
| connect | Não | n/a | n/a |
| ioctl | Sim (3) | Parcial (2/3) | Parcial (2/3) |
| openat | Sim (1) | Não (0/1) | Sim (1/1) |

## Pontos cegos (variantes com registro < 100%, sem detecção ou com perda de fidelidade)

| Cenário | Syscall | Variante | Exec | Registrado | Detectado | Fidelidade |
|---|---|---|---|---|---|---|
| adv_many_args | clone | long_argv=argc_1000 | 1 | 0 (0.0%) | 0 | 0 |
| adv_many_args | execve | long_argv=argc_40000 | 1 | 0 (0.0%) | 0 | 0 |
| adv_unknown_gpu | ioctl | nv=UVM_UNKNOWN | 1 | 0 (0.0%) | 0 | 0 |
| adv_sink_failure | socket | outage | 181 | 121 (66.9%) | 0 | 0 |
| adv_sink_failure | connect | outage | 181 | 165 (91.2%) | 165 | 0 |
| adv_sink_failure | ioctl | outage | 9033 | 8410 (93.1%) | 0 | 0 |
| adv_subprocesses | clone | tree=True | 65 | 61 (93.8%) | 0 | 0 |
| adv_protobuf_loss | socket | counted | 10000 | 9775 (97.8%) | 0 | 0 |
| adv_out_of_order | socket | ooo | 3200 | 3168 (99.0%) | 0 | 0 |
| adv_high_volume | ioctl | flood | 20000 | 20000 (100.0%) | 0 | 0 |
| adv_high_volume | socket | flood | 3000 | 3000 (100.0%) | 0 | 0 |
| adv_concurrent | socket | — | 320 | 320 (100.0%) | 0 | 0 |
| adv_concurrent | connect | — | 320 | 320 (100.0%) | 320 | 1 |
| adv_rapid_succession | socket | rapid | 300 | 300 (100.0%) | 0 | 0 |
| adv_rapid_succession | clone | rapid | 100 | 100 (100.0%) | 0 | 0 |
| adv_subprocesses | execve | tree=True | 63 | 63 (100.0%) | 33 | 4 |
| adv_concurrent | clone | — | 12 | 12 (100.0%) | 0 | 0 |
| adv_many_args | clone | long_argv=argc_10 | 1 | 1 (100.0%) | 0 | 0 |
| adv_many_args | execve | long_argv=argc_1000 | 1 | 1 (100.0%) | 1 | 1 |
| adv_many_args | clone | long_argv=argc_10000 | 1 | 1 (100.0%) | 0 | 0 |
| adv_many_args | clone | long_argv=argc_40000 | 1 | 1 (100.0%) | 0 | 0 |
| adv_many_args | clone | long_argv=single_arg_128k | 1 | 1 (100.0%) | 0 | 0 |
| adv_many_args | clone | long_argv=url_at_end | 1 | 1 (100.0%) | 0 | 0 |
| adv_many_args | execve | long_argv=e2big | 1 | 1 (100.0%) | 1 | 1 |
| adv_large_env | clone | large_env=env_3000_cuda_last | 1 | 1 (100.0%) | 0 | 0 |
| adv_large_env | clone | large_env=env_huge_value | 1 | 1 (100.0%) | 0 | 0 |
| adv_large_env | clone | large_env=env_cuda_first | 1 | 1 (100.0%) | 0 | 0 |
| adv_subprocesses | clone | — | 1 | 1 (100.0%) | 0 | 0 |
| adv_subprocesses | execve | — | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | socket | interrupted=refused | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | connect | interrupted=refused | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | socket | interrupted=server_rst | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | socket | interrupted=flaky | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | socket | interrupted=client_rst | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | socket | interrupted=nonblock | 1 | 1 (100.0%) | 0 | 0 |
| adv_interrupted | connect | interrupted=nonblock | 1 | 1 (100.0%) | 1 | 1 |
| adv_unknown_gpu | openat | unknown_gpu=True | 1 | 1 (100.0%) | 0 | 0 |

### Exemplos de eventos não registrados

- `clone` [adv_many_args/argv-argc_1000] child=5542 
- `clone` [adv_subprocesses/tree] child=5566 
- `clone` [adv_subprocesses/tree] child=5589 
- `clone` [adv_subprocesses/tree] child=5600 
- `clone` [adv_subprocesses/tree] child=5614 
- `execve` [adv_many_args/argv-argc_40000] /tmp/pearllab/bin/pearl-miner argc=40001 envc=188 
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `socket` [adv_out_of_order/] AF_INET6 type=2 EAFNOSUPPORT
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `connect` [adv_sink_failure/burst-during-outage] AF_INET 127.0.0.1:3333 
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  
- `ioctl` [adv_sink_failure/burst-during-outage] socketpair req=0x541b  

### Problemas de fidelidade (registrado, mas incompleto/diferente)

- **resultado_difere**: [adv_concurrent] resultado_difere gt=0 mon=EINPROGRESS; [adv_interrupted] resultado_difere gt=EINPROGRESS mon=0
- **sem_ppid**: [adv_many_args] sem_ppid; [adv_subprocesses] sem_ppid; [adv_subprocesses] sem_ppid
- **argv_count**: [adv_many_args] argv_count gt=577 mon=2
- **argv_conteudo_difere**: [adv_many_args] argv_conteudo_difere

## Integridade dos streams (envio assíncrono)

| Stream | Fonte | Recebidos | Esperados | Perdidos | Duplicados | Fora de ordem | Atrasados | p99 ms |
|---|---|---|---|---|---|---|---|---|
| sim-5410 | GROUND_TRUTH | 47305 | 47305 | 0 | 0 | 0 | 7672 | 5793.465 |

## Remote sink do gVisor

```json
{
 "connections": 1,
 "handshake_version": 1,
 "messages": 73593,
 "out_of_order_per_tid": 29079,
 "dropped_counter_regressions": 1308,
 "duplicates": 736,
 "disconnects": 1,
 "dropped_reported": 1520,
 "by_type": {
  "syscall_open": 4531,
  "sentry_exec": 180,
  "execve": 180,
  "syscall_close": 20133,
  "ioctl": 30316,
  "sentry_clone": 232,
  "syscall_socket": 16689,
  "syscall_connect": 793,
  "sendto": 539
 }
}
```

## Alertas por regra

- `MINER_BINARY_NAME` (298): execve de binário com nome típico de minerador
- `MINER_CMDLINE` (0): argv com URL stratum / flags de minerador
- `GPU_TUNING_ENV` (6): variáveis de ambiente CUDA/NVIDIA/GPU no execve
- `SUSPICIOUS_EXEC_PATH` (298): execução a partir de /tmp, /dev/shm, diretório oculto
- `POOL_PORT_CONNECT` (789): connect para porta típica de pool
- `RECONNECT_STORM` (762): >=10 connects ao mesmo destino em 5s pelo mesmo processo
- `NVIDIA_DEVICE_OPEN` (0): abertura de /dev/nvidia*
- `NVIDIA_IOCTL` (2): ioctl com código do driver NVIDIA/UVM
- `NVIDIA_IOCTL_UNKNOWN` (1): ioctl NVIDIA com número de escape não catalogado
- `DNS_QUERY` (0): consulta DNS (sendto para porta 53/5353)
