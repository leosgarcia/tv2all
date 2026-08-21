from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Optional


class LibMpvError(RuntimeError):
    pass


class LibMpvPlayer:
    """Small ctypes adapter for an embeddable libmpv runtime."""

    def __init__(self, runtime_dir: Path) -> None:
        self.runtime_dir = runtime_dir
        self.library: Optional[ctypes.CDLL] = None
        self.handle: Optional[int] = None

    @property
    def available(self) -> bool:
        return self.library is not None

    def load(self) -> None:
        if self.library is not None:
            return
        runtime_dir = self.runtime_dir.resolve()
        candidates = (
            runtime_dir / "libmpv-2.dll",
            runtime_dir / "libmpv-1.dll",
            runtime_dir / "libmpv.dll",
        )
        library_path = next((path for path in candidates if path.is_file()), None)
        if library_path is None:
            raise LibMpvError(
                "libmpv não encontrado. Coloque libmpv-2.dll em runtime/."
            )
        try:
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(str(library_path.parent))
            library = ctypes.CDLL(str(library_path))
            library.mpv_create.restype = ctypes.c_void_p
            library.mpv_set_option_string.argtypes = [
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_char_p,
            ]
            library.mpv_set_option_string.restype = ctypes.c_int
            library.mpv_initialize.argtypes = [ctypes.c_void_p]
            library.mpv_initialize.restype = ctypes.c_int
            library.mpv_command.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
            library.mpv_command.restype = ctypes.c_int
            library.mpv_terminate_destroy.argtypes = [ctypes.c_void_p]
            library.mpv_terminate_destroy.restype = None
        except OSError as exc:
            raise LibMpvError(f"Não foi possível carregar libmpv: {exc}") from exc
        self.library = library

    def _set_option(self, name: str, value: str) -> None:
        assert self.library is not None
        result = self.library.mpv_set_option_string(
            self.handle,
            name.encode("utf-8"),
            value.encode("utf-8"),
        )
        if result < 0:
            raise LibMpvError(f"Falha ao configurar libmpv: {name}={value}")

    def create_instance(self, window_id: int, extra_options: Optional[dict[str, str]] = None) -> None:
        self.load()
        assert self.library is not None
        if self.handle is not None:
            self.stop()

        self.handle = self.library.mpv_create()
        if not self.handle:
            raise LibMpvError("libmpv não criou uma instância válida")
        self._set_option("terminal", "no")
        self._set_option("input-default-bindings", "no")
        self._set_option("osc", "no")
        self._set_option("wid", str(window_id))
        self._set_option("force-window", "yes")
        self._set_option("keep-open", "yes")
        self._set_option("hwdec", "auto-safe")

        if extra_options:
            for opt_name, opt_val in extra_options.items():
                try:
                    self._set_option(opt_name, str(opt_val))
                except LibMpvError:
                    pass

        result = self.library.mpv_initialize(self.handle)
        if result < 0:
            self.stop()
            raise LibMpvError(f"Falha ao inicializar libmpv: código {result}")

    def play(self, window_id: int, url: str, extra_options: Optional[dict[str, str]] = None) -> None:
        if self.handle is None:
            self.create_instance(window_id, extra_options)

        assert self.library is not None
        command = (ctypes.c_char_p * 3)()
        command[0] = b"loadfile"
        command[1] = url.encode("utf-8")
        command[2] = None
        result = self.library.mpv_command(self.handle, command)
        if result < 0:
            raise LibMpvError(f"Falha ao carregar mídia: código {result}")

    def command(self, *args: str) -> None:
        if not self.library or not self.handle:
            return
        cmd_args = (ctypes.c_char_p * (len(args) + 1))()
        for i, arg in enumerate(args):
            cmd_args[i] = arg.encode("utf-8")
        cmd_args[len(args)] = None
        self.library.mpv_command(self.handle, cmd_args)

    def set_pause(self, paused: bool) -> None:
        self.command("set", "pause", "yes" if paused else "no")

    def set_mute(self, muted: bool) -> None:
        self.command("set", "mute", "yes" if muted else "no")

    def set_volume(self, volume: int) -> None:
        self.command("set", "volume", str(max(0, min(100, volume))))

    def seek(self, seconds: float) -> None:
        self.command("seek", str(seconds), "relative")

    def cycle_aspect_ratio(self) -> None:
        self.command("cycle-values", "video-aspect-override", "16:9", "4:3", "2.35:1", "-1")

    def set_aspect_ratio(self, aspect: str) -> None:
        """Define uma proporção específica (ex: '16:9', '4:3', '2.35:1', '-1' para auto)."""
        self.command("set", "video-aspect-override", aspect)

    def cycle_audio(self) -> None:
        self.command("cycle", "audio")

    def cycle_subtitles(self) -> None:
        self.command("cycle", "sub")

    def is_playing(self) -> bool:
        """Retorna True se o mpv está ativo e com mídia carregada."""
        if self.library is None or self.handle is None:
            return False
        try:
            # Envia um comando no-op (cycle sem efeito) como probe de saúde
            self.command("cycle-values", "osd-level", "0", "0")
            return True
        except Exception:
            return False

    def stop(self) -> None:
        if self.library is not None and self.handle is not None:
            self.command("stop")
            self.library.mpv_terminate_destroy(self.handle)
        self.handle = None

    def __del__(self) -> None:
        self.stop()
