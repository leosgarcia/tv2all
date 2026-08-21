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

def build_epg_page(self) -> QWidget:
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
