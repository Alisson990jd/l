# Configuração do gVisor real (runsc trace → coletor)

Este guia liga o seu `runsc` ao **Detection Collector** do laboratório. Os itens
marcados com ⚠️ dependem da versão do runsc: confira com `runsc trace metadata`
e com os `.proto` da sua release antes de tirar conclusões.

## 1. Protos oficiais do seccheck

```bash
runsc --version                         # ex.: runsc version release-20251110.0
scripts/fetch_gvisor_protos.sh release-20251110.0
```

O script baixa `pkg/sentry/seccheck/points/{common,container,sentry,syscall}.proto`
da **mesma release** e compila em `third_party/gvisor_py/`. Ao final ele lista
os tipos de mensagem decodificáveis. Se algum `MessageType` aparecer sem classe,
o coletor contará essas mensagens em `undecoded_types` (visível no painel) — isso,
por si só, é um ponto cego do *seu pipeline* de coleta.

> Os protos em `tests/fixtures/gvisor_stub/` são **stubs de teste** (mesmos nomes,
> números de campo não garantidos). Nunca use-os contra um runsc real.

## 2. Validar os pontos de rastreamento

```bash
runsc trace metadata > /tmp/points.txt
python -m pearllab.tools.check_points config/pod_init.json /tmp/points.txt
```

Saída esperada: nenhum ponto inexistente; ioctl coberto via `syscall/sysno/16/*`
(x86_64; use `29` em arm64). Ajuste `config/pod_init.json` conforme o resultado.

Dois perfis de configuração acompanham o laboratório:

| Arquivo | Para quê |
|---|---|
| `config/pod_init.json` | cobertura máxima: sentry/*, execve/execveat, socket, connect, open/openat, close, clone/fork/vfork, crus `sysno/16` (ioctl), `44`/`46` (sendto/sendmsg), `9` (mmap), `435` (clone3) |
| `config/pod_init.minimal.json` | configuração "típica" (só sentry/clone, sentry/execve, execve, socket, connect) — use para medir o que se perde quando o monitoramento é enxuto |

⚠️ Nomes de `context_fields` (`time`, `thread_id`, `thread_group_id`, `container_id`,
`cwd`, `process_name`, `credentials`, `thread_start_time`, ...) e de
`optional_fields` (`fd_path`, `binary_sha256`) variam por ponto: `runsc trace metadata`
lista os aceitos. Um nome inválido faz o runsc falhar no setup do sandbox.

## 3. Runtime Docker com a sessão de trace

`/etc/docker/daemon.json` (modelo em `docker/daemon.json.example`):

```json
{
  "runtimes": {
    "runsc-pearllab": {
      "path": "/usr/local/bin/runsc",
      "runtimeArgs": [
        "--pod-init-config=/etc/pearllab/pod_init.json",
        "--debug", "--debug-log=/var/log/runsc-pearllab/", "--strace",
        "--nvproxy=true"
      ]
    }
  }
}
```

```bash
sudo mkdir -p /etc/pearllab /run/pearllab /var/log/runsc-pearllab
sudo cp config/pod_init.json /etc/pearllab/pod_init.json
sudo systemctl restart docker
```

* `--strace` + `--debug-log` alimentam a coluna **Interceptado** (prova de que o
  Sentry viu a syscall, independentemente do sink). Remova em medições de
  desempenho: o `--strace` deixa o sandbox bem mais lento e altera a temporização.
* `--nvproxy=true` só é necessário com GPU (`GPU=1`). ⚠️ Em versões antigas a
  flag é `--nvproxy` + `--nvproxy-docker`.
* Alternativa sem reiniciar o Docker: `runsc trace create --config pod_init.json <sandbox-id>`
  num sandbox já em execução (a sessão começa a valer a partir daí).

## 4. Executar

```bash
docker build -t pearllab-sim -f docker/Dockerfile.simulator .
scripts/run_gvisor.sh all 1.0                 # sem GPU
GPU=1 SIM_EXTRA=--gpu-raw-ioctl scripts/run_gvisor.sh all 1.0   # com GPU + ioctl de consulta
CHAOS="--outage-at 20000 --outage-s 8" scripts/run_gvisor.sh adversarial   # testes 9/10 com runsc real
```

O que acontece:

1. Coletor no host: TCP `0.0.0.0:7700` (verdade de campo), HTTP `0.0.0.0:8080`
   (painel), SEQPACKET `/run/pearllab/gvisor.sock` (remote sink do runsc).
2. Container com `--runtime=runsc-pearllab`: sobe o pool falso em `127.0.0.1`
   **dentro do sandbox** e roda o simulador, que envia a verdade de campo ao
   coletor pelo gateway da bridge (`--allow-private` libera somente RFC1918/ULA).
3. Ao final: `runs/<run_id>/report.md` (ao vivo) e `report.offline.md` (usa os
   *journals* do simulador como verdade de campo — inclui eventos cujo envio
   falhou — e o log do `runsc --strace`).

## 5. Linha de base nativa e comparação (teste 12)

```bash
RUN_ID=native scripts/run_local.sh all 1.0
RUN_ID=gvisor scripts/run_gvisor.sh all 1.0
scripts/compare.sh runs/native runs/gvisor     # -> runs/gvisor/compare_vs_native.md
```

## 6. PIDs e namespaces

A correlação usa o PID (thread group) do simulador. Se o seu monitor reportar
PIDs de outro namespace, o relatório mostra o aviso *"PIDs ... em namespaces
diferentes"* e cai para correspondência relaxada (por conteúdo). Se isso
acontecer, corrija a fonte de PID no monitor antes de confiar nos números.
