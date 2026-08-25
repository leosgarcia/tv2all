from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

try:
    from PySide6.QtCore import Qt, QThreadPool, QTimer
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc

from image_loader import ImageLoader
from iptv_urls import build_xtream_stream_url
from source_core import SourceProfile
from ui.workers import BackgroundTask, CancellationToken
from vod_core import VodItem
from xtream_client import XtreamClient


def _fetch_series_episodes_worker(profile: SourceProfile, stream_id: str, cancel_token: Optional[CancellationToken] = None) -> Any:
    if cancel_token and cancel_token.is_cancelled():
        return None
    client = XtreamClient(profile)
    return client.series_info(stream_id)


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
        self.cancel_token = CancellationToken()
        self.thread_pool = QThreadPool.globalInstance()
        self._is_closed = False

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

        # Dispara carregamento assíncrono dos episódios
        QTimer.singleShot(10, self._load_episodes)

    def reject(self) -> None:
        self._is_closed = True
        self.cancel_token.cancel()
        super().reject()

    def closeEvent(self, event: Any) -> None:
        self._is_closed = True
        self.cancel_token.cancel()
        super().closeEvent(event)

    def _load_episodes(self) -> None:
        if self._is_closed:
            return
        if not self.profile or self.profile.source_type != "xtream":
            self.lbl_status.setText("Fonte sem suporte a episódios via API.")
            return

        self.lbl_status.setText("Carregando episódios do servidor...")
        task = BackgroundTask(
            _fetch_series_episodes_worker,
            self.profile,
            self.series.stream_id,
            cancel_token=self.cancel_token,
        )
        task.signals.succeeded.connect(self._on_episodes_loaded)
        task.signals.failed.connect(self._on_episodes_failed)
        self.thread_pool.start(task)

    def _on_episodes_loaded(self, data: Any, generation: int) -> None:
        if self._is_closed or self.cancel_token.is_cancelled():
            return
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

    def _on_episodes_failed(self, error_msg: str, generation: int) -> None:
        if self._is_closed or self.cancel_token.is_cancelled():
            return
        self.lbl_status.setText(f"Erro ao obter episódios: {error_msg}")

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
