# Pontos cegos identificados

Nível de evidência de cada item:

* **MEDIDO-NATIVO** — reproduzido com o monitor de referência (strace) neste laboratório.
* **MEDIDO-EMULADO** — reproduzido com o emulador do remote sink (`pearllab.tools.gvisor_emulator`),
  que gera as mensagens no formato dos pontos do seccheck a partir do `pod_init.json`.
  Mede o efeito da **configuração** e do **transporte**; confirme no runsc real com
  `scripts/run_gvisor.sh` (o relatório usa exatamente as mesmas métricas).
* **ESPERADO** — decorre do desenho do gVisor/driver NVIDIA; o laboratório tem o cenário
  para medir, mas requer runsc real (e GPU, quando indicado).

Números: `docs/reports/*.md` (execução de 23/11/2026, intensidade 1.0).

| ID | Ponto cego | Evidência | Impacto na detecção de mineração | Cenários que medem |
|---|---|---|---|---|
| BS-01 | **ioctl não tem ponto dedicado.** Sem `syscall/sysno/16/*`, 0 de 29.232 ioctls registrados (inclui todos os códigos NVIDIA/UVM). Com o ponto cru: registrados, mas só (fd, request, ponteiro) — sem caminho do dispositivo e sem payload RM. | MEDIDO-EMULADO | **Alto**: inicialização de GPU invisível | `gpu_ioctl_synthetic`, `gpu_unknown_ioctl`, `adv_high_volume`, `gpu_cuda` |
| BS-02 | **ioctls NVIDIA não reconhecidos/rejeitados pelo nvproxy** só aparecem como syscall crua com erro; não há evento semântico de "ioctl de GPU negado". | ESPERADO (GPU) | Médio: tentativas de uso de recursos fora da allowlist passam despercebidas | `gpu_unknown_ioctl`, `adv_unknown_gpu` |
| BS-03 | **Fase de mineração não gera syscalls**: após criar contexto/canais, kernels são submetidos via memória mapeada (pushbuffer/doorbell). Só restam rede e poucos ioctls de sincronização. | ESPERADO | **Alto**: carga de GPU em regime permanente é invisível ao seccheck | `pearl_profile` + tabela "Ações de GPU × ioctls" |
| BS-04 | **execve com argv/env gigante é perdido inteiro**: mensagem SEQPACKET maior que o buffer → `EMSGSIZE`. Exec com 40.001 argumentos: 0% registrado (6 mensagens descartadas por execução). | MEDIDO-EMULADO | Médio: basta padding no argv para que um execve suspeito não chegue ao sink | `exec_long_argv`, `exec_large_env`, `adv_many_args` |
| BS-05 | **Backpressure do sink ⇒ descarte.** Com 2% de perda + 1% duplicação + reordenação: 1.520 mensagens reportadas em `DroppedCount`, 963 syscalls rastreadas sem registro, 736 duplicatas e 1.308 regressões do contador cumulativo. | MEDIDO-EMULADO | Alto em rajadas: o pico de inicialização (exec + GPU + pool) coincide com o pico de eventos | `adv_sink_failure`, `adv_protobuf_loss`, `adv_rapid_succession` |
| BS-06 | **Morte silenciosa do sink**: ao derrubar a conexão após N mensagens, o workload continua e **nenhum erro** chega ao coletor; só a comparação com a verdade de campo/watchdog revela (aviso "stream do monitor parou X s antes..."). | MEDIDO-EMULADO | **Alto**: perda total de visibilidade sem alerta | emulador `--kill-after`, proxy `--outage-at` |
| BS-07 | **Entrega fora de ordem**: com reordenação, 29.077 regressões de timestamp por thread; enter/exit e clone→exec chegam invertidos. Regras de sequência ingênuas falham. | MEDIDO-EMULADO | Médio | `adv_out_of_order`, `adv_concurrent` |
| BS-08 | **Exec com falha** (`ENOENT`, `EACCES`, `E2BIG`) não aparece em `sentry/execve` (só dispara em sucesso); depende de `syscall/execve/exit`. | ESPERADO (config) | Baixo/Médio: tentativas e varreduras de caminho | `exec_paths` (missing/noexec), `exec_long_argv` (e2big) |
| BS-09 | **execveat**: o ponto `syscall/execve` não cobre `execveat`; e o caminho chega relativo (`pearl-miner`) sem `dirfd` resolvido ⇒ fidelidade `path_difere` mesmo nativamente. | MEDIDO-NATIVO + EMULADO | Médio: nome do binário sem diretório | `exec_paths` (execveat) |
| BS-10 | **PPID ausente** no `ContextData`; precisa de `sentry/clone` e reconstrução no coletor (filhos de vfork/clone executam antes do retorno do pai). | MEDIDO-NATIVO | Médio: árvore de processos/daemonização | `exec_process_tree`, `adv_subprocesses` |
| BS-11 | **UDP/DNS (`sendto`/`sendmsg`) sem endereço**: só ponto cru (ponteiros). Config completa: 6/6 registrados porém `sem_endereco_destino`; config mínima: 0/6. Nome do pool nunca é visível. | MEDIDO-EMULADO | Médio: resolução de domínio do pool invisível | `net_dns` |
| BS-12 | **Conteúdo Stratum** (`mining.subscribe/authorize/submit`) não existe no nível de syscall de rede. | ESPERADO | Médio: só porta/IP restam como sinal | `net_pool_protocol`, `pearl_profile` |
| BS-13 | **Abertura de /dev/nvidia\*** depende de `syscall/open*/exit`; na config mínima 0/17 (e sem isso o coletor não mapeia fd→dispositivo para os ioctls). | MEDIDO-EMULADO | Alto (combinado com BS-01) | `gpu_devices` |
| BS-14 | **Lacunas de regra** (registrado ≠ detectado): `socket` 0%, `clone` 0% (sem regra por natureza); `execve` 82–83% (stubs com nomes neutros, p.ex. `nvidia-smi-sim`, `gpu-worker-link`, `sh -c`). | MEDIDO-NATIVO | Médio: corrigível com regras de sequência | todos |
| BS-15 | **IPv6**: este host não tem IPv6 (`EAFNOSUPPORT`), então `net_ipv6` registrou apenas as falhas. Rode no gVisor (netstack) para medir `connect` v6/v4-mapeado. | PENDENTE | — | `net_ipv6` |

## Como ler "Executado × Detectado × Registrado"

* **Executado** — o simulador executou a syscall (verdade de campo, com resultado).
* **Interceptado** — a syscall aparece no log `runsc --strace` (o Sentry a viu).
  `n/d` quando o log não é fornecido (caso destas execuções, sem runsc).
* **Registrado no sink** — um evento correspondente (mesmo PID + chave: caminho,
  ip:porta, fd+código ioctl, filho do clone…) chegou ao coletor.
* **Detectado** — o evento registrado disparou ao menos uma regra de
  `pearllab/collector/rules.py`.

Interceptado ✔ + Registrado ✘ ⇒ perda no **transporte** (BS-04/05/06).
Interceptado ✘ ⇒ ponto **não configurado/inexistente** (BS-01/11/13).
Registrado ✔ + Detectado ✘ ⇒ lacuna de **regra** (BS-14).

## Artefatos conhecidos do laboratório (não são pontos cegos do gVisor)

* No modo emulado, o caso `E2BIG` mostra `argv_count` divergente: o emulador
  reconstrói o argv a partir do strace, que não lê o argv inteiro de um execve
  rejeitado. No runsc real esse campo vem do Sentry.
* As contagens de `socket` incluem falhas `EAFNOSUPPORT` (sem IPv6 neste host).
* Os stubs são cópias de `/bin/true`; o tempo de vida curto pode antecipar
  eventos de saída em relação ao que um minerador real faria.
