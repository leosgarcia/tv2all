from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class NetworkBufferConfig:
    network_timeout: int = 15
    user_agent: str = "IPTVPlayerPro/2.0 (Windows; x64)"
    cache_secs: int = 10
    demuxer_max_bytes: str = "150M"
    demuxer_readahead_secs: int = 20
    hwdec: str = "auto-safe"  # 'auto-safe', 'd3d11va', 'nvdec', 'vaapi', 'no'
    deinterlace: str = "auto"
    low_latency_zapping: bool = True

    def get_mpv_options(self) -> Dict[str, str]:
        opts = {
            "network-timeout": str(self.network_timeout),
            "user-agent": self.user_agent,
            "hwdec": self.hwdec,
            "deinterlace": self.deinterlace,
        }
        if self.low_latency_zapping:
            opts.update({
                "demuxer-max-bytes": "64M",
                "demuxer-readahead-secs": "5",
                "cache": "yes",
                "cache-secs": "5",
                "cache-pause": "no",
            })
        else:
            opts.update({
                "demuxer-max-bytes": self.demuxer_max_bytes,
                "demuxer-readahead-secs": str(self.demuxer_readahead_secs),
                "cache": "yes",
                "cache-secs": str(self.cache_secs),
            })
        return opts
