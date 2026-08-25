from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QListWidgetItem, QTableWidgetItem
except ImportError:
    QApplication = None
    Qt = None
    QListWidgetItem = None
    QTableWidgetItem = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from catchup_core import CatchupBuilder
from epg_core import EpgProgram, EpgStore
from player_core import Channel
from url_security import redact_url


class EpgCatchupIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = None

    def test_catchup_url_generation_xtream_format(self) -> None:
        channel = Channel(
            name="Telecine Premium HD",
            url="http://server.test:8080/live/user123/pass456/1001.ts",
            group="Filmes",
        )
        past_time = datetime(2026, 8, 21, 14, 0, 0)
        catchup_url = CatchupBuilder.build_catchup_url(channel.url, past_time, duration_secs=7200)

        self.assertIn("/timeshift/user123/pass456/120/2026-08-21:14-00/1001.ts", catchup_url)
        self.assertTrue(catchup_url.startswith("http://server.test:8080"))

        # Confirma que a URL gerada é devidamente sanitizada por redact_url
        redacted = redact_url(catchup_url)
        self.assertNotIn("user123", redacted or "")
        self.assertNotIn("pass456", redacted or "")
        self.assertIn("/timeshift/REDACTED/REDACTED/120/2026-08-21:14-00/1001.ts", redacted or "")

    def test_catchup_url_generation_custom_template(self) -> None:
        channel = Channel(
            name="Canal Custom",
            url="http://server.test:8080/stream.m3u8",
            group="Geral",
        )
        past_time = datetime(2026, 8, 21, 10, 0, 0)
        template = "?utc={utc}&lutc={lutc}&duration={duration}"
        catchup_url = CatchupBuilder.build_catchup_url(
            channel.url, past_time, duration_secs=3600, catchup_source=template
        )
        self.assertIn("utc=", catchup_url)
        self.assertIn("duration=3600", catchup_url)

    def test_epg_table_sync_and_catchup_dispatch(self) -> None:
        from iptv_player import ProPlayerWindow

        with patch.object(ProPlayerWindow, "_load_cached_profiles"):
            window = ProPlayerWindow()
            channel = Channel(
                name="Globo SP HD",
                url="http://server.test:8080/live/user/pass/200.ts",
                group="Abertos",
            )
            window.channels = [channel]

            # Popula programa no EpgStore
            prog_start = datetime.now() - timedelta(hours=3)
            prog_stop = datetime.now() - timedelta(hours=2)
            program = EpgProgram(
                channel_id="Globo SP HD",
                title="Jornal da Tarde",
                start=prog_start,
                stop=prog_stop,
                description="Edição vespertina de notícias",
            )
            window.epg_store.programs["Globo SP HD"] = [program]

            # Executa sync de dados na tabela EPG
            window._sync_epg_data()
            self.assertGreaterEqual(window.epg_table.rowCount(), 1)

            item_title = window.epg_table.item(0, 2)
            self.assertIsNotNone(item_title)
            self.assertEqual(item_title.text(), "Jornal da Tarde")

            # Mock do playback_controller para verificar despacho
            window.playback_controller.play_url = MagicMock()

            # Dispara clique no programa passado
            window._on_epg_item_clicked(item_title)

            # Verifica se play_url foi chamado com a URL de catch-up
            window.playback_controller.play_url.assert_called_once()
            called_args = window.playback_controller.play_url.call_args[0]
            called_url = called_args[1]
            self.assertIn("/timeshift/user/pass/", called_url)

    def test_smart_epg_matching_with_decorated_iptv_channel_name(self) -> None:
        """Valida que nomes como 'TV SBT RIO FHD¹ (SBT)' casam com o EPG 'SBT RIO HD'."""
        store = EpgStore()
        xml_sample = """<?xml version="1.0" encoding="utf-8"?>
        <tv>
            <channel id="sbt.rio.br"><display-name>SBT RIO HD</display-name></channel>
            <programme start="20260822120000" stop="20260822130000" channel="sbt.rio.br">
                <title>SBT Rio Notícias</title>
                <desc>Jornal local do Rio de Janeiro</desc>
            </programme>
        </tv>""".encode("utf-8")
        store.load_xmltv(xml_sample)

        # Canal com decorações de IPTV
        channel = Channel(
            name="TV SBT RIO FHD¹ (SBT)",
            url="http://server.test:8080/live/user/pass/101.ts",
            group="Abertos",
        )

        now_target = datetime(2026, 8, 22, 12, 30, 0)
        prog = store.get_current_program(channel, when=now_target)
        self.assertIsNotNone(prog)
        assert prog is not None
        self.assertEqual(prog.title, "SBT Rio Notícias")
        self.assertEqual(prog.description, "Jornal local do Rio de Janeiro")

    def test_epg_matching_with_explicit_epg_id_and_tvg_name(self) -> None:
        """Valida que epg_id e tvg_name têm prioridade imediata de resolução."""
        store = EpgStore()
        xml_sample = b"""<?xml version="1.0" encoding="utf-8"?>
        <tv>
            <channel id="globo.sp"><display-name>Rede Globo SP</display-name></channel>
            <programme start="20260822140000" stop="20260822160000" channel="globo.sp">
                <title>Futebol ao Vivo</title>
            </programme>
        </tv>"""
        store.load_xmltv(xml_sample)

        channel = Channel(
            name="Canal 502",
            url="http://server.test:8080/live/user/pass/502.ts",
            group="Esportes",
            epg_id="globo.sp",
            tvg_name="Rede Globo SP",
        )

        now_target = datetime(2026, 8, 22, 15, 0, 0)
        prog = store.get_current_program(channel, when=now_target)
        self.assertIsNotNone(prog)
        assert prog is not None
        self.assertEqual(prog.title, "Futebol ao Vivo")

    @unittest.skipIf(QApplication is None or QListWidgetItem is None, "PySide6 não disponível")
    def test_quick_epg_timeout_clears_stuck_sync_state(self) -> None:
        from iptv_player import ProPlayerWindow

        with patch.object(ProPlayerWindow, "_load_cached_profiles"):
            window = ProPlayerWindow()
            channel = Channel(
                name="TV ESPN HD+ (ESPN)",
                url="http://server.test:8080/live/user/pass/321.ts",
                group="Esportes",
            )
            item = QListWidgetItem(channel.name)
            item.setData(Qt.ItemDataRole.UserRole, channel)
            window.channel_list.addItem(item)
            window.channel_list.setCurrentItem(item)
            window._active_epg_fetch_streams.add("321")
            window.lbl_epg_now.setText("Agora: Sincronizando programação...")
            window.lbl_epg_desc.setText("Consultando guia de programação em tempo real...")

            window._timeout_quick_epg_sync_state("321")

            self.assertEqual(window.lbl_epg_now.text(), "Agora: Programação ao vivo")
            self.assertEqual(window.lbl_epg_desc.text(), "EPG não disponível para este canal.")
            self.assertNotIn("321", window._active_epg_fetch_streams)


if __name__ == "__main__":
    unittest.main()
