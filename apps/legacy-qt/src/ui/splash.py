from __future__ import annotations

from pathlib import Path

try:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QColor, QFont, QPixmap
    from PySide6.QtWidgets import QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QMainWindow, QProgressBar, QVBoxLayout, QWidget
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc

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
