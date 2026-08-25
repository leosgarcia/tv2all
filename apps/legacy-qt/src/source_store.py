from __future__ import annotations

import json
import hashlib
import hmac
import secrets
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from credential_store import build_credential_target, get_credential_store
from source_core import SourceProfile, profile_from_dict
from url_security import redact_url


class SourceStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.profiles: list[SourceProfile] = []
        self.favorites: set[str] = set()
        self.settings: Dict[str, Any] = {"parental_pin_hash": ""}
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict):
            return
        self.profiles = []
        needs_migration_save = False
        for item in data.get("profiles", []):
            if not isinstance(item, dict):
                continue
            if not item.get("profile_id"):
                needs_migration_save = True
            try:
                prof = profile_from_dict(item)
                self.profiles.append(prof)
            except ValueError:
                continue
        favorites = data.get("favorites", [])
        self.favorites = {redact_url(str(item)) or "" for item in favorites if isinstance(item, str)}
        self.favorites.discard("")
        settings = data.get("settings")
        if isinstance(settings, dict):
            self.settings.update(settings)
        if needs_migration_save:
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "profiles": [profile.to_dict() for profile in self.profiles],
            "favorites": sorted(self.favorites),
            "settings": self.settings,
        }
        temporary_path = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary_path.replace(self.path)

    def add(self, profile: SourceProfile) -> None:
        self.profiles.append(profile)
        self.save()

    def update(self, index: int, profile: SourceProfile) -> None:
        if 0 <= index < len(self.profiles):
            self.profiles[index] = profile
            self.save()

    def remove(self, index: int) -> None:
        if 0 <= index < len(self.profiles):
            prof = self.profiles[index]
            if prof.source_type == "xtream" and prof.profile_id:
                try:
                    store = get_credential_store()
                    if store.is_available():
                        store.delete_secret(build_credential_target(prof.profile_id))
                except Exception:
                    pass
            del self.profiles[index]
            self.save()

    def toggle_favorite(self, channel_url: str) -> bool:
        favorite_key = redact_url(channel_url) or channel_url
        if favorite_key in self.favorites:
            self.favorites.remove(favorite_key)
            state = False
        else:
            self.favorites.add(favorite_key)
            state = True
        self.save()
        return state

    def set_parental_pin(self, pin: str) -> None:
        if not pin.isdigit() or len(pin) < 4:
            raise ValueError("PIN deve conter pelo menos 4 dígitos")
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 200_000)
        self.settings["parental_pin_hash"] = f"{salt.hex()}:{digest.hex()}"
        self.save()

    def verify_parental_pin(self, pin: str) -> bool:
        encoded = self.settings.get("parental_pin_hash", "")
        try:
            salt_hex, digest_hex = encoded.split(":", 1)
            expected = bytes.fromhex(digest_hex)
            actual = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt_hex), 200_000)
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(actual, expected)
