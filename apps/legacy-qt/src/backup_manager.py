from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

MAX_BACKUP_SIZE_BYTES = 5 * 1024 * 1024  # Limite seguro de 5MB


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
            # Validação de tamanho máximo contra DoS/Memory bomb
            if backup_file.stat().st_size > MAX_BACKUP_SIZE_BYTES:
                return False

            payload = json.loads(backup_file.read_text(encoding="utf-8"))
            data = payload.get("data", payload)
            if not isinstance(data, dict):
                return False

            # Validação de schema essencial
            if "profiles" in data and not isinstance(data["profiles"], list):
                return False
            if "favorites" in data and not isinstance(data["favorites"], list):
                return False
            if "settings" in data and not isinstance(data["settings"], dict):
                return False

            # Limpeza preventiva: nunca restaura senhas por backup e desativa remember_password
            if "profiles" in data:
                import uuid
                for prof in data["profiles"]:
                    if isinstance(prof, dict):
                        prof.pop("password", None)
                        # Converte remember_password para false ao importar de outro dispositivo/arquivo
                        prof["remember_password"] = False
                        # Gera novo profile_id para não colidir com credenciais locais
                        prof["profile_id"] = str(uuid.uuid4())

            store_path.parent.mkdir(parents=True, exist_ok=True)
            store_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            return True
        except Exception:
            return False
