from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict

from checker.models import HostSpec


QUARANTINE_ERROR_DAYS = 5


def host_state_key(spec: HostSpec) -> str:
    return f"{spec.host}:{spec.service_port}"


def load_host_state(path: Path) -> Dict[str, Dict[str, Any]]:
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Não foi possível ler o estado dos hosts: {exc}") from exc
    if not isinstance(payload, dict):
        raise SystemExit(f"Estado inválido em {path}")
    return payload


def save_host_state(path: Path, state: Dict[str, Dict[str, Any]]) -> None:
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


@contextmanager
def execution_lock(path: Path):
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise SystemExit(f"Já existe uma execução ativa: {path}") from exc
    try:
        os.write(descriptor, str(os.getpid()).encode("ascii"))
        yield
    finally:
        os.close(descriptor)
        path.unlink(missing_ok=True)


def get_host_state(state: Dict[str, Dict[str, Any]], key: str) -> Dict[str, Any]:
    record = state.get(key)
    if not isinstance(record, dict):
        record = {}
        state[key] = record
    error_dates = record.get("error_dates", [])
    if not isinstance(error_dates, list):
        record["error_dates"] = []
    return record


def update_host_state(
    state: Dict[str, Dict[str, Any]],
    key: str,
    today: str,
    succeeded: bool,
) -> Dict[str, Any]:
    record = get_host_state(state, key)
    error_dates = set(record.get("error_dates", []))
    if not succeeded:
        error_dates.add(today)
        record["last_error"] = today
    else:
        record["last_success"] = today
    record["error_dates"] = sorted(error_dates)
    record["quarantined"] = len(error_dates) >= QUARANTINE_ERROR_DAYS
    return record
