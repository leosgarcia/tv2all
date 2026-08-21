from __future__ import annotations

import hashlib
import os
from pathlib import Path
import ssl
from typing import Callable, Dict, List, Optional
import urllib.request
from urllib.parse import urlsplit

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap

CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "cache" / "images"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Contexto SSL permissivo para lidar com CDNs de IPTV e servidores com certificados autoassinados/expirados
_SSL_CONTEXT = ssl.create_default_context()
_SSL_CONTEXT.check_hostname = False
_SSL_CONTEXT.verify_mode = ssl.CERT_NONE


class WorkerSignals(QObject):
    data_ready = Signal(str, bytes)  # url, raw_bytes
    failed = Signal(str)            # url


class ImageDownloadTask(QRunnable):
    def __init__(self, url: str, signals: WorkerSignals) -> None:
        super().__init__()
        self.url = url
        self.signals = signals
        self.setAutoDelete(True)

    @Slot()
    def run(self) -> None:
        if not self.url or not self.url.startswith(("http://", "https://")):
            try:
                self.signals.failed.emit(self.url)
            except RuntimeError:
                pass
            return

        # Hash SHA-256 para nome do arquivo em disco
        url_hash = hashlib.sha256(self.url.encode("utf-8")).hexdigest()
        ext = os.path.splitext(urlsplit(self.url).path)[1]
        if not ext or len(ext) > 5 or "?" in ext:
            ext = ".jpg"
        cached_file = CACHE_DIR / f"{url_hash}{ext}"

        # 1. Verifica cache local em disco
        if cached_file.exists():
            try:
                data = cached_file.read_bytes()
                if data:
                    self.signals.data_ready.emit(self.url, data)
                    return
            except Exception:
                pass

        # 2. Download via HTTP/HTTPS com User-Agent padrão e SSL permissivo
        try:
            req = urllib.request.Request(
                self.url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                    "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
                },
            )
            with urllib.request.urlopen(req, context=_SSL_CONTEXT, timeout=8.0) as res:
                data = res.read()
                if data and len(data) > 100:  # Evita arquivos corrompidos ou vazios
                    try:
                        cached_file.write_bytes(data)
                    except Exception:
                        pass
                    self.signals.data_ready.emit(self.url, data)
                    return
        except Exception:
            pass

        try:
            self.signals.failed.emit(self.url)
        except RuntimeError:
            pass


class ImageLoader(QObject):
    """Gerenciador central assíncrono e thread-safe para download e cache de logos e posters."""

    _instance: Optional[ImageLoader] = None

    @classmethod
    def instance(cls) -> ImageLoader:
        if cls._instance is None:
            cls._instance = ImageLoader()
        return cls._instance

    def __init__(self) -> None:
        super().__init__()
        self.thread_pool = QThreadPool()
        self.thread_pool.setMaxThreadCount(16)
        self.memory_cache: Dict[str, QPixmap] = {}
        self.active_tasks: set[str] = set()
        self._callbacks: Dict[str, List[tuple[Callable[[QPixmap], None], Optional[tuple[int, int]]]]] = {}

        # Sinais centrais do ImageLoader que garantem entrega na GUI Thread
        self.signals = WorkerSignals()
        self.signals.data_ready.connect(self._on_data_ready)
        self.signals.failed.connect(self._on_failed)

        self._placeholder_cache: Dict[str, QPixmap] = {}

    def get_pixmap(self, url: str, max_size: Optional[tuple[int, int]] = None) -> Optional[QPixmap]:
        if not url:
            return None
        cache_key = f"{url}_{max_size}" if max_size else url
        if cache_key in self.memory_cache:
            return self.memory_cache[cache_key]

        # Verifica cache em disco
        url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()
        ext = os.path.splitext(urlsplit(url).path)[1]
        if not ext or len(ext) > 5 or "?" in ext:
            ext = ".jpg"
        cached_file = CACHE_DIR / f"{url_hash}{ext}"

        if cached_file.exists():
            pix = QPixmap(str(cached_file))
            if not pix.isNull():
                if max_size:
                    pix = pix.scaled(max_size[0], max_size[1], Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.memory_cache[cache_key] = pix
                return pix
        return None

    def load_async(
        self,
        url: str,
        on_success: Callable[[QPixmap], None],
        max_size: Optional[tuple[int, int]] = None,
    ) -> None:
        if not url or not url.startswith(("http://", "https://")):
            return

        cached = self.get_pixmap(url, max_size)
        if cached and not cached.isNull():
            on_success(cached)
            return

        # Registra callback
        if url not in self._callbacks:
            self._callbacks[url] = []
        self._callbacks[url].append((on_success, max_size))

        if url not in self.active_tasks:
            self.active_tasks.add(url)
            task = ImageDownloadTask(url, self.signals)
            self.thread_pool.start(task)

    @Slot(str, bytes)
    def _on_data_ready(self, url: str, raw_bytes: bytes) -> None:
        self.active_tasks.discard(url)
        cbs = self._callbacks.pop(url, [])
        if not raw_bytes or not cbs:
            return

        base_pix = QPixmap()
        if not base_pix.loadFromData(raw_bytes) or base_pix.isNull():
            return

        for callback, max_size in cbs:
            try:
                if max_size:
                    cache_key = f"{url}_{max_size}"
                    if cache_key not in self.memory_cache:
                        self.memory_cache[cache_key] = base_pix.scaled(
                            max_size[0],
                            max_size[1],
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    pix = self.memory_cache[cache_key]
                else:
                    pix = base_pix

                callback(pix)
            except Exception:
                pass

    @Slot(str)
    def _on_failed(self, url: str) -> None:
        self.active_tasks.discard(url)
        self._callbacks.pop(url, None)

    def get_poster_placeholder(self, width: int = 150, height: int = 225) -> QPixmap:
        """Gera um card placeholder elegante para filmes e séries enquanto o poster carrega."""
        key = f"poster_{width}x{height}"
        if key in self._placeholder_cache:
            return self._placeholder_cache[key]

        pix = QPixmap(width, height)
        pix.fill(QColor("#121824"))
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Borda sutil
        painter.setPen(QColor("#1e293b"))
        painter.drawRoundedRect(1, 1, width - 2, height - 2, 8, 8)

        # Ícone central
        painter.setPen(QColor("#475569"))
        font = QFont("Segoe UI Emoji, Segoe UI", 32)
        painter.setFont(font)
        painter.drawText(0, 0, width, height, Qt.AlignmentFlag.AlignCenter, "🎬")
        painter.end()

        self._placeholder_cache[key] = pix
        return pix

    def get_logo_placeholder(self, width: int = 42, height: int = 28) -> QPixmap:
        """Gera um placeholder elegante para logos de canais."""
        key = f"logo_{width}x{height}"
        if key in self._placeholder_cache:
            return self._placeholder_cache[key]

        pix = QPixmap(width, height)
        pix.fill(QColor("#1e293b"))
        painter = QPainter(pix)
        painter.setPen(QColor("#38bdf8"))
        font = QFont("Segoe UI Emoji, Segoe UI", 12)
        painter.setFont(font)
        painter.drawText(0, 0, width, height, Qt.AlignmentFlag.AlignCenter, "📺")
        painter.end()

        self._placeholder_cache[key] = pix
        return pix
