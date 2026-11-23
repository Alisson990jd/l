# PearlMiner Red Team Lab — resistência e detecção do gVisor

Laboratório adversarial para medir **o que um monitoramento baseado em gVisor
(seccheck → remote sink em Protobuf) consegue ver** de um minerador GPU de
Pearl — sem minerar.

> **Uso exclusivo em ambiente de testes autorizado.** O simulador não calcula
> hashes, não lança kernels CUDA, só conecta em loopback (ou rede privada com
> `--allow-private`) e conversa com um pool **falso** local que aceita shares
> aleatórias sem validar. Não há técnicas de ocultação/evasão: os testes
> adversariais estressam a **instrumentação** (volume, concorrência, falhas do
> sink), não tentam escondê-la.

## Arquitetura

```
                      ┌──────────────────────── sandbox gVisor (runsc) ───────────────────────┐
                      │  PearlMiner Simulator ──execve/socket/connect/ioctl──▶ Sentry (seccheck)│
                      │        │  (verdade de campo)          ▲                     │          │
                      │        │                              │ pool falso (127.0.0.1)         │
                      └────────┼──────────────────────────────┼─────────────────────┼──────────┘
          TCP :7700 (EventBatch│async, seq, spool)            │       UNIX SEQPACKET│(remote sink:
                               ▼                              │      handshake + hdr 8B + proto)
                    ┌──────────────────────────── Detection Collector (host) ─────────────────┐
                    │ ingest lab │ gVisor sink receiver → decoder → normalização → regras     │
                    │ correlação verdade×monitor → cobertura, perdas, duplicatas, ordem       │
                    │ painel HTTP :8080 · runs/<id>/report.{md,json} · events.pb              │
                    └─────────────────────────────────────────────────────────────────────────┘
```

| Componente | Caminho | Função |
|---|---|---|
| Schema Protobuf | `proto/events.proto` | `Event`/`EventBatch` com timestamp, PID/PPID/TID, syscall, caminho, argv, env relevante, IP/porta, dispositivo, código ioctl, resultado, ID único, seq |
| Simulador | `pearllab/simulator/` | 36 cenários (execve, rede, GPU, adversariais, perfil Pearl); registra a **verdade de campo** de cada syscall |
| Envio assíncrono | `pearllab/common/telemetry.py` | fila limitada, lotes, reconexão com backoff, spool em disco, journal local, contadores; evento `STATS` final permite calcular perdas exatas |
| Pool falso + DNS | `pearllab/pool/server.py` | Stratum-like (subscribe/authorize/notify/submit/ping), portas com falha (`flaky`, `reset`), DNS para `*.test` |
| Coletor | `pearllab/collector/` | ingestão TCP, receptor do remote sink do gVisor, regras de detecção, correlação, relatórios, painel |
| Monitor nativo | `pearllab/monitors/strace_bridge.py` | linha de base (teste 12) e validação ponta a ponta sem gVisor |
| Emulador do sink | `pearllab/tools/gvisor_emulator.py` | gera mensagens no formato do seccheck conforme `pod_init.json`, com injeção de falhas |
| Proxy de falhas | `pearllab/tools/sink_chaos_proxy.py` | perda/dup/atraso/reordenação/queda entre o runsc real e o coletor |
| Configs runsc | `config/pod_init*.json` | sessão de trace completa e mínima; `docker/daemon.json.example` |

## Início rápido

```bash
pip install -r requirements.txt          # protobuf + grpcio-tools (+ pytest)
scripts/run_tests.sh                     # 12 testes: unitários + ponta a ponta (≈20 s)

# Linha de base nativa (strace) — painel em http://127.0.0.1:8080 durante a execução
scripts/run_local.sh all 1.0

# Caminho do remote sink do gVisor, sem runsc (emulado), com config mínima e com falhas
scripts/run_emulated.sh config/pod_init.minimal.json all 0.5
scripts/run_emulated.sh config/pod_init.json adversarial 0.5 -- --drop-rate 0.05 --reorder 8

# gVisor REAL (ver docs/GVISOR_SETUP.md)
scripts/fetch_gvisor_protos.sh <release-do-seu-runsc>
docker build -t pearllab-sim -f docker/Dockerfile.simulator .
scripts/run_gvisor.sh all 1.0                     # GPU=1 para nvproxy
scripts/compare.sh runs/<native> runs/<gvisor>    # teste 12
```

Saída de cada execução: `runs/<run_id>/report.md` (tabelas Executado ×
Interceptado × Detectado × Registrado, por syscall e por teste; pontos cegos;
integridade dos streams; estatísticas do sink), `report.json` e `events.pb`
(reprocessável com `python -m pearllab.collector.report --run-dir ...`).

## Cenários

`python -m pearllab.simulator --list` — suites `smoke` (4), `behavior` (24),
`adversarial` (12), `all` (36).

| Grupo | Cenários |
|---|---|
| A. execve | nomes de minerador, formatos de argv, env CUDA/NVIDIA, caminhos (`/tmp`, `/dev/shm`, oculto, relativo, `PATH`, symlink, `sh -c`, `execveat`, inexistente, sem permissão), sequência, shebang, argv extenso (até 40k args, arg de 128 KiB, `E2BIG`), env extenso, árvore de processos + dupla fork |
| B. rede | portas variadas, IPv6/v4-mapeado, sessão persistente com heartbeat, reconexões e tempestade, DNS UDP, protocolo de pool completo, conexões interrompidas (recusa, RST servidor/cliente, queda no meio, não bloqueante) |
| C. GPU | abertura de `/dev/nvidia*`, ioctls NVIDIA/UVM sintéticos (sem GPU), ioctl de consulta real (`--gpu-raw-ioctl`), ioctls desconhecidos, CUDA Driver API (init, nome, VRAM, compute capability, contexto, alloc/memset/free — **sem kernels**), NVML, `nvidia-smi` |
| Adversariais 1–12 | rápida sucessão, grande volume, concorrência, muitos argumentos, env extenso, subprocessos, conexões interrompidas, fora de ordem, falha do sink (pausa via API), perda de Protobuf, GPU não reconhecida, nativo × gVisor |
| Perfil Pearl | script com nome de minerador → ambiente CUDA → identificação de GPU/VRAM → contexto → pool (subscribe/authorize) → heartbeats, jobs e shares fictícias → reconexões (`config/pearl_profile.json`) |

## Resultados e recomendações

* [docs/COVERAGE_REPORT.md](docs/COVERAGE_REPORT.md) — cobertura medida (nativo e gVisor emulado: config completa, mínima, com falhas).
* [docs/BLIND_SPOTS.md](docs/BLIND_SPOTS.md) — 15 pontos cegos, com nível de evidência.
* [docs/HARDENING.md](docs/HARDENING.md) — o que mudar no gVisor, na sessão de trace, no sink e nas regras.
* [docs/GVISOR_SETUP.md](docs/GVISOR_SETUP.md) — ligar o seu runsc ao coletor.

Principais achados: ioctl só existe como ponto cru (sem dispositivo/payload) e
some por completo numa configuração enxuta; a fase de mineração em si quase não
gera syscalls; execve com argv gigante excede o tamanho de mensagem SEQPACKET e
é descartado inteiro; o remote sink descarta sob backpressure e uma queda do
socket é silenciosa sem watchdog; UDP/DNS chega sem endereço de destino.

## Limitações honestas

* Este repositório foi validado num host **sem runsc e sem GPU**: os números do
  gVisor vêm do emulador do wire (modelo dos pontos do seccheck), e os de GPU de
  ioctls sintéticos. `scripts/run_gvisor.sh` mede o seu sistema real com as
  mesmas métricas — trate os resultados emulados como hipóteses a confirmar.
* Os `.proto` do gVisor não são copiados; `scripts/fetch_gvisor_protos.sh` baixa
  os da sua release. Detalhes do protocolo (handshake, cabeçalho de 8 bytes,
  semântica cumulativa de `DroppedCount`, nomes de pontos/campos) devem ser
  conferidos com `runsc trace metadata` na sua versão (`--gvisor-dropped-mode delta`
  se o contador for por mensagem).
* Números de escape NVIDIA (`pearllab/common/events.py`) seguem os headers
  abertos do driver; confira com a versão instalada.
