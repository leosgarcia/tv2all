from __future__ import annotations

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication, QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc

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
