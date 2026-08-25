from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "apps" / "desktop-next" / "backend"
TAURI_DIR = REPO_ROOT / "apps" / "desktop-next" / "src-tauri"
RESOURCES_DIR = TAURI_DIR / "resources"
BACKEND_TARGET_DIR = RESOURCES_DIR / "backend"
RUNTIME_TARGET_DIR = RESOURCES_DIR / "runtime"
LEGACY_RUNTIME_DLL = REPO_ROOT / "apps" / "legacy-qt" / "runtime" / "libmpv-2.dll"

def run_pyinstaller() -> None:
    print("=== [1/4] Preparando diretórios de saída ===")
    BACKEND_TARGET_DIR.mkdir(parents=True, exist_ok=True)
    RUNTIME_TARGET_DIR.mkdir(parents=True, exist_ok=True)

    entry_point = BACKEND_DIR / "tv2all_api.py"
    legacy_src = REPO_ROOT / "apps" / "legacy-qt" / "src"
    shared_src = REPO_ROOT / "shared" / "src"
    desktop_next_backend = REPO_ROOT / "apps" / "desktop-next" / "backend"

    print("=== [2/4] Executando PyInstaller para tv2all_backend ===")
    dist_path = BACKEND_DIR / "dist"
    work_path = BACKEND_DIR / "build"
    spec_path = BACKEND_DIR

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name=tv2all_backend",
        "--onefile",
        "--noconfirm",
        "--clean",
        "--noconsole",
        f"--distpath={dist_path}",
        f"--workpath={work_path}",
        f"--specpath={spec_path}",
        f"--paths={legacy_src}",
        f"--paths={shared_src}",
        f"--paths={desktop_next_backend}",
        "--hidden-import=uvicorn.logging",
        "--hidden-import=uvicorn.loops",
        "--hidden-import=uvicorn.loops.auto",
        "--hidden-import=uvicorn.protocols",
        "--hidden-import=uvicorn.protocols.http",
        "--hidden-import=uvicorn.protocols.http.auto",
        "--hidden-import=uvicorn.protocols.websockets",
        "--hidden-import=uvicorn.protocols.websockets.auto",
        "--hidden-import=uvicorn.lifespans",
        "--hidden-import=uvicorn.lifespans.on",
        "--hidden-import=uvicorn.lifespans.off",
        str(entry_point),
    ]

    print(f"Executando: {' '.join(cmd)}")
    subprocess.run(cmd, check=True, cwd=REPO_ROOT)

    built_exe = dist_path / "tv2all_backend.exe"
    if not built_exe.exists():
        raise RuntimeError(f"Executável compilado não encontrado em {built_exe}")

    print(f"=== [3/4] Copiando tv2all_backend.exe para {BACKEND_TARGET_DIR} ===")
    target_backend_exe = BACKEND_TARGET_DIR / "tv2all_backend.exe"
    shutil.copy2(built_exe, target_backend_exe)
    print(f"Backend empacotado copiado com sucesso: {target_backend_exe} ({target_backend_exe.stat().st_size / (1024*1024):.1f} MB)")

    print("=== [4/4] Copiando runtime libmpv-2.dll ===")
    if LEGACY_RUNTIME_DLL.exists():
        target_dll = RUNTIME_TARGET_DIR / "libmpv-2.dll"
        shutil.copy2(LEGACY_RUNTIME_DLL, target_dll)
        print(f"Runtime libmpv-2.dll copiado com sucesso: {target_dll}")
    else:
        print(f"AVISO: {LEGACY_RUNTIME_DLL} não encontrada.")

if __name__ == "__main__":
    run_pyinstaller()
