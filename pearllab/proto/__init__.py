"""Compilação sob demanda do schema Protobuf do laboratório.

`from pearllab.proto import events_pb2` gera o módulo a partir de
proto/events.proto na primeira importação (ou quando o .proto muda), usando
grpc_tools.protoc. Assim o código gerado sempre corresponde ao runtime
protobuf instalado.
"""
from __future__ import annotations

import importlib
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
_SRC = _ROOT / "proto" / "events.proto"
_OUT = _HERE / "events_pb2.py"


def _ensure_generated() -> None:
    if _OUT.exists() and (not _SRC.exists() or _OUT.stat().st_mtime >= _SRC.stat().st_mtime):
        return
    try:
        from grpc_tools import protoc  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "events_pb2.py ausente e grpcio-tools não instalado. "
            "Rode: pip install -r requirements.txt  (ou scripts/gen_proto.sh)"
        ) from exc
    rc = protoc.main(["protoc", f"-I{_SRC.parent}", f"--python_out={_HERE}", str(_SRC)])
    if rc != 0:
        raise RuntimeError(f"protoc falhou (rc={rc}) ao compilar {_SRC}")


_ensure_generated()
events_pb2 = importlib.import_module("pearllab.proto.events_pb2")
sys.modules.setdefault("events_pb2", events_pb2)

__all__ = ["events_pb2"]
