from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class CatchupBuilder:
    """Gera URLs de Replay / Catch-up e Timeshift para canais que suportam arquivo."""

    @staticmethod
    def build_catchup_url(
        stream_url: str,
        start_time: datetime,
        duration_secs: int,
        catchup_type: str = "default",
        catchup_source: Optional[str] = None,
    ) -> str:
        """
        Gera a URL de reprodução do programa anterior.
        Formatos comuns:
        - Xtream / timeshift: http://servidor/timeshift/user/pass/duration/YYYY-MM-DD:HH-MM/stream_id.ts
        - Append / query: ?utc={utc}&lutc={lutc}
        - Flussonic: /timeshift_abs-{utc}.m3u8
        """
        start_utc = int(start_time.timestamp())
        start_iso = start_time.strftime("%Y-%m-%d:%H-%M")

        if catchup_source and "{" in catchup_source:
            # Modelo customizado fornecido pela tag catchup-source do M3U
            formatted_source = catchup_source.replace("{utc}", str(start_utc))
            formatted_source = formatted_source.replace("{lutc}", str(int(datetime.now().timestamp())))
            formatted_source = formatted_source.replace("{duration}", str(duration_secs))
            formatted_source = formatted_source.replace("{offset}", str(duration_secs))
            formatted_source = formatted_source.replace("{Y}", start_time.strftime("%Y"))
            formatted_source = formatted_source.replace("{m}", start_time.strftime("%m"))
            formatted_source = formatted_source.replace("{d}", start_time.strftime("%d"))
            formatted_source = formatted_source.replace("{H}", start_time.strftime("%H"))
            formatted_source = formatted_source.replace("{M}", start_time.strftime("%M"))
            formatted_source = formatted_source.replace("{S}", start_time.strftime("%S"))

            if formatted_source.startswith("?"):
                parsed = urlsplit(stream_url)
                delim = "&" if parsed.query else "?"
                return stream_url + delim + formatted_source.lstrip("?")
            elif formatted_source.startswith("http"):
                return formatted_source

        # Padrão Xtream se detectado na URL
        parsed = urlsplit(stream_url)
        path_parts = [p for p in parsed.path.split("/") if p]
        
        # Xtream ao vivo padrão: http://server:port/live/username/password/12345.ts ou http://server:port/username/password/12345
        if len(path_parts) >= 3:
            username = path_parts[0] if path_parts[0] != "live" else path_parts[1]
            password = path_parts[1] if path_parts[0] != "live" else path_parts[2]
            filename = path_parts[-1]
            stream_id = filename.split(".")[0]
            duration_mins = max(1, duration_secs // 60)
            
            timeshift_path = f"/timeshift/{username}/{password}/{duration_mins}/{start_iso}/{stream_id}.ts"
            return urlunsplit((parsed.scheme, parsed.netloc, timeshift_path, "", ""))

        # Padrão query param fallback (?utc=...)
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query["utc"] = str(start_utc)
        query["lutc"] = str(int(datetime.now().timestamp()))
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))
