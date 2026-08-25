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

def build_ui(self) -> None:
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
        QTabWidget#settingsTabs::pane {
            border: 1px solid #1e293b;
            border-radius: 8px;
            background: #0b1120;
            top: -1px;
        }
        QTabWidget#settingsTabs QTabBar::tab {
            background: #111827;
            color: #94a3b8;
            border: 1px solid #1e293b;
            border-bottom: none;
            padding: 10px 18px;
            min-height: 24px;
            font-size: 18px;
            font-weight: 700;
        }
        QTabWidget#settingsTabs QTabBar::tab:selected {
            background: #0f172a;
            color: #e2e8f0;
            border-color: #334155;
        }
        QFrame#settingsCard {
            background-color: #0f172a;
            border: 1px solid #1e293b;
            border-radius: 8px;
        }
        QLabel#settingsCardTitle {
            color: #e2e8f0;
            font-size: 14px;
            font-weight: 700;
            border: none;
            background: transparent;
        }
        QLabel#settingsCardSubtitle {
            color: #94a3b8;
            font-size: 12px;
            font-weight: 500;
            border: none;
            background: transparent;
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
