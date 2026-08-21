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
from services.playback_controller import PlaybackController
from source_core import SourceProfile
from source_store import SourceStore
from tmdb_client import TmdbClient
from ui.dialogs.disclaimer_dialog import DisclaimerDialog
from ui.dialogs.series_detail_dialog import SeriesDetailDialog
from ui.pages.epg_page import build_epg_page
from ui.pages.live_page import build_live_page
from ui.pages.multiview_page import build_multiview_page
from ui.pages.settings_page import build_settings_page
from ui.pages.ui_builder import build_ui
from ui.pages.vod_page import build_vod_page
from ui.splash import ModernSplashScreen
from url_security import redact_url
from vod_core import EpisodeItem, SeriesDetail, VodItem

# Ativa o resolvedor de DNS customizado anti-bloqueio para todas as requisições
patch_socket_dns()
from zapping_engine import NetworkBufferConfig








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
        self.playback_controller = PlaybackController(self.mpv, self.buffer_config)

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
        return build_ui(self)

    def _build_live_page(self) -> QWidget:
        return build_live_page(self)

    def _build_epg_page(self) -> QWidget:
        return build_epg_page(self)

    def _build_vod_page(self) -> QWidget:
        return build_vod_page(self)

    def _build_multiview_page(self) -> QWidget:
        return build_multiview_page(self)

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
        rows = (num_screens + cols - 1) // cols
        self.multi_grid_layout.setContentsMargins(0, 0, 0, 0)
        self.multi_grid_layout.setHorizontalSpacing(8)
        self.multi_grid_layout.setVerticalSpacing(8)
        for col in range(cols):
            self.multi_grid_layout.setColumnStretch(col, 1)
            self.multi_grid_layout.setColumnMinimumWidth(col, 0)
        for row in range(rows):
            self.multi_grid_layout.setRowStretch(row, 1)
            self.multi_grid_layout.setRowMinimumHeight(row, 0)

        for i in range(num_screens):
            slot_widget = QFrame()
            slot_widget.setMinimumSize(0, 0)
            slot_widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            slot_widget.setStyleSheet("background-color: #121824; border: 1px solid #334155; border-radius: 8px;")
            slot_layout = QVBoxLayout(slot_widget)
            slot_layout.setContentsMargins(6, 6, 6, 6)
            slot_layout.setSpacing(6)

            header_box = QHBoxLayout()
            header_box.setSpacing(6)
            lbl_slot = QLabel(f"Slot {i + 1}")
            lbl_slot.setFixedWidth(44)
            lbl_slot.setStyleSheet("font-weight: bold; color: #38bdf8;")
            header_box.addWidget(lbl_slot)

            combo_chan = QComboBox()
            combo_chan.setMinimumWidth(0)
            combo_chan.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            combo_chan.addItem("-- Escolha o canal --", "")
            for ch in self.channels:
                combo_chan.addItem(ch.name, ch.url)
            header_box.addWidget(combo_chan, 1)
            self.multi_combos.append(combo_chan)

            btn_audio = QPushButton(f"🔊 Áudio {i + 1}")
            btn_audio.setFixedWidth(88)
            btn_audio.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            btn_audio.clicked.connect(lambda _, slot=i: self.multiview_manager.set_focus_audio(slot))
            header_box.addWidget(btn_audio)

            slot_layout.addLayout(header_box)

            screen = QLabel("Sem sinal")
            screen.setObjectName("video_screen")
            screen.setAlignment(Qt.AlignmentFlag.AlignCenter)
            screen.setMinimumSize(0, 0)
            screen.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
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
        return build_settings_page(self)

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
            self.playback_controller.play_channel(int(self.video_widget.winId()), channel)
            self.playback_controller.set_volume(self.current_volume if not self.is_muted else 0)
            if self.is_muted:
                self.playback_controller.set_mute(True)
            self.lbl_current_channel.setText(f"TV {channel.name} ({channel.group})")
            self.video_widget.setText("")
            self.btn_pause.setText("⏸")
            self.statusBar().showMessage(f"Reproduzindo {channel.name} · Zapping HW+")
            self._update_quick_epg(channel.name)
            # Overlay de canal: exibe nome por 3s no topo do player
            self._show_channel_overlay(channel.name, channel.group)
            # Watchdog: registra canal atual e reinicia monitoramento
            self._current_channel_for_watchdog = self.playback_controller.current_channel_for_watchdog
            self._watchdog_failures = self.playback_controller.watchdog_failures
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
        channel = self.playback_controller.current_channel_for_watchdog
        if not channel:
            return
        try:
            reconnected = self.playback_controller.watchdog_check(int(self.video_widget.winId()))
            self._watchdog_failures = self.playback_controller.watchdog_failures
            self._current_channel_for_watchdog = self.playback_controller.current_channel_for_watchdog
            if reconnected:
                self.statusBar().showMessage(f"⚡ Reconectando {channel.name}... (tentativa {self._watchdog_failures})")
            if self._watchdog_failures > 5:
                self._watchdog_timer.stop()
                self.statusBar().showMessage(f"❌ Não foi possível reconectar a {channel.name}.")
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
            self.playback_controller.set_pause(True)
            self.btn_pause.setText("▶")
            self.btn_pause.setToolTip("Continuar Reprodução (Espaço)")
        else:
            self.playback_controller.set_pause(False)
            self.btn_pause.setText("⏸")
            self.btn_pause.setToolTip("Pausar (Espaço)")

    def _stop_playback(self) -> None:
        self.playback_controller.stop()
        self._current_channel_for_watchdog = None
        self._watchdog_failures = 0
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
        self.playback_controller.set_volume(value)

    def _toggle_mute(self) -> None:
        self.is_muted = not self.is_muted
        if self.is_muted:
            self.btn_mute.setText("X)")
            self.playback_controller.set_mute(True)
            self.lbl_volume.setText("0%")
        else:
            self.btn_mute.setText("◄)")
            self.playback_controller.set_mute(False)
            self.lbl_volume.setText(f"{self.current_volume}%")
            self.playback_controller.set_volume(self.current_volume)

    def _toggle_fullscreen(self) -> None:
        self.playback_controller.toggle_fullscreen(self)

    def _auto_hide_osd(self) -> None:
        """Esconde a barra OSD e o cursor em tela cheia após inatividade."""
        self.playback_controller.auto_hide_osd(self)

    def _reset_osd_timer(self) -> None:
        """Mostra a barra OSD e reinicia o timer de auto-hide."""
        self.playback_controller.reset_osd_timer(self)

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
        self.playback_controller.set_aspect_ratio(val)
        if hasattr(self, "btn_aspect"):
            self.btn_aspect.setText(f"📐 {name}")
            self.btn_aspect.setToolTip(f"Proporção: {desc} (Clique para alternar / Atalho: A)")
        self.statusBar().showMessage(f"Proporção de vídeo ajustada para {desc}")
        self._show_channel_overlay(f"Proporção: {desc}", "Vídeo")

    def _cycle_audio_track(self) -> None:
        self.playback_controller.cycle_audio()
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
            self.playback_controller.play_url(int(self.video_widget.winId()), catchup_url)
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
            self.playback_controller.play_url(int(self.video_widget.winId()), m.direct_source)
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
            self.playback_controller.play_url(int(self.video_widget.winId()), play_url)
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
