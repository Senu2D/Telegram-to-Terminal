from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import argparse
import json
import os
from pathlib import Path
import sqlite3
from typing import Any

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_PATH = ROOT_DIR / "data" / "robot.db"


@dataclass
class ExecutionFailure:
    message_id: int
    symbol: str | None
    action: str
    source_format: str
    processed_at_utc: str | None
    status: str | None
    message: str | None
    retcode: int | None
    mt5_comment: str | None


@dataclass
class ReportSummary:
    database_path: Path
    range_label: str
    total_messages: int
    action_counts: dict[str, int]
    symbol_counts: dict[str, int]
    source_format_counts: dict[str, int]
    top_reasons: list[tuple[str, int]]
    execution_failures: list[ExecutionFailure]
    first_processed_at_utc: str | None
    last_processed_at_utc: str | None


def load_database_path() -> Path:
    load_dotenv()
    return Path(os.getenv("DATABASE_PATH", str(DEFAULT_DATABASE_PATH))).expanduser()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize Telegram-to-MT5 router activity from robot.db")
    parser.add_argument("--database-path", default=None, help="Optional override for the SQLite database path.")
    parser.add_argument("--days", type=int, default=1, help="How many trailing days to include. Use 0 with --all for full history.")
    parser.add_argument("--all", action="store_true", help="Report across the full database history.")
    parser.add_argument("--limit-failures", type=int, default=5, help="How many recent execution failures to show.")
    parser.add_argument("--top", type=int, default=5, help="How many top symbols, formats, and reasons to show.")
    return parser.parse_args()


def _parse_json(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def fetch_rows(database_path: Path, *, since_utc: datetime | None = None) -> list[dict[str, Any]]:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in connection.execute(
            """
            SELECT
                message_id,
                action,
                symbol,
                source_format,
                message_date_utc,
                processed_at_utc,
                reasons_json,
                execution_json,
                parse_json
            FROM processed_messages
            ORDER BY processed_at_utc ASC, message_id ASC
            """
        )]
    finally:
        connection.close()

    if since_utc is None:
        return rows

    filtered: list[dict[str, Any]] = []
    for row in rows:
        processed_at = _parse_iso_datetime(row.get("processed_at_utc"))
        if processed_at is None:
            continue
        if processed_at >= since_utc:
            filtered.append(row)
    return filtered


def build_report_summary(
    rows: list[dict[str, Any]],
    *,
    database_path: Path,
    range_label: str,
    top_n: int = 5,
    failure_limit: int = 5,
) -> ReportSummary:
    action_counts = Counter()
    symbol_counts = Counter()
    source_format_counts = Counter()
    reason_counts = Counter()
    execution_failures: list[ExecutionFailure] = []

    first_processed_at_utc = rows[0].get("processed_at_utc") if rows else None
    last_processed_at_utc = rows[-1].get("processed_at_utc") if rows else None

    for row in rows:
        action = row.get("action") or "unknown"
        symbol = row.get("symbol") or "UNKNOWN"
        source_format = row.get("source_format") or "unknown"

        action_counts[action] += 1
        symbol_counts[symbol] += 1
        source_format_counts[source_format] += 1

        for reason in _parse_json(row.get("reasons_json"), []):
            if isinstance(reason, str) and reason.strip():
                reason_counts[reason.strip()] += 1

        execution = _parse_json(row.get("execution_json"), {})
        if not isinstance(execution, dict):
            continue
        status = execution.get("status")
        if status != "error":
            continue

        response = execution.get("response") if isinstance(execution.get("response"), dict) else {}
        execution_failures.append(
            ExecutionFailure(
                message_id=int(row.get("message_id") or 0),
                symbol=row.get("symbol"),
                action=action,
                source_format=source_format,
                processed_at_utc=row.get("processed_at_utc"),
                status=status if isinstance(status, str) else None,
                message=execution.get("message") if isinstance(execution.get("message"), str) else None,
                retcode=response.get("retcode") if isinstance(response.get("retcode"), int) else None,
                mt5_comment=response.get("comment") if isinstance(response.get("comment"), str) else None,
            )
        )

    execution_failures.sort(key=lambda item: item.processed_at_utc or "", reverse=True)

    return ReportSummary(
        database_path=database_path,
        range_label=range_label,
        total_messages=len(rows),
        action_counts=dict(sorted(action_counts.items(), key=lambda item: (-item[1], item[0]))),
        symbol_counts=dict(sorted(symbol_counts.items(), key=lambda item: (-item[1], item[0]))[:top_n]),
        source_format_counts=dict(sorted(source_format_counts.items(), key=lambda item: (-item[1], item[0]))[:top_n]),
        top_reasons=sorted(reason_counts.items(), key=lambda item: (-item[1], item[0]))[:top_n],
        execution_failures=execution_failures[:failure_limit],
        first_processed_at_utc=first_processed_at_utc,
        last_processed_at_utc=last_processed_at_utc,
    )


def render_report(summary: ReportSummary) -> str:
    lines: list[str] = []
    lines.append("Telegram MT5 Daily Report")
    lines.append(f"Database: {summary.database_path}")
    lines.append(f"Range: {summary.range_label}")
    lines.append(f"Messages processed: {summary.total_messages}")
    if summary.first_processed_at_utc and summary.last_processed_at_utc:
        lines.append(f"Observed window: {summary.first_processed_at_utc} -> {summary.last_processed_at_utc}")

    lines.append("")
    lines.append("Action Counts")
    if summary.action_counts:
        for action, count in summary.action_counts.items():
            lines.append(f"- {action}: {count}")
    else:
        lines.append("- No messages found in the selected range.")

    lines.append("")
    lines.append("Top Symbols")
    if summary.symbol_counts:
        for symbol, count in summary.symbol_counts.items():
            lines.append(f"- {symbol}: {count}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("Top Formats")
    if summary.source_format_counts:
        for source_format, count in summary.source_format_counts.items():
            lines.append(f"- {source_format}: {count}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("Top Reasons")
    if summary.top_reasons:
        for reason, count in summary.top_reasons:
            lines.append(f"- {count}x {reason}")
    else:
        lines.append("- No skip or warning reasons recorded.")

    lines.append("")
    lines.append("Recent Execution Failures")
    if summary.execution_failures:
        for failure in summary.execution_failures:
            details = []
            if failure.retcode is not None:
                details.append(f"retcode={failure.retcode}")
            if failure.mt5_comment:
                details.append(f"comment={failure.mt5_comment}")
            if failure.message:
                details.append(f"message={failure.message}")
            joined = "; ".join(details) if details else "no extra MT5 detail"
            lines.append(
                f"- message_id={failure.message_id} symbol={failure.symbol or 'UNKNOWN'} action={failure.action} "
                f"format={failure.source_format} at={failure.processed_at_utc or 'unknown'} -> {joined}"
            )
    else:
        lines.append("- No execution failures recorded in the selected range.")

    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    database_path = Path(args.database_path).expanduser() if args.database_path else load_database_path()
    if not database_path.exists():
        raise SystemExit(f"Database not found: {database_path}")

    since_utc: datetime | None = None
    if not args.all:
        if args.days < 1:
            raise SystemExit("--days must be at least 1 unless --all is used.")
        since_utc = datetime.now(UTC) - timedelta(days=args.days)
        range_label = f"last {args.days} day(s)"
    else:
        range_label = "full history"

    rows = fetch_rows(database_path, since_utc=since_utc)
    summary = build_report_summary(
        rows,
        database_path=database_path,
        range_label=range_label,
        top_n=max(args.top, 1),
        failure_limit=max(args.limit_failures, 1),
    )
    print(render_report(summary))


if __name__ == "__main__":
    main()
