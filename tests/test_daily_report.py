from pathlib import Path

from daily_report import build_report_summary, render_report


def test_build_report_summary_counts_actions_symbols_and_formats() -> None:
    rows = [
        {
            "message_id": 1,
            "action": "demo_executed",
            "symbol": "XAUUSD",
            "source_format": "narrative_level_entry",
            "processed_at_utc": "2026-04-01T07:20:44+00:00",
            "reasons_json": "[]",
            "execution_json": '{"status": "executed"}',
        },
        {
            "message_id": 2,
            "action": "duplicate_body",
            "symbol": "XAUUSD",
            "source_format": "narrative_level_entry",
            "processed_at_utc": "2026-04-01T07:23:33+00:00",
            "reasons_json": '["Message body matches an already processed signal."]',
            "execution_json": None,
        },
        {
            "message_id": 3,
            "action": "skip_symbol_not_allowed",
            "symbol": "USDJPY",
            "source_format": "narrative_level_entry",
            "processed_at_utc": "2026-04-01T07:30:00+00:00",
            "reasons_json": '["Symbol USDJPY is not in the allowed symbol list."]',
            "execution_json": None,
        },
    ]

    summary = build_report_summary(
        rows,
        database_path=Path('robot.db'),
        range_label='last 1 day(s)',
        top_n=5,
        failure_limit=5,
    )

    assert summary.total_messages == 3
    assert summary.action_counts["demo_executed"] == 1
    assert summary.action_counts["duplicate_body"] == 1
    assert summary.symbol_counts["XAUUSD"] == 2
    assert summary.source_format_counts["narrative_level_entry"] == 3
    assert summary.top_reasons[0][0] == "Message body matches an already processed signal."


def test_build_report_summary_collects_recent_execution_failures() -> None:
    rows = [
        {
            "message_id": 10,
            "action": "demo_error",
            "symbol": "XAUUSD",
            "source_format": "narrative_level_entry",
            "processed_at_utc": "2026-04-01T07:11:42+00:00",
            "reasons_json": "[]",
            "execution_json": '{"status": "error", "message": "MT5 order_send failed with retcode 10016.", "response": {"retcode": 10016, "comment": "Invalid stops"}}',
        },
        {
            "message_id": 11,
            "action": "demo_error",
            "symbol": "EURUSD",
            "source_format": "explicit_entry",
            "processed_at_utc": "2026-04-01T08:00:00+00:00",
            "reasons_json": "[]",
            "execution_json": '{"status": "error", "message": "Trade disabled", "response": {"retcode": 10017, "comment": "Trade disabled"}}',
        },
    ]

    summary = build_report_summary(
        rows,
        database_path=Path('robot.db'),
        range_label='last 1 day(s)',
        top_n=5,
        failure_limit=1,
    )

    assert len(summary.execution_failures) == 1
    assert summary.execution_failures[0].message_id == 11
    assert summary.execution_failures[0].retcode == 10017
    assert summary.execution_failures[0].mt5_comment == "Trade disabled"


def test_render_report_includes_key_sections() -> None:
    rows = [
        {
            "message_id": 20,
            "action": "skip_invalid_levels",
            "symbol": "XAUUSD",
            "source_format": "narrative_level_entry",
            "processed_at_utc": "2026-04-01T09:00:00+00:00",
            "reasons_json": '["Invalid BUY target: take profit 4700.0 must be above entry 4710.0."]',
            "execution_json": None,
        }
    ]

    summary = build_report_summary(
        rows,
        database_path=Path('robot.db'),
        range_label='last 1 day(s)',
        top_n=5,
        failure_limit=5,
    )
    report = render_report(summary)

    assert "Telegram MT5 Daily Report" in report
    assert "Action Counts" in report
    assert "Top Reasons" in report
    assert "skip_invalid_levels: 1" in report
    assert "Invalid BUY target" in report
