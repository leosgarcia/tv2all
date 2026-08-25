from __future__ import annotations

import re
from typing import Any, Iterable, List, Optional, Set


class ParentalManager:
    """Gerencia detecção e bloqueio de categorias e canais adultos por PIN."""

    DEFAULT_ADULT_KEYWORDS = {
        "adult",
        "adulto",
        "adultos",
        "xxx",
        "+18",
        "18+",
        "erotic",
        "erotico",
        "playboy",
        "venus",
        "sextreme",
        "forman",
        "hustler",
        "redlight",
        "brazzers",
        "penthouse",
    }

    def __init__(self, blocked_categories: Optional[Iterable[str]] = None) -> None:
        self.blocked_categories: Set[str] = set(blocked_categories or [])

    def is_adult_content(self, title: str, category: str = "") -> bool:
        combined = f"{title.lower()} {category.lower()}"
        words = re.findall(r"\w+|\+18|18\+", combined)
        for keyword in self.DEFAULT_ADULT_KEYWORDS:
            if keyword in words or keyword in combined:
                return True
        if category and category.lower() in {c.lower() for c in self.blocked_categories}:
            return True
        return False

    def filter_channels(
        self,
        channels: List[Any],
        unlocked: bool = False,
        title_attr: str = "name",
        group_attr: str = "group",
    ) -> List[Any]:
        if unlocked:
            return channels
        visible: List[Any] = []
        for ch in channels:
            title = getattr(ch, title_attr, "")
            group = getattr(ch, group_attr, "")
            if not self.is_adult_content(title, group):
                visible.append(ch)
        return visible
