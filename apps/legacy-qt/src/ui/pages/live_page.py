from __future__ import annotations

from typing import Any

try:
    from PySide6.QtCore import QEvent, QSize, Qt, QTimer
    from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPixmap
    from PySide6.QtWidgets import (
        QComboBox,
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

def build_live_page(self) -> QWidget:
    page = QWidget()
    self.live_page_layout = QVBoxLayout(page)
    self.live_page_layout.setContentsMargins(8, 8, 8, 8)
    self.live_page_layout.setSpacing(6)

    # Barra de Pesquisa e Ferramentas Superiores
    self.top_bar_widget = QWidget()
    top_bar = QHBoxLayout(self.top_bar_widget)
    top_bar.setContentsMargins(0, 0, 0, 0)
    top_bar.setSpacing(8)

    self.search_input = QLineEdit()
    self.search_input.setPlaceholderText("🔍 Buscar canais por nome...")
    self.search_input.textChanged.connect(self._filter_channels)
    top_bar.addWidget(self.search_input, 3)

    btn_fav = QPushButton("⭐ Favoritos")
    btn_fav.setObjectName("btn_fav")
    btn_fav.clicked.connect(self._toggle_favorite_filter)
    top_bar.addWidget(btn_fav)

    self.btn_parental = QPushButton("🔒 Desbloquear +18")
    self.btn_parental.setObjectName("btn_parental")
    self.btn_parental.clicked.connect(self._prompt_parental_unlock)
    top_bar.addWidget(self.btn_parental)

    self.live_page_layout.addWidget(self.top_bar_widget)

    # Splitter Principal de 3 Colunas (Categorias | Canais com Logos | Player de Vídeo)
    self.live_splitter = QSplitter(Qt.Orientation.Horizontal)

    # Coluna 1: Lista de Categorias com Contadores
    self.cat_container = QWidget()
    cat_layout = QVBoxLayout(self.cat_container)
    cat_layout.setContentsMargins(0, 0, 0, 0)
    lbl_cat_title = QLabel("📂 Categorias")
    lbl_cat_title.setStyleSheet("font-weight: bold; color: #38bdf8; font-size: 13px; padding: 4px;")
    cat_layout.addWidget(lbl_cat_title)

    self.live_category_list = QListWidget()
    self.live_category_list.itemClicked.connect(self._on_live_category_selected)
    cat_layout.addWidget(self.live_category_list)
    self.live_splitter.addWidget(self.cat_container)

    # Coluna 2: Lista de Canais com Logos e Badges
    self.chan_container = QWidget()
    chan_layout = QVBoxLayout(self.chan_container)
    chan_layout.setContentsMargins(0, 0, 0, 0)
    self.lbl_channel_count = QLabel("📺 Canais")
    self.lbl_channel_count.setStyleSheet("font-weight: bold; color: #38bdf8; font-size: 13px; padding: 4px;")
    chan_layout.addWidget(self.lbl_channel_count)

    self.channel_list = QListWidget()
    self.channel_list.setIconSize(QSize(42, 28))
    self.channel_list.setUniformItemSizes(True)  # acelera o scroll em listas longas
    self.channel_list.itemClicked.connect(self._play_selected_channel)
    self.channel_list.itemDoubleClicked.connect(self._on_channel_double_clicked)
    self.channel_list.currentItemChanged.connect(self._on_channel_item_changed)
    chan_layout.addWidget(self.channel_list)
    self.live_splitter.addWidget(self.chan_container)

    # Coluna 3: Player de Vídeo + EPG Info + Controles
    self.right_panel = QWidget()
    self.right_panel.setMouseTracking(True)
    self.right_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    player_layout = QVBoxLayout(self.right_panel)
    player_layout.setContentsMargins(0, 0, 0, 0)
    player_layout.setSpacing(6)

    self.video_widget = QLabel("Selecione um canal para reproduzir")
    self.video_widget.setObjectName("video_screen")
    self.video_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    self.video_widget.setMouseTracking(True)
    self.video_widget.mouseDoubleClickEvent = lambda e: self._toggle_fullscreen()
    player_layout.addWidget(self.video_widget, 1)

    # Overlay de informação de canal (aparece 3s ao trocar de canal)
    self._channel_overlay = QLabel(self.right_panel)
    self._channel_overlay.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    self._channel_overlay.setStyleSheet(
        "background: rgba(8,10,15,0.82); color: #f1f5f9; font-size: 15px; font-weight: 700; "
        "border-radius: 10px; padding: 10px 18px; border-left: 3px solid #0ea5e9;"
    )
    self._channel_overlay.hide()
    self._channel_overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    self._overlay_opacity = QGraphicsOpacityEffect(self._channel_overlay)
    self._channel_overlay.setGraphicsEffect(self._overlay_opacity)
    self._overlay_timer = QTimer(self)
    self._overlay_timer.setSingleShot(True)
    self._overlay_timer.timeout.connect(self._hide_channel_overlay)

    # Título do Canal Ativo em Destaque
    self.lbl_current_channel = QLabel("Nenhum canal selecionado")
    self.lbl_current_channel.setStyleSheet("font-weight: bold; font-size: 15px; color: #38bdf8; padding: 2px 6px;")
    player_layout.addWidget(self.lbl_current_channel)

    # Painel EPG do Programa Atual
    self.epg_quick_box = QGroupBox("Guia de Programação (EPG)")
    epg_quick_layout = QVBoxLayout(self.epg_quick_box)
    epg_quick_layout.setContentsMargins(8, 8, 8, 8)
    self.lbl_epg_now = QLabel("Agora: -")
    self.lbl_epg_now.setStyleSheet("color: #f8fafc; font-weight: bold;")
    self.lbl_epg_desc = QLabel("Sem informações de guia.")
    self.lbl_epg_desc.setStyleSheet("color: #94a3b8; font-size: 12px;")
    self.lbl_epg_desc.setWordWrap(True)
    epg_quick_layout.addWidget(self.lbl_epg_now)
    epg_quick_layout.addWidget(self.lbl_epg_desc)
    player_layout.addWidget(self.epg_quick_box)

    # ================================================================
    # BARRA OSD — Cápsula Centralizada Flutuante (Design Moderno & Compacto)
    # ================================================================
    self.osd_box = QFrame()
    self.osd_box.setObjectName("osd_box")
    self.osd_box.setStyleSheet(
        "QFrame#osd_box {"
        "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1,"
        "    stop:0 rgba(17, 24, 39, 0.95), stop:1 rgba(8, 12, 20, 0.98));"
        "  border: 1px solid #1e3a5f;"
        "  border-top: 1px solid #2563eb;"
        "  border-radius: 16px;"
        "}"
    )
    self.osd_box.setFixedHeight(62)
    osd_layout = QHBoxLayout(self.osd_box)
    osd_layout.setContentsMargins(14, 8, 14, 8)
    osd_layout.setSpacing(6)

    # ---- estilos comuns ----
    _S = 42  # tamanho padrão para botões de ícone (compacto e ergonômico)
    _BTN = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a2540, stop:1 #111827);"
        "  color: #cbd5e1; font-size: 16px; font-weight: 600;"
        "  border: 1px solid #2d3d5a; border-radius: 9px;"
        "}"
        "QPushButton:hover {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1e3a6e, stop:1 #162f5a);"
        "  color: #7dd3fc; border-color: #3b82f6;"
        "}"
        "QPushButton:pressed { background: #0f1e3a; color: #38bdf8; }"
    )
    _BTN_PLAY = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #0284c7, stop:1 #0369a1);"
        "  color: #ffffff; font-size: 18px; font-weight: 700;"
        "  border: 1px solid #38bdf8; border-radius: 9px;"
        "}"
        "QPushButton:hover {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #38bdf8, stop:1 #0284c7);"
        "  color: #0f172a; border-color: #7dd3fc;"
        "}"
        "QPushButton:pressed { background: #075985; color: #ffffff; }"
    )
    _BTN_STOP = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #450a0a, stop:1 #1f0a0a);"
        "  color: #f87171; font-size: 15px;"
        "  border: 1px solid #7f1d1d; border-radius: 9px;"
        "}"
        "QPushButton:hover { background: #7f1d1d; color: #fca5a5; border-color: #dc2626; }"
        "QPushButton:pressed { background: #450a0a; }"
    )
    _BTN_FAV = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2d1a00, stop:1 #1a0f00);"
        "  color: #fbbf24; font-size: 16px;"
        "  border: 1px solid #78350f; border-radius: 9px;"
        "}"
        "QPushButton:hover { background: #78350f; color: #fde68a; border-color: #f59e0b; }"
        "QPushButton:pressed { background: #451f00; }"
    )
    _BTN_FS = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #0c2a4a, stop:1 #071929);"
        "  color: #38bdf8; font-size: 15px;"
        "  border: 1px solid #0369a1; border-radius: 9px;"
        "}"
        "QPushButton:hover { background: #0284c7; color: #ffffff; border-color: #38bdf8; }"
        "QPushButton:pressed { background: #075985; }"
    )
    _BTN_TXT = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a2540, stop:1 #111827);"
        "  color: #94a3b8; font-size: 11px; font-weight: 700;"
        "  border: 1px solid #2d3d5a; border-radius: 9px;"
        "  padding: 0px 10px;"
        "}"
        "QPushButton:hover { background: #1e3a6e; color: #7dd3fc; border-color: #3b82f6; }"
        "QPushButton:pressed { background: #0f1e3a; }"
    )

    _BTN_PAUSED = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #15803d, stop:1 #166534);"
        "  color: #ffffff; font-size: 18px; font-weight: 700;"
        "  border: 1px solid #22c55e; border-radius: 9px;"
        "}"
        "QPushButton:hover {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #22c55e, stop:1 #15803d);"
        "  color: #ffffff; border-color: #4ade80;"
        "}"
        "QPushButton:pressed { background: #14532d; color: #ffffff; }"
    )
    _BTN_MUTE_ON = (
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7f1d1d, stop:1 #450a0a);"
        "  color: #fca5a5; font-size: 16px; font-weight: 700;"
        "  border: 1px solid #ef4444; border-radius: 9px;"
        "}"
        "QPushButton:hover { background: #991b1b; color: #ffffff; border-color: #f87171; }"
        "QPushButton:pressed { background: #450a0a; }"
    )

    self.STYLE_BTN_NORMAL = _BTN
    self.STYLE_BTN_PLAY = _BTN_PLAY
    self.STYLE_BTN_PAUSED = _BTN_PAUSED
    self.STYLE_BTN_MUTE_ON = _BTN_MUTE_ON
    self.STYLE_BTN_FAV_ON = _BTN_FAV
    self.STYLE_BTN_FAV_OFF = _BTN

    # Estilo unificado para botões com dois estados (normal / checked)
    # O pseudo-estado :checked é garantido pelo Qt — muito mais confiável que setStyleSheet dinâmico
    _BTN_TOGGLE_PAUSE = (
        # Estado TOCANDO (não-pausado) — azul
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #0284c7, stop:1 #0369a1);"
        "  color: #ffffff; font-size: 18px; font-weight: 700;"
        "  border: 1px solid #38bdf8; border-radius: 9px;"
        "}"
        "QPushButton:hover {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #38bdf8, stop:1 #0284c7);"
        "  color: #0f172a; border-color: #7dd3fc;"
        "}"
        "QPushButton:pressed { background: #075985; color: #ffffff; }"
        # Estado PAUSADO — verde
        "QPushButton:checked {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #15803d, stop:1 #166534);"
        "  color: #ffffff; font-size: 18px; font-weight: 700;"
        "  border: 1px solid #22c55e; border-radius: 9px;"
        "}"
        "QPushButton:checked:hover {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #22c55e, stop:1 #15803d);"
        "  color: #ffffff; border-color: #4ade80;"
        "}"
        "QPushButton:checked:pressed { background: #14532d; }"
    )
    _BTN_TOGGLE_MUTE = (
        # Estado DESMUTADO — normal cinza
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a2540, stop:1 #111827);"
        "  color: #cbd5e1; font-size: 16px; font-weight: 600;"
        "  border: 1px solid #2d3d5a; border-radius: 9px;"
        "}"
        "QPushButton:hover {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1e3a6e, stop:1 #162f5a);"
        "  color: #7dd3fc; border-color: #3b82f6;"
        "}"
        "QPushButton:pressed { background: #0f1e3a; }"
        # Estado MUTADO — vermelho
        "QPushButton:checked {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7f1d1d, stop:1 #450a0a);"
        "  color: #fca5a5; font-size: 16px; font-weight: 700;"
        "  border: 1px solid #ef4444; border-radius: 9px;"
        "}"
        "QPushButton:checked:hover { background: #991b1b; color: #ffffff; border-color: #f87171; }"
        "QPushButton:checked:pressed { background: #450a0a; }"
    )
    _BTN_TOGGLE_FAV = (
        # Estado NÃO-FAVORITO
        "QPushButton {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a2540, stop:1 #111827);"
        "  color: #fbbf24; font-size: 16px;"
        "  border: 1px solid #2d3d5a; border-radius: 9px;"
        "}"
        "QPushButton:hover { background: #1e3a6e; color: #fde68a; border-color: #f59e0b; }"
        "QPushButton:pressed { background: #0f1e3a; }"
        # Estado FAVORITO — dourado
        "QPushButton:checked {"
        "  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2d1a00, stop:1 #1a0f00);"
        "  color: #fde68a; font-size: 16px;"
        "  border: 1px solid #f59e0b; border-radius: 9px;"
        "}"
        "QPushButton:checked:hover { background: #78350f; color: #fef9c3; border-color: #fbbf24; }"
        "QPushButton:checked:pressed { background: #451f00; }"
    )
    self.STYLE_BTN_TOGGLE_PAUSE = _BTN_TOGGLE_PAUSE
    self.STYLE_BTN_TOGGLE_MUTE = _BTN_TOGGLE_MUTE
    self.STYLE_BTN_TOGGLE_FAV = _BTN_TOGGLE_FAV

    def _sep():
        """Separador vertical sutil entre blocos funcionais."""
        s = QFrame()
        s.setFrameShape(QFrame.Shape.VLine)
        s.setStyleSheet("background: #1e3a5f; border: none; max-width: 1px; margin: 4px 2px;")
        return s

    # ---- Grupo 1: Transporte ----
    btn_prev = QPushButton("⏮")
    btn_prev.setToolTip("Canal Anterior (Page Up)")
    btn_prev.setFixedSize(_S, _S)
    btn_prev.setStyleSheet(_BTN)
    btn_prev.clicked.connect(self._play_previous_channel)
    osd_layout.addWidget(btn_prev)

    self.btn_pause = QPushButton("⏸")
    self.btn_pause.setToolTip("Pausar (Espaço)")
    self.btn_pause.setFixedSize(_S + 10, _S)
    self.btn_pause.setCheckable(True)
    self.btn_pause.setChecked(False)  # não-pausado = azul
    self.btn_pause.setStyleSheet(_BTN_TOGGLE_PAUSE)
    self.btn_pause.clicked.connect(self._toggle_pause)
    osd_layout.addWidget(self.btn_pause)

    btn_stop = QPushButton("■")
    btn_stop.setToolTip("Parar Reprodução (S)")
    btn_stop.setFixedSize(_S, _S)
    btn_stop.setStyleSheet(_BTN_STOP)
    btn_stop.clicked.connect(self._stop_playback)
    osd_layout.addWidget(btn_stop)

    btn_next = QPushButton("⏭")
    btn_next.setToolTip("Próximo Canal (Page Down)")
    btn_next.setFixedSize(_S, _S)
    btn_next.setStyleSheet(_BTN)
    btn_next.clicked.connect(self._play_next_channel)
    osd_layout.addWidget(btn_next)

    osd_layout.addWidget(_sep())

    # ---- Grupo 2: Favorito ----
    self.btn_fav_chan = QPushButton("☆")
    self.btn_fav_chan.setToolTip("Favoritar Canal (F5)")
    self.btn_fav_chan.setFixedSize(_S, _S)
    self.btn_fav_chan.setCheckable(True)
    self.btn_fav_chan.setChecked(False)
    self.btn_fav_chan.setStyleSheet(_BTN_TOGGLE_FAV)
    self.btn_fav_chan.clicked.connect(self._toggle_current_favorite)
    osd_layout.addWidget(self.btn_fav_chan)

    osd_layout.addWidget(_sep())

    # ---- Grupo 3: Volume ----
    self.btn_mute = QPushButton("🔊")
    self.btn_mute.setToolTip("Mutar Áudio (M)")
    self.btn_mute.setFixedSize(_S, _S)
    self.btn_mute.setCheckable(True)
    self.btn_mute.setChecked(False)  # não-mutado = normal
    self.btn_mute.setStyleSheet(_BTN_TOGGLE_MUTE)
    self.btn_mute.clicked.connect(self._toggle_mute)
    osd_layout.addWidget(self.btn_mute)

    self.slider_volume = QSlider(Qt.Orientation.Horizontal)
    self.slider_volume.setRange(0, 100)
    self.slider_volume.setValue(100)
    self.slider_volume.setFixedWidth(85)
    self.slider_volume.setFixedHeight(20)
    self.slider_volume.setToolTip("Volume (+ / -)")
    self.slider_volume.valueChanged.connect(self._on_volume_changed)
    osd_layout.addWidget(self.slider_volume)

    self.lbl_volume = QLabel("100%")
    self.lbl_volume.setStyleSheet(
        "color: #64748b; font-size: 11px; font-weight: 700; "
        "min-width: 34px; border: none; background: transparent;"
    )
    self.lbl_volume.setAlignment(Qt.AlignmentFlag.AlignCenter)
    osd_layout.addWidget(self.lbl_volume)

    osd_layout.addWidget(_sep())

    # ---- Grupo 4: Configurações ----
    self.btn_aspect = QPushButton("📐 16:9")
    self.btn_aspect.setToolTip("Proporção: 16:9 (Widescreen) — Clique para alternar (Atalho: A)")
    self.btn_aspect.setFixedHeight(_S)
    self.btn_aspect.setStyleSheet(_BTN_TXT)
    self.btn_aspect.clicked.connect(self._cycle_aspect_ratio)
    osd_layout.addWidget(self.btn_aspect)

    btn_audio_track = QPushButton("🎙 ÁUDIO")
    btn_audio_track.setToolTip("Trocar Faixa de Áudio")
    btn_audio_track.setFixedHeight(_S)
    btn_audio_track.setStyleSheet(_BTN_TXT)
    btn_audio_track.clicked.connect(self._cycle_audio_track)
    osd_layout.addWidget(btn_audio_track)

    osd_layout.addWidget(_sep())

    self.btn_fullscreen = QPushButton("[ ]")
    self.btn_fullscreen.setToolTip("Tela Cheia (F / F11 / ESC)")
    self.btn_fullscreen.setFixedSize(_S, _S)
    self.btn_fullscreen.setStyleSheet(_BTN_FS)
    self.btn_fullscreen.clicked.connect(self._toggle_fullscreen)
    osd_layout.addWidget(self.btn_fullscreen)

    # Adiciona a barra OSD centralizada horizontalmente no painel de reprodução
    player_layout.addWidget(self.osd_box, 0, Qt.AlignmentFlag.AlignHCenter)
    self.live_splitter.addWidget(self.right_panel)

    # Proporções das 3 colunas: Categorias (240px) | Canais (320px) | Player (Flex)
    self.live_splitter.setStretchFactor(0, 1)
    self.live_splitter.setStretchFactor(1, 2)
    self.live_splitter.setStretchFactor(2, 4)
    self.live_splitter.setSizes([220, 320, 720])

    self.live_page_layout.addWidget(self.live_splitter, 1)
    return page
