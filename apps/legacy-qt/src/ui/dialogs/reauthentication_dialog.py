from __future__ import annotations

from typing import Optional

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QCheckBox,
        QDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc

from credential_store import get_credential_store


class ReauthenticationDialog(QDialog):
    """Diálogo de reautenticação em memória para perfis Xtream cuja senha não foi persistida."""

    def __init__(self, profile_name: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.profile_name = profile_name
        self.password: Optional[str] = None
        self.remember_password: bool = False

        self.setWindowTitle("Autenticação Necessária — TV2All")
        self.setFixedSize(490, 290)
        self.setStyleSheet(
            """
            QDialog {
                background-color: #0b0f19;
                color: #f1f5f9;
            }
            QLabel {
                color: #f1f5f9;
            }
            QLineEdit {
                background-color: #111827;
                color: #f8fafc;
                border: 1px solid #1e293b;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                border: 1px solid #38bdf8;
                border-radius: 8px;
                padding: 8px 18px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
            }
            QPushButton#btn_cancel {
                background: #1e293b;
                color: #94a3b8;
                border: 1px solid #334155;
            }
            QPushButton#btn_cancel:hover {
                background: #334155;
                color: #ffffff;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title_lbl = QLabel(f"🔒 Autenticação necessária para '{profile_name}'")
        title_lbl.setStyleSheet("font-size: 15px; font-weight: bold; color: #38bdf8;")
        layout.addWidget(title_lbl)

        info_lbl = QLabel(
            "Por segurança e privacidade, senhas Xtream não são salvas em arquivos de texto ou JSON.\n"
            "Informe a senha da assinatura para sincronizar os dados desta sessão."
        )
        info_lbl.setWordWrap(True)
        info_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; line-height: 1.4;")
        layout.addWidget(info_lbl)

        self.inp_pass = QLineEdit()
        self.inp_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_pass.setPlaceholderText("Digite a senha do perfil...")
        layout.addWidget(self.inp_pass)

        self.chk_remember = QCheckBox("Lembrar senha neste dispositivo (Windows Credential Manager)")
        self.chk_remember.setChecked(False)
        cred_store = get_credential_store()
        if not cred_store.is_available():
            self.chk_remember.setEnabled(False)
            self.chk_remember.setToolTip("Cofre seguro indisponível no ambiente.")
        else:
            self.chk_remember.setToolTip("Armazena a credencial com segurança no cofre nativo do Windows.")
        layout.addWidget(self.chk_remember)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_box.addStretch(1)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setObjectName("btn_cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_confirm = QPushButton("Confirmar")
        btn_confirm.clicked.connect(self._on_confirm)
        btn_confirm.setDefault(True)
        btn_box.addWidget(btn_confirm)

        layout.addLayout(btn_box)

    def _on_confirm(self) -> None:
        pwd = self.inp_pass.text().strip()
        if not pwd:
            self.inp_pass.setFocus()
            return
        self.password = pwd
        self.remember_password = self.chk_remember.isChecked() and self.chk_remember.isEnabled()
        self.accept()

    @classmethod
    def request_password(cls, profile_name: str, parent: Optional[QWidget] = None) -> Optional[str]:
        dlg = cls(profile_name, parent=parent)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.password
        return None

    @classmethod
    def request_password_with_options(
        cls, profile_name: str, parent: Optional[QWidget] = None
    ) -> tuple[Optional[str], bool]:
        dlg = cls(profile_name, parent=parent)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.password, dlg.remember_password
        return None, False
