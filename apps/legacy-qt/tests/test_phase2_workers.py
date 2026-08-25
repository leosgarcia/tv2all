from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from PySide6.QtCore import QCoreApplication, QEventLoop, QThreadPool
    from PySide6.QtWidgets import QApplication
except ImportError:
    QCoreApplication = None
    QApplication = None
    QThreadPool = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from catalog_loader import CatalogLoader, CatalogLoadResult, CatalogLoadStatus
from epg_core import EpgChannel, EpgProgram, EpgStore, fetch_and_parse_epg
from iptv_player import ProPlayerWindow
from player_core import Channel
from source_core import SourceProfile
from ui.dialogs.series_detail_dialog import SeriesDetailDialog
from ui.workers import BackgroundTask, CancellationToken
from vod_core import VodItem


import tempfile


class Phase2WorkersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = QApplication.instance()

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_sources_path = Path(self.temp_dir.name) / "player_sources.json"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_worker_success_execution(self) -> None:
        def _dummy_work(val: int) -> int:
            return val * 2

        token = CancellationToken()
        task = BackgroundTask(_dummy_work, 21, generation=5, cancel_token=token)
        results = []
        task.signals.succeeded.connect(lambda res, gen: results.append((res, gen)))
        task.run()

        self.assertEqual(results, [(42, 5)])

    def test_worker_failed_execution_sanitizes_error(self) -> None:
        def _failing_work() -> None:
            raise ValueError("Erro com senha: http://server.com/live/user/supersecret/1.ts")

        token = CancellationToken()
        task = BackgroundTask(_failing_work, generation=7, cancel_token=token)
        errors = []
        task.signals.failed.connect(lambda err, gen: errors.append((err, gen)))
        task.run()

        self.assertEqual(len(errors), 1)
        err_msg, gen = errors[0]
        self.assertEqual(gen, 7)
        self.assertNotIn("supersecret", err_msg)
        self.assertIn("REDACTED", err_msg)

    def test_worker_cancelled_before_run(self) -> None:
        def _dummy_work() -> str:
            return "ok"

        token = CancellationToken()
        token.cancel()
        task = BackgroundTask(_dummy_work, generation=10, cancel_token=token)
        cancelled_gens = []
        succeeded = []
        task.signals.cancelled.connect(lambda gen: cancelled_gens.append(gen))
        task.signals.succeeded.connect(lambda res, gen: succeeded.append(res))
        task.run()

        self.assertEqual(cancelled_gens, [10])
        self.assertEqual(succeeded, [])

    def test_worker_progress_emission(self) -> None:
        def _progress_work(progress_callback=None, cancel_token=None) -> str:
            if progress_callback:
                progress_callback(50, "Processando item http://server.com/get.php?password=123")
            return "done"

        token = CancellationToken()
        task = BackgroundTask(_progress_work, generation=3, cancel_token=token, progress_callback_enabled=True)
        progress_events = []
        task.signals.progress.connect(lambda pct, msg, gen: progress_events.append((pct, msg, gen)))
        task.run()

        self.assertEqual(len(progress_events), 1)
        pct, msg, gen = progress_events[0]
        self.assertEqual(pct, 50)
        self.assertEqual(gen, 3)
        self.assertNotIn("123", msg)
        self.assertIn("REDACTED", msg)

    def test_generation_protection_ignores_obsolete_results(self) -> None:
        if QApplication is None:
            self.skipTest("PySide6 não disponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window._is_shutting_down = False
        window._catalog_generation = 2  # Geração ativa é 2

        # Chega resultado da geração 1 (obsoleta)
        obsolete_result = CatalogLoadResult(
            channels=[Channel("Canal Antigo", "http://old")],
            status=CatalogLoadStatus.SUCCESS,
        )
        old_channels = list(window.channels)
        window._handle_catalog_result(obsolete_result, SourceProfile("Old", "m3u", "http://old"), generation=1)

        # UI não deve ser alterada pelo resultado obsoleto
        self.assertEqual(window.channels, old_channels)

        # Chega resultado da geração atual 2
        fresh_result = CatalogLoadResult(
            channels=[Channel("Canal Novo", "http://new")],
            status=CatalogLoadStatus.SUCCESS,
        )
        window._handle_catalog_result(fresh_result, SourceProfile("New", "m3u", "http://new"), generation=2)
        self.assertEqual(len(window.channels), 1)
        self.assertEqual(window.channels[0].name, "Canal Novo")

    def test_epg_cancelled_does_not_modify_store(self) -> None:
        token = CancellationToken()
        token.cancel()

        with patch("urllib.request.urlopen") as mock_url:
            channels, programs = fetch_and_parse_epg("http://epg.test/xmltv.xml", cancel_token=token)
            self.assertEqual(channels, [])
            self.assertEqual(programs, [])
            mock_url.assert_not_called()

    def test_series_dialog_closed_before_response_ignores_callback(self) -> None:
        if QApplication is None:
            self.skipTest("PySide6 não disponível")

        series = VodItem(stream_id="10", name="Série Teste", stream_type="series")
        profile = SourceProfile("Xtream", "xtream", "http://srv", "user", "pass")
        dialog = SeriesDetailDialog(series, profile, lambda *_: None)

        # Simula fechamento do diálogo antes da chegada do worker
        dialog.reject()
        self.assertTrue(dialog._is_closed)
        self.assertTrue(dialog.cancel_token.is_cancelled())

        # Dispara callback com dados simulados
        dialog._on_episodes_loaded({"episodes": {"1": [{"id": 100, "title": "Ep 1"}]}}, generation=0)
        # Combo não deve ter sido preenchido
        self.assertEqual(dialog.season_combo.count(), 0)

    def test_close_event_orderly_and_idempotent(self) -> None:
        if QApplication is None:
            self.skipTest("PySide6 não disponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        mock_event = MagicMock()

        # Configura tokens ativos
        token_cat = CancellationToken()
        token_epg = CancellationToken()
        window._catalog_cancel_token = token_cat
        window._epg_cancel_token = token_epg

        # Dispara primeiro closeEvent
        window.closeEvent(mock_event)
        self.assertTrue(window._is_shutting_down)
        self.assertTrue(token_cat.is_cancelled())
        self.assertTrue(token_epg.is_cancelled())
        mock_event.accept.assert_called_once()

        # Dispara segundo closeEvent (idempotência)
        mock_event_2 = MagicMock()
        window.closeEvent(mock_event_2)
        mock_event_2.accept.assert_called_once()


if __name__ == "__main__":
    unittest.main()
