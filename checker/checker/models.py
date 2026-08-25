from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from url_security import redact_url


@dataclass
class HttpResult:
    label: str
    url: str
    ok: bool
    status: Optional[int]
    reason: str
    final_url: Optional[str]
    content_type: Optional[str]
    content_length: Optional[int]
    response_sample: Optional[str]


@dataclass
class HostResult:
    host: str
    service_port: int
    resolved: bool
    addresses: List[str]
    tcp_checks: Dict[str, bool]
    http_get: List[HttpResult]
    http_portal: List[HttpResult]
    attempts: List[AttemptRecord]
    additional_http: Dict[str, HttpResult] = field(default_factory=dict)

    @property
    def comparison(self) -> Dict[str, Any]:
        from checker.report import best_result

        best_get = best_result(self.http_get)
        best_portal = best_result(self.http_portal)
        return {
            "same_status": best_get.status == best_portal.status,
            "both_ok": best_get.ok and best_portal.ok,
            "get_vs_portal": f"{best_get.status!s} vs {best_portal.status!s}",
            "get_final_url": redact_url(best_get.final_url),
            "portal_final_url": redact_url(best_portal.final_url),
        }


@dataclass
class HostSpec:
    host: str
    service_port: int


@dataclass
class AttemptRecord:
    host: str
    category: str
    label: str
    url: str
    attempt: int
    ok: bool
    status: Optional[int]
    reason: str
    final_url: Optional[str]
