from __future__ import annotations

from typing import Any, List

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

def build_multiview_page(self) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(16, 16, 16, 16)

    top_controls = QHBoxLayout()
    top_controls.setSpacing(8)
    title = QLabel("🔲 Modo Multiview (Até 4 Telas Simultâneas)")
    title.setStyleSheet("font-size: 18px; font-weight: bold; color: #38bdf8;")
    top_controls.addWidget(title)
    top_controls.addStretch(1)

    self.grid_mode_combo = QComboBox()
    self.grid_mode_combo.addItem("2 Telas (1x2 Split)", 2)
    self.grid_mode_combo.addItem("4 Telas (2x2 Quad)", 4)
    self.grid_mode_combo.setMinimumWidth(180)
    self.grid_mode_combo.setMaximumWidth(260)
    self.grid_mode_combo.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    self.grid_mode_combo.currentIndexChanged.connect(self._rebuild_multiview_grid)
    top_controls.addWidget(self.grid_mode_combo, 0)

    btn_stop_all = QPushButton("⏹ Parar Multiview")
    btn_stop_all.setObjectName("danger")
    btn_stop_all.setMinimumWidth(160)
    btn_stop_all.setMaximumWidth(220)
    btn_stop_all.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    btn_stop_all.clicked.connect(self.multiview_manager.stop_all)
    top_controls.addWidget(btn_stop_all, 0)

    layout.addLayout(top_controls)

    self.multi_grid_layout = QGridLayout()
    self.multi_screens: List[QLabel] = []
    self.multi_combos: List[QComboBox] = []

    grid_container = QWidget()
    grid_container.setLayout(self.multi_grid_layout)
    layout.addWidget(grid_container, 1)

    self._rebuild_multiview_grid()
    return page
