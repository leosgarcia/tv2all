from __future__ import annotations

from typing import Any

try:
    from PySide6.QtCore import QEvent, QSize, Qt, QTimer
    from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPixmap
    from PySide6.QtWidgets import (
        QComboBox,
        QFormLayout,
        QFrame,
        QGraphicsOpacityEffect,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMessageBox,
        QPushButton,
        QScrollArea,
        QSizePolicy,
        QSlider,
        QSpinBox,
        QSplitter,
        QStackedWidget,
        QStatusBar,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QToolBar,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc

from image_loader import ImageLoader

def build_settings_page(self) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(24, 24, 24, 24)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    c_layout = QVBoxLayout(content)

    # Seção de Fontes / Servidores
    src_group = QGroupBox("Adicionar Fonte de Canais / Playlist")
    form = QFormLayout(src_group)

    self.inp_src_name = QLineEdit()
    self.inp_src_name.setPlaceholderText("Ex: Minha Assinatura Principal")
    self.combo_src_type = QComboBox()
    self.combo_src_type.addItem("M3U / M3U8 URL ou Arquivo", "m3u")
    self.combo_src_type.addItem("Xtream Codes API", "xtream")
    self.combo_src_type.addItem("Stalker Portal / MAC", "stalker")
    self.combo_src_type.currentIndexChanged.connect(self._on_source_type_change)

    self.inp_src_url = QLineEdit()
    self.inp_src_url.setPlaceholderText("http://servidor:porta ou caminho de arquivo")
    self.inp_src_user = QLineEdit()
    self.inp_src_user.setPlaceholderText("Usuário (ou MAC para Stalker: 00:1A:79:XX:XX:XX)")
    self.inp_src_pass = QLineEdit()
    self.inp_src_pass.setPlaceholderText("Senha (deixe em branco para Stalker)")
    self.inp_src_pass.setEchoMode(QLineEdit.EchoMode.Password)

    form.addRow("Nome da Fonte:", self.inp_src_name)
    form.addRow("Tipo de Protocolo:", self.combo_src_type)
    form.addRow("URL / Servidor:", self.inp_src_url)
    form.addRow("Usuário / MAC:", self.inp_src_user)
    form.addRow("Senha:", self.inp_src_pass)

    # Botões de Ação do Formulário
    btn_box = QHBoxLayout()
    self.btn_add_source = QPushButton("➕ Salvar e Carregar Fonte")
    self.btn_add_source.clicked.connect(self._save_new_source)
    self.btn_cancel_edit = QPushButton("✖ Cancelar Edição")
    self.btn_cancel_edit.setVisible(False)
    self.btn_cancel_edit.clicked.connect(self._cancel_editing_source)
    btn_box.addWidget(self.btn_add_source)
    btn_box.addWidget(self.btn_cancel_edit)
    form.addRow("", btn_box)

    c_layout.addWidget(src_group)

    # Seção de Fontes Cadastradas
    saved_group = QGroupBox("Minhas Fontes e Assinaturas Salvas")
    saved_layout = QVBoxLayout(saved_group)
    self.table_sources = QTableWidget()
    self.table_sources.setColumnCount(4)
    self.table_sources.setHorizontalHeaderLabels(["Nome", "Tipo", "URL / Servidor", "Ações"])
    self.table_sources.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    self.table_sources.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    self.table_sources.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
    self.table_sources.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
    self.table_sources.verticalHeader().setDefaultSectionSize(44)
    self.table_sources.setMinimumHeight(220)
    saved_layout.addWidget(self.table_sources)
    c_layout.addWidget(saved_group)

    # Seção de DNS Anti-Bloqueio & Rede
    dns_group = QGroupBox("DNS Anti-Bloqueio & Resolução de Rede")
    dns_form = QFormLayout(dns_group)

    self.combo_dns = QComboBox()
    self.combo_dns.addItem("🚀 Cloudflare DNS (1.1.1.1 / 1.0.0.1 - Recomendado)", "cloudflare")
    self.combo_dns.addItem("🌐 Google Public DNS (8.8.8.8 / 8.8.4.4)", "google")
    self.combo_dns.addItem("🛡️ Quad9 DNS (9.9.9.9 / 149.112.112.112)", "quad9")
    self.combo_dns.addItem("⚙️ DNS Personalizado (Informar IPs)", "custom")
    self.combo_dns.addItem("💻 Padrão do Sistema Operacional (Roteador/Provedor)", "system")
    self.combo_dns.currentIndexChanged.connect(self._on_dns_preset_changed)
    dns_form.addRow("Servidor DNS:", self.combo_dns)

    self.inp_custom_dns = QLineEdit("1.1.1.1, 1.0.0.1")
    self.inp_custom_dns.setPlaceholderText("Ex: 1.1.1.1, 1.0.0.1 ou 8.8.8.8")
    self.inp_custom_dns.setEnabled(False)
    dns_form.addRow("IPs do DNS:", self.inp_custom_dns)

    btn_apply_dns = QPushButton("⚡ Aplicar DNS Agora")
    btn_apply_dns.clicked.connect(self._apply_dns_settings)
    dns_form.addRow("", btn_apply_dns)

    c_layout.addWidget(dns_group)

    # Seção de Desempenho e Zapping
    perf_group = QGroupBox("Ajustes de Motor de Vídeo & Aceleração (Desempenho)")
    perf_form = QFormLayout(perf_group)

    self.combo_hwdec = QComboBox()
    self.combo_hwdec.addItem("Decodificação por Hardware Automática (HW+)", "auto-safe")
    self.combo_hwdec.addItem("Direct3D 11 (d3d11va - Windows)", "d3d11va")
    self.combo_hwdec.addItem("NVIDIA NVDEC", "nvdec")
    self.combo_hwdec.addItem("Desativada (Software CPU)", "no")
    perf_form.addRow("Aceleração de Hardware:", self.combo_hwdec)

    self.spin_buffer = QSpinBox()
    self.spin_buffer.setRange(2, 60)
    self.spin_buffer.setValue(self.buffer_config.cache_secs)
    perf_form.addRow("Buffer de Rede (Segundos):", self.spin_buffer)

    self.inp_ua = QLineEdit(self.buffer_config.user_agent)
    perf_form.addRow("User-Agent HTTP:", self.inp_ua)

    c_layout.addWidget(perf_group)

    # Seção de Controle Parental & Backup
    sec_group = QGroupBox("Segurança, PIN Parental & Backup")
    sec_form = QFormLayout(sec_group)

    self.inp_new_pin = QLineEdit()
    self.inp_new_pin.setPlaceholderText("Definir novo PIN (4 dígitos)")
    self.inp_new_pin.setEchoMode(QLineEdit.EchoMode.Password)
    btn_save_pin = QPushButton("🔒 Salvar PIN Parental")
    btn_save_pin.clicked.connect(self._save_parental_pin)
    sec_form.addRow("PIN Parental:", self.inp_new_pin)
    sec_form.addRow("", btn_save_pin)

    btn_export = QPushButton("📤 Exportar Backup de Configurações")
    btn_export.clicked.connect(self._export_backup)
    btn_import = QPushButton("📥 Importar Backup")
    btn_import.clicked.connect(self._import_backup)
    sec_form.addRow("Backup & Sync:", btn_export)
    sec_form.addRow("", btn_import)

    c_layout.addWidget(sec_group)
    c_layout.addStretch()

    scroll.setWidget(content)
    layout.addWidget(scroll)
    return page
