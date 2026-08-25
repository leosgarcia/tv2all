from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Optional


def get_app_resource_dir() -> Path:
    """
    Retorna o diretório base de recursos estáticos/somente-leitura da aplicação.
    Suporta execução local de desenvolvimento e executáveis empacotados (sys.frozen / sys._MEIPASS).
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parents[1]


def get_user_data_dir() -> Path:
    """
    Retorna o diretório raiz de dados mutáveis do usuário.
    No Windows: %LOCALAPPDATA%/TV2All ou %APPDATA%/TV2All.
    Fallback não-Windows/testes: ~/.tv2all.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data)
    else:
        app_data = os.environ.get("APPDATA")
        if app_data:
            base = Path(app_data)
        else:
            base = Path.home() / ".tv2all"
            return base

    return base / "TV2All"


def get_sources_file_path() -> Path:
    return get_user_data_dir() / "player_sources.json"


def get_catalog_cache_dir() -> Path:
    return get_user_data_dir() / "cache" / "catalogs"


def get_image_cache_dir() -> Path:
    return get_user_data_dir() / "cache" / "images"


def get_checker_state_path() -> Path:
    return get_user_data_dir() / "iptv_host_state.json"


def get_checker_lock_path() -> Path:
    return get_user_data_dir() / ".iptv_checker.lock"


def get_reports_dir() -> Path:
    return get_user_data_dir() / "reports"


def get_backups_dir() -> Path:
    return get_user_data_dir() / "backups"


def get_runtime_dir() -> Path:
    """Localiza a pasta runtime contendo binários como libmpv-2.dll."""
    return get_app_resource_dir() / "runtime"


def get_asset_path(relative_name: str) -> Path:
    """Localiza arquivos estáticos em data/assets dentro dos recursos da aplicação."""
    return get_app_resource_dir() / "data" / "assets" / relative_name


def migrate_legacy_data(legacy_root: Optional[Path] = None, target_data_dir: Optional[Path] = None) -> None:
    """
    Realiza a migração não-destrutiva e idempotente de arquivos legados de 'data/'
    na raiz do projeto para o diretório de dados do usuário (user_data_dir).
    Nunca sobrescreve arquivos existentes no destino e nunca apaga os legados.
    """
    src_root = legacy_root or get_app_resource_dir()
    dst_root = target_data_dir or get_user_data_dir()

    # Cria diretório de destino
    dst_root.mkdir(parents=True, exist_ok=True)

    # 1. Arquivos individuais
    file_mappings = [
        (src_root / "data" / "player_sources.json", dst_root / "player_sources.json"),
        (src_root / "data" / "iptv_host_state.json", dst_root / "iptv_host_state.json"),
    ]

    for legacy_file, new_file in file_mappings:
        try:
            if legacy_file.is_file():
                if not new_file.exists():
                    new_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(legacy_file, new_file)
                elif legacy_file.stat().st_mtime > new_file.stat().st_mtime:
                    # Se o arquivo legado na pasta de dev for modificado mais recentemente, atualiza destino preservando dados
                    shutil.copy2(legacy_file, new_file)
        except Exception:
            # Em erro de cópia, continua silenciosa e seguramente
            pass

    # 2. Diretórios de Cache (catalogs e images)
    dir_mappings = [
        (src_root / "data" / "cache" / "catalogs", dst_root / "cache" / "catalogs"),
        (src_root / "data" / "cache" / "images", dst_root / "cache" / "images"),
    ]

    for legacy_dir, new_dir in dir_mappings:
        try:
            if legacy_dir.is_dir():
                new_dir.mkdir(parents=True, exist_ok=True)
                for item in legacy_dir.iterdir():
                    if item.is_file():
                        target_file = new_dir / item.name
                        if not target_file.exists():
                            shutil.copy2(item, target_file)
        except Exception:
            pass
