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

def build_vod_page(self) -> QWidget:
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
