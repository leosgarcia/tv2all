import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app_paths import (
    get_app_resource_dir,
    get_asset_path,
    get_backups_dir,
    get_catalog_cache_dir,
    get_checker_lock_path,
    get_checker_state_path,
    get_image_cache_dir,
    get_reports_dir,
    get_runtime_dir,
    get_sources_file_path,
    get_user_data_dir,
    migrate_legacy_data,
)


class AppPathsTests(unittest.TestCase):
    def test_localappdata_resolution(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": "C:\\Users\\FakeUser\\AppData\\Local", "APPDATA": "C:\\Users\\FakeUser\\AppData\\Roaming"}):
            path = get_user_data_dir()
            self.assertEqual(path, Path("C:/Users/FakeUser/AppData/Local/TV2All"))

    def test_appdata_fallback_when_no_localappdata(self):
        with patch.dict(os.environ, {"APPDATA": "C:\\Users\\FakeUser\\AppData\\Roaming"}, clear=True):
            path = get_user_data_dir()
            self.assertEqual(path, Path("C:/Users/FakeUser/AppData/Roaming/TV2All"))

    def test_home_fallback_when_no_windows_env(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("pathlib.Path.home", return_value=Path("/home/fakeuser")):
                path = get_user_data_dir()
                self.assertEqual(path, Path("/home/fakeuser/.tv2all"))

    def test_resource_and_user_data_separation(self):
        res_dir = get_app_resource_dir()
        user_dir = get_user_data_dir()
        self.assertNotEqual(res_dir, user_dir)
        self.assertTrue(str(get_runtime_dir()).startswith(str(res_dir)))
        self.assertTrue(str(get_asset_path("test.jpg")).startswith(str(res_dir)))
        self.assertTrue(str(get_sources_file_path()).startswith(str(user_dir)))
        self.assertTrue(str(get_catalog_cache_dir()).startswith(str(user_dir)))
        self.assertTrue(str(get_image_cache_dir()).startswith(str(user_dir)))
        self.assertTrue(str(get_checker_state_path()).startswith(str(user_dir)))
        self.assertTrue(str(get_checker_lock_path()).startswith(str(user_dir)))
        self.assertTrue(str(get_reports_dir()).startswith(str(user_dir)))
        self.assertTrue(str(get_backups_dir()).startswith(str(user_dir)))

    def test_migrate_legacy_data_is_idempotent_and_non_destructive(self):
        with tempfile.TemporaryDirectory() as temp_src, tempfile.TemporaryDirectory() as temp_dst:
            src_root = Path(temp_src)
            dst_root = Path(temp_dst)

            # Prepara arquivos legados
            legacy_data = src_root / "data"
            legacy_data.mkdir(parents=True)
            (legacy_data / "player_sources.json").write_text('{"profiles": [{"name": "P1"}]}', encoding="utf-8")
            (legacy_data / "iptv_host_state.json").write_text('{"host": {}}', encoding="utf-8")
            
            legacy_cat = legacy_data / "cache" / "catalogs"
            legacy_cat.mkdir(parents=True)
            (legacy_cat / "cat1.json").write_text('{"channels": []}', encoding="utf-8")

            legacy_img = legacy_data / "cache" / "images"
            legacy_img.mkdir(parents=True)
            (legacy_img / "img1.jpg").write_bytes(b"dummy image")

            # Executa primeira migração
            migrate_legacy_data(legacy_root=src_root, target_data_dir=dst_root)

            # Verifica se os arquivos foram copiados
            self.assertTrue((dst_root / "player_sources.json").exists())
            self.assertTrue((dst_root / "iptv_host_state.json").exists())
            self.assertTrue((dst_root / "cache" / "catalogs" / "cat1.json").exists())
            self.assertTrue((dst_root / "cache" / "images" / "img1.jpg").exists())

            # Verifica que os arquivos de origem NÃO foram apagados
            self.assertTrue((legacy_data / "player_sources.json").exists())
            self.assertTrue((legacy_cat / "cat1.json").exists())

            # Modifica destino para testar que não sobrescreve
            (dst_root / "player_sources.json").write_text('{"profiles": [{"name": "MODIFICADO"}]}', encoding="utf-8")

            # Executa segunda migração (idempotente)
            migrate_legacy_data(legacy_root=src_root, target_data_dir=dst_root)
            self.assertEqual((dst_root / "player_sources.json").read_text(encoding="utf-8"), '{"profiles": [{"name": "MODIFICADO"}]}')


if __name__ == "__main__":
    unittest.main()
