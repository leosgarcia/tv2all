from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
from mpv_player import LibMpvPlayer, LibMpvError


class MultiviewPlayerManager:
    """Gerencia múltiplas instâncias de reprodução libmpv para grades multitela (2 a 9 telas)."""

    def __init__(self, runtime_dir: Path) -> None:
        self.runtime_dir = runtime_dir
        self.players: Dict[int, LibMpvPlayer] = {}
        self.active_audio_slot: int = 0

    def play_slot(self, slot_id: int, window_id: int, stream_url: str, extra_options: Optional[dict[str, str]] = None) -> None:
        if slot_id not in self.players:
            player = LibMpvPlayer(self.runtime_dir)
            self.players[slot_id] = player
        else:
            player = self.players[slot_id]

        opts = dict(extra_options or {})
        # Silencia slots secundários por padrão
        if slot_id != self.active_audio_slot:
            opts["mute"] = "yes"
        else:
            opts["mute"] = "no"

        player.play(window_id, stream_url, opts)

    def set_focus_audio(self, active_slot_id: int) -> None:
        self.active_audio_slot = active_slot_id
        for slot_id, player in self.players.items():
            if slot_id == active_slot_id:
                player.set_mute(False)
            else:
                player.set_mute(True)

    def stop_slot(self, slot_id: int) -> None:
        if slot_id in self.players:
            self.players[slot_id].stop()
            del self.players[slot_id]

    def stop_all(self) -> None:
        for player in self.players.values():
            player.stop()
        self.players.clear()

    def __del__(self) -> None:
        self.stop_all()
