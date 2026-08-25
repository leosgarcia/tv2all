from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List

from checker.models import HostResult, HttpResult
from url_security import redact_url


def best_result(results: List[HttpResult]) -> HttpResult:
    if not results:
        return HttpResult(
            label="not checked",
            url="",
            ok=False,
            status=None,
            reason="check skipped or produced no result",
            final_url=None,
            content_type=None,
            content_length=None,
            response_sample=None,
        )
    for candidate in results:
        if candidate.ok:
            return candidate
    for code in (200, 401, 403):
        for candidate in results:
            if candidate.status == code:
                return candidate
    return results[0]


def summarize_status(result: HttpResult) -> str:
    if result.status is None:
        return f"ERR ({result.reason})"
    return f"{result.status} {'OK' if result.ok else 'ERR'}"


def print_human(results: List[HostResult]) -> None:
    for item in results:
        print(f"Host: {item.host}")
        print(f"  DNS: {'OK' if item.resolved else 'FAIL'}"
              + (f" -> {', '.join(item.addresses)}" if item.addresses else ""))
        for name, is_open in item.tcp_checks.items():
            print(f"  {name}: {'OPEN' if is_open else 'CLOSED'}")
        best_get = best_result(item.http_get)
        best_portal = best_result(item.http_portal)
        print(f"  get.php best: {summarize_status(best_get)} [{best_get.label}]")
        if best_get.final_url:
            print(f"    final: {redact_url(best_get.final_url)}")
        if best_get.response_sample:
            print(f"    sample: {best_get.response_sample}")
        print(f"  /c/ best: {summarize_status(best_portal)} [{best_portal.label}]")
        if best_portal.final_url:
            print(f"    final: {redact_url(best_portal.final_url)}")
        if best_portal.response_sample:
            print(f"    sample: {best_portal.response_sample}")
        for endpoint, endpoint_result in item.additional_http.items():
            print(f"  {endpoint} best: {summarize_status(endpoint_result)}")
        comp = item.comparison
        print(f"  comparison: same_status={comp['same_status']} both_ok={comp['both_ok']} "
              f"get_vs_portal={comp['get_vs_portal']}")
        print()


def print_json(
    results: List[HostResult],
    skipped: List[Dict[str, str]],
    generated_files: Dict[str, str],
) -> None:
    payload = []
    for item in results:
        http_get = []
        for result in item.http_get:
            result_data = asdict(result)
            result_data["url"] = redact_url(result_data["url"])
            result_data["final_url"] = redact_url(result_data["final_url"])
            http_get.append(result_data)

        http_portal = []
        for result in item.http_portal:
            result_data = asdict(result)
            result_data["url"] = redact_url(result_data["url"])
            result_data["final_url"] = redact_url(result_data["final_url"])
            http_portal.append(result_data)

        attempts = []
        for attempt in item.attempts:
            attempt_data = asdict(attempt)
            attempt_data["url"] = redact_url(attempt_data["url"])
            attempt_data["final_url"] = redact_url(attempt_data["final_url"])
            attempts.append(attempt_data)

        additional_http = {}
        for endpoint, result in item.additional_http.items():
            result_data = asdict(result)
            result_data["url"] = redact_url(result_data["url"])
            result_data["final_url"] = redact_url(result_data["final_url"])
            additional_http[endpoint] = result_data

        payload.append(
            {
                "host": item.host,
                "resolved": item.resolved,
                "addresses": item.addresses,
                "tcp_checks": item.tcp_checks,
                "http_get": http_get,
                "http_portal": http_portal,
                "attempts": attempts,
                "additional_http": additional_http,
                "comparison": item.comparison,
            }
        )
    print(
        json.dumps(
            {
                "tested": payload,
                "skipped": skipped,
                "generated_files": generated_files,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


def write_csv_summary(results: List[HostResult], path: Path) -> None:
    headers = [
        "host",
        "service_port",
        "resolved",
        "addresses",
        "service_tcp",
        "portal_tcp_80",
        "portal_tcp_443",
        "best_get_status",
        "best_get_label",
        "best_portal_status",
        "best_portal_label",
        "epg_status",
        "api_status",
        "same_status",
        "both_ok",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        for item in results:
            best_get = best_result(item.http_get)
            best_portal = best_result(item.http_portal)
            writer.writerow(
                {
                    "host": item.host,
                    "service_port": item.service_port,
                    "resolved": item.resolved,
                    "addresses": ";".join(item.addresses),
                    "service_tcp": item.tcp_checks.get(f"service:{item.service_port}", False),
                    "portal_tcp_80": item.tcp_checks.get("portal:80", ""),
                    "portal_tcp_443": item.tcp_checks.get("portal:443", ""),
                    "best_get_status": best_get.status,
                    "best_get_label": best_get.label,
                    "best_portal_status": best_portal.status,
                    "best_portal_label": best_portal.label,
                    "epg_status": item.additional_http.get("xmltv.php").status
                    if item.additional_http.get("xmltv.php")
                    else "",
                    "api_status": item.additional_http.get("player_api.php").status
                    if item.additional_http.get("player_api.php")
                    else "",
                    "same_status": item.comparison["same_status"],
                    "both_ok": item.comparison["both_ok"],
                }
            )


def write_attempt_log(results: List[HostResult], path: Path) -> None:
    lines: List[str] = []
    for item in results:
        lines.append(f"Host: {item.host}")
        lines.append(f"Service port: {item.service_port}")
        lines.append(
            f"DNS: {'OK' if item.resolved else 'FAIL'}"
            + (f" -> {', '.join(item.addresses)}" if item.addresses else "")
        )
        for attempt in item.attempts:
            lines.append(
                f"[{attempt.category.upper()}] attempt={attempt.attempt} label={attempt.label} "
                f"ok={'yes' if attempt.ok else 'no'} status={attempt.status} reason={attempt.reason} "
                f"url={redact_url(attempt.url)}"
            )
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def build_final_report(
    results: List[HostResult],
    skipped: List[Dict[str, str]],
    generated_files: Dict[str, str],
) -> str:
    lines = [
        "Relatorio final",
        "",
        "| Host | Porta | Status | DNS | Playlist | Portal | EPG | API | Detalhe |",
        "|---|---:|---|---|---|---|---|---|---|",
    ]
    for item in results:
        best_get = best_result(item.http_get)
        best_portal = best_result(item.http_portal)
        status = "SUCESSO" if best_get.ok else "PORTAL_OK" if best_portal.ok else "ERRO"
        detail = (
            "playlist respondeu corretamente"
            if status == "SUCESSO"
            else "somente o portal respondeu"
            if status == "PORTAL_OK"
            else "nenhuma resposta HTTP positiva"
        )
        epg = item.additional_http.get("xmltv.php")
        api = item.additional_http.get("player_api.php")
        lines.append(
            f"| {item.host} | {item.service_port} | {status} | "
            f"{'OK' if item.resolved else 'ERRO'} | {summarize_status(best_get)} | "
            f"{summarize_status(best_portal)} | "
            f"{summarize_status(epg) if epg else '-'} | "
            f"{summarize_status(api) if api else '-'} | {detail} |"
        )
    for item in skipped:
        lines.append(
            f"| {item['host']} | {item['service_port']} | {item['status']} | - | - | - | - | - | "
            f"{item['detail']} |"
        )
    lines.extend(["", "Arquivos gerados:"])
    for label, file_path in generated_files.items():
        lines.append(f"- {label}: {file_path}")
    return "\n".join(lines)


def write_final_report(report_text: str, path: Path) -> None:
    path.write_text(report_text, encoding="utf-8")
