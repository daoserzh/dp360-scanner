"""DP360 Scanner CLI — `dp360-scan ...`."""
from __future__ import annotations

import json
import logging
import sys
import uuid
from pathlib import Path

import click

from dp360_scanner.heuristics import classify_column
from dp360_scanner.scanners import make_scanner
from dp360_scanner.uploader import DEFAULT_API, upload

VERSION = "0.1.0"


def _scan(target: str, sample_size: int) -> dict:
    """Локальное сканирование. Возвращает envelope для отправки."""
    scanner = make_scanner(target, sample_size=sample_size)
    findings = []
    columns_seen = 0
    try:
        for col in scanner.iter_columns():
            columns_seen += 1
            classification = classify_column(col.name, col.sample_values)
            if classification is None:
                continue
            findings.append({
                "asset": col.asset,
                "pii_type": classification["pii_type"],
                "confidence": classification["confidence"],
                "evidence": classification["evidence"],
            })
    finally:
        scanner.close()

    return {
        "source": target,
        "scan_id": str(uuid.uuid4()),
        "scanner_version": VERSION,
        "findings": findings,
        "_columns_scanned": columns_seen,  # info-only, удаляется перед отправкой
    }


@click.command()
@click.option("--target", required=True, help='Источник: "postgres://...", "mysql://...", "sqlite:///path", "file:///folder"')
@click.option("--token", default=None, help="Discovery-токен DP360. Можно через env DP360_TOKEN.")
@click.option("--api", default=DEFAULT_API, show_default=True, help="URL DP360 API")
@click.option("--sample-size", default=100, show_default=True, type=int)
@click.option("--dry-run", is_flag=True, help="Не отправлять, только напечатать envelope.")
@click.option("--output", type=click.Path(), default=None, help="Сохранить envelope в файл.")
@click.option("--verbose", "-v", is_flag=True)
def main(target: str, token: str | None, api: str, sample_size: int,
         dry_run: bool, output: str | None, verbose: bool) -> None:
    """Локальный сканер PII для DataPrivacy360."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    log = logging.getLogger("dp360-scan")

    log.info("Сканирую %s (sample_size=%s)", target, sample_size)
    envelope = _scan(target, sample_size)
    cols_scanned = envelope.pop("_columns_scanned", 0)
    log.info("Просканировано колонок: %s, найдено PII-полей: %s",
             cols_scanned, len(envelope["findings"]))

    if output:
        Path(output).write_text(json.dumps(envelope, ensure_ascii=False, indent=2),
                                encoding="utf-8")
        log.info("Сохранено: %s", output)

    if dry_run:
        click.echo(json.dumps(envelope, ensure_ascii=False, indent=2))
        return

    import os
    token = token or os.environ.get("DP360_TOKEN")
    if not token:
        click.echo("ERROR: --token не задан и DP360_TOKEN не установлен. "
                   "Используйте --dry-run чтобы посмотреть результат без отправки.",
                   err=True)
        sys.exit(2)

    log.info("Отправляю envelope в %s", api)
    result = upload(envelope, token=token, api_url=api)
    log.info(
        "DP360 ответ: source_id=%s created=%s updated=%s marked_stale=%s",
        result.get("source_id"), result.get("created"),
        result.get("updated"), result.get("marked_stale"),
    )


if __name__ == "__main__":
    main()
