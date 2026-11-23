# Relatório de cobertura de syscalls

Execuções de referência (23/11/2026, `--scenarios all --intensity 1.0`, 36 cenários).
Relatórios completos em [`docs/reports/`](reports/). Ambiente: Linux 6.18 sem GPU
e sem runsc — por isso o gVisor foi avaliado pelo **emulador do remote sink**
(ver nível de evidência em [BLIND_SPOTS.md](BLIND_SPOTS.md)). Para medir o seu
sistema real, rode `scripts/run_gvisor.sh` (mesmas métricas, mesma tabela).

## Execuções

| Run | Monitor | Configuração | Relatório |
|---|---|---|---|
| `native-baseline` | strace (nativo) | todas as syscalls de interesse | [native-baseline.md](reports/native-baseline.md) |
| `gvisor-emu-full` | remote sink (emulado) | `config/pod_init.json` | [gvisor-emu-full.md](reports/gvisor-emu-full.md) |
| `gvisor-emu-minimal` | remote sink (emulado) | `config/pod_init.minimal.json` | [gvisor-emu-minimal.md](reports/gvisor-emu-minimal.md) |
| `gvisor-emu-faults` | remote sink (emulado) + falhas | full + 2% perda, 1% dup, reordenação 4 | [gvisor-emu-faults.md](reports/gvisor-emu-faults.md) |

Comparações (teste 12): [nativo × mínima](reports/compare_native_vs_minimal.md),
[nativo × completa](reports/compare_native_vs_full.md).

## Tabela principal — Registrado no sink

| Evento | Executado | Nativo (strace) | gVisor config completa | gVisor config mínima | gVisor completa + falhas |
|---|---|---|---|---|---|
| execve | Sim (273) | Sim 273/273 | Parcial 271/273 | Parcial 271/273 | Parcial 185/186 |
| socket | Sim (~17.070) | Sim 100% | Sim 100% | Sim 100% | Parcial 98,1% |
| connect | Sim (~860) | Sim 100% | Sim 100% | Sim 100% | Parcial 98,0% |
| ioctl | Sim (~29.000) | Sim 100% | Sim 100% (sem payload) | **Não 0/29.232** | Parcial 97,9% |
| execveat | Sim (1) | Sim (path relativo) | Sim (path relativo) | Sim | — |
| clone | Sim (274) | Sim 100% | Sim 100% | Sim 100% | Parcial 182/187 |
| openat (/dev/nvidia*, /dev/null) | Sim (17) | Sim 17/17 | Sim 17/17 | **Não 0/17** | Sim 1/1 |
| sendto (DNS UDP) | Sim (6) | Sim 6/6 | Sim 6/6 **sem endereço** | **Não 0/6** | — |

## Tabela principal — Detectado (regras)

| Evento | Nativo | gVisor completa | gVisor mínima | Observação |
|---|---|---|---|---|
| execve | Parcial 227/273 (83%) | 225/273 | 225/273 | nomes neutros/wrappers não casam com as regras |
| socket | Não 0% | 0% | 0% | sem regra (por natureza) |
| connect | Parcial 851/853 | 866/868 | 862/864 | só falham portas fora da lista de pool |
| ioctl | 9/28.691 | 9/29.447 | **0** | 9 = todos os ioctls NVIDIA; o restante é flood benigno (`FIONREAD`) |
| openat | 14/17 | 14/17 | **0** | `/dev/null` corretamente não alerta |
| sendto | 6/6 | **0/6** | 0/6 | sem endereço ⇒ regra de DNS não dispara |

## Integridade do transporte (async → sink)

| Métrica | native | emu-full | emu-faults |
|---|---|---|---|
| Streams do lab perdidos | 0 | 0 | 0 |
| Eventos do lab atrasados (> 2 s, durante pausa do sink) | sim (teste 9) | sim | sim |
| `DroppedCount` reportado pelo sink | n/a | 6 (EMSGSIZE) | 1.520 |
| Duplicatas detectadas | 0 | 0 | 736 |
| Regressões do contador cumulativo | 0 | 0 | 1.308 |
| Regressões de timestamp por thread | 0 | 0 | 29.077 |

O canal do laboratório (TCP + seq + spool) não perde eventos mesmo com o sink
pausado: eles chegam **atrasados** (latência p99 ≈ 5,8 s na pausa de 6 s). O
remote sink do gVisor, em contraste, **descarta** quando o socket enche — esse
contraste é o objetivo do teste 9.

## O que o seu sistema consegue / não consegue detectar (resumo)

Consegue (com `config/pod_init.json`): execve/execveat (exceto argv gigante),
nomes e argumentos de minerador, variáveis CUDA, connect para portas de pool e
tempestades de reconexão, abertura de `/dev/nvidia*`, ioctls com código NVIDIA
(via ponto cru + reconstrução de fd), árvore de processos (via `sentry/clone`).

Não consegue: payload de ioctl RM (classes/comandos de GPU), uso de GPU em
regime permanente, destino de UDP/DNS, conteúdo Stratum, execve com argv/env
acima do limite de mensagem, e qualquer evento durante queda/saturação do sink
(sem alerta, a menos que haja watchdog). Com a configuração mínima, perde todo
ioctl, open e sendto.

Ações: [HARDENING.md](HARDENING.md).
