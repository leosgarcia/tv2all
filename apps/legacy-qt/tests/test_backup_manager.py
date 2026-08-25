from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from backup_manager import BackupManager
from source_core import SourceProfile
from source_store import SourceStore


class BackupManagerTests(unittest.TestCase):
    def test_export_backup_generates_valid_json_structure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store_file = Path(directory) / "sources.json"
            backup_file = Path(directory) / "backup_export.json"

            store = SourceStore(store_file)
            store.add(SourceProfile("Minha Lista", "xtream", "http://server.test", "user1", "pass1"))
            store.toggle_favorite("http://server.test/live/user1/pass1/100.ts")
            store.set_parental_pin("1234")

            success = BackupManager.export_backup(store_file, backup_file)
            self.assertTrue(success)
            self.assertTrue(backup_file.exists())

            payload = json.loads(backup_file.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("version"), "1.0")
            self.assertEqual(payload.get("app"), "IPTVPlayerPro")
            self.assertIn("data", payload)

            data = payload["data"]
            self.assertEqual(len(data["profiles"]), 1)
            self.assertEqual(data["profiles"][0]["name"], "Minha Lista")
            self.assertEqual(data["profiles"][0]["source_type"], "xtream")
            self.assertTrue(data["profiles"][0]["has_password"])
            self.assertIn("parental_pin_hash", data["settings"])

    def test_export_backup_does_not_contain_plaintext_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store_file = Path(directory) / "sources.json"
            backup_file = Path(directory) / "backup_export.json"

            store = SourceStore(store_file)
            store.add(SourceProfile("Minha Lista", "xtream", "http://server.test", "user1", "supersecretpass"))
            store.toggle_favorite("http://server.test/live/user1/supersecretpass/100.ts")
            store.set_parental_pin("9876")

            BackupManager.export_backup(store_file, backup_file)
            raw_content = backup_file.read_text(encoding="utf-8")

            self.assertNotIn("supersecretpass", raw_content)
            self.assertNotIn("9876", raw_content)
            self.assertIn("password=REDACTED", raw_content.replace("/REDACTED/REDACTED/", "password=REDACTED"))

    def test_export_backup_nonexistent_store_returns_false(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store_file = Path(directory) / "nao_existe.json"
            backup_file = Path(directory) / "backup.json"
            success = BackupManager.export_backup(store_file, backup_file)
            self.assertFalse(success)
            self.assertFalse(backup_file.exists())

    def test_import_backup_restores_valid_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup_file = Path(directory) / "backup_to_import.json"
            store_file = Path(directory) / "restored_sources.json"

            backup_data = {
                "version": "1.0",
                "app": "IPTVPlayerPro",
                "data": {
                    "profiles": [
                        {
                            "name": "Lista Restaurada",
                            "source_type": "m3u",
                            "source": "http://playlist.test/ch.m3u",
                            "enabled": True,
                        }
                    ],
                    "favorites": ["http://playlist.test/live/1.ts"],
                    "settings": {
                        "dns_mode": "google",
                        "dns_servers": ["8.8.8.8"],
                    },
                },
            }
            backup_file.write_text(json.dumps(backup_data), encoding="utf-8")

            success = BackupManager.import_backup(backup_file, store_file)
            self.assertTrue(success)
            self.assertTrue(store_file.exists())

            store = SourceStore(store_file)
            self.assertEqual(len(store.profiles), 1)
            self.assertEqual(store.profiles[0].name, "Lista Restaurada")
            self.assertEqual(store.settings.get("dns_mode"), "google")

    def test_import_backup_malformed_json_returns_false(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup_file = Path(directory) / "corrompido.json"
            store_file = Path(directory) / "sources.json"
            backup_file.write_text("NÃO É JSON {{{", encoding="utf-8")

            success = BackupManager.import_backup(backup_file, store_file)
            self.assertFalse(success)
            self.assertFalse(store_file.exists())

    def test_import_backup_invalid_data_payload_returns_false(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup_file = Path(directory) / "invalid_payload.json"
            store_file = Path(directory) / "sources.json"
            backup_file.write_text(json.dumps({"version": "1.0", "data": "STRING_INVALIDA"}), encoding="utf-8")

            success = BackupManager.import_backup(backup_file, store_file)
            self.assertFalse(success)
            self.assertFalse(store_file.exists())

    def test_import_backup_nonexistent_file_returns_false(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup_file = Path(directory) / "nao_existe.json"
            store_file = Path(directory) / "sources.json"
            success = BackupManager.import_backup(backup_file, store_file)
            self.assertFalse(success)


if __name__ == "__main__":
    unittest.main()
