from __future__ import annotations

from typing import Callable

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QCheckBox,
        QComboBox,
        QFormLayout,
        QFrame,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QPushButton,
        QSizePolicy,
        QSpinBox,
        QTableWidget,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc


def _make_tab_page() -> tuple[QWidget, QVBoxLayout]:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(18, 18, 18, 18)
    layout.setSpacing(22)
    return page, layout


def _make_card(title: str, subtitle: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("settingsCard")
    card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(12)

    title_label = QLabel(title)
    title_label.setObjectName("settingsCardTitle")
    layout.addWidget(title_label)

    if subtitle:
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("settingsCardSubtitle")
        subtitle_label.setWordWrap(True)
        layout.addWidget(subtitle_label)

    return card, layout


def _make_form(parent: QWidget) -> QFormLayout:
    form = QFormLayout(parent)
    form.setVerticalSpacing(8)
    form.setHorizontalSpacing(16)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return form


def _add_form_to_card(card_layout: QVBoxLayout) -> QFormLayout:
    form_container = QWidget()
    form_container.setObjectName("settingsForm")
    form = _make_form(form_container)
    card_layout.addWidget(form_container)
    return form


def _make_action_row(*buttons: QPushButton) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addStretch(1)
    for button in buttons:
        layout.addWidget(button)
    return row


def _bind_adaptive_table_height(table: QTableWidget) -> Callable[[], None]:
    def _resize() -> None:
        try:
            header_height = table.horizontalHeader().height() or 32
            row_height = table.verticalHeader().defaultSectionSize() or 44
            visible_rows = min(max(table.rowCount(), 1), 5)
            height = header_height + (visible_rows * row_height) + 18
            table.setMinimumHeight(max(132, height))
            table.setMaximumHeight(max(132, min(272, height)))
        except RuntimeError:
            return

    model = table.model()
    model.rowsInserted.connect(_resize)
    model.rowsRemoved.connect(_resize)
    model.modelReset.connect(_resize)
    _resize()
    return _resize


def build_settings_page(self) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(0)

    tabs = QTabWidget()
    tabs.setObjectName("settingsTabs")
    layout.addWidget(tabs)

    sources_tab, sources_layout = _make_tab_page()
    network_tab, network_layout = _make_tab_page()
    security_tab, security_layout = _make_tab_page()

    tabs.addTab(sources_tab, "Fontes")
    tabs.addTab(network_tab, "Rede e Reprodução")
    tabs.addTab(security_tab, "Segurança e Backup")

    # Aba Fontes: cadastro e fontes salvas.
    source_card, source_layout = _make_card(
        "Fonte de Canais / Playlist",
        "Cadastre listas M3U, Xtream Codes ou portais Stalker.",
    )
    form = _add_form_to_card(source_layout)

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
    self.inp_src_pass.setMaximumWidth(340)

    from credential_store import get_credential_store
    self.chk_remember_pass = QCheckBox("Lembrar senha neste dispositivo (Windows Credential Manager)")
    self.chk_remember_pass.setChecked(False)
    cred_store = get_credential_store()
    if not cred_store.is_available():
        self.chk_remember_pass.setEnabled(False)
        self.chk_remember_pass.setToolTip("Cofre seguro indisponível neste ambiente. A senha será mantida apenas em memória nesta sessão.")
    else:
        self.chk_remember_pass.setToolTip("Armazena a senha com segurança no Windows Credential Manager. A senha nunca entra em backups ou arquivos de configuração.")

    form.addRow("Nome da Fonte:", self.inp_src_name)
    form.addRow("Tipo de Protocolo:", self.combo_src_type)
    form.addRow("URL / Servidor:", self.inp_src_url)
    form.addRow("Usuário / MAC:", self.inp_src_user)
    form.addRow("Senha:", self.inp_src_pass)
    form.addRow("", self.chk_remember_pass)

    self.btn_add_source = QPushButton("➕ Salvar e Carregar Fonte")
    self.btn_add_source.clicked.connect(self._save_new_source)
    self.btn_cancel_edit = QPushButton("✖ Cancelar Edição")
    self.btn_cancel_edit.setVisible(False)
    self.btn_cancel_edit.clicked.connect(self._cancel_editing_source)
    source_layout.addWidget(_make_action_row(self.btn_cancel_edit, self.btn_add_source))
    sources_layout.addWidget(source_card)

    saved_card, saved_layout = _make_card(
        "Fontes Salvas",
        "Gerencie as assinaturas e playlists cadastradas.",
    )
    self.table_sources = QTableWidget()
    self.table_sources.setColumnCount(4)
    self.table_sources.setHorizontalHeaderLabels(["Nome", "Tipo", "URL / Servidor", "Ações"])
    self.table_sources.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    self.table_sources.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    self.table_sources.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
    self.table_sources.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
    self.table_sources.verticalHeader().setDefaultSectionSize(44)
    self._resize_sources_table = _bind_adaptive_table_height(self.table_sources)
    saved_layout.addWidget(self.table_sources)
    sources_layout.addWidget(saved_card)
    sources_layout.addStretch(1)

    # Aba Rede e Reprodução: conectividade, buffer e motor de vídeo.
    dns_card, dns_layout = _make_card(
        "DNS Anti-Bloqueio",
        "Escolha o resolvedor usado para listas, APIs e streams.",
    )
    dns_form = _add_form_to_card(dns_layout)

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
    self.inp_custom_dns.setMaximumWidth(460)
    dns_form.addRow("IPs do DNS:", self.inp_custom_dns)

    btn_apply_dns = QPushButton("⚡ Aplicar DNS Agora")
    btn_apply_dns.clicked.connect(self._apply_dns_settings)
    dns_layout.addWidget(_make_action_row(btn_apply_dns))
    network_layout.addWidget(dns_card)

    streaming_card, streaming_layout = _make_card(
        "Streaming e Reprodução",
        "Ajustes de aceleração, buffer e cabeçalhos HTTP usados na reprodução.",
    )
    perf_form = _add_form_to_card(streaming_layout)

    self.combo_hwdec = QComboBox()
    self.combo_hwdec.addItem("Decodificação por Hardware Automática (HW+)", "auto-safe")
    self.combo_hwdec.addItem("Direct3D 11 (d3d11va - Windows)", "d3d11va")
    self.combo_hwdec.addItem("NVIDIA NVDEC", "nvdec")
    self.combo_hwdec.addItem("Desativada (Software CPU)", "no")
    perf_form.addRow("Aceleração de Hardware:", self.combo_hwdec)

    self.spin_buffer = QSpinBox()
    self.spin_buffer.setRange(2, 60)
    self.spin_buffer.setValue(self.buffer_config.cache_secs)
    self.spin_buffer.setMaximumWidth(100)
    perf_form.addRow("Buffer de Rede (Segundos):", self.spin_buffer)

    self.inp_ua = QLineEdit(self.buffer_config.user_agent)
    perf_form.addRow("User-Agent HTTP:", self.inp_ua)
    network_layout.addWidget(streaming_card)
    network_layout.addStretch(1)

    # Aba Segurança e Backup: PIN parental e exportação/importação.
    parental_card, parental_layout = _make_card(
        "Controle Parental",
        "Defina o PIN usado para desbloquear conteúdo protegido nesta sessão.",
    )
    sec_form = _add_form_to_card(parental_layout)

    self.inp_new_pin = QLineEdit()
    self.inp_new_pin.setPlaceholderText("Definir novo PIN (4 dígitos)")
    self.inp_new_pin.setEchoMode(QLineEdit.EchoMode.Password)
    self.inp_new_pin.setMaximumWidth(160)
    btn_save_pin = QPushButton("🔒 Salvar PIN Parental")
    btn_save_pin.clicked.connect(self._save_parental_pin)
    sec_form.addRow("PIN Parental:", self.inp_new_pin)
    parental_layout.addWidget(_make_action_row(btn_save_pin))
    security_layout.addWidget(parental_card)

    backup_card, backup_layout = _make_card(
        "Backup",
        "Exporte ou restaure as configurações salvas do player.",
    )
    btn_export = QPushButton("📤 Exportar Backup de Configurações")
    btn_export.clicked.connect(self._export_backup)
    btn_import = QPushButton("📥 Importar Backup")
    btn_import.clicked.connect(self._import_backup)
    backup_layout.addWidget(_make_action_row(btn_export, btn_import))
    security_layout.addWidget(backup_card)
    security_layout.addStretch(1)

    return page
