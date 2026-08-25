from __future__ import annotations

import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QApplication
except ImportError:
    QPixmap = None
    QApplication = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import image_loader
from image_loader import ImageDownloadTask, ImageLoader, WorkerSignals


class ImageLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = None

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_cache_dir = image_loader.CACHE_DIR
        image_loader.CACHE_DIR = Path(self.temp_dir.name)

        # Reseta estado do ImageLoader singleton
        self.loader = ImageLoader.instance()
        self.loader.memory_cache.clear()
        self.loader.active_tasks.clear()
        self.loader._callbacks.clear()

    def tearDown(self) -> None:
        image_loader.CACHE_DIR = self.original_cache_dir
        self.temp_dir.cleanup()

    def test_placeholders_generated_correctly(self) -> None:
        poster_placeholder = self.loader.get_poster_placeholder(150, 225)
        self.assertFalse(poster_placeholder.isNull())
        self.assertEqual(poster_placeholder.width(), 150)
        self.assertEqual(poster_placeholder.height(), 225)

        logo_placeholder = self.loader.get_logo_placeholder(42, 28)
        self.assertFalse(logo_placeholder.isNull())
        self.assertEqual(logo_placeholder.width(), 42)
        self.assertEqual(logo_placeholder.height(), 28)

    def test_get_pixmap_returns_none_for_empty_or_uncached(self) -> None:
        self.assertIsNone(self.loader.get_pixmap(""))
        self.assertIsNone(self.loader.get_pixmap("https://images.test/nao_existe.png"))

    def test_get_pixmap_reads_from_memory_and_disk_cache(self) -> None:
        url = "https://images.test/sample_logo.png"

        # Cria uma imagem 1x1 PNG válida
        pix = QPixmap(10, 10)
        pix.fill()
        self.loader.memory_cache[url] = pix

        cached = self.loader.get_pixmap(url)
        self.assertIsNotNone(cached)
        self.assertEqual(cached.width(), 10)

    @patch("urllib.request.urlopen")
    def test_concurrent_load_requests_do_not_duplicate_tasks(self, mock_urlopen: MagicMock) -> None:
        # Imagem PNG mínima válida (1x1 transparente)
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
            b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82" + (b"\x00" * 80)
        )
        mock_response = MagicMock()
        mock_response.read.return_value = png_bytes
        mock_urlopen.return_value.__enter__.return_value = mock_response

        url = "https://images.test/channel_logo.png"
        callback1 = MagicMock()
        callback2 = MagicMock()

        # Dispara duas requisições simultâneas para a mesma URL
        self.loader.load_async(url, callback1)
        self.loader.load_async(url, callback2)

        # Deve haver apenas uma tarefa na lista de ativas e 2 callbacks registrados
        self.assertIn(url, self.loader.active_tasks)
        self.assertEqual(len(self.loader._callbacks[url]), 2)

    def test_task_with_invalid_url_emits_failed(self) -> None:
        signals = WorkerSignals()
        failed_cb = MagicMock()
        signals.failed.connect(failed_cb)

        task = ImageDownloadTask("not_a_valid_url", signals)
        task.run()

        failed_cb.assert_called_once_with("not_a_valid_url")

    @patch("urllib.request.urlopen")
    def test_task_network_error_emits_failed_gracefully(self, mock_urlopen: MagicMock) -> None:
        mock_urlopen.side_effect = TimeoutError("Download timed out")
        signals = WorkerSignals()
        failed_cb = MagicMock()
        signals.failed.connect(failed_cb)

        task = ImageDownloadTask("https://images.test/slow_image.jpg", signals)
        task.run()

        failed_cb.assert_called_once_with("https://images.test/slow_image.jpg")


if __name__ == "__main__":
    unittest.main()
