#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from checker.models import AttemptRecord, HostResult, HostSpec, HttpResult
from checker.network import (
    PinnedHTTPConnection,
    PinnedHTTPSConnection,
    build_playlist_query,
    build_url,
    check_tcp,
    fetch_http,
    format_host,
    is_private_address,
    parse_host_spec,
    resolve_host,
    validate_dns_servers,
    validate_endpoint_path,
)
from checker import network as network_checks
from checker.report import (
    best_result,
    build_final_report,
    print_human,
    print_json,
    summarize_status,
    write_attempt_log,
    write_csv_summary,
    write_final_report,
)
from checker.state import (
    QUARANTINE_ERROR_DAYS,
    execution_lock,
    get_host_state,
    host_state_key,
    load_host_state,
    save_host_state,
    update_host_state,
)
from app_paths import (
    get_app_resource_dir,
    get_checker_lock_path,
    get_checker_state_path,
    get_reports_dir,
    migrate_legacy_data,
)
from url_security import SENSITIVE_QUERY_KEYS, redact_url


DEFAULT_PORT = 8880
DEFAULT_TIMEOUT = 12.0
DEFAULT_RETRIES = 3
DEFAULT_PORTAL_PORTS = [80, 443]
DEFAULT_SCHEMES = ["http", "https"]
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; ConnectivityChecker/1.0)"
ENV_FILE_NAME = ".env"
USERNAME_ENV_NAME = "IPTV_USERNAME"
PASSWORD_ENV_NAME = "IPTV_PASSWORD"
STATE_FILE_NAME = "iptv_host_state.json"
LOCK_FILE_NAME = ".iptv_checker.lock"


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return

    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("export "):
            entry = entry[7:].lstrip()
        if "=" not in entry:
            raise ValueError(f"Invalid entry in {path} at line {line_number}")

        name, value = entry.split("=", 1)
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if name:
            os.environ.setdefault(name, value)


def test_host(
    host: str,
    service_port: int,
    username: Optional[str],
    password: Optional[str],
    portal_ports: List[int],
    schemes: List[str],
    timeout: float,
    retries: int,
    verbose: bool = False,
    dns_servers: Optional[List[str]] = None,
    playlist_path: str = "/get.php",
    portal_path: str = "/c/",
    check_epg: bool = False,
    check_api: bool = False,
) -> HostResult:
    return network_checks.test_host(
        host,
        service_port,
        username,
        password,
        portal_ports,
        schemes,
        timeout,
        retries,
        verbose,
        dns_servers,
        playlist_path,
        portal_path,
        check_epg,
        check_api,
        resolve_host_func=resolve_host,
        check_tcp_func=check_tcp,
        fetch_http_func=fetch_http,
    )


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check DNS, TCP port 8880, and HTTP behavior for IPTV-style endpoints."
    )
    parser.add_argument(
        "hosts",
        nargs="*",
        help="Base hosts, domains, or URLs to test, for example: live.example.com or http://live.example.com:8080",
    )
    parser.add_argument(
        "--hosts-file",
        help="Path to a text file with one host or URL per line",
    )
    parser.add_argument("--username", help=f"Username for get.php (used with --with-credentials)")
    parser.add_argument("--password", help=f"Password for get.php (used with --with-credentials)")
    credentials = parser.add_mutually_exclusive_group()
    credentials.add_argument(
        "--with-credentials",
        action="store_true",
        help="Explicitly enable credentials from .env or command line",
    )
    credentials.add_argument(
        "--no-credentials",
        action="store_true",
        help="Do not send Xtream credentials (default)",
    )
    parser.add_argument(
        "--allow-insecure-http",
        action="store_true",
        help="Allow credentials over HTTP; unsafe and disabled by default",
    )
    parser.add_argument(
        "--allow-private-addresses",
        action="store_true",
        help="Allow credential checks against non-global addresses",
    )
    parser.add_argument(
        "--service-port",
        type=int,
        default=DEFAULT_PORT,
        help="Port used by get.php checks",
    )
    parser.add_argument(
        "--portal-port",
        dest="portal_ports",
        action="append",
        type=int,
        help="Portal port to test; can be repeated. Default: 80 and 443",
    )
    parser.add_argument(
        "--skip-portal",
        action="store_true",
        help="Skip TCP and HTTP portal checks to speed up large host lists",
    )
    parser.add_argument(
        "--scheme",
        dest="schemes",
        action="append",
        choices=["http", "https"],
        help="Scheme to test; can be repeated. Default: http and https",
    )
    parser.add_argument(
        "--playlist-path",
        default="/get.php",
        help="Playlist endpoint path. Default: /get.php",
    )
    parser.add_argument(
        "--portal-path",
        default="/c/",
        help="Portal endpoint path. Default: /c/",
    )
    parser.add_argument(
        "--check-epg",
        action="store_true",
        help="Check the xmltv.php EPG endpoint",
    )
    parser.add_argument(
        "--check-api",
        action="store_true",
        help="Check the player_api.php endpoint",
    )
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Timeout in seconds")
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES, help="Retries per check")
    parser.add_argument(
        "--dns-server",
        dest="dns_servers",
        action="append",
        help="DNS server IPv4/IPv6 to use; can be repeated (default: system DNS)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show progress for DNS, TCP and HTTP checks",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of human-readable output",
    )
    return parser.parse_args(argv)


def load_host_specs(args: argparse.Namespace) -> List[HostSpec]:
    entries: List[str] = list(args.hosts)
    if args.hosts_file:
        with open(args.hosts_file, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                entries.append(line)

    if not entries:
        raise SystemExit("Provide at least one host or use --hosts-file.")

    specs: List[HostSpec] = []
    for entry in entries:
        specs.append(parse_host_spec(entry, args.service_port))
    return specs


def _main_locked(argv: List[str]) -> int:
    project_root = Path(__file__).resolve().parents[2]
    load_env_file(project_root / ENV_FILE_NAME)
    args = parse_args(argv)
    username = (args.username or os.getenv(USERNAME_ENV_NAME)) if args.with_credentials else None
    password = (args.password or os.getenv(PASSWORD_ENV_NAME)) if args.with_credentials else None
    if args.with_credentials and (not username or not password):
        raise SystemExit(
            f"Configure {USERNAME_ENV_NAME} and {PASSWORD_ENV_NAME} in .env "
            "or provide --username and --password together with --with-credentials."
        )
    if (args.username or args.password) and not args.with_credentials:
        raise SystemExit("--username e --password exigem --with-credentials.")
    portal_ports = [] if args.skip_portal else args.portal_ports if args.portal_ports else DEFAULT_PORTAL_PORTS
    schemes = args.schemes if args.schemes else DEFAULT_SCHEMES
    if args.with_credentials and "http" in schemes and not args.allow_insecure_http:
        raise SystemExit(
            "Credenciais via HTTP estão bloqueadas. Use HTTPS ou "
            "--allow-insecure-http conscientemente."
        )
    dns_servers = validate_dns_servers(args.dns_servers)
    playlist_path = validate_endpoint_path(args.playlist_path)
    portal_path = validate_endpoint_path(args.portal_path)
    specs = load_host_specs(args)
    output_dir = get_reports_dir()
    output_dir.mkdir(parents=True, exist_ok=True)
    state_path = get_checker_state_path()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = load_host_state(state_path)
    today = date.today().isoformat()
    results: List[HostResult] = []
    skipped: List[Dict[str, str]] = []
    for index, spec in enumerate(specs, 1):
        key = host_state_key(spec)
        record = get_host_state(state, key)
        error_dates = record.get("error_dates", [])
        if record.get("quarantined"):
            skipped.append(
                {
                    "host": spec.host,
                    "service_port": str(spec.service_port),
                    "status": "QUARENTENA",
                    "detail": "cinco dias distintos com erro",
                }
            )
            if args.verbose:
                print(f"[{index}/{len(specs)}] Ignorado {spec.host}: quarentena", flush=True)
            continue
        if today in error_dates:
            skipped.append(
                {
                    "host": spec.host,
                    "service_port": str(spec.service_port),
                    "status": "IGNORADO",
                    "detail": "erro já registrado hoje",
                }
            )
            if args.verbose:
                print(f"[{index}/{len(specs)}] Ignorado {spec.host}: erro de hoje", flush=True)
            continue
        if args.with_credentials and not args.allow_private_addresses:
            resolved, addresses = resolve_host(spec.host, dns_servers, args.timeout)
            if not resolved or any(is_private_address(address) for address in addresses):
                skipped.append(
                    {
                        "host": spec.host,
                        "service_port": str(spec.service_port),
                        "status": "BLOQUEADO",
                        "detail": "DNS sem endereço global; use --allow-private-addresses se autorizado",
                    }
                )
                if args.verbose:
                    print(f"[{index}/{len(specs)}] Bloqueado {spec.host}: destino não global", flush=True)
                continue
        if args.verbose:
            print(
                f"[{index}/{len(specs)}] Iniciando {spec.host}:{spec.service_port}",
                flush=True,
            )
        result = test_host(
            spec.host,
            spec.service_port,
            username,
            password,
            portal_ports,
            schemes,
            args.timeout,
            args.retries,
            args.verbose,
            dns_servers,
            playlist_path,
            portal_path,
            args.check_epg,
            args.check_api,
        )
        results.append(result)
        best_get = best_result(result.http_get)
        best_portal = best_result(result.http_portal)
        succeeded = best_get.ok or best_portal.ok
        updated_record = update_host_state(state, key, today, succeeded)
        save_host_state(state_path, state)
        if args.verbose:
            outcome = "SUCESSO" if best_get.ok else "PORTAL_OK" if best_portal.ok else "ERRO"
            print(
                f"    concluído: DNS={'OK' if result.resolved else 'FAIL'}, "
                f"get.php={summarize_status(best_get)}, "
                f"status={outcome}",
                flush=True,
            )
            if updated_record.get("quarantined"):
                print("    host movido para quarentena após cinco dias de erro", flush=True)
    save_host_state(state_path, state)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = output_dir / f"iptv_summary_{stamp}.csv"
    log_path = output_dir / f"iptv_attempts_{stamp}.log"
    report_path = output_dir / f"iptv_report_{stamp}.md"
    write_csv_summary(results, csv_path)
    write_attempt_log(results, log_path)
    generated_files = {
        "CSV resumido": str(csv_path),
        "Log detalhado": str(log_path),
        "Relatorio final": str(report_path),
        "Estado dos hosts": str(state_path),
    }
    report_text = build_final_report(
        results,
        skipped,
        generated_files,
    )
    write_final_report(report_text, report_path)
    if args.json:
        print_json(results, skipped, generated_files)
    else:
        print_human(results)
        print()
        print(report_text)
    return 0


def main(argv: List[str]) -> int:
    migrate_legacy_data()
    lock_path = get_checker_lock_path()
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with execution_lock(lock_path):
        return _main_locked(argv)


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        print("\nExecução interrompida pelo usuário.", file=sys.stderr)
        raise SystemExit(130)
