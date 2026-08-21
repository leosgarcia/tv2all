from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional


class BackupManager:
    """Gerencia exportação e importação de configurações, listas e favoritos."""

    @staticmethod
    def export_backup(store_path: Path, output_file: Path) -> bool:
        if not store_path.exists():
            return False
        try:
            content = store_path.read_text(encoding="utf-8")
            data = json.loads(content)
            backup_payload = {
                "version": "1.0",
                "app": "IPTVPlayerPro",
                "data": data,
            }
            output_file.parent.mkdir(parents=True, exist_ok=True)
            output_file.write_text(
                json.dumps(backup_payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            return True
        except Exception:
            return False

    @staticmethod
    def import_backup(backup_file: Path, store_path: Path) -> bool:
        if not backup_file.exists():
            return False
        try:
            payload = json.loads(backup_file.read_text(encoding="utf-8"))
            data = payload.get("data", payload)
            if not isinstance(data, dict):
                return False
            store_path.parent.mkdir(parents=True, exist_ok=True)
            store_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            return True
        except Exception:
            return False
