from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from PySide6.QtWidgets import QApplication, QDialog
except ImportError:
    QApplication = None
    QDialog = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from catalog_loader import CatalogLoader, CatalogLoadStatus
from player_core import Channel
from source_core import SourceProfile
from ui.dialogs.reauthentication_dialog import ReauthenticationDialog


class ReauthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = None

    def test_xtream_without_password_and_valid_cache_does_not_prompt(self):
        profile = SourceProfile("Meu Xtream", "xtream", "http://server.com", username="user1", password=None)
        cache_data = {
            "timestamp": 9999999999.0,
            "channels": [{"name": "Canal 1", "url": "http://server.com/live/user1/pass/1.ts", "group": "Geral"}],
            "movie_categories": {},
            "series_categories": {},
            "vod_movies": [],
            "vod_series": [],
        }

        with patch("catalog_loader.load_catalog_cache", return_value=cache_data):
            result = CatalogLoader().load(profile, force_refresh=False)
            self.assertEqual(result.status, CatalogLoadStatus.SUCCESS)
            self.assertTrue(result.from_cache)
            self.assertEqual(len(result.channels), 1)

    def test_xtream_without_password_and_forced_refresh_returns_auth_required(self):
        profile = SourceProfile("Meu Xtream", "xtream", "http://server.com", username="user1", password=None)
        result = CatalogLoader().load(profile, force_refresh=True)
        self.assertEqual(result.status, CatalogLoadStatus.AUTH_REQUIRED)
        self.assertIn("Senha necessária", result.error_message)

    def test_reauthentication_dialog_empty_password_not_accepted(self):
        if QApplication is None:
            self.skipTest("PySide6 não disponível")
        dlg = ReauthenticationDialog("Perfil Teste")
        dlg.inp_pass.setText("   ")
        dlg._on_confirm()
        self.assertIsNone(dlg.password)

    def test_reauthentication_dialog_valid_password_accepted(self):
        if QApplication is None:
            self.skipTest("PySide6 não disponível")
        dlg = ReauthenticationDialog("Perfil Teste")
        dlg.inp_pass.setText("senha_secreta_123")
        with patch.object(dlg, "accept") as mock_accept:
            dlg._on_confirm()
            self.assertEqual(dlg.password, "senha_secreta_123")
            mock_accept.assert_called_once()

    def test_password_injection_only_in_memory_and_not_in_to_dict(self):
        profile = SourceProfile("Meu Xtream", "xtream", "http://server.com", username="user1", password=None)
        # Injeta senha em memória
        profile.password = "senha_temporaria"
        self.assertEqual(profile.password, "senha_temporaria")

        # Serializa para salvar em JSON
        serialized = profile.to_dict()
        self.assertNotIn("password", serialized)
        self.assertTrue(serialized["has_password"])


if __name__ == "__main__":
    unittest.main()
