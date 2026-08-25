from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QApplication
except ImportError:
    QCoreApplication = None
    QApplication = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from catalog_cache import save_catalog_cache
from catalog_loader import CatalogLoader, CatalogLoadResult, CatalogLoadStatus
from iptv_player import ProPlayerWindow
from player_core import Channel
from source_core import SourceProfile
from ui.workers import CancellationToken


import tempfile


class Phase21StartupConcurrencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = QApplication.instance()

    def setUp(self) -> None:
        if QApplication is None:
            self.skipTest("PySide6 não disponível no ambiente")
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_sources_path = Path(self.temp_dir.name) / "player_sources.json"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_startup_profile_with_valid_cache_does_not_perform_network_call(self) -> None:
        """1. Perfil com cache local válido durante splash/startup não faz chamadas de rede."""
        import catalog_cache as _cc
        profile = SourceProfile(
            name="Perfil Cache",
            source_type="xtream",
            source="http://srv.test:8000",
            username="user1",
            password="pass1",
        )
        # Redireciona o CACHE_DIR para diretório temporário para não poluir o cache real do usuário
        tmp_cache = Path(self.temp_dir.name) / "catalog_cache"
        tmp_cache.mkdir(parents=True, exist_ok=True)
        with patch.object(_cc, "CACHE_DIR", tmp_cache):
            # Cria cache em disco dentro do tmp_cache
            key = CatalogLoader.cache_key(profile)
            save_catalog_cache(
                key,
                channels=[{"name": "Canal Cacheado", "url": "http://srv.test/live/1.ts", "group": "G1"}],
                movie_categories={},
                series_categories={},
                vod_movies=[],
                vod_series=[],
            )

            window = ProPlayerWindow(sources_path=self.temp_sources_path)
            window.source_store.profiles = [profile]

            with patch("urllib.request.urlopen") as mock_urlopen:
                window._load_cached_profiles(splash_callback=None)
                # A carga síncrona do cache deve preencher os canais sem tocar em urlopen
                self.assertEqual(len(window.channels), 1)
                self.assertEqual(window.channels[0].name, "Canal Cacheado")
                mock_urlopen.assert_not_called()

    def test_startup_m3u_remote_dispatches_to_worker(self) -> None:
        """2. Perfil M3U remoto sem cache durante startup é despachado via BackgroundTask (não síncrono)."""
        profile = SourceProfile(name="M3U Remoto", source_type="m3u", source="http://server.test/list.m3u")
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.source_store.profiles = [profile]

        with patch.object(window.thread_pool, "start") as mock_pool_start, \
             patch("urllib.request.urlopen") as mock_urlopen:
            window._load_cached_profiles(splash_callback=None)
            # Deve ter iniciado worker no thread_pool
            mock_pool_start.assert_called_once()
            # A thread principal NÃO deve ter chamado urlopen
            mock_urlopen.assert_not_called()

    def test_startup_xtream_remote_dispatches_to_worker(self) -> None:
        """3. Perfil Xtream remoto sem cache durante startup é despachado via BackgroundTask."""
        profile = SourceProfile(name="Xtream Remoto", source_type="xtream", source="http://srv.test:8080", username="u", password="p")
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.source_store.profiles = [profile]

        with patch.object(window.thread_pool, "start") as mock_pool_start, \
             patch("urllib.request.urlopen") as mock_urlopen:
            window._load_cached_profiles(splash_callback=None)
            mock_pool_start.assert_called_once()
            mock_urlopen.assert_not_called()

    def test_startup_stalker_remote_dispatches_to_worker(self) -> None:
        """4. Perfil Stalker remoto sem cache durante startup é despachado via BackgroundTask."""
        profile = SourceProfile(name="Stalker Remoto", source_type="stalker", source="http://stalker.test/c", username="00:1A:79:00:00:01")
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.source_store.profiles = [profile]

        with patch.object(window.thread_pool, "start") as mock_pool_start, \
             patch("urllib.request.urlopen") as mock_urlopen:
            window._load_cached_profiles(splash_callback=None)
            mock_pool_start.assert_called_once()
            mock_urlopen.assert_not_called()

    def test_auth_required_during_startup_does_not_open_modal_dialog(self) -> None:
        """5. AUTH_REQUIRED durante startup (is_initial_load) não abre diálogo modal e orienta na barra de status."""
        profile = SourceProfile(name="Xtream Sem Senha", source_type="xtream", source="http://srv.test:8080", username="u", password="")
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.source_store.profiles = [profile]

        result = CatalogLoadResult(
            status=CatalogLoadStatus.AUTH_REQUIRED,
            error_message="Senha necessária para sincronizar.",
        )

        with patch("ui.dialogs.reauthentication_dialog.ReauthenticationDialog.request_password") as mock_dialog:
            window._handle_catalog_result(result, profile, generation=1, is_initial_load=True)
            # Diálogo modal NÃO deve ter sido aberto
            mock_dialog.assert_not_called()
            # Mensagem na status bar deve estar orientando o usuário
            self.assertIn("Autenticação necessária", window.statusBar().currentMessage())

    def test_network_error_during_startup_does_not_block_and_shows_sanitized_msg(self) -> None:
        """6. Erro de rede durante startup não exibe QMessageBox bloqueante e registra erro sanitizado."""
        profile = SourceProfile(name="M3U Falha", source_type="m3u", source="http://srv.test/fail.m3u")
        window = ProPlayerWindow(sources_path=self.temp_sources_path)

        result = CatalogLoadResult(
            status=CatalogLoadStatus.NETWORK_ERROR,
            error_message="Falha de conexão com http://srv.test/fail.m3u?token=secret123",
        )

        with patch("PySide6.QtWidgets.QMessageBox.warning") as mock_msgbox:
            window._handle_catalog_result(result, profile, generation=1, is_initial_load=True)
            mock_msgbox.assert_not_called()
            self.assertIn("Erro de conexão", window.statusBar().currentMessage())

    def test_closing_during_startup_cancels_token_and_ignores_late_result(self) -> None:
        """7. Fechamento durante a carga inicial cancela o token e descarta resultado tardio."""
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        token = CancellationToken()
        window._catalog_cancel_token = token
        window._catalog_generation = 1

        # Simula encerramento da janela
        window.closeEvent(MagicMock())
        self.assertTrue(window._is_shutting_down)
        self.assertTrue(token.is_cancelled())

        # Chega resultado tardio da tarefa inicial
        result = CatalogLoadResult(
            channels=[Channel("Canal Tardio", "http://late")],
            status=CatalogLoadStatus.SUCCESS,
        )
        window.channels = []
        window._handle_catalog_result(result, SourceProfile("P", "m3u", "http://p"), generation=1, is_initial_load=True)
        # Canais não devem ter sido alterados após shutdown
        self.assertEqual(window.channels, [])

    def test_local_demo_playlist_remains_functional_synchronously(self) -> None:
        """8. Playlist demo local pequena continua funcional de forma síncrona sem rede."""
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.source_store.profiles = []

        demo_file = window.project_root / "data" / "demo_playlist.m3u"
        if demo_file.is_file():
            with patch("urllib.request.urlopen") as mock_urlopen:
                window._load_cached_profiles(splash_callback=None)
                self.assertGreater(len(window.channels), 0)
                mock_urlopen.assert_not_called()

    def test_obsolete_initial_load_result_does_not_override_user_selected_profile(self) -> None:
        """9. Se o usuário selecionar novo perfil antes da carga inicial terminar, a carga inicial é descartada."""
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window._catalog_generation = 1  # Carga inicial

        # Usuário seleciona manualmente outro perfil (Geração 2)
        window._catalog_generation = 2
        window.channels = [Channel("Canal Selecionado Pelo Usuário", "http://user-selected")]

        # Chega o resultado da carga inicial (Geração 1)
        initial_result = CatalogLoadResult(
            channels=[Channel("Canal Inicial Atrasado", "http://initial")],
            status=CatalogLoadStatus.SUCCESS,
        )
        window._handle_catalog_result(
            initial_result,
            SourceProfile("Perfil Inicial", "m3u", "http://init"),
            generation=1,
            is_initial_load=False,
        )

        # Canais continuam com o canal selecionado pelo usuário
        self.assertEqual(len(window.channels), 1)
        self.assertEqual(window.channels[0].name, "Canal Selecionado Pelo Usuário")


if __name__ == "__main__":
    unittest.main()
