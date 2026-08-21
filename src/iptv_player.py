from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

# Garante que o diretório src esteja no sys.path para importações relativas e diretas
_src_dir = str(Path(__file__).resolve().parent)
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

try:
    from PySide6.QtCore import QEvent, QPropertyAnimation, QSize, Qt, QTimer, QTime
    from PySide6.QtGui import QAction, QColor, QFont, QIcon, QKeyEvent, QPixmap
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QDialog,
        QFileDialog,
        QFormLayout,
        QFrame,
        QGraphicsDropShadowEffect,
        QGraphicsOpacityEffect,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMessageBox,
        QProgressBar,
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

from backup_manager import BackupManager
from catalog_loader import CatalogLoader
from catchup_core import CatchupBuilder
from catalog_cache import clear_catalog_cache
from custom_dns import patch_socket_dns, resolve_url_with_custom_dns, set_custom_dns_servers
from epg_core import EpgChannel, EpgProgram, EpgStore, parse_xmltv
from image_loader import ImageLoader
from iptv_urls import build_xtream_stream_url
from mpv_player import LibMpvError, LibMpvPlayer
from multiview_player import MultiviewPlayerManager
from parental_manager import ParentalManager
from player_core import Channel, load_playlist
from source_core import SourceProfile
from source_store import SourceStore
from tmdb_client import TmdbClient
from url_security import redact_url
from vod_core import EpisodeItem, SeriesDetail, VodItem

# Ativa o resolvedor de DNS customizado anti-bloqueio para todas as requisições
patch_socket_dns()
from zapping_engine import NetworkBufferConfig


class DisclaimerDialog(QDialog):
    """Diálogo de Aviso Legal exibido na primeira execução do TV2All."""

    DISCLAIMER_TEXT = (
        "<b>TV2All</b> não fornece, hospeda ou distribui canais, filmes "
        "ou qualquer mídia.<br><br>"
        "O aplicativo funciona <b>exclusivamente como player</b> para conteúdo "
        "adicionado pelo próprio usuário.<br><br>"
        "É responsabilidade do usuário garantir que o conteúdo utilizado seja "
        "legal e esteja em conformidade com as leis de direitos autorais do seu país.<br><br>"
        "<b>Não temos afiliação com provedores terceiros de IPTV.</b><br><br>"
        "Ao continuar, você declara ter lido e concordado com os termos acima."
    )

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("TV2All — Aviso Legal")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(560, 440)

        # Centraliza na tela
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.geometry()
            self.move((geo.width() - self.width()) // 2, (geo.height() - self.height()) // 2)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #080a0f; border: 1px solid #1e293b; border-radius: 20px; }"
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(60)
        shadow.setColor(QColor(0, 0, 0, 220))
        shadow.setOffset(0, 8)
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(40, 36, 40, 32)
        card_layout.setSpacing(16)

        # Ícone + Título
        header = QHBoxLayout()
        ico_lbl = QLabel("⚖️")
        ico_lbl.setStyleSheet("font-size: 28px; border: none; background: transparent;")
        header.addWidget(ico_lbl)
        title = QLabel("Aviso Legal — TV2All")
        title.setStyleSheet(
            "color: #f1f5f9; font-size: 18px; font-weight: 800; "
            "letter-spacing: 1px; border: none; background: transparent;"
        )
        header.addWidget(title)
        header.addStretch()
        card_layout.addLayout(header)

        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background: #1e293b; border: none; max-height: 1px;")
        card_layout.addWidget(sep)

        # Texto do disclaimer em scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QLabel()
        inner.setText(self.DISCLAIMER_TEXT)
        inner.setWordWrap(True)
        inner.setStyleSheet(
            "color: #94a3b8; font-size: 13px; line-height: 1.7; "
            "border: none; background: transparent; padding: 4px;"
        )
        inner.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(inner)
        card_layout.addWidget(scroll, 1)

        # Separador inferior
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("background: #1e293b; border: none; max-height: 1px;")
        card_layout.addWidget(sep2)

        # Checkbox de concordância
        self.chk_agree = QPushButton("☐  Li e concordo com os termos acima")
        self.chk_agree.setCheckable(True)
        self.chk_agree.setStyleSheet(
            "QPushButton { background: transparent; color: #64748b; font-size: 13px; "
            "font-weight: 600; border: 1px solid #1e293b; border-radius: 8px; padding: 8px 14px; text-align: left; }"
            "QPushButton:checked { color: #38bdf8; border-color: #38bdf8; background: #0f172a; }"
            "QPushButton:hover { border-color: #334155; color: #94a3b8; }"
        )
        self.chk_agree.toggled.connect(self._on_agree_toggled)
        card_layout.addWidget(self.chk_agree)

        # Botão Entrar
        self.btn_enter = QPushButton("Entrar no TV2All  →")
        self.btn_enter.setEnabled(False)
        self.btn_enter.setFixedHeight(44)
        self.btn_enter.setStyleSheet(
            "QPushButton { background: #1e293b; color: #475569; font-size: 14px; font-weight: 700; "
            "border: 1px solid #1e293b; border-radius: 10px; }"
            "QPushButton:enabled { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0284c7,stop:1 #0ea5e9); "
            "color: #ffffff; border: 1px solid #38bdf8; }"
            "QPushButton:enabled:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0369a1,stop:1 #0284c7); }"
        )
        self.btn_enter.clicked.connect(self.accept)
        card_layout.addWidget(self.btn_enter)

        outer.addWidget(card)

    def _on_agree_toggled(self, checked: bool) -> None:
        self.chk_agree.setText(
            ("☑  Li e concordo com os termos acima" if checked else "☐  Li e concordo com os termos acima")
        )
        self.btn_enter.setEnabled(checked)

    @staticmethod
    def should_show(settings: dict) -> bool:
        return not settings.get("disclaimer_accepted", False)


class SeriesDetailDialog(QDialog):
    """Diálogo moderno para exibição de detalhes, temporadas e episódios de uma Série."""

    def __init__(
        self,
        series: VodItem,
        profile: Optional[SourceProfile],
        on_play_episode: Callable[[str, str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.series = series
        self.profile = profile
        self.on_play_episode = on_play_episode
        self.episodes_by_season: Dict[int, List[Dict[str, Any]]] = {}

        self.setWindowTitle(f"TV2All — {series.name}")
        self.resize(860, 560)
        self.setStyleSheet(
            """
            QDialog {
                background-color: #0b0f19;
                color: #f1f5f9;
            }
            QLabel {
                color: #f1f5f9;
            }
            QComboBox {
                background-color: #111827;
                color: #f8fafc;
                border: 1px solid #1e293b;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
                font-weight: 600;
            }
            QListWidget {
                background-color: #080c14;
                color: #f8fafc;
                border: 1px solid #1e293b;
                border-radius: 10px;
                padding: 6px;
            }
            QListWidget::item {
                padding: 10px 14px;
                border-radius: 8px;
                margin-bottom: 4px;
                background-color: #0f172a;
                border: 1px solid #1e293b;
            }
            QListWidget::item:hover {
                background-color: #1e293b;
                border-color: #38bdf8;
                color: #38bdf8;
            }
            QListWidget::item:selected {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0369a1);
                color: #ffffff;
                font-weight: 600;
                border-color: #38bdf8;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                border: 1px solid #38bdf8;
                border-radius: 10px;
                padding: 9px 18px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # 1. Header com Informações da Série
        header = QHBoxLayout()
        header.setSpacing(18)

        self.poster_lbl = QLabel()
        self.poster_lbl.setFixedSize(110, 160)
        self.poster_lbl.setStyleSheet("background: #0f172a; border: 1px solid #1e293b; border-radius: 10px;")
        self.poster_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_lbl.setText("Sem Capa")
        if self.series.poster_url:
            loader = ImageLoader.instance()
            def _cb(px: QPixmap) -> None:
                if not px.isNull():
                    self.poster_lbl.setPixmap(px.scaled(110, 160, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
                    self.poster_lbl.setText("")
            loader.load_async(self.series.poster_url, _cb, max_size=(110, 160))
        header.addWidget(self.poster_lbl)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(6)

        title_lbl = QLabel(self.series.name)
        title_lbl.setStyleSheet("font-size: 20px; font-weight: 800; color: #38bdf8;")
        title_lbl.setWordWrap(True)
        info_layout.addWidget(title_lbl)

        sub_info = QHBoxLayout()
        rating_str = f"⭐ {self.series.rating:.1f}/10" if self.series.rating > 0 else "⭐ Sem Avaliação"
        lbl_rate = QLabel(rating_str)
        lbl_rate.setStyleSheet("color: #fbbf24; font-weight: bold; font-size: 13px;")
        sub_info.addWidget(lbl_rate)

        if self.series.release_date:
            lbl_date = QLabel(f"📅 {self.series.release_date}")
            lbl_date.setStyleSheet("color: #94a3b8; font-size: 13px;")
            sub_info.addWidget(lbl_date)
        sub_info.addStretch()
        info_layout.addLayout(sub_info)

        plot_text = self.series.plot if self.series.plot else "Sinopse não informada pelo servidor."
        plot_lbl = QLabel(plot_text)
        plot_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; line-height: 1.4;")
        plot_lbl.setWordWrap(True)
        plot_lbl.setMaximumHeight(80)
        info_layout.addWidget(plot_lbl)
        info_layout.addStretch()

        header.addLayout(info_layout, 1)
        layout.addLayout(header)

        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background: #1e293b; border: none; max-height: 1px;")
        layout.addWidget(sep)

        # 2. Seletor de Temporada
        season_row = QHBoxLayout()
        lbl_season = QLabel("Temporada:")
        lbl_season.setStyleSheet("font-weight: bold; color: #38bdf8; font-size: 13px;")
        season_row.addWidget(lbl_season)

        self.season_combo = QComboBox()
        self.season_combo.currentIndexChanged.connect(self._on_season_changed)
        season_row.addWidget(self.season_combo, 1)

        self.lbl_status = QLabel("Carregando episódios...")
        self.lbl_status.setStyleSheet("color: #94a3b8; font-size: 12px;")
        season_row.addWidget(self.lbl_status)
        layout.addLayout(season_row)

        # 3. Lista de Episódios
        self.episode_list = QListWidget()
        self.episode_list.itemDoubleClicked.connect(self._on_episode_double_clicked)
        layout.addWidget(self.episode_list, 1)

        # 4. Ações
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_close = QPushButton("Fechar")
        btn_close.setStyleSheet("background: #1e293b; color: #94a3b8; border: 1px solid #334155; border-radius: 10px; padding: 9px 18px;")
        btn_close.clicked.connect(self.reject)
        btn_row.addWidget(btn_close)

        self.btn_play = QPushButton("▶  Assistir Episódio")
        self.btn_play.clicked.connect(self._play_current_selected_episode)
        btn_row.addWidget(self.btn_play)

        layout.addLayout(btn_row)

        # Dispara carregamento dos episódios
        QTimer.singleShot(40, self._load_episodes)

    def _load_episodes(self) -> None:
        if not self.profile or self.profile.source_type != "xtream":
            self.lbl_status.setText("Fonte sem suporte a episódios via API.")
            return

        try:
            client = XtreamClient(self.profile)
            data = client.series_info(self.series.stream_id)
            if not isinstance(data, dict):
                self.lbl_status.setText("Não foi possível carregar os episódios.")
                return

            episodes_raw = data.get("episodes", {})
            if isinstance(episodes_raw, list):
                self.episodes_by_season = {1: episodes_raw}
            elif isinstance(episodes_raw, dict):
                self.episodes_by_season = {}
                for s_key, eps in episodes_raw.items():
                    try:
                        s_num = int(s_key)
                    except ValueError:
                        s_num = 1
                    if isinstance(eps, list):
                        self.episodes_by_season[s_num] = eps

            self.season_combo.blockSignals(True)
            self.season_combo.clear()
            sorted_seasons = sorted(self.episodes_by_season.keys())
            for s_num in sorted_seasons:
                eps_count = len(self.episodes_by_season[s_num])
                self.season_combo.addItem(f"Temporada {s_num} ({eps_count} Episódios)", s_num)
            self.season_combo.blockSignals(False)

            if sorted_seasons:
                self.lbl_status.setText(f"{len(sorted_seasons)} temporada(s) disponível(is)")
                self._populate_episodes(sorted_seasons[0])
            else:
                self.lbl_status.setText("Nenhum episódio retornado pelo servidor.")
        except Exception as exc:
            self.lbl_status.setText(f"Erro: {exc}")

    def _on_season_changed(self, index: int) -> None:
        s_num = self.season_combo.currentData()
        if s_num is not None:
            self._populate_episodes(s_num)

    def _populate_episodes(self, season_num: int) -> None:
        self.episode_list.clear()
        episodes = self.episodes_by_season.get(season_num, [])
        for ep in episodes:
            ep_id = str(ep.get("id", ""))
            ep_num = ep.get("episode_num", 1)
            title = str(ep.get("title", f"Episódio {ep_num}")).strip()
            ext = str(ep.get("container_extension", "mp4"))
            
            display_text = f"▶  Episódio {ep_num}: {title}"
            duration = ep.get("info", {}).get("duration_secs") if isinstance(ep.get("info"), dict) else None
            if duration:
                try:
                    mins = int(duration) // 60
                    display_text += f" ({mins} min)"
                except Exception:
                    pass

            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, (season_num, ep_num, title, ep_id, ext))
            self.episode_list.addItem(item)

        if self.episode_list.count() > 0:
            self.episode_list.setCurrentRow(0)

    def _on_episode_double_clicked(self, item: QListWidgetItem) -> None:
        self._play_current_selected_episode()

    def _play_current_selected_episode(self) -> None:
        item = self.episode_list.currentItem()
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        season_num, ep_num, title, ep_id, ext = data
        if not self.profile or not self.profile.password:
            return

        url = build_xtream_stream_url(self.profile.source, "series", self.profile.username, self.profile.password, ep_id, ext)
        ep_name = f"{self.series.name} - T{season_num:02d}E{ep_num:02d} - {title}"
        self.on_play_episode(ep_name, url)
        self.accept()


class ModernSplashScreen(QWidget):
    """Tela de abertura cinematográfica e minimalista TV2All."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.SplashScreen
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(520, 340)

        # Centraliza perfeitamente no monitor
        screen = QApplication.primaryScreen()
        if screen:
            screen_geo = screen.geometry()
            x = (screen_geo.width() - self.width()) // 2
            y = (screen_geo.height() - self.height()) // 2
            self.move(x, y)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # Cartão escuro minimalista de alto luxo
        self.card = QFrame(self)
        self.card.setStyleSheet(
            """
            QFrame {
                background-color: #080a0f;
                border: 1px solid #1a2234;
                border-radius: 20px;
            }
            """
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(40)
        shadow.setColor(QColor(0, 0, 0, 230))
        shadow.setOffset(0, 10)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(36, 32, 36, 28)
        card_layout.setSpacing(10)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Logo TV2All Centralizada em Alta Resolução
        logo_path = Path(__file__).resolve().parents[1] / "data" / "assets" / "tv2all_logo.jpg"
        lbl_logo = QLabel()
        if logo_path.exists():
            pix = QPixmap(str(logo_path)).scaled(
                92, 92, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            lbl_logo.setPixmap(pix)
            lbl_logo.setStyleSheet("border: none; background: transparent;")
        else:
            lbl_logo.setText("📺")
            lbl_logo.setStyleSheet("color: #38bdf8; font-size: 48px; border: none; background: transparent;")
        lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(lbl_logo)

        # Título TV2All
        lbl_title = QLabel("TV2All")
        lbl_title.setStyleSheet(
            "color: #ffffff; font-size: 30px; font-weight: 900; letter-spacing: 5px; font-family: 'Segoe UI', sans-serif; border: none; background: transparent;"
        )
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(lbl_title)

        # Subtítulo com o site oficial
        lbl_sub = QLabel("tv2all.com.br")
        lbl_sub.setStyleSheet(
            "color: #38bdf8; font-size: 12px; font-weight: 700; letter-spacing: 2px; border: none; background: transparent;"
        )
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(lbl_sub)

        card_layout.addSpacing(16)

        # Barra de Progresso Ultra-Fina e Minimalista (Estilo Apple / Cinema)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(10)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setStyleSheet(
            """
            QProgressBar {
                background-color: #161e2e;
                border: none;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00d2ff, stop:1 #3a7bd5);
                border-radius: 2px;
            }
            """
        )
        card_layout.addWidget(self.progress_bar)

        card_layout.addSpacing(6)

        # Status Discreto e Elegante
        status_box = QHBoxLayout()
        self.lbl_status = QLabel("Carregando TV2All...")
        self.lbl_status.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 500; border: none; background: transparent;")
        
        self.lbl_info = QLabel("10%")
        self.lbl_info.setStyleSheet("color: #475569; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        
        status_box.addWidget(self.lbl_status)
        status_box.addStretch()
        status_box.addWidget(self.lbl_info)
        card_layout.addLayout(status_box)

        main_layout.addWidget(self.card)

    def set_progress(self, value: int, message: str) -> None:
        self.progress_bar.setValue(value)
        self.lbl_status.setText(message)
        self.lbl_info.setText(f"{value}%")
        QApplication.processEvents()

    def finish_splash(self, main_window: QMainWindow) -> None:
        self.set_progress(100, "Pronto!")
        QTimer.singleShot(250, self.close)


class ProPlayerWindow(QMainWindow):
    """
    TV2All Player Pro - Reprodutor e Gerenciador de Mídia de Alto Desempenho.
    Inspirado nos melhores recursos de TiviMate e OTT Navigator.
    Website: tv2all.com.br
    """

    def __init__(self, splash_callback: Optional[Callable[[int, str], None]] = None) -> None:
        super().__init__()
        self.setWindowTitle("TV2All — Ultimate IPTV Player (tv2all.com.br)")
        self.resize(1280, 768)

        self.project_root = Path(__file__).resolve().parents[1]
        
        # Define ícone oficial da janela do TV2All
        logo_path = self.project_root / "data" / "assets" / "tv2all_logo.jpg"
        if logo_path.exists():
            self.setWindowIcon(QIcon(str(logo_path)))

        if splash_callback:
            splash_callback(15, "Inicializando motor de mídia TV2All e aceleração...")

        self.project_root = Path(__file__).resolve().parents[1]
        self.sources_path = self.project_root / "data" / "player_sources.json"
        self.source_store = SourceStore(self.sources_path)
        self.mpv = LibMpvPlayer(self.project_root / "runtime")
        self.multiview_manager = MultiviewPlayerManager(self.project_root / "runtime")

        self.epg_store = EpgStore()
        self.parental_manager = ParentalManager()
        self.tmdb = TmdbClient()
        self.buffer_config = NetworkBufferConfig()
        self.catalog_loader = CatalogLoader()

        self.channels: List[Channel] = []
        self.current_channel_index: int = -1
        self.vod_movies: List[VodItem] = []
        self.vod_series: List[VodItem] = []
        self.movie_categories: Dict[str, str] = {}
        self.series_categories: Dict[str, str] = {}
        self.parental_unlocked: bool = False
        self.current_volume: int = 100
        self.is_muted: bool = False
        self.editing_source_index: Optional[int] = None
        self.channel_number_buffer: str = ""
        self.channel_number_timer = QTimer(self)
        self.channel_number_timer.setInterval(1200)
        self.channel_number_timer.timeout.connect(self._commit_numeric_zapping)

        # Flag de controle de tela cheia (mais confiável que isFullScreen() no primeiro frame)
        self._fs_active: bool = False

        # Configurações de proporção de aspecto (aspect ratio)
        self.ASPECT_RATIOS = [
            ("16:9", "16:9", "16:9 (Widescreen)"),
            ("4:3", "4:3", "4:3 (TV Clássica)"),
            ("21:9", "2.35:1", "21:9 (Cinema Ultrawide)"),
            ("Auto", "-1", "Automática (Original)"),
        ]
        self._current_aspect_idx: int = 0

        # Timer para auto-recolher a barra OSD em Tela Cheia após inatividade
        self.osd_hide_timer = QTimer(self)
        self.osd_hide_timer.setSingleShot(True)
        self.osd_hide_timer.timeout.connect(self._auto_hide_osd)

        # Timer watchdog: detecta stream parado e tenta reconectar automaticamente
        self._watchdog_timer = QTimer(self)
        self._watchdog_timer.setInterval(8000)  # verifica a cada 8s
        self._watchdog_timer.timeout.connect(self._watchdog_check)
        self._watchdog_failures = 0
        self._current_channel_for_watchdog: Optional["Channel"] = None

        if splash_callback:
            splash_callback(30, "Construindo interface gráfica moderna...")

        self._build_ui()

        if splash_callback:
            splash_callback(50, "Carregando fontes salvas e DNS Anti-Bloqueio...")

        self._load_cached_profiles(splash_callback=splash_callback)
        self.setMouseTracking(True)
        # Ativa mouse tracking em todos os widgets filhos relevantes
        self.centralWidget().setMouseTracking(True) if self.centralWidget() else None
        qApp = QApplication.instance()
        if qApp:
            qApp.installEventFilter(self)

    def _build_ui(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow {
                background-color: #080a0f;
                color: #f1f5f9;
                font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            }
            QToolBar {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #111827, stop:1 #0b0f19);
                border-bottom: 1px solid #1e293b;
                padding: 8px 12px;
                spacing: 8px;
            }
            QToolButton {
                background: #111827;
                color: #94a3b8;
                font-weight: 600;
                font-size: 13px;
                padding: 8px 16px;
                border-radius: 8px;
                border: 1px solid #1e293b;
            }
            QToolButton:hover {
                background: #1e293b;
                color: #38bdf8;
                border: 1px solid #38bdf8;
            }
            QToolButton:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                color: #ffffff;
                font-weight: 700;
                border: 1px solid #38bdf8;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0284c7);
                color: #ffffff;
                border: 1px solid #0369a1;
                padding: 7px 14px;
                border-radius: 8px;
                font-weight: 600;
                font-size: 12px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border: 1px solid #38bdf8;
            }
            QPushButton:pressed {
                background-color: #0369a1;
            }
            QPushButton#btn_fav {
                background: #78350f;
                color: #fef3c7;
                border: 1px solid #b45309;
            }
            QPushButton#btn_fav:hover {
                background: #b45309;
                color: #ffffff;
                border: 1px solid #f59e0b;
            }
            QPushButton#btn_parental {
                background: #1e293b;
                color: #cbd5e1;
                border: 1px solid #334155;
            }
            QPushButton#btn_parental:hover {
                background: #334155;
                color: #ffffff;
            }
            QPushButton#danger {
                background: #991b1b;
                border: 1px solid #dc2626;
                color: #ffffff;
            }
            QPushButton#danger:hover {
                background: #dc2626;
            }
            QLineEdit, QComboBox, QSpinBox {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #1e293b;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #38bdf8;
                background-color: #111c33;
            }
            QListWidget {
                background-color: #0a0e17;
                color: #f8fafc;
                border: 1px solid #1a2234;
                border-radius: 10px;
                padding: 6px;
            }
            QListWidget::item {
                padding: 9px 12px;
                border-radius: 8px;
                margin-bottom: 3px;
            }
            QListWidget::item:hover {
                background-color: #162032;
                color: #38bdf8;
            }
            QListWidget::item:selected {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0369a1);
                color: #ffffff;
                font-weight: 600;
            }
            QListWidget#vod_grid {
                background-color: #080a0f;
                border: none;
            }
            QListWidget#vod_grid::item {
                padding: 6px;
                border-radius: 10px;
                margin: 6px;
                background: #0f172a;
                border: 1px solid #1e293b;
            }
            QListWidget#vod_grid::item:hover {
                background: #1e293b;
                border: 1px solid #38bdf8;
            }
            QListWidget#vod_grid::item:selected {
                background: #0284c7;
                border: 1px solid #38bdf8;
            }
            QTableWidget {
                background-color: #0f172a;
                color: #f8fafc;
                gridline-color: #1e293b;
                border: 1px solid #1e293b;
                border-radius: 10px;
            }
            QTableWidget::item:selected {
                background-color: #0369a1;
            }
            QHeaderView::section {
                background-color: #1e293b;
                color: #94a3b8;
                font-weight: 600;
                padding: 8px;
                border: none;
            }
            QLabel#video_screen {
                background-color: #020408;
                color: #475569;
                font-size: 20px;
                font-weight: bold;
                border-radius: 10px;
            }
            QGroupBox {
                border: 1px solid #1e293b;
                border-radius: 10px;
                margin-top: 14px;
                font-weight: bold;
                color: #38bdf8;
                padding-top: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 14px;
                padding: 0 6px;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
            QSlider::groove:horizontal {
                border: none;
                height: 6px;
                background: #1e293b;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #ffffff;
                border: 2px solid #38bdf8;
                width: 14px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 8px;
            }
            QSlider::handle:horizontal:hover {
                background: #38bdf8;
            }
            QScrollBar:vertical {
                background: #080a0f;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #1e293b;
                min-height: 24px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: #38bdf8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            """
        )

        self.main_toolbar = QToolBar("Navegação Principal")
        self.main_toolbar.setMovable(False)
        self.addToolBar(self.main_toolbar)

        self.act_live = QAction("📺 TV Ao Vivo", self)
        self.act_live.triggered.connect(lambda: self.pages.setCurrentWidget(self.live_page))
        self.main_toolbar.addAction(self.act_live)

        self.act_vod = QAction("🎬 Filmes & Séries", self)
        self.act_vod.triggered.connect(lambda: self.pages.setCurrentWidget(self.vod_page))
        self.main_toolbar.addAction(self.act_vod)

        self.act_epg = QAction("📅 Grade EPG", self)
        self.act_epg.triggered.connect(lambda: self.pages.setCurrentWidget(self.epg_page))
        self.main_toolbar.addAction(self.act_epg)

        self.act_multi = QAction("🔲 Multiview (4 Telas)", self)
        self.act_multi.triggered.connect(lambda: self.pages.setCurrentWidget(self.multiview_page))
        self.main_toolbar.addAction(self.act_multi)

        self.act_settings = QAction("⚙️ Configurações", self)
        self.act_settings.triggered.connect(lambda: self.pages.setCurrentWidget(self.settings_page))
        self.main_toolbar.addAction(self.act_settings)

        self.act_refresh = QAction("🔄 Atualizar Lista", self)
        self.act_refresh.setToolTip("Recarregar canais, filmes e séries do servidor")
        self.act_refresh.triggered.connect(self._force_refresh_current_profile)
        self.main_toolbar.addAction(self.act_refresh)

        self.pages = QStackedWidget()
        self.live_page = self._build_live_page()
        self.vod_page = self._build_vod_page()
        self.epg_page = self._build_epg_page()
        self.multiview_page = self._build_multiview_page()
        self.settings_page = self._build_settings_page()

        self.pages.addWidget(self.live_page)
        self.pages.addWidget(self.vod_page)
        self.pages.addWidget(self.epg_page)
        self.pages.addWidget(self.multiview_page)
        self.pages.addWidget(self.settings_page)

        self.setCentralWidget(self.pages)
        self.main_statusbar = QStatusBar()
        self.setStatusBar(self.main_statusbar)
        self.statusBar().showMessage("TV2All Pronto · Modo Ultra Desempenho · tv2all.com.br")

    def _build_live_page(self) -> QWidget:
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
        self.btn_pause.setToolTip("Pausar / Continuar (Espaço)")
        self.btn_pause.setFixedSize(_S + 10, _S)
        self.btn_pause.setStyleSheet(_BTN_PLAY)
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
        btn_fav_chan = QPushButton("★")
        btn_fav_chan.setToolTip("Favoritar Canal (F5)")
        btn_fav_chan.setFixedSize(_S, _S)
        btn_fav_chan.setStyleSheet(_BTN_FAV)
        btn_fav_chan.clicked.connect(self._toggle_current_favorite)
        osd_layout.addWidget(btn_fav_chan)

        osd_layout.addWidget(_sep())

        # ---- Grupo 3: Volume ----
        self.btn_mute = QPushButton("◄)")
        self.btn_mute.setToolTip("Mutar Áudio (M)")
        self.btn_mute.setFixedSize(_S, _S)
        self.btn_mute.setStyleSheet(_BTN)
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

    def _build_epg_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)

        header = QHBoxLayout()
        title = QLabel("📅 Grade de Programação Interativa (Timeline Grid)")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #38bdf8;")
        header.addWidget(title)

        btn_refresh_epg = QPushButton("🔄 Atualizar XMLTV")
        btn_refresh_epg.clicked.connect(self._sync_epg_data)
        header.addWidget(btn_refresh_epg)
        layout.addLayout(header)

        self.epg_table = QTableWidget()
        self.epg_table.setColumnCount(4)
        self.epg_table.setHorizontalHeaderLabels(["Canal", "Horário", "Programa", "Catch-up / Replay"])
        self.epg_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.epg_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.epg_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.epg_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.epg_table.itemDoubleClicked.connect(self._on_epg_item_clicked)
        layout.addWidget(self.epg_table)

        return page

    def _build_vod_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        tab_widget = QTabWidget()
        tab_widget.setStyleSheet(
            "QTabBar::tab { background: #121824; color: #cbd5e1; padding: 10px 24px; border-top-left-radius: 6px; border-top-right-radius: 6px; font-weight: bold; } "
            "QTabBar::tab:selected { background: #0284c7; color: white; }"
        )

        # ==================== ABA FILMES ====================
        movies_tab = QWidget()
        m_layout = QVBoxLayout(movies_tab)
        m_layout.setContentsMargins(0, 8, 0, 0)
        m_layout.setSpacing(6)

        # Barra de Pesquisa de Filmes
        m_top = QHBoxLayout()
        self.movie_search = QLineEdit()
        self.movie_search.setPlaceholderText("🔍 Buscar filme por título...")
        self.movie_search.textChanged.connect(self._filter_movies)
        m_top.addWidget(self.movie_search, 3)

        self.lbl_movies_total = QLabel("Total: 0 filmes")
        self.lbl_movies_total.setStyleSheet("color: #94a3b8; font-weight: bold; padding-right: 8px;")
        m_top.addWidget(self.lbl_movies_total)
        m_layout.addLayout(m_top)

        # Splitter de Filmes (Categorias à Esquerda | Grade de Cards à Direita)
        m_splitter = QSplitter(Qt.Orientation.Horizontal)

        m_cat_widget = QWidget()
        m_cat_layout = QVBoxLayout(m_cat_widget)
        m_cat_layout.setContentsMargins(0, 0, 0, 0)
        lbl_mcat = QLabel("📂 Categorias de Filmes")
        lbl_mcat.setStyleSheet("font-weight: bold; color: #38bdf8; font-size: 13px; padding: 4px;")
        m_cat_layout.addWidget(lbl_mcat)

        self.movie_category_list = QListWidget()
        self.movie_category_list.itemClicked.connect(self._on_movie_category_selected)
        m_cat_layout.addWidget(self.movie_category_list)
        m_splitter.addWidget(m_cat_widget)

        # Grade de Posters (Cards de Filmes)
        self.movie_grid = QListWidget()
        self.movie_grid.setObjectName("vod_grid")
        self.movie_grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.movie_grid.setIconSize(QSize(150, 225))
        self.movie_grid.setGridSize(QSize(170, 280))
        self.movie_grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.movie_grid.setWordWrap(True)
        self.movie_grid.itemDoubleClicked.connect(self._play_movie)
        m_splitter.addWidget(self.movie_grid)

        m_splitter.setStretchFactor(0, 1)
        m_splitter.setStretchFactor(1, 4)
        m_splitter.setSizes([240, 960])
        m_layout.addWidget(m_splitter, 1)
        tab_widget.addTab(movies_tab, "🎬 Filmes (VOD)")

        # ==================== ABA SÉRIES ====================
        series_tab = QWidget()
        s_layout = QVBoxLayout(series_tab)
        s_layout.setContentsMargins(0, 8, 0, 0)
        s_layout.setSpacing(6)

        # Barra de Pesquisa de Séries
        s_top = QHBoxLayout()
        self.series_search = QLineEdit()
        self.series_search.setPlaceholderText("🔍 Buscar série por título...")
        self.series_search.textChanged.connect(self._filter_series)
        s_top.addWidget(self.series_search, 3)

        self.lbl_series_total = QLabel("Total: 0 séries")
        self.lbl_series_total.setStyleSheet("color: #94a3b8; font-weight: bold; padding-right: 8px;")
        s_top.addWidget(self.lbl_series_total)
        s_layout.addLayout(s_top)

        # Splitter de Séries (Categorias à Esquerda | Grade de Cards à Direita)
        s_splitter = QSplitter(Qt.Orientation.Horizontal)

        s_cat_widget = QWidget()
        s_cat_layout = QVBoxLayout(s_cat_widget)
        s_cat_layout.setContentsMargins(0, 0, 0, 0)
        lbl_scat = QLabel("📂 Categorias de Séries")
        lbl_scat.setStyleSheet("font-weight: bold; color: #38bdf8; font-size: 13px; padding: 4px;")
        s_cat_layout.addWidget(lbl_scat)

        self.series_category_list = QListWidget()
        self.series_category_list.itemClicked.connect(self._on_series_category_selected)
        s_cat_layout.addWidget(self.series_category_list)
        s_splitter.addWidget(s_cat_widget)

        # Grade de Posters (Cards de Séries)
        self.series_grid = QListWidget()
        self.series_grid.setObjectName("vod_grid")
        self.series_grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.series_grid.setIconSize(QSize(150, 225))
        self.series_grid.setGridSize(QSize(170, 280))
        self.series_grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.series_grid.setWordWrap(True)
        self.series_grid.itemDoubleClicked.connect(self._show_series_details)
        s_splitter.addWidget(self.series_grid)

        s_splitter.setStretchFactor(0, 1)
        s_splitter.setStretchFactor(1, 4)
        s_splitter.setSizes([240, 960])
        s_layout.addWidget(s_splitter, 1)
        tab_widget.addTab(series_tab, "📺 Séries de TV")

        layout.addWidget(tab_widget)
        return page

    def _build_multiview_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)

        top_controls = QHBoxLayout()
        title = QLabel("🔲 Modo Multiview (Até 4 Telas Simultâneas)")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #38bdf8;")
        top_controls.addWidget(title)

        self.grid_mode_combo = QComboBox()
        self.grid_mode_combo.addItem("2 Telas (1x2 Split)", 2)
        self.grid_mode_combo.addItem("4 Telas (2x2 Quad)", 4)
        self.grid_mode_combo.currentIndexChanged.connect(self._rebuild_multiview_grid)
        top_controls.addWidget(self.grid_mode_combo)

        btn_stop_all = QPushButton("⏹ Parar Multiview")
        btn_stop_all.setObjectName("danger")
        btn_stop_all.clicked.connect(self.multiview_manager.stop_all)
        top_controls.addWidget(btn_stop_all)

        layout.addLayout(top_controls)

        self.multi_grid_layout = QGridLayout()
        self.multi_screens: List[QLabel] = []
        self.multi_combos: List[QComboBox] = []

        grid_container = QWidget()
        grid_container.setLayout(self.multi_grid_layout)
        layout.addWidget(grid_container, 1)

        self._rebuild_multiview_grid()
        return page

    def _rebuild_multiview_grid(self) -> None:
        # Limpa widgets existentes no grid
        for i in reversed(range(self.multi_grid_layout.count())):
            item = self.multi_grid_layout.itemAt(i)
            if item and item.widget():
                item.widget().setParent(None)

        self.multi_screens.clear()
        self.multi_combos.clear()
        num_screens = self.grid_mode_combo.currentData() or 4
        cols = 2 if num_screens <= 4 else 3

        for i in range(num_screens):
            slot_widget = QFrame()
            slot_widget.setStyleSheet("background-color: #121824; border: 1px solid #334155; border-radius: 8px;")
            slot_layout = QVBoxLayout(slot_widget)
            slot_layout.setContentsMargins(6, 6, 6, 6)

            header_box = QHBoxLayout()
            lbl_slot = QLabel(f"Slot {i + 1}")
            lbl_slot.setStyleSheet("font-weight: bold; color: #38bdf8;")
            header_box.addWidget(lbl_slot)

            combo_chan = QComboBox()
            combo_chan.addItem("-- Escolha o canal --", "")
            for ch in self.channels:
                combo_chan.addItem(ch.name, ch.url)
            header_box.addWidget(combo_chan, 1)
            self.multi_combos.append(combo_chan)

            btn_audio = QPushButton(f"🔊 Áudio {i + 1}")
            btn_audio.clicked.connect(lambda _, slot=i: self.multiview_manager.set_focus_audio(slot))
            header_box.addWidget(btn_audio)

            slot_layout.addLayout(header_box)

            screen = QLabel("Sem sinal")
            screen.setObjectName("video_screen")
            screen.setAlignment(Qt.AlignmentFlag.AlignCenter)
            slot_layout.addWidget(screen, 1)
            self.multi_screens.append(screen)

            # Ao selecionar o canal no combo, reproduz no respectivo slot
            combo_chan.currentIndexChanged.connect(
                lambda idx, slot=i, cmb=combo_chan, scr=screen: self._play_multiview_slot(slot, cmb, scr)
            )

            r = i // cols
            c = i % cols
            self.multi_grid_layout.addWidget(slot_widget, r, c)

    def _play_multiview_slot(self, slot: int, combo: QComboBox, screen: QLabel) -> None:
        url = combo.currentData()
        if not url:
            self.multiview_manager.stop_slot(slot)
            screen.setText("Sem sinal")
            return
        try:
            screen.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
            wid = int(screen.winId())
            play_url, extra_opts = resolve_url_with_custom_dns(url)
            self.multiview_manager.play_slot(slot, wid, play_url, extra_opts)
            screen.setText("")
        except Exception as exc:
            screen.setText(f"Erro: {exc}")

    def _build_settings_page(self) -> QWidget:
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

    def _on_source_type_change(self) -> None:
        st = self.combo_src_type.currentData()
        if st == "stalker":
            self.inp_src_user.setPlaceholderText("Endereço MAC (ex: 00:1A:79:B1:22:33)")
            self.inp_src_pass.setEnabled(False)
        elif st == "xtream":
            self.inp_src_user.setPlaceholderText("Usuário Xtream")
            self.inp_src_pass.setEnabled(True)
        else:
            self.inp_src_user.setPlaceholderText("Opcional")
            self.inp_src_pass.setEnabled(False)

    def _on_dns_preset_changed(self) -> None:
        mode = self.combo_dns.currentData()
        if mode == "cloudflare":
            self.inp_custom_dns.setText("1.1.1.1, 1.0.0.1")
            self.inp_custom_dns.setEnabled(False)
        elif mode == "google":
            self.inp_custom_dns.setText("8.8.8.8, 8.8.4.4")
            self.inp_custom_dns.setEnabled(False)
        elif mode == "quad9":
            self.inp_custom_dns.setText("9.9.9.9, 149.112.112.112")
            self.inp_custom_dns.setEnabled(False)
        elif mode == "custom":
            self.inp_custom_dns.setEnabled(True)
        else:  # system
            self.inp_custom_dns.setText("Padrão do Sistema")
            self.inp_custom_dns.setEnabled(False)

    def _apply_dns_settings(self) -> None:
        mode = self.combo_dns.currentData()
        if mode == "system":
            set_custom_dns_servers(None)
            self.source_store.settings["dns_mode"] = "system"
            self.source_store.settings["dns_servers"] = []
            self.source_store.save()
            self.statusBar().showMessage("DNS redefinido para o padrão do Sistema.")
            QMessageBox.information(self, "DNS Aplicado", "O Player agora usará o resolvedor de DNS padrão do Sistema.")
        else:
            raw_ips = self.inp_custom_dns.text()
            ips = [ip.strip() for ip in raw_ips.split(",") if ip.strip()]
            if not ips:
                QMessageBox.warning(self, "DNS Inválido", "Informe pelo menos um IP de servidor DNS válido.")
                return
            set_custom_dns_servers(ips)
            self.source_store.settings["dns_mode"] = mode
            self.source_store.settings["dns_servers"] = ips
            self.source_store.save()
            self.statusBar().showMessage(f"DNS Anti-Bloqueio ativado e salvo: {', '.join(ips)}")
            QMessageBox.information(
                self,
                "DNS Aplicado com Sucesso",
                f"Resolvedor de DNS Anti-Bloqueio salvo com os servidores:\n{', '.join(ips)}"
            )

    def _save_new_source(self) -> None:
        name = self.inp_src_name.text().strip()
        st = self.combo_src_type.currentData()
        url = self.inp_src_url.text().strip()
        user = self.inp_src_user.text().strip() or None
        pwd = self.inp_src_pass.text().strip() or None

        if not name or not url:
            QMessageBox.warning(self, "Campos obrigatórios", "Informe o Nome e a URL/Servidor.")
            return

        try:
            profile = SourceProfile(name=name, source_type=st, source=url, username=user, password=pwd)
            if self.editing_source_index is not None:
                self.source_store.update(self.editing_source_index, profile)
                self.editing_source_index = None
                self.btn_add_source.setText("➕ Salvar e Carregar Fonte")
                self.btn_cancel_edit.setVisible(False)
                msg_action = "atualizada"
            else:
                self.source_store.add(profile)
                msg_action = "configurada"

            self._update_saved_sources_table()
            self._load_profile_data(profile)
            self.inp_src_name.clear()
            self.inp_src_url.clear()
            self.inp_src_user.clear()
            self.inp_src_pass.clear()
            QMessageBox.information(self, "Sucesso", f"Fonte '{name}' {msg_action} e sincronizada!")
        except Exception as exc:
            QMessageBox.critical(self, "Erro na fonte", str(exc))

    def _edit_source_profile(self, index: int) -> None:
        if 0 <= index < len(self.source_store.profiles):
            prof = self.source_store.profiles[index]
            self.editing_source_index = index
            self.inp_src_name.setText(prof.name)
            
            # Localiza o tipo de protocolo no combo
            idx_type = self.combo_src_type.findData(prof.source_type)
            if idx_type >= 0:
                self.combo_src_type.setCurrentIndex(idx_type)
            
            self.inp_src_url.setText(prof.source)
            self.inp_src_user.setText(prof.username or "")
            self.inp_src_pass.setText(prof.password or "")

            self.btn_add_source.setText("💾 Salvar Alterações")
            self.btn_cancel_edit.setVisible(True)
            self.inp_src_name.setFocus()
            self.statusBar().showMessage(f"Editando fonte: {prof.name}")

    def _cancel_editing_source(self) -> None:
        self.editing_source_index = None
        self.inp_src_name.clear()
        self.inp_src_url.clear()
        self.inp_src_user.clear()
        self.inp_src_pass.clear()
        self.btn_add_source.setText("➕ Salvar e Carregar Fonte")
        self.btn_cancel_edit.setVisible(False)
        self.statusBar().showMessage("Edição cancelada.")

    def _update_saved_sources_table(self) -> None:
        self.table_sources.setRowCount(0)
        for idx, prof in enumerate(self.source_store.profiles):
            self.table_sources.insertRow(idx)
            self.table_sources.setItem(idx, 0, QTableWidgetItem(prof.name))
            self.table_sources.setItem(idx, 1, QTableWidgetItem(prof.source_type.upper()))
            self.table_sources.setItem(idx, 2, QTableWidgetItem(prof.source))

            actions_box = QWidget()
            a_layout = QHBoxLayout(actions_box)
            a_layout.setContentsMargins(4, 2, 4, 2)
            a_layout.setSpacing(6)

            btn_load = QPushButton("Carregar")
            btn_load.clicked.connect(lambda _, p=prof: self._load_profile_data(p))
            a_layout.addWidget(btn_load)

            btn_edit = QPushButton("✏️ Editar")
            btn_edit.clicked.connect(lambda _, i=idx: self._edit_source_profile(i))
            a_layout.addWidget(btn_edit)

            btn_del = QPushButton("Excluir")
            btn_del.setObjectName("danger")
            btn_del.clicked.connect(lambda _, i=idx: self._delete_source_profile(i))
            a_layout.addWidget(btn_del)

            self.table_sources.setCellWidget(idx, 3, actions_box)

    def _delete_source_profile(self, index: int) -> None:
        if 0 <= index < len(self.source_store.profiles):
            prof = self.source_store.profiles[index]
            resp = QMessageBox.question(
                self,
                "Excluir Fonte",
                f"Deseja realmente remover a fonte '{prof.name}'?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if resp == QMessageBox.StandardButton.Yes:
                if self.editing_source_index == index:
                    self._cancel_editing_source()
                self.source_store.remove(index)
                self._update_saved_sources_table()
                self.statusBar().showMessage(f"Fonte '{prof.name}' removida.")

    def _load_cached_profiles(self, splash_callback: Optional[Callable[[int, str], None]] = None) -> None:
        # Restaura configuração de DNS salva
        saved_dns_mode = self.source_store.settings.get("dns_mode", "cloudflare")
        saved_dns_servers = self.source_store.settings.get("dns_servers")
        idx_dns = self.combo_dns.findData(saved_dns_mode)
        if idx_dns >= 0:
            self.combo_dns.setCurrentIndex(idx_dns)
            if saved_dns_mode == "custom" and saved_dns_servers:
                self.inp_custom_dns.setText(", ".join(saved_dns_servers))
        
        if saved_dns_mode == "system":
            set_custom_dns_servers(None)
        elif saved_dns_servers:
            set_custom_dns_servers(saved_dns_servers)

        # Atualiza a tabela de fontes salvas
        self._update_saved_sources_table()
        # Se houver fontes salvas pelo usuário, carrega a mais recente automaticamente
        if self.source_store.profiles:
            latest_profile = self.source_store.profiles[-1]
            try:
                if splash_callback:
                    splash_callback(60, f"Conectando a {latest_profile.name}...")
                self._load_profile_data(latest_profile, splash_callback=splash_callback)
                return
            except Exception:
                pass

        # Fallback: carrega lista demo caso não haja perfis cadastrados
        demo_path = self.project_root / "data" / "demo_playlist.m3u"
        if demo_path.exists():
            try:
                if splash_callback:
                    splash_callback(75, "Carregando canais locais...")
                self.channels = load_playlist(str(demo_path))
                self._update_channels_ui()
            except Exception:
                pass

    def _force_refresh_current_profile(self) -> None:
        if self.source_store.profiles:
            active_prof = self.source_store.profiles[-1]
            clear_catalog_cache(active_prof.source + (active_prof.username or ""))
            self.statusBar().showMessage(f"Sincronizando {active_prof.name} do servidor...")
            self._load_profile_data(active_prof, force_refresh=True)
            QMessageBox.information(self, "Lista Atualizada", f"Canais, filmes e séries de '{active_prof.name}' foram sincronizados!")

    def _load_profile_data(
        self,
        profile: SourceProfile,
        splash_callback: Optional[Callable[[int, str], None]] = None,
        force_refresh: bool = False,
    ) -> None:
        self.active_profile = profile
        self.statusBar().showMessage(f"Conectando a {profile.name}...")
        try:
            result = self.catalog_loader.load(profile, splash_callback=splash_callback, force_refresh=force_refresh)
            self.channels = result.channels
            self.movie_categories = result.movie_categories
            self.series_categories = result.series_categories
            self.vod_movies = result.vod_movies
            self.vod_series = result.vod_series
            self._update_channels_ui()
            self._update_vod_ui()
            self._rebuild_multiview_grid()
            if result.from_cache:
                self.statusBar().showMessage(f"{len(self.channels)} canais e {len(self.vod_movies)} filmes carregados (Cache local)")
            else:
                self.statusBar().showMessage(f"{len(self.channels)} canais carregados de {profile.name}")
        except Exception as exc:
            self.statusBar().showMessage(f"Falha ao sincronizar {profile.name}: {exc}")

    def _update_channels_ui(self) -> None:
        self.live_category_list.clear()

        visible = self.parental_manager.filter_channels(
            self.channels,
            unlocked=self.parental_unlocked,
            title_attr="name",
            group_attr="group",
        )

        # Contagem por categoria
        cat_counts: Dict[str, int] = {}
        for c in visible:
            g = c.group or "Sem Categoria"
            cat_counts[g] = cat_counts.get(g, 0) + 1

        # Item "Todos os Canais"
        all_item = QListWidgetItem(f"🌐 Todos os Canais ({len(visible)})")
        all_item.setData(Qt.ItemDataRole.UserRole, "")
        self.live_category_list.addItem(all_item)

        for g in sorted(cat_counts.keys()):
            item = QListWidgetItem(f"{g} ({cat_counts[g]})")
            item.setData(Qt.ItemDataRole.UserRole, g)
            self.live_category_list.addItem(item)

        self.live_category_list.setCurrentRow(0)
        self._filter_channels()

    def _on_live_category_selected(self, item: QListWidgetItem) -> None:
        self._filter_channels()

    def _filter_channels(self) -> None:
        self.channel_list.clear()
        term = self.search_input.text().casefold().strip()
        
        sel_cat_item = self.live_category_list.currentItem()
        cat = sel_cat_item.data(Qt.ItemDataRole.UserRole) if sel_cat_item else ""

        visible = self.parental_manager.filter_channels(
            self.channels,
            unlocked=self.parental_unlocked,
            title_attr="name",
            group_attr="group",
        )

        image_loader = ImageLoader.instance()
        rendered_count = 0
        logo_placeholder = image_loader.get_logo_placeholder(42, 28)

        for idx, ch in enumerate(visible):
            if cat and ch.group != cat:
                continue
            if term and term not in f"{ch.name} {ch.group}".casefold():
                continue

            rendered_count += 1
            item = QListWidgetItem(f"{idx + 1:03d}   {ch.name}")
            item.setData(Qt.ItemDataRole.UserRole, ch)

            # Define placeholder inicial
            item.setIcon(QIcon(logo_placeholder))

            # Carregamento assíncrono de logo
            if ch.logo:
                cached_pix = image_loader.get_pixmap(ch.logo, max_size=(50, 35))
                if cached_pix:
                    item.setIcon(QIcon(cached_pix))
                else:
                    def _make_icon_callback(it: QListWidgetItem, widget: QListWidget):
                        def _apply(pix: QPixmap):
                            it.setIcon(QIcon(pix))
                            if it.listWidget() is not None:
                                widget.viewport().update()
                        return _apply
                    image_loader.load_async(ch.logo, _make_icon_callback(item, self.channel_list), max_size=(50, 35))

            self.channel_list.addItem(item)

        cat_title = cat if cat else "Todos os Canais"
        self.lbl_channel_count.setText(f"📺 {cat_title} ({rendered_count})")

    def _toggle_favorite_filter(self) -> None:
        # Mostra apenas favoritos
        self.channel_list.clear()
        image_loader = ImageLoader.instance()
        logo_placeholder = image_loader.get_logo_placeholder(42, 28)
        for idx, ch in enumerate(self.channels):
            if (redact_url(ch.url) or ch.url) in self.source_store.favorites:
                item = QListWidgetItem(f"⭐ {idx + 1:03d}   {ch.name}")
                item.setData(Qt.ItemDataRole.UserRole, ch)
                item.setIcon(QIcon(logo_placeholder))
                if ch.logo:
                    cached_pix = image_loader.get_pixmap(ch.logo, max_size=(50, 35))
                    if cached_pix:
                        item.setIcon(QIcon(cached_pix))
                    else:
                        def _make_fav_icon_callback(it: QListWidgetItem, widget: QListWidget):
                            def _apply(pix: QPixmap):
                                it.setIcon(QIcon(pix))
                                if it.listWidget() is not None:
                                    widget.viewport().update()
                            return _apply
                        image_loader.load_async(ch.logo, _make_fav_icon_callback(item, self.channel_list), max_size=(50, 35))
                self.channel_list.addItem(item)
        self.lbl_channel_count.setText(f"⭐ Favoritos ({self.channel_list.count()})")

    def _prompt_parental_unlock(self) -> None:
        if self.parental_unlocked:
            self.parental_unlocked = False
            self.btn_parental.setText("🔒 Desbloquear +18")
            self._filter_channels()
            self.statusBar().showMessage("Canais adultos bloqueados.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Controle Parental")
        d_layout = QVBoxLayout(dialog)
        lbl = QLabel("Digite seu PIN Parental para liberar categorias adultas:")
        pin_inp = QLineEdit()
        pin_inp.setEchoMode(QLineEdit.EchoMode.Password)
        d_layout.addWidget(lbl)
        d_layout.addWidget(pin_inp)

        btn_ok = QPushButton("Confirmar")
        btn_ok.clicked.connect(dialog.accept)
        d_layout.addWidget(btn_ok)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            pin = pin_inp.text()
            if self.source_store.verify_parental_pin(pin):
                self.parental_unlocked = True
                self.btn_parental.setText("🔓 Bloquear +18")
                self._filter_channels()
                self.statusBar().showMessage("Canais adultos desbloqueados para esta sessão.")
            else:
                QMessageBox.warning(self, "PIN Incorreto", "O PIN informado não confere.")

    def _play_selected_channel(self) -> None:
        item = self.channel_list.currentItem()
        if not item:
            return
        ch: Channel = item.data(Qt.ItemDataRole.UserRole)
        self._play_stream(ch)

    def _on_channel_double_clicked(self) -> None:
        self._play_selected_channel()
        if not self.isFullScreen():
            self._toggle_fullscreen()

    def _play_stream(self, channel: Channel) -> None:
        try:
            play_url, extra_opts = resolve_url_with_custom_dns(channel.url)
            opts = self.buffer_config.get_mpv_options()
            if extra_opts:
                opts.update(extra_opts)
            self.mpv.play(int(self.video_widget.winId()), play_url, opts)
            self.mpv.set_volume(self.current_volume if not self.is_muted else 0)
            if self.is_muted:
                self.mpv.set_mute(True)
            self.lbl_current_channel.setText(f"TV {channel.name} ({channel.group})")
            self.video_widget.setText("")
            self.btn_pause.setText("⏸")
            self.statusBar().showMessage(f"Reproduzindo {channel.name} · Zapping HW+")
            self._update_quick_epg(channel.name)
            # Overlay de canal: exibe nome por 3s no topo do player
            self._show_channel_overlay(channel.name, channel.group)
            # Watchdog: registra canal atual e reinicia monitoramento
            self._current_channel_for_watchdog = channel
            self._watchdog_failures = 0
            self._watchdog_timer.start()
        except LibMpvError as exc:
            self.video_widget.setText(f"Erro ao iniciar vídeo: {exc}")

    def _show_channel_overlay(self, name: str, group: str) -> None:
        """Exibe overlay temporário com nome do canal (some após 3 segundos)."""
        if not hasattr(self, "_channel_overlay"):
            return
        prog = self.epg_store.get_current_program(name)
        prog_line = f"  ·  {prog.title}" if prog else ""
        self._channel_overlay.setText(f"📺  {name}  ({group}){prog_line}")
        self._channel_overlay.adjustSize()
        # Posiciona no topo-esquerdo do right_panel com margem
        self._channel_overlay.move(16, 14)
        self._channel_overlay.show()
        self._channel_overlay.raise_()
        self._overlay_timer.start(3000)

    def _hide_channel_overlay(self) -> None:
        if hasattr(self, "_channel_overlay"):
            self._channel_overlay.hide()

    def _watchdog_check(self) -> None:
        """Watchdog: verifica se o stream ainda está ativo e reconecta se necessário."""
        channel = getattr(self, "_current_channel_for_watchdog", None)
        if not channel:
            return
        try:
            # Verifica se o mpv está em erro ou parado inesperadamente
            is_playing = self.mpv.is_playing()
            if not is_playing:
                self._watchdog_failures += 1
                if self._watchdog_failures >= 2:
                    # Tenta reconectar automaticamente
                    self.statusBar().showMessage(f"⚡ Reconectando {channel.name}... (tentativa {self._watchdog_failures})")
                    self._play_stream(channel)
                    if self._watchdog_failures > 5:
                        # Desiste após 5 tentativas
                        self._watchdog_timer.stop()
                        self.statusBar().showMessage(f"❌ Não foi possível reconectar a {channel.name}.")
            else:
                self._watchdog_failures = 0
        except Exception:
            pass

    def _update_quick_epg(self, channel_name: str) -> None:
        # Busca programa atual na store EPG
        prog = self.epg_store.get_current_program(channel_name)
        if prog:
            self.lbl_epg_now.setText(f"Agora: {prog.title} ({prog.start.strftime('%H:%M')} - {prog.stop.strftime('%H:%M')})")
            self.lbl_epg_desc.setText(prog.description or "Sem sinopse.")
        else:
            self.lbl_epg_now.setText("Agora: Programação ao vivo")
            self.lbl_epg_desc.setText("Guia EPG não sincronizado para este canal.")

    def _toggle_pause(self) -> None:
        # Usa texto ASCII puro para evitar problemas de QFont com emoji
        if self.btn_pause.text() in ("⏸", "II"):  # pausado ou tocando
            self.mpv.set_pause(True)
            self.btn_pause.setText("▶")
            self.btn_pause.setToolTip("Continuar Reprodução (Espaço)")
        else:
            self.mpv.set_pause(False)
            self.btn_pause.setText("⏸")
            self.btn_pause.setToolTip("Pausar (Espaço)")

    def _stop_playback(self) -> None:
        self.mpv.stop()
        self._watchdog_timer.stop()
        self.lbl_current_channel.setText("Reprodução parada")
        self.video_widget.setText("Selecione um canal para reproduzir")
        self.btn_pause.setText("⏸")
        self.statusBar().showMessage("Reprodução parada.")

    def _on_volume_changed(self, value: int) -> None:
        self.current_volume = value
        self.lbl_volume.setText(f"{value}%")
        if self.is_muted and value > 0:
            self.is_muted = False
            self.btn_mute.setText("🔊")
        self.mpv.set_volume(value)

    def _toggle_mute(self) -> None:
        self.is_muted = not self.is_muted
        if self.is_muted:
            self.btn_mute.setText("X)")
            self.mpv.set_mute(True)
            self.lbl_volume.setText("0%")
        else:
            self.btn_mute.setText("◄)")
            self.mpv.set_mute(False)
            self.lbl_volume.setText(f"{self.current_volume}%")
            self.mpv.set_volume(self.current_volume)

    def _toggle_fullscreen(self) -> None:
        if self._fs_active:  # usa flag própria — isFullScreen() pode atrasar no primeiro frame
            # -------------------------------------------------------
            # SAIR DO FULLSCREEN
            # -------------------------------------------------------
            self._fs_active = False
            self.osd_hide_timer.stop()

            # 1. Restaura cursor e visibilidade dos controles
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.main_toolbar.show()
            self.main_statusbar.show()
            for attr in ("top_bar_widget", "cat_container", "chan_container",
                         "right_panel", "epg_quick_box", "lbl_current_channel", "osd_box"):
                if hasattr(self, attr):
                    getattr(self, attr).show()
            if hasattr(self, "osd_box"):
                self.osd_box.setWindowOpacity(1.0)
            if hasattr(self, "live_page_layout"):
                self.live_page_layout.setContentsMargins(8, 8, 8, 8)

            # 2. Colapsa o splitter ANTES de chamar showNormal para liberar
            #    o minimumSize que o Qt memoriza ao expandir para tela cheia.
            if hasattr(self, "live_splitter"):
                self.live_splitter.setSizes([0, 0, 0])
            self.setMinimumSize(0, 0)

            # 3. Sai do fullscreen e restaura o estado anterior da janela.
            #    Qt exige showNormal() antes de showMaximized().
            self.showNormal()
            was_max = getattr(self, "_was_maximized", True)
            if was_max:
                QTimer.singleShot(40, self.showMaximized)
            # Else: fica em showNormal com o tamanão padrão (não maximizado)

            # 4. Restaura tamanhos do splitter após a janela se recompor
            def _restore_splitter():
                if hasattr(self, "live_splitter"):
                    self.live_splitter.setSizes([220, 320, 740])
            QTimer.singleShot(80, _restore_splitter)

            self.btn_fullscreen.setText("⛶")
            self.btn_fullscreen.setToolTip("Tela Cheia (F / F11 / ESC)")
            self.statusBar().showMessage("Modo janela restaurado.")
        else:
            # -------------------------------------------------------
            # ENTRAR NO FULLSCREEN
            # -------------------------------------------------------
            self._was_maximized = self.isMaximized()
            self._fs_active = True  # marca ANTES de showFullScreen()

            # Navega para a aba de TV ao vivo
            self.pages.setCurrentWidget(self.live_page)
            self.main_toolbar.hide()
            self.main_statusbar.hide()
            for attr in ("top_bar_widget", "cat_container", "chan_container",
                         "epg_quick_box", "lbl_current_channel"):
                if hasattr(self, attr):
                    getattr(self, attr).hide()
            if hasattr(self, "right_panel"):
                self.right_panel.show()
            if hasattr(self, "osd_box"):
                self.osd_box.setWindowOpacity(1.0)
                self.osd_box.show()
            if hasattr(self, "live_page_layout"):
                self.live_page_layout.setContentsMargins(0, 0, 0, 0)

            # FIX: Cola painel lateral (cat + chan) para que o right_panel
            # ocupe 100% da área e os botões OSD fiquem visíveis/clicáveis.
            if hasattr(self, "live_splitter"):
                self.live_splitter.setSizes([0, 0, 9999])

            self.showFullScreen()
            self.activateWindow()  # garante foco correto após showFullScreen
            self.btn_fullscreen.setText("🗗")
            self.btn_fullscreen.setToolTip("Sair da Tela Cheia (F ou ESC)")
            # Inicia timer de 4s para auto-esconder a barra OSD
            self.osd_hide_timer.start(4000)

    def _auto_hide_osd(self) -> None:
        """Esconde a barra OSD e o cursor em tela cheia após inatividade."""
        if not self._fs_active:
            return
        if hasattr(self, "osd_box") and self.osd_box.isVisible():
            anim = QPropertyAnimation(self.osd_box, b"windowOpacity", self)
            anim.setDuration(400)
            anim.setStartValue(1.0)
            anim.setEndValue(0.0)
            anim.finished.connect(self.osd_box.hide)
            anim.finished.connect(lambda: self.osd_box.setWindowOpacity(1.0))
            anim.start()
            self._osd_anim = anim  # evita garbage collection
        self.setCursor(Qt.CursorShape.BlankCursor)

    def _reset_osd_timer(self) -> None:
        """Mostra a barra OSD e reinicia o timer de auto-hide."""
        if not self._fs_active:
            return
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if hasattr(self, "osd_box"):
            self.osd_box.setWindowOpacity(1.0)
            self.osd_box.show()
        self.osd_hide_timer.start(3500)

    def eventFilter(self, watched: Any, event: Any) -> bool:
        try:
            if event is not None:
                etype = event.type()
                if etype == QEvent.Type.KeyPress:
                    key = event.key()
                    # 1. ESC SAI IMEDIATAMENTE DA TELA CHEIA
                    # Usa _fs_active (flag própria) pois isFullScreen() pode
                    # não refletir o estado real no primeiro frame após showFullScreen().
                    if key == Qt.Key.Key_Escape and self._fs_active:
                        self._toggle_fullscreen()
                        return True

                    # 2. F OU F11 ALTERNA TELA CHEIA
                    if key in (Qt.Key.Key_F, Qt.Key.Key_F11):
                        focus_w = QApplication.focusWidget()
                        if not isinstance(focus_w, QLineEdit):
                            self._toggle_fullscreen()
                            return True

                    # 3. ESPAÇO PAUSA / CONTINUA
                    if key == Qt.Key.Key_Space:
                        focus_w = QApplication.focusWidget()
                        if not isinstance(focus_w, QLineEdit):
                            self._toggle_pause()
                            return True

                    # 4. TECLA M MUTA ÁUDIO
                    if key in (Qt.Key.Key_M, Qt.Key.Key_VolumeMute):
                        focus_w = QApplication.focusWidget()
                        if not isinstance(focus_w, QLineEdit):
                            self._toggle_mute()
                            return True

                    # 5. ATALHOS DE CANAL (PageUp / PageDown)
                    if key in (Qt.Key.Key_PageUp, Qt.Key.Key_ChannelUp):
                        focus_w = QApplication.focusWidget()
                        if not isinstance(focus_w, QLineEdit):
                            self._play_next_channel()
                            return True
                    if key in (Qt.Key.Key_PageDown, Qt.Key.Key_ChannelDown):
                        focus_w = QApplication.focusWidget()
                        if not isinstance(focus_w, QLineEdit):
                            self._play_previous_channel()
                            return True

                elif etype in (
                    QEvent.Type.MouseMove,
                    QEvent.Type.MouseButtonPress,
                    QEvent.Type.MouseButtonDblClick,
                    QEvent.Type.Wheel,
                ):
                    if self._fs_active:  # usa flag própria
                        self._reset_osd_timer()
        except Exception:
            pass
        try:
            return QMainWindow.eventFilter(self, watched, event)
        except Exception:
            return False

    def _cycle_aspect_ratio(self) -> None:
        self._current_aspect_idx = (getattr(self, "_current_aspect_idx", 0) + 1) % len(self.ASPECT_RATIOS)
        name, val, desc = self.ASPECT_RATIOS[self._current_aspect_idx]
        self.mpv.set_aspect_ratio(val)
        if hasattr(self, "btn_aspect"):
            self.btn_aspect.setText(f"📐 {name}")
            self.btn_aspect.setToolTip(f"Proporção: {desc} (Clique para alternar / Atalho: A)")
        self.statusBar().showMessage(f"Proporção de vídeo ajustada para {desc}")
        self._show_channel_overlay(f"Proporção: {desc}", "Vídeo")

    def _cycle_audio_track(self) -> None:
        self.mpv.cycle_audio()
        self.statusBar().showMessage("Faixa de áudio alternada.")

    def _play_next_channel(self) -> None:
        row = self.channel_list.currentRow()
        if row < self.channel_list.count() - 1:
            self.channel_list.setCurrentRow(row + 1)
            self._play_selected_channel()
            if self._fs_active:
                self._reset_osd_timer()

    def _play_previous_channel(self) -> None:
        row = self.channel_list.currentRow()
        if row > 0:
            self.channel_list.setCurrentRow(row - 1)
            self._play_selected_channel()
            if self._fs_active:
                self._reset_osd_timer()

    def _toggle_current_favorite(self) -> None:
        item = self.channel_list.currentItem()
        if not item:
            return
        ch: Channel = item.data(Qt.ItemDataRole.UserRole)
        is_fav = self.source_store.toggle_favorite(ch.url)
        self.statusBar().showMessage(f"{'Adicionado a' if is_fav else 'Removido de'} favoritos: {ch.name}")

    def _sync_epg_data(self) -> None:
        self.epg_table.setRowCount(0)
        now = datetime.now()
        row = 0
        for ch in self.channels[:50]:  # Grade para primeiros canais
            self.epg_table.insertRow(row)
            self.epg_table.setItem(row, 0, QTableWidgetItem(ch.name))
            self.epg_table.setItem(row, 1, QTableWidgetItem(now.strftime("%H:%M") + " - " + (now + timedelta(hours=1)).strftime("%H:%M")))
            self.epg_table.setItem(row, 2, QTableWidgetItem(f"Programação Especial: {ch.name}"))
            
            btn_replay = QPushButton("⏪ Catch-up")
            btn_replay.clicked.connect(lambda _, c=ch: self._play_catchup(c))
            self.epg_table.setCellWidget(row, 3, btn_replay)
            row += 1
        self.statusBar().showMessage(f"Grade EPG atualizada ({row} entradas).")

    def _play_catchup(self, channel: Channel) -> None:
        # Gera link retroativo de 2 horas atrás
        past_time = datetime.now() - timedelta(hours=2)
        catchup_url = CatchupBuilder.build_catchup_url(channel.url, past_time, duration_secs=7200)
        try:
            self.mpv.play(int(self.video_widget.winId()), catchup_url)
            self.lbl_current_channel.setText(f"⏪ [Catch-up / Replay] {channel.name}")
            self.pages.setCurrentWidget(self.live_page)
            self.statusBar().showMessage(f"Reproduzindo Replay: {channel.name}")
        except Exception as exc:
            QMessageBox.warning(self, "Falha no Replay", str(exc))

    def _on_epg_item_clicked(self, item: QTableWidgetItem) -> None:
        row = item.row()
        ch_name_item = self.epg_table.item(row, 0)
        if ch_name_item:
            target_name = ch_name_item.text()
            for ch in self.channels:
                if ch.name == target_name:
                    self._play_stream(ch)
                    self.pages.setCurrentWidget(self.live_page)
                    break

    def _update_vod_ui(self) -> None:
        # Atualiza lista de categorias de filmes
        self.movie_category_list.clear()
        movie_cat_counts: Dict[str, int] = {}
        for m in self.vod_movies:
            c_name = self.movie_categories.get(m.category_id, m.category_id) or "Sem Categoria"
            movie_cat_counts[c_name] = movie_cat_counts.get(c_name, 0) + 1

        all_m_item = QListWidgetItem(f"🌐 Todos os Filmes ({len(self.vod_movies)})")
        all_m_item.setData(Qt.ItemDataRole.UserRole, "")
        self.movie_category_list.addItem(all_m_item)

        for c_name in sorted(movie_cat_counts.keys()):
            it = QListWidgetItem(f"{c_name} ({movie_cat_counts[c_name]})")
            it.setData(Qt.ItemDataRole.UserRole, c_name)
            self.movie_category_list.addItem(it)

        self.movie_category_list.setCurrentRow(0)
        self._filter_movies()

        # Atualiza lista de categorias de séries
        self.series_category_list.clear()
        series_cat_counts: Dict[str, int] = {}
        for s in self.vod_series:
            c_name = self.series_categories.get(s.category_id, s.category_id) or "Sem Categoria"
            series_cat_counts[c_name] = series_cat_counts.get(c_name, 0) + 1

        all_s_item = QListWidgetItem(f"🌐 Todas as Séries ({len(self.vod_series)})")
        all_s_item.setData(Qt.ItemDataRole.UserRole, "")
        self.series_category_list.addItem(all_s_item)

        for c_name in sorted(series_cat_counts.keys()):
            it = QListWidgetItem(f"{c_name} ({series_cat_counts[c_name]})")
            it.setData(Qt.ItemDataRole.UserRole, c_name)
            self.series_category_list.addItem(it)

        self.series_category_list.setCurrentRow(0)
        self._filter_series()

    def _on_movie_category_selected(self, item: QListWidgetItem) -> None:
        self._filter_movies()

    def _on_series_category_selected(self, item: QListWidgetItem) -> None:
        self._filter_series()

    def _filter_movies(self) -> None:
        self.movie_grid.clear()
        term = self.movie_search.text().casefold().strip()
        
        sel_cat_item = self.movie_category_list.currentItem()
        target_cat = sel_cat_item.data(Qt.ItemDataRole.UserRole) if sel_cat_item else ""

        image_loader = ImageLoader.instance()
        poster_placeholder = image_loader.get_poster_placeholder(150, 225)
        count = 0

        for m in self.vod_movies:
            m_cat = self.movie_categories.get(m.category_id, m.category_id) or "Sem Categoria"
            if target_cat and m_cat != target_cat:
                continue
            if term and term not in m.name.casefold():
                continue

            count += 1
            if count > 200:  # Limite de paginação rápida para fluidez
                continue

            rating_str = f"⭐ {m.rating:.1f}" if m.rating else ""
            label_text = f"{m.name}\n{rating_str}"
            item = QListWidgetItem(label_text)
            item.setData(Qt.ItemDataRole.UserRole, m)
            item.setSizeHint(QSize(160, 260))

            # Define placeholder inicial
            item.setIcon(QIcon(poster_placeholder))

            # Carrega poster se existir
            if m.poster_url:
                cached_pix = image_loader.get_pixmap(m.poster_url, max_size=(150, 225))
                if cached_pix:
                    item.setIcon(QIcon(cached_pix))
                else:
                    def _make_poster_callback(it: QListWidgetItem, widget: QListWidget):
                        def _apply(pix: QPixmap):
                            it.setIcon(QIcon(pix))
                            if it.listWidget() is not None:
                                widget.viewport().update()
                        return _apply
                    image_loader.load_async(m.poster_url, _make_poster_callback(item, self.movie_grid), max_size=(150, 225))

            self.movie_grid.addItem(item)

        self.lbl_movies_total.setText(f"Exibindo: {min(count, 200)} de {count} filmes")

    def _filter_series(self) -> None:
        self.series_grid.clear()
        term = self.series_search.text().casefold().strip() if hasattr(self, 'series_search') else ""

        sel_cat_item = self.series_category_list.currentItem()
        target_cat = sel_cat_item.data(Qt.ItemDataRole.UserRole) if sel_cat_item else ""

        image_loader = ImageLoader.instance()
        poster_placeholder = image_loader.get_poster_placeholder(150, 225)
        count = 0

        for s in self.vod_series:
            s_cat = self.series_categories.get(s.category_id, s.category_id) or "Sem Categoria"
            if target_cat and s_cat != target_cat:
                continue
            if term and term not in s.name.casefold():
                continue

            count += 1
            if count > 200:  # Limite de paginação rápida para fluidez
                continue

            rating_str = f"⭐ {s.rating:.1f}" if s.rating else ""
            label_text = f"{s.name}\n{rating_str}"
            item = QListWidgetItem(label_text)
            item.setData(Qt.ItemDataRole.UserRole, s)
            item.setSizeHint(QSize(160, 260))

            # Define placeholder inicial
            item.setIcon(QIcon(poster_placeholder))

            # Carrega poster de série se existir
            if s.poster_url:
                cached_pix = image_loader.get_pixmap(s.poster_url, max_size=(150, 225))
                if cached_pix:
                    item.setIcon(QIcon(cached_pix))
                else:
                    def _make_series_poster_callback(it: QListWidgetItem, widget: QListWidget):
                        def _apply(pix: QPixmap):
                            it.setIcon(QIcon(pix))
                            if it.listWidget() is not None:
                                widget.viewport().update()
                        return _apply
                    image_loader.load_async(s.poster_url, _make_series_poster_callback(item, self.series_grid), max_size=(150, 225))

            self.series_grid.addItem(item)

        self.lbl_series_total.setText(f"Exibindo: {min(count, 200)} de {count} séries")

    def _play_movie(self) -> None:
        item = self.movie_grid.currentItem()
        if not item:
            return
        m: VodItem = item.data(Qt.ItemDataRole.UserRole)
        try:
            play_url, extra_opts = resolve_url_with_custom_dns(m.direct_source)
            opts = self.buffer_config.get_mpv_options()
            if extra_opts:
                opts.update(extra_opts)
            self.mpv.play(int(self.video_widget.winId()), play_url, opts)
            self.lbl_current_channel.setText(f"🎬 {m.name}")
            self.pages.setCurrentWidget(self.live_page)
            self.statusBar().showMessage(f"Reproduzindo Filme: {m.name}")
        except Exception as exc:
            QMessageBox.warning(self, "Falha no Filme", str(exc))

    def _show_series_details(self) -> None:
        item = self.series_grid.currentItem()
        if not item:
            return
        s: VodItem = item.data(Qt.ItemDataRole.UserRole)
        active_prof = getattr(self, "active_profile", None)
        if not active_prof and self.source_store.profiles:
            active_prof = self.source_store.profiles[-1]

        dlg = SeriesDetailDialog(
            series=s,
            profile=active_prof,
            on_play_episode=self._play_episode_stream,
            parent=self,
        )
        dlg.exec()

    def _play_episode_stream(self, episode_name: str, play_url: str) -> None:
        try:
            resolved_url, extra_opts = resolve_url_with_custom_dns(play_url)
            opts = self.buffer_config.get_mpv_options()
            if extra_opts:
                opts.update(extra_opts)
            self.mpv.play(int(self.video_widget.winId()), resolved_url, opts)
            self.lbl_current_channel.setText(f"📺 {episode_name}")
            self.pages.setCurrentWidget(self.live_page)
            self.statusBar().showMessage(f"Reproduzindo: {episode_name}")
            self._show_channel_overlay(episode_name, "Série")
        except Exception as exc:
            QMessageBox.warning(self, "Falha ao Reproduzir Episódio", str(exc))

    def _save_parental_pin(self) -> None:
        pin = self.inp_new_pin.text().strip()
        try:
            self.source_store.set_parental_pin(pin)
            self.inp_new_pin.clear()
            QMessageBox.information(self, "PIN Salvo", "PIN Parental gravado com hash seguro.")
        except ValueError as exc:
            QMessageBox.warning(self, "PIN Inválido", str(exc))

    def _export_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Exportar Backup", "iptv_backup.json", "JSON (*.json)")
        if path:
            if BackupManager.export_backup(self.sources_path, Path(path)):
                QMessageBox.information(self, "Sucesso", "Backup exportado com sucesso!")
            else:
                QMessageBox.critical(self, "Erro", "Falha ao salvar arquivo de backup.")

    def _import_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importar Backup", "", "JSON (*.json)")
        if path:
            if BackupManager.import_backup(Path(path), self.sources_path):
                self.source_store.load()
                self._update_saved_sources_table()
                QMessageBox.information(self, "Sucesso", "Backup importado com sucesso!")
            else:
                QMessageBox.critical(self, "Erro", "Falha ao restaurar dados do backup.")

    # Navegação por D-PAD / Teclado / Controle Remoto de TV
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        # Zapping Numérico (0-9)
        if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            digit = chr(key)
            self.channel_number_buffer += digit
            self.statusBar().showMessage(f"Canal: {self.channel_number_buffer}...")
            self.channel_number_timer.start()
            return
        # Atalhos de TV Box / Controle / Teclado
        elif key in (Qt.Key.Key_PageUp, Qt.Key.Key_ChannelUp, Qt.Key.Key_Down):
            self._play_next_channel()
        elif key in (Qt.Key.Key_PageDown, Qt.Key.Key_ChannelDown, Qt.Key.Key_Up):
            self._play_previous_channel()
        elif key == Qt.Key.Key_Space:
            self._toggle_pause()
        elif key in (Qt.Key.Key_F, Qt.Key.Key_F11):
            self._toggle_fullscreen()
        elif key == Qt.Key.Key_Escape and self.isFullScreen():
            self._toggle_fullscreen()
        elif key in (Qt.Key.Key_M, Qt.Key.Key_VolumeMute):
            self._toggle_mute()
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_VolumeUp):
            new_vol = min(100, self.slider_volume.value() + 5)
            self.slider_volume.setValue(new_vol)
        elif key in (Qt.Key.Key_Minus, Qt.Key.Key_Underscore, Qt.Key.Key_VolumeDown):
            new_vol = max(0, self.slider_volume.value() - 5)
            self.slider_volume.setValue(new_vol)
        elif key == Qt.Key.Key_S:
            self._stop_playback()
        elif key == Qt.Key.Key_A:
            self._cycle_aspect_ratio()
        else:
            super().keyPressEvent(event)

    def _commit_numeric_zapping(self) -> None:
        self.channel_number_timer.stop()
        if not self.channel_number_buffer:
            return
        try:
            num = int(self.channel_number_buffer)
            idx = num - 1
            if 0 <= idx < len(self.channels):
                ch = self.channels[idx]
                self._play_stream(ch)
                self.pages.setCurrentWidget(self.live_page)
            else:
                self.statusBar().showMessage(f"Canal {num} não encontrado.")
        except Exception:
            pass
        self.channel_number_buffer = ""


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("TV2All")
    app.setOrganizationName("TV2All")
    app.setOrganizationDomain("tv2all.com.br")

    # Fix QFont warning: define fonte base explícita com tamanho em pixels
    from PySide6.QtGui import QFont as _QFont
    _base_font = _QFont("Segoe UI")
    _base_font.setPixelSize(13)
    _base_font.setStyleHint(_QFont.StyleHint.SansSerif)
    app.setFont(_base_font)

    logo_path = Path(__file__).resolve().parents[1] / "data" / "assets" / "tv2all_logo.jpg"
    if logo_path.exists():
        app.setWindowIcon(QIcon(str(logo_path)))

    # Verifica se o usuário já aceitou o disclaimer
    _settings_path = Path(__file__).resolve().parents[1] / "data" / "player_sources.json"
    _settings: dict = {}
    if _settings_path.exists():
        try:
            import json as _json
            _raw = _json.loads(_settings_path.read_text(encoding="utf-8"))
            _settings = _raw.get("settings", {}) if isinstance(_raw, dict) else {}
        except Exception:
            pass

    if DisclaimerDialog.should_show(_settings):
        dlg = DisclaimerDialog()
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return 0  # usuário fechou sem aceitar
        # Salva aceitação no arquivo de configurações
        try:
            import json as _json
            data: dict = {}
            if _settings_path.exists():
                data = _json.loads(_settings_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
            if "settings" not in data or not isinstance(data["settings"], dict):
                data["settings"] = {}
            data["settings"]["disclaimer_accepted"] = True
            _settings_path.parent.mkdir(parents=True, exist_ok=True)
            _settings_path.write_text(_json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    # Exibe tela de abertura moderna TV2All
    splash = ModernSplashScreen()
    splash.show()
    splash.set_progress(10, "Iniciando TV2All...")

    # Inicializa janela principal com callback de progresso na splash
    window = ProPlayerWindow(splash_callback=splash.set_progress)
    window.showMaximized()

    # Fecha suavemente a splash screen após transição
    splash.finish_splash(window)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
