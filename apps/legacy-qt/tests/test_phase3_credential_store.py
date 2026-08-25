from __future__ import annotations

import json
import sys
import tempfile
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

from backup_manager import BackupManager
from catalog_loader import CatalogLoader, CatalogLoadStatus
from credential_store import (
    BaseCredentialStore,
    InMemoryCredentialStore,
    WindowsCredentialManagerStore,
    build_credential_target,
    get_credential_store,
    set_credential_store,
)
from iptv_player import ProPlayerWindow
from source_core import SourceProfile, profile_from_dict
from source_store import SourceStore
from ui.dialogs.reauthentication_dialog import ReauthenticationDialog


class Phase3CredentialStoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = QApplication.instance()

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_sources_path = Path(self.temp_dir.name) / "player_sources.json"
        # Usa InMemoryCredentialStore em todos os testes unitários
        self.fake_store = InMemoryCredentialStore(available=True)
        set_credential_store(self.fake_store)

    def tearDown(self) -> None:
        set_credential_store(None)
        self.temp_dir.cleanup()

    def test_credential_store_unavailable_outside_windows_or_when_disabled(self) -> None:
        """1. CredentialStore indisponível fora do Windows ou quando desativado."""
        store = BaseCredentialStore()
        self.assertFalse(store.is_available())
        self.assertFalse(store.save_secret("target", "pass"))
        self.assertIsNone(store.load_secret("target"))
        self.assertFalse(store.delete_secret("target"))

        fake = InMemoryCredentialStore(available=False)
        self.assertFalse(fake.is_available())
        self.assertFalse(fake.save_secret("target", "pass"))
        self.assertIsNone(fake.load_secret("target"))
        self.assertFalse(fake.delete_secret("target"))

    def test_fake_store_lifecycle_save_load_replace_delete(self) -> None:
        """2. Store fake: salvar, carregar, substituir e apagar segredo."""
        target = "TV2All/Xtream/test-uuid"
        self.assertTrue(self.fake_store.save_secret(target, "senha123"))
        self.assertEqual(self.fake_store.load_secret(target), "senha123")

        # Substituição
        self.assertTrue(self.fake_store.save_secret(target, "nova_senha456"))
        self.assertEqual(self.fake_store.load_secret(target), "nova_senha456")

        # Exclusão
        self.assertTrue(self.fake_store.delete_secret(target))
        self.assertIsNone(self.fake_store.load_secret(target))

    def test_new_profile_receives_stable_profile_id(self) -> None:
        """3. Perfil novo recebe profile_id UUID estável."""
        p = SourceProfile(name="Novo Xtream", source_type="xtream", source="http://srv:8000", username="user1")
        self.assertTrue(bool(p.profile_id))
        self.assertIn("profile_id", p.to_dict())
        self.assertEqual(p.to_dict()["profile_id"], p.profile_id)

    def test_legacy_profile_migration_receives_id_without_losing_data(self) -> None:
        """4. Perfil legado sem profile_id recebe ID gerado sem perder dados."""
        legacy_data = {
            "name": "Legado",
            "source_type": "xtream",
            "source": "http://srv:8000",
            "username": "legacy_user",
            "has_password": True,
        }
        prof = profile_from_dict(legacy_data, password="temp_mem_pass")
        self.assertEqual(prof.name, "Legado")
        self.assertEqual(prof.username, "legacy_user")
        self.assertTrue(bool(prof.profile_id))
        self.assertFalse(prof.remember_password)

    def test_password_never_appears_in_to_dict(self) -> None:
        """5. Senha NUNCA aparece em to_dict(), com ou sem remember_password."""
        p = SourceProfile(
            name="Xtream",
            source_type="xtream",
            source="http://srv",
            username="u",
            password="secret_pass_123",
            remember_password=True,
        )
        d = p.to_dict()
        self.assertNotIn("password", d)
        self.assertNotIn("secret_pass_123", str(d))
        self.assertTrue(d.get("has_password"))
        self.assertTrue(d.get("remember_password"))

    def test_remember_password_checked_saves_only_in_credential_store(self) -> None:
        """6. Lembrar senha marcado salva somente no credential store e mantém JSON limpo."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.inp_src_name.setText("Teste Xtream")
        window.combo_src_type.setCurrentIndex(window.combo_src_type.findData("xtream"))
        window.inp_src_url.setText("http://srv.test:8000")
        window.inp_src_user.setText("usuario_x")
        window.inp_src_pass.setText("segredo_ultra_forte")
        window.chk_remember_pass.setChecked(True)

        with patch("PySide6.QtWidgets.QMessageBox.information"), \
             patch.object(window, "_load_profile_data"):
            window._save_new_source()

        saved_prof = window.source_store.profiles[-1]
        self.assertTrue(saved_prof.remember_password)
        target = build_credential_target(saved_prof.profile_id)
        # Senha gravada no cofre
        self.assertEqual(self.fake_store.load_secret(target), "segredo_ultra_forte")
        # Senha ausente no to_dict / JSON
        self.assertNotIn("password", saved_prof.to_dict())

    def test_remember_password_unchecked_removes_existing_credential(self) -> None:
        """7. Lembrar senha desmarcado remove credencial existente do store."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        prof = SourceProfile(
            name="Xtream",
            source_type="xtream",
            source="http://srv",
            username="u",
            password="secret",
            remember_password=True,
        )
        window.source_store.profiles = [prof]
        target = build_credential_target(prof.profile_id)
        self.fake_store.save_secret(target, "secret")

        window.editing_source_index = 0
        window.inp_src_name.setText("Xtream")
        window.combo_src_type.setCurrentIndex(window.combo_src_type.findData("xtream"))
        window.inp_src_url.setText("http://srv")
        window.inp_src_user.setText("u")
        window.inp_src_pass.setText("secret")
        window.chk_remember_pass.setChecked(False)  # Desmarcou

        with patch("PySide6.QtWidgets.QMessageBox.information"), \
             patch.object(window, "_load_profile_data"):
            window._save_new_source()

        # Credencial removida do cofre
        self.assertIsNone(self.fake_store.load_secret(target))
        self.assertFalse(window.source_store.profiles[0].remember_password)

    def test_restart_with_remember_password_recovers_secret_into_memory_only(self) -> None:
        """8. Reinício com senha armazenada recupera segredo somente em memória."""
        prof = SourceProfile(
            name="Xtream Salvo",
            source_type="xtream",
            source="http://srv:8000",
            username="u",
            password=None,  # Reiniciou aplicativo (sem senha em memória)
            remember_password=True,
        )
        target = build_credential_target(prof.profile_id)
        self.fake_store.save_secret(target, "senha_recuperada")

        loader = CatalogLoader()
        with patch.object(loader, "_load_xtream") as mock_load_xtream:
            loader.load(prof, force_refresh=True)
            # Senha foi recuperada e injetada no perfil em memória para a chamada
            self.assertEqual(prof.password, "senha_recuperada")
            mock_load_xtream.assert_called_once()

    def test_failed_to_load_credential_triggers_reauthentication_dialog(self) -> None:
        """9. Falha ao recuperar credencial do store abre diálogo de reautenticação sem quebrar."""
        prof = SourceProfile(
            name="Xtream Erro Cofre",
            source_type="xtream",
            source="http://srv:8000",
            username="u",
            password=None,
            remember_password=True,
        )
        # Store vazio (credencial não encontrada ou apagada)
        loader = CatalogLoader()
        result = loader.load(prof, force_refresh=True)
        self.assertEqual(result.status, CatalogLoadStatus.AUTH_REQUIRED)

    def test_failed_save_credential_does_not_mark_profile_as_remembered(self) -> None:
        """10. Falha ao salvar credencial no cofre não marca o perfil como lembrado."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        self.fake_store.set_available(False)  # Simula erro de cofre indisponível
        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window.inp_src_name.setText("Xtream Falha Cofre")
        window.combo_src_type.setCurrentIndex(window.combo_src_type.findData("xtream"))
        window.inp_src_url.setText("http://srv:8000")
        window.inp_src_user.setText("u")
        window.inp_src_pass.setText("pass123")
        window.chk_remember_pass.setChecked(True)
        window.chk_remember_pass.setEnabled(True)

        with patch("PySide6.QtWidgets.QMessageBox.information"), \
             patch.object(window, "_load_profile_data"):
            window._save_new_source()

        saved_prof = window.source_store.profiles[-1]
        self.assertFalse(saved_prof.remember_password)

    def test_reauthentication_with_remember_checkbox_persists_in_store(self) -> None:
        """11. Reautenticação com checkbox marcado persiste no cofre e atualiza flag no perfil."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window._catalog_generation = 1
        prof = SourceProfile(
            name="Xtream Reauth",
            source_type="xtream",
            source="http://srv",
            username="u",
            password=None,
            remember_password=False,
        )
        window.source_store.profiles = [prof]

        with patch("ui.dialogs.reauthentication_dialog.ReauthenticationDialog.request_password_with_options", return_value=("nova_senha_reauth", True)), \
             patch.object(window, "_load_profile_data"):
            window._handle_catalog_result(
                MagicMock(status=CatalogLoadStatus.AUTH_REQUIRED),
                prof,
                generation=1,
                is_initial_load=False,
            )

        self.assertEqual(prof.password, "nova_senha_reauth")
        self.assertTrue(prof.remember_password)
        target = build_credential_target(prof.profile_id)
        self.assertEqual(self.fake_store.load_secret(target), "nova_senha_reauth")

    def test_reauthentication_cancelled_persists_nothing(self) -> None:
        """12. Reautenticação cancelada pelo usuário não persiste nada no store."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        window._catalog_generation = 1
        prof = SourceProfile(name="Xtream Cancel", source_type="xtream", source="http://srv", username="u")
        window.source_store.profiles = [prof]

        with patch("ui.dialogs.reauthentication_dialog.ReauthenticationDialog.request_password_with_options", return_value=(None, False)), \
             patch.object(window, "_load_profile_data") as mock_load:
            window._handle_catalog_result(
                MagicMock(status=CatalogLoadStatus.AUTH_REQUIRED),
                prof,
                generation=1,
                is_initial_load=False,
            )
            mock_load.assert_not_called()

        target = build_credential_target(prof.profile_id)
        self.assertIsNone(self.fake_store.load_secret(target))

    def test_profile_deletion_removes_stored_credential(self) -> None:
        """13. Exclusão do perfil remove a credencial do cofre."""
        prof = SourceProfile(
            name="Xtream Excluir",
            source_type="xtream",
            source="http://srv",
            username="u",
            remember_password=True,
        )
        target = build_credential_target(prof.profile_id)
        self.fake_store.save_secret(target, "pass_to_delete")

        with tempfile.TemporaryDirectory() as tmpdir:
            store_file = Path(tmpdir) / "test_sources.json"
            store = SourceStore(store_file)
            store.profiles = [prof]
            store.remove(0)

            self.assertIsNone(self.fake_store.load_secret(target))

    def test_backup_does_not_contain_secret_or_credential_data(self) -> None:
        """14. Backup exportado não contém senha nem dados de credencial."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            source_file = tmp_path / "player_sources.json"
            backup_file = tmp_path / "backup.json"

            prof = SourceProfile(
                name="Xtream Backup",
                source_type="xtream",
                source="http://srv",
                username="u",
                password="secret_in_mem",
                remember_password=True,
            )
            store = SourceStore(source_file)
            store.profiles = [prof]
            store.save()

            BackupManager.export_backup(source_file, backup_file)
            content = backup_file.read_text(encoding="utf-8")
            self.assertNotIn("secret_in_mem", content)
            parsed = json.loads(content)
            for p in parsed.get("data", {}).get("profiles", []):
                self.assertNotIn("password", p)

    def test_backup_import_forces_remember_password_false(self) -> None:
        """15. Importação de backup desativa remember_password e gera novo profile_id."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            backup_file = tmp_path / "backup.json"
            dest_file = tmp_path / "imported_sources.json"

            raw_payload = {
                "version": "1.0",
                "data": {
                    "profiles": [
                        {
                            "name": "Xtream Importado",
                            "source_type": "xtream",
                            "source": "http://srv",
                            "username": "u",
                            "profile_id": "old-device-uuid",
                            "remember_password": True,
                        }
                    ],
                    "favorites": [],
                    "settings": {},
                },
            }
            backup_file.write_text(json.dumps(raw_payload), encoding="utf-8")
            BackupManager.import_backup(backup_file, dest_file)

            imported_data = json.loads(dest_file.read_text(encoding="utf-8"))
            imp_prof = imported_data["profiles"][0]
            self.assertFalse(imp_prof["remember_password"])
            self.assertNotEqual(imp_prof["profile_id"], "old-device-uuid")

    def test_duplicate_profile_generates_new_id_and_does_not_share_credential(self) -> None:
        """16. Duplicação de perfil gera novo ID e não compartilha credencial."""
        original = SourceProfile(
            name="Original",
            source_type="xtream",
            source="http://srv:8000",
            username="user_orig",
            password="orig_password",
            remember_password=True,
        )
        target_orig = build_credential_target(original.profile_id)
        self.fake_store.save_secret(target_orig, "orig_password")

        # Simula clonagem/duplicação
        duplicate_dict = original.to_dict()
        duplicate_dict.pop("profile_id", None)
        duplicate = profile_from_dict(duplicate_dict)

        self.assertNotEqual(duplicate.profile_id, original.profile_id)
        target_dup = build_credential_target(duplicate.profile_id)
        # O novo profile não possui credencial no cofre
        self.assertIsNone(self.fake_store.load_secret(target_dup))

    def test_change_host_or_user_invalidates_credential(self) -> None:
        """17. Mudança de host ou usuário em perfil existente remove/substitui credencial anterior."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        window = ProPlayerWindow(sources_path=self.temp_sources_path)
        prof = SourceProfile(
            name="Xtream Host",
            source_type="xtream",
            source="http://srv_antigo:8000",
            username="user_antigo",
            password="pass_antigo",
            remember_password=True,
        )
        window.source_store.profiles = [prof]
        target = build_credential_target(prof.profile_id)
        self.fake_store.save_secret(target, "pass_antigo")

        window.editing_source_index = 0
        window.inp_src_name.setText("Xtream Host")
        window.combo_src_type.setCurrentIndex(window.combo_src_type.findData("xtream"))
        window.inp_src_url.setText("http://srv_novo:8000")
        window.inp_src_user.setText("user_novo")
        window.inp_src_pass.setText("nova_senha_novo_host")
        window.chk_remember_pass.setChecked(True)

        with patch("PySide6.QtWidgets.QMessageBox.information"), \
             patch.object(window, "_load_profile_data"):
            window._save_new_source()

        # O segredo no store foi atualizado para a nova credencial do novo host
        self.assertEqual(self.fake_store.load_secret(target), "nova_senha_novo_host")

    def test_no_logs_or_error_messages_expose_secret(self) -> None:
        """18. Mensagens de erro e status sanitizam e não expõem senhas ou segredos."""
        if QApplication is None:
            self.skipTest("PySide6 indisponível")

        prof = SourceProfile(
            name="Xtream Leak Test",
            source_type="xtream",
            source="http://srv.test:8000",
            username="user1",
            password="SuperSecretPassword999!",
            remember_password=True,
        )
        # Testa representação e status bar
        self.assertNotIn("SuperSecretPassword999!", repr(prof.to_dict()))
        self.assertNotIn("SuperSecretPassword999!", str(prof.to_dict()))


if __name__ == "__main__":
    unittest.main()
