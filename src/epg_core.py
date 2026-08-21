from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from typing import BinaryIO, Iterable, Optional


@dataclass(frozen=True)
class EpgChannel:
    channel_id: str
    name: str
    icon: str = ""


@dataclass(frozen=True)
class EpgProgram:
    channel_id: str
    title: str
    start: datetime
    stop: datetime
    description: str = ""


def parse_xmltv(payload: bytes) -> tuple[list[EpgChannel], list[EpgProgram]]:
    if payload[:2] == b"\x1f\x8b":
        payload = gzip.decompress(payload)
    root = ET.fromstring(payload)
    channels: list[EpgChannel] = []
    programs: list[EpgProgram] = []
    for element in root.findall("channel"):
        icon = element.find("icon")
        channels.append(
            EpgChannel(
                channel_id=element.attrib.get("id", ""),
                name=" ".join(element.findtext("display-name", "").split()),
                icon=icon.attrib.get("src", "") if icon is not None else "",
            )
        )
    for element in root.findall("programme"):
        try:
            start = parse_xmltv_datetime(element.attrib["start"])
            stop = parse_xmltv_datetime(element.attrib["stop"])
        except (KeyError, ValueError):
            continue
        programs.append(
            EpgProgram(
                channel_id=element.attrib.get("channel", ""),
                title=" ".join(element.findtext("title", "").split()),
                description=" ".join(element.findtext("desc", "").split()),
                start=start,
                stop=stop,
            )
        )
    return channels, programs


def parse_xmltv_datetime(value: str) -> datetime:
    raw = value.strip().split(" ", 1)[0]
    return datetime.strptime(raw, "%Y%m%d%H%M%S")


class EpgStore:
    """Repositório e indexador em memória para guias EPG com busca rápida."""

    def __init__(self) -> None:
        self.channels: dict[str, EpgChannel] = {}
        self.programs: dict[str, list[EpgProgram]] = {}

    def load_xmltv(self, payload: bytes) -> None:
        channels, programs = parse_xmltv(payload)
        for ch in channels:
            self.channels[ch.channel_id] = ch
        for prog in programs:
            self.programs.setdefault(prog.channel_id, []).append(prog)
        for cid in self.programs:
            self.programs[cid].sort(key=lambda p: p.start)

    def get_current_program(self, channel_id: str, when: Optional[datetime] = None) -> Optional[EpgProgram]:
        target = when or datetime.now()
        progs = self.programs.get(channel_id, [])
        for p in progs:
            if p.start <= target < p.stop:
                return p
        return None

    def get_programs_for_channel(self, channel_id: str) -> list[EpgProgram]:
        return self.programs.get(channel_id, [])
