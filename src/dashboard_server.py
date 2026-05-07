from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import escape
import argparse
import json
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from daily_report import build_report_summary, fetch_rows, load_database_path, ReportSummary


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a local web dashboard for the Telegram MT5 robot")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host interface to bind.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to bind.")
    parser.add_argument("--database-path", default=None, help="Optional override for the SQLite database path.")
    return parser.parse_args()


def _coerce_positive_int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _query_first(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key)
    if not values:
        return None
    return values[0]


def summarize_action_groups(summary: ReportSummary) -> dict[str, int]:
    executed = 0
    errors = 0
    duplicates = 0
    skipped = 0
    review = 0

    for action, count in summary.action_counts.items():
        if action.endswith("executed"):
            executed += count
        elif action.endswith("error") or action == "demo_blocked":
            errors += count
        elif action.startswith("duplicate"):
            duplicates += count
        elif action.startswith("skip_"):
            skipped += count
            if action == "skip_review":
                review += count

    return {
        "executed": executed,
        "errors": errors,
        "duplicates": duplicates,
        "skipped": skipped,
        "review": review,
    }


def render_action_table(summary: ReportSummary) -> str:
    rows: list[str] = []
    for action, count in summary.action_counts.items():
        rows.append(
            "<tr>"
            f"<td>{escape(action)}</td>"
            f"<td class='num'>{count}</td>"
            "</tr>"
        )
    if not rows:
        rows.append("<tr><td colspan='2'>No messages in this range.</td></tr>")
    return "".join(rows)


def render_rank_table(title: str, items: dict[str, int], empty_label: str) -> str:
    rows: list[str] = []
    for key, count in items.items():
        rows.append(
            "<tr>"
            f"<td>{escape(key)}</td>"
            f"<td class='num'>{count}</td>"
            "</tr>"
        )
    if not rows:
        rows.append(f"<tr><td colspan='2'>{escape(empty_label)}</td></tr>")
    return (
        "<section class='panel small-panel'>"
        f"<h2>{escape(title)}</h2>"
        "<table><tbody>"
        f"{''.join(rows)}"
        "</tbody></table>"
        "</section>"
    )


def render_reasons(summary: ReportSummary) -> str:
    if not summary.top_reasons:
        return "<li>No skip or warning reasons recorded.</li>"
    return "".join(
        f"<li><span class='badge'>{count}x</span> {escape(reason)}</li>"
        for reason, count in summary.top_reasons
    )


def render_failures(summary: ReportSummary) -> str:
    if not summary.execution_failures:
        return "<tr><td colspan='6'>No execution failures recorded in this range.</td></tr>"

    rows: list[str] = []
    for failure in summary.execution_failures:
        rows.append(
            "<tr>"
            f"<td>{failure.message_id}</td>"
            f"<td>{escape(failure.symbol or 'UNKNOWN')}</td>"
            f"<td>{escape(failure.action)}</td>"
            f"<td>{escape(failure.source_format)}</td>"
            f"<td>{escape(str(failure.retcode) if failure.retcode is not None else '-')}</td>"
            f"<td>{escape(failure.mt5_comment or failure.message or '-')}</td>"
            "</tr>"
        )
    return "".join(rows)


def render_dashboard_html(
    *,
    summary: ReportSummary,
    days: int,
    include_all: bool,
    top: int,
    failure_limit: int,
    refresh_seconds: int,
) -> str:
    grouped = summarize_action_groups(summary)
    meta_refresh = f"<meta http-equiv='refresh' content='{refresh_seconds}'>" if refresh_seconds > 0 else ""
    filter_days = "" if include_all else str(days)
    filter_all = "checked" if include_all else ""

    return f"""<!doctype html>
<html lang='en'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  {meta_refresh}
  <title>Telegram MT5 Dashboard</title>
  <style>
    :root {{
      --bg: #f5efe2;
      --panel: rgba(255,255,255,0.84);
      --text: #1e1b18;
      --muted: #62574d;
      --accent: #0f766e;
      --accent-soft: #d5f3ef;
      --danger: #a61b1b;
      --warn: #8a5a12;
      --line: rgba(30, 27, 24, 0.12);
      --shadow: 0 18px 40px rgba(66, 48, 24, 0.12);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", "Trebuchet MS", sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(15,118,110,0.18), transparent 30%),
        radial-gradient(circle at top right, rgba(166,27,27,0.14), transparent 24%),
        linear-gradient(180deg, #f8f3e8 0%, #efe6d6 100%);
      min-height: 100vh;
    }}
    .shell {{ max-width: 1240px; margin: 0 auto; padding: 28px 20px 40px; }}
    .hero {{ display: grid; gap: 14px; margin-bottom: 22px; }}
    .eyebrow {{ color: var(--accent); text-transform: uppercase; font-size: 12px; letter-spacing: 0.14em; font-weight: 700; }}
    h1 {{ margin: 0; font-size: clamp(30px, 5vw, 56px); line-height: 0.98; }}
    .subtext {{ color: var(--muted); max-width: 900px; font-size: 15px; line-height: 1.6; }}
    .panel {{ background: var(--panel); border: 1px solid var(--line); border-radius: 24px; box-shadow: var(--shadow); backdrop-filter: blur(10px); }}
    .filters {{ padding: 18px; display: flex; flex-wrap: wrap; gap: 14px; align-items: end; margin-bottom: 20px; }}
    label {{ display: grid; gap: 6px; font-size: 13px; color: var(--muted); font-weight: 600; }}
    input[type='number'] {{ width: 100px; }}
    input[type='number'], input[type='text'] {{
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 10px 12px;
      font: inherit;
      background: rgba(255,255,255,0.92);
      color: var(--text);
    }}
    .check {{ display: flex; align-items: center; gap: 10px; padding-bottom: 10px; }}
    .check input {{ width: 18px; height: 18px; }}
    button {{
      border: 0;
      border-radius: 999px;
      padding: 12px 18px;
      background: linear-gradient(135deg, #0f766e, #155e75);
      color: white;
      font-weight: 700;
      cursor: pointer;
    }}
    .meta {{ display: flex; flex-wrap: wrap; gap: 12px; color: var(--muted); font-size: 13px; margin-bottom: 20px; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin-bottom: 20px; }}
    .card {{ padding: 18px; }}
    .card h2 {{ margin: 0 0 10px; font-size: 14px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; }}
    .metric {{ font-size: clamp(28px, 4vw, 44px); font-weight: 800; line-height: 1; }}
    .metric.executed {{ color: var(--accent); }}
    .metric.errors {{ color: var(--danger); }}
    .metric.duplicates {{ color: var(--warn); }}
    .grid {{ display: grid; grid-template-columns: 1.3fr 0.9fr; gap: 18px; align-items: start; }}
    .stack {{ display: grid; gap: 18px; }}
    .panel h2 {{ margin: 0 0 16px; font-size: 20px; }}
    .panel-body {{ padding: 20px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ padding: 12px 10px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; font-size: 14px; }}
    th {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    ul {{ margin: 0; padding-left: 18px; }}
    li {{ margin: 0 0 10px; line-height: 1.45; }}
    .badge {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 44px;
      padding: 4px 8px;
      border-radius: 999px;
      background: var(--accent-soft);
      color: var(--accent);
      font-weight: 700;
      margin-right: 8px;
    }}
    .small-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }}
    .small-panel {{ padding: 20px; }}
    .footer-note {{ margin-top: 18px; color: var(--muted); font-size: 13px; }}
    @media (max-width: 960px) {{
      .grid {{ grid-template-columns: 1fr; }}
      .small-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <main class='shell'>
    <section class='hero'>
      <div class='eyebrow'>Telegram to MT5 Control Room</div>
      <h1>Robot activity, execution health, and parser pressure in one view.</h1>
      <div class='subtext'>This dashboard reads the same SQLite history as the CLI report and turns it into a live browser view for demo-stage monitoring. It helps us see execution health, skipped formats, duplicate pressure, and where the parser still needs work.</div>
    </section>

    <form class='panel filters' method='get'>
      <label>
        Days
        <input type='number' name='days' min='1' value='{escape(filter_days)}' {'disabled' if include_all else ''}>
      </label>
      <label>
        Top Rows
        <input type='number' name='top' min='1' value='{top}'>
      </label>
      <label>
        Failure Rows
        <input type='number' name='limit_failures' min='1' value='{failure_limit}'>
      </label>
      <label>
        Auto Refresh (sec)
        <input type='number' name='refresh' min='0' value='{refresh_seconds}'>
      </label>
      <label class='check'>
        <input type='checkbox' name='all' value='1' {filter_all}>
        <span>Use full history</span>
      </label>
      <button type='submit'>Update Dashboard</button>
    </form>

    <div class='meta'>
      <span><strong>Range:</strong> {escape(summary.range_label)}</span>
      <span><strong>Database:</strong> {escape(str(summary.database_path))}</span>
      <span><strong>Observed Window:</strong> {escape(summary.first_processed_at_utc or '-')} -> {escape(summary.last_processed_at_utc or '-')}</span>
    </div>

    <section class='cards'>
      <article class='panel card'>
        <h2>Messages</h2>
        <div class='metric'>{summary.total_messages}</div>
      </article>
      <article class='panel card'>
        <h2>Executed</h2>
        <div class='metric executed'>{grouped['executed']}</div>
      </article>
      <article class='panel card'>
        <h2>Errors</h2>
        <div class='metric errors'>{grouped['errors']}</div>
      </article>
      <article class='panel card'>
        <h2>Duplicates</h2>
        <div class='metric duplicates'>{grouped['duplicates']}</div>
      </article>
      <article class='panel card'>
        <h2>Skipped</h2>
        <div class='metric'>{grouped['skipped']}</div>
      </article>
    </section>

    <section class='grid'>
      <div class='stack'>
        <section class='panel'>
          <div class='panel-body'>
            <h2>Action Breakdown</h2>
            <table>
              <thead>
                <tr><th>Action</th><th class='num'>Count</th></tr>
              </thead>
              <tbody>{render_action_table(summary)}</tbody>
            </table>
          </div>
        </section>

        <section class='panel'>
          <div class='panel-body'>
            <h2>Recent Execution Failures</h2>
            <table>
              <thead>
                <tr>
                  <th>Message</th>
                  <th>Symbol</th>
                  <th>Action</th>
                  <th>Format</th>
                  <th>Retcode</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>{render_failures(summary)}</tbody>
            </table>
          </div>
        </section>
      </div>

      <div class='stack'>
        <section class='panel'>
          <div class='panel-body'>
            <h2>Top Reasons</h2>
            <ul>{render_reasons(summary)}</ul>
            <div class='footer-note'>These are the main clues for what parser or safety rule we should improve next.</div>
          </div>
        </section>

        <div class='small-grid'>
          {render_rank_table('Top Symbols', summary.symbol_counts, 'No symbols yet.')}
          {render_rank_table('Top Formats', summary.source_format_counts, 'No formats yet.')}
        </div>
      </div>
    </section>
  </main>
</body>
</html>
"""


def build_dashboard_summary(database_path: Path, query: dict[str, list[str]]) -> tuple[ReportSummary, dict[str, int | bool]]:
    include_all = _query_first(query, "all") in {"1", "true", "yes", "on"}
    top = _coerce_positive_int(_query_first(query, "top"), 5)
    failure_limit = _coerce_positive_int(_query_first(query, "limit_failures"), 5)
    refresh_seconds = _coerce_positive_int(_query_first(query, "refresh"), 30)
    days = _coerce_positive_int(_query_first(query, "days"), 1)

    since_utc = None if include_all else datetime.now(UTC) - timedelta(days=days)
    range_label = "full history" if include_all else f"last {days} day(s)"
    rows = fetch_rows(database_path, since_utc=since_utc)
    summary = build_report_summary(
        rows,
        database_path=database_path,
        range_label=range_label,
        top_n=top,
        failure_limit=failure_limit,
    )
    return summary, {
        "days": days,
        "include_all": include_all,
        "top": top,
        "failure_limit": failure_limit,
        "refresh_seconds": refresh_seconds,
    }


def make_dashboard_app(database_path: Path):
    def app(environ, start_response):
        path = environ.get("PATH_INFO", "/")
        query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)

        if path == "/api/summary":
            summary, filters = build_dashboard_summary(database_path, query)
            payload = {
                "range": summary.range_label,
                "database_path": str(summary.database_path),
                "total_messages": summary.total_messages,
                "action_counts": summary.action_counts,
                "symbol_counts": summary.symbol_counts,
                "source_format_counts": summary.source_format_counts,
                "top_reasons": summary.top_reasons,
                "execution_failures": [failure.__dict__ for failure in summary.execution_failures],
                "filters": filters,
                "first_processed_at_utc": summary.first_processed_at_utc,
                "last_processed_at_utc": summary.last_processed_at_utc,
            }
            body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            start_response("200 OK", [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(body)))])
            return [body]

        if path != "/":
            body = b"Not Found"
            start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(body)))])
            return [body]

        summary, filters = build_dashboard_summary(database_path, query)
        body_text = render_dashboard_html(summary=summary, **filters)
        body = body_text.encode("utf-8")
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body)))])
        return [body]

    return app


def main() -> None:
    args = parse_args()
    database_path = Path(args.database_path).expanduser() if args.database_path else load_database_path()
    if not database_path.exists():
        raise SystemExit(f"Database not found: {database_path}")

    app = make_dashboard_app(database_path)
    print(f"Telegram MT5 dashboard running at http://{args.host}:{args.port}")
    print(f"Database: {database_path}")
    with make_server(args.host, args.port, app) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
