# Recomendações para reforçar a detecção no gVisor

Ordenadas por impacto na detecção de mineração GPU. Cada item aponta o ponto
cego correspondente em [BLIND_SPOTS.md](BLIND_SPOTS.md) e como validar a
correção com o laboratório.

## R1. Cobrir ioctl de GPU (BS-01, BS-02)

**Problema.** O seccheck não tem ponto dedicado a `ioctl`. Só existe o ponto
cru `syscall/sysno/16/{enter,exit}` (x86_64; 29 em arm64), que carrega os 6
argumentos inteiros: fd, código da requisição e **um ponteiro** — sem caminho do
dispositivo e sem o conteúdo (`NVOS*_PARAMETERS`, classe RM alocada, comando de
controle).

**Ações.**
1. Configuração imediata: habilitar `syscall/sysno/16/exit` (e `/enter` se quiser
   ver chamadas que travam) **e** `syscall/openat/exit` + `syscall/close/enter`,
   para que o coletor reconstrua `fd → /dev/nvidia*` (o coletor já faz isso).
   Habilite também `optional_fields: ["fd_path"]` onde o ponto aceitar.
2. Filtrar no coletor, não no runsc: o volume de ioctl é alto (o laboratório gera
   20–60 mil por execução). Agregue por (container, fd, `ioc_nr`) em janelas.
3. Patch no gVisor (maior ganho): adicionar um ponto `nvproxy/ioctl` emitido em
   `pkg/sentry/devices/nvproxy` após o *dispatch*, com: tipo de arquivo
   (`ctl`/`uvm`/`dev`), `ioc_nr`, tamanho, para `NV_ESC_RM_ALLOC` a **classe**
   alocada (ex.: classes de compute/canal), para `NV_ESC_RM_CONTROL` o **cmd**,
   e o status RM. Isso torna visíveis "contexto CUDA criado", "canal de compute
   alocado", "memória de vídeo alocada" — sinais fortes de carga de compute.
4. Registrar ioctls **rejeitados** pelo nvproxy (fora da allowlist) como evento
   próprio — hoje eles retornam erro ao processo e, sem ponto cru, somem.

**Validar:** `scenarios=gpu_ioctl_synthetic,gpu_unknown_ioctl,gpu_cuda` com
`GPU=1`; a tabela "Ações de GPU × ioctls NVIDIA observados" deve deixar de ser 0.

## R2. Não depender de syscalls para a fase de mineração (BS-03)

Depois que o contexto CUDA e os canais estão criados, o lançamento de kernels
acontece por escrita em memória mapeada (pushbuffer/GPFIFO + *doorbell*), **sem
syscalls**. Um minerador em regime permanente quase não gera eventos: só rede
(shares) e alguns ioctls de sincronização.

**Ações.** Correlacionar o seccheck com telemetria de GPU **no host**: DCGM/NVML
(`nvidia-smi --query-compute-apps`, utilização SM, memória, potência) por PID do
processo `runsc-sandbox`/container. Regra: *utilização SM > X% por > N min* em
container sem rótulo de workload de GPU autorizado ⇒ alerta, independentemente
dos eventos de syscall.

## R3. Garantir entrega e detectar perda (BS-05, BS-06, BS-07)

1. Leitor do sink dedicado e não bloqueante (thread só para `recv` + fila em
   memória); nunca fazer parsing/regra no mesmo laço. O coletor do laboratório
   segue esse padrão e expõe `pause` para provar o efeito do backpressure.
2. Monitorar `DroppedCount` (cabeçalho de 8 bytes) como métrica com alerta em
   qualquer valor > 0, e tratar regressões do contador (entrega fora de ordem).
3. **Heartbeat/watchdog**: se o stream de um sandbox ativo ficar mudo por N s,
   alertar (o laboratório emite o aviso "stream do monitor parou X s antes...").
   A queda do socket do sink não derruba o workload: sem watchdog, a perda é
   silenciosa.
4. Ajustar `retries`/backoff do sink remoto e aumentar `SO_RCVBUF` no coletor
   (`sysctl net.core.rmem_max`).
5. Supervisão: reiniciar o coletor **e** recriar a sessão (`runsc trace create`)
   se a conexão cair — confirme na sua versão se o sink remoto reconecta sozinho.

## R4. Mensagens grandes (BS-04)

`argv`/`envp` muito grandes (dezenas de milhares de argumentos, argumento de
128 KiB, ambiente com milhares de variáveis) geram mensagens SEQPACKET maiores
que o buffer de envio do socket UNIX → `EMSGSIZE` e descarte do evento inteiro
(o emulador do laboratório reproduz exatamente isso). Ações: aumentar
`net.core.wmem_max`/`SO_SNDBUF`, ou truncar argv/env no runsc preservando
`argc`, `envc`, primeiros/últimos N itens e um hash do restante — **nunca**
descartar o evento de execve inteiro. Valide com `scenarios=exec_long_argv,exec_large_env`.

## R5. Execução: usar `sentry/execve` + `syscall/execve*` (BS-08, BS-09)

* `sentry/execve` traz `binary_path` resolvido (+ `binary_sha256` opcional) —
  essencial para shebang (`pathname` = script, binário real = interpretador) e
  para symlinks.
* Configure **também** `syscall/execveat/*` (não é coberto por `syscall/execve`)
  com `fd_path` para reconstruir caminhos relativos a `dirfd`.
* Inclua `exit` dos pontos de execve: execuções que falham (`ENOENT`, `EACCES`,
  `E2BIG`) são sinal de varredura/tentativa e somem se só `sentry/execve`
  (que só dispara em sucesso) estiver ativo.

## R6. Árvore de processos e PPID (BS-10)

`ContextData` não carrega PPID. Habilite `sentry/clone` (+ `sentry/exit_notify_parent`,
`sentry/task_exit`) e mantenha a árvore no coletor (o coletor do laboratório já
deriva PPID de clone). Use `thread_start_time`/`thread_group_start_time` para
desambiguar reuso de PID.

## R7. Rede (BS-11, BS-12)

* `connect` em `enter` **e** `exit`: o `exit` dá o resultado (recusado, RST,
  `EINPROGRESS` de connect não bloqueante); o `enter` garante registro mesmo se o
  processo morrer.
* UDP/DNS via `sendto`/`sendmsg` só existe como ponto cru → sem endereço de
  destino. Complementar com log de DNS do netstack/host (o nome do pool só aparece
  no payload) ou adicionar ponto dedicado para `sendto/sendmsg` com sockaddr.
* Conteúdo Stratum (`mining.subscribe`, `mining.submit`) **não é visível** em
  syscalls de rede: detecção por conteúdo exige inspeção no netstack/egress.

## R8. Regras de detecção

Regras usadas e o que cobriram estão em `pearllab/collector/rules.py` e no
relatório ("Alertas por regra"). Lacunas de *regra* (registrado mas não
detectado) a fechar: `socket`/`clone` não têm regra por natureza; combine-os em
regras de **sequência** (exec de nome suspeito → open `/dev/nvidia*` → rajada de
ioctl NV → connect em porta de pool, no mesmo processo em T segundos).
