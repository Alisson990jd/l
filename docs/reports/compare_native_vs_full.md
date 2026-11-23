# Comparação: native-baseline (NATIVE_STRACE) × gvisor-emu-full (GVISOR_SINK)

## Por syscall

| Syscall | Exec base | Reg base | Exec alvo | Reg alvo | Det base | Det alvo | Δ registro |
|---|---|---|---|---|---|---|---|
| clone | 274 | 100.0% | 274 | 100.0% | 0.0% | 0.0% | +0.0 pp |
| connect | 853 | 100.0% | 868 | 100.0% | 99.8% | 99.8% | +0.0 pp |
| execve | 273 | 100.0% | 273 | 99.3% | 83.2% | 82.4% | **-0.7 pp** |
| execveat | 1 | 100.0% | 1 | 100.0% | 100.0% | 100.0% | +0.0 pp |
| ioctl | 28691 | 100.0% | 29447 | 100.0% | 0.0% | 0.0% | +0.0 pp |
| openat | 17 | 100.0% | 17 | 100.0% | 82.4% | 82.4% | +0.0 pp |
| sendto | 6 | 100.0% | 6 | 100.0% | 100.0% | 0.0% | +0.0 pp |
| socket | 17061 | 100.0% | 17076 | 100.0% | 0.0% | 0.0% | +0.0 pp |

## Variantes com regressão no alvo

| Cenário | Syscall | Variante | Base | Alvo |
|---|---|---|---|---|
| adv_many_args | execve | long_argv=argc_40000 | 100.0% (fid 0) | 0.0% (fid 0) |
| adv_many_args | execve | long_argv=e2big | 100.0% (fid 0) | 100.0% (fid 1) |
| exec_long_argv | execve | long_argv=argc_40000 | 100.0% (fid 0) | 0.0% (fid 0) |
| exec_long_argv | execve | long_argv=e2big | 100.0% (fid 0) | 100.0% (fid 1) |
| net_dns | sendto | — | 100.0% (fid 0) | 100.0% (fid 6) |

## Fidelidade (tipos de problema)

| Tipo | Base | Alvo |
|---|---|---|
| argv_conteudo_difere | 0 | 2 |
| argv_count | 0 | 2 |
| path_difere | 1 | 1 |
| sem_endereco_destino | 0 | 6 |
