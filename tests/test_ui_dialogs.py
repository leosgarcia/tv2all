import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class UiDialogSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_iptv_player_imports_with_extracted_ui_modules(self):
        import iptv_player  # noqa: F401

    def test_disclaimer_dialog_instantiates(self):
        from ui.dialogs.disclaimer_dialog import DisclaimerDialog

        dialog = DisclaimerDialog()
        self.assertEqual(dialog.windowTitle(), "TV2All — Aviso Legal")
        dialog.close()

    def test_series_detail_dialog_instantiates(self):
        from ui.dialogs.series_detail_dialog import SeriesDetailDialog
        from vod_core import VodItem

        dialog = SeriesDetailDialog(VodItem(stream_id="1", name="Serie", stream_type="series"), None, lambda *_: None)
        self.assertIn("Serie", dialog.windowTitle())
        dialog.close()

    def test_splash_instantiates(self):
        from ui.splash import ModernSplashScreen

        splash = ModernSplashScreen()
        splash.set_progress(10, "Teste")
        self.assertEqual(splash.progress_bar.value(), 10)
        splash.close()


if __name__ == "__main__":
    unittest.main()
