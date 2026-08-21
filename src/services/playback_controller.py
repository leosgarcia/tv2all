from __future__ import annotations

from typing import Any, Callable, Optional

try:
    from PySide6.QtCore import QPropertyAnimation, QTimer, Qt
    from PySide6.QtWidgets import QApplication
except ImportError:
    QPropertyAnimation = None
    QTimer = None
    Qt = None
    QApplication = None

from custom_dns import resolve_url_with_custom_dns
from player_core import Channel


ResolveUrlFunc = Callable[[str], tuple[str, Optional[dict[str, str]]]]


class PlaybackController:
    def __init__(
        self,
        mpv: Any,
        buffer_config: Any,
        resolve_url: ResolveUrlFunc = resolve_url_with_custom_dns,
    ) -> None:
        self.mpv = mpv
        self.buffer_config = buffer_config
        self.resolve_url = resolve_url
        self.watchdog_failures = 0
        self.current_channel_for_watchdog: Optional[Channel] = None

    def play_channel(self, window_id: int, channel: Channel) -> tuple[str, dict[str, str]]:
        play_url, extra_opts = self.resolve_url(channel.url)
        opts = self.buffer_config.get_mpv_options()
        if extra_opts:
            opts.update(extra_opts)
        self.mpv.play(window_id, play_url, opts)
        self.current_channel_for_watchdog = channel
        self.watchdog_failures = 0
        return play_url, opts

    def play_url(self, window_id: int, url: str) -> tuple[str, dict[str, str]]:
        play_url, extra_opts = self.resolve_url(url)
        opts = self.buffer_config.get_mpv_options()
        if extra_opts:
            opts.update(extra_opts)
        self.mpv.play(window_id, play_url, opts)
        self.watchdog_failures = 0
        return play_url, opts

    def stop(self) -> None:
        self.mpv.stop()
        self.current_channel_for_watchdog = None
        self.watchdog_failures = 0

    def set_volume(self, volume: int) -> None:
        self.mpv.set_volume(volume)

    def set_mute(self, muted: bool) -> None:
        self.mpv.set_mute(muted)

    def toggle_mute(self, muted: bool) -> bool:
        new_state = not muted
        self.set_mute(new_state)
        return new_state

    def toggle_pause(self, paused: bool) -> bool:
        new_state = not paused
        self.mpv.set_pause(new_state)
        return new_state

    def set_pause(self, paused: bool) -> None:
        self.mpv.set_pause(paused)

    def set_aspect_ratio(self, value: str) -> None:
        self.mpv.set_aspect_ratio(value)

    def cycle_audio(self) -> None:
        self.mpv.cycle_audio()

    def watchdog_check(self, window_id: int) -> bool:
        channel = self.current_channel_for_watchdog
        if channel is None:
            return False
        if self.mpv.is_playing():
            self.watchdog_failures = 0
            return False
        self.watchdog_failures += 1
        if self.watchdog_failures >= 2:
            self.play_channel(window_id, channel)
            return True
        return False

    def toggle_fullscreen(self, window: Any) -> None:
        if Qt is None or QTimer is None:
            return
        self = window
        if self._fs_active:
            self._fs_active = False
            self.osd_hide_timer.stop()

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

            if hasattr(self, "live_splitter"):
                self.live_splitter.setSizes([0, 0, 0])
            self.setMinimumSize(0, 0)

            self.showNormal()
            was_max = getattr(self, "_was_maximized", True)
            if was_max:
                QTimer.singleShot(40, self.showMaximized)

            def _restore_splitter() -> None:
                if hasattr(self, "live_splitter"):
                    self.live_splitter.setSizes([220, 320, 740])

            QTimer.singleShot(80, _restore_splitter)
            self.btn_fullscreen.setText("⛶")
            self.btn_fullscreen.setToolTip("Tela Cheia (F / F11 / ESC)")
            self.statusBar().showMessage("Modo janela restaurado.")
        else:
            self._was_maximized = self.isMaximized()
            self._fs_active = True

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

            if hasattr(self, "live_splitter"):
                self.live_splitter.setSizes([0, 0, 9999])

            self.showFullScreen()
            self.activateWindow()
            self.btn_fullscreen.setText("🗗")
            self.btn_fullscreen.setToolTip("Sair da Tela Cheia (F ou ESC)")
            self.osd_hide_timer.start(4000)

    def auto_hide_osd(self, window: Any) -> None:
        if QPropertyAnimation is None or Qt is None:
            return
        self = window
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
            self._osd_anim = anim
        self.setCursor(Qt.CursorShape.BlankCursor)

    def reset_osd_timer(self, window: Any) -> None:
        self = window
        if not self._fs_active:
            return
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if hasattr(self, "osd_box"):
            self.osd_box.setWindowOpacity(1.0)
            self.osd_box.show()
        self.osd_hide_timer.start(3500)
