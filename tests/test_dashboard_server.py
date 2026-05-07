from pathlib import Path

from daily_report import ExecutionFailure, ReportSummary
from dashboard_server import make_dashboard_app, render_dashboard_html, summarize_action_groups


def make_summary() -> ReportSummary:
    return ReportSummary(
        database_path=Path('robot.db'),
        range_label='last 1 day(s)',
        total_messages=12,
        action_counts={
            'demo_executed': 4,
            'demo_error': 2,
            'duplicate_body': 3,
            'skip_rejected': 2,
            'skip_review': 1,
        },
        symbol_counts={'XAUUSD': 5, 'EURUSD': 4},
        source_format_counts={'narrative_level_entry': 7, 'explicit_entry': 3},
        top_reasons=[('Message format is not recognized by the current parser.', 2)],
        execution_failures=[
            ExecutionFailure(
                message_id=58,
                symbol='XAUUSD',
                action='demo_error',
                source_format='narrative_level_entry',
                processed_at_utc='2026-04-01T07:20:01+00:00',
                status='error',
                message='MT5 order_send failed with retcode 10016.',
                retcode=10016,
                mt5_comment='Invalid stops',
            )
        ],
        first_processed_at_utc='2026-04-01T05:58:21+00:00',
        last_processed_at_utc='2026-04-01T07:23:33+00:00',
    )


def test_summarize_action_groups_rolls_up_counts() -> None:
    grouped = summarize_action_groups(make_summary())
    assert grouped['executed'] == 4
    assert grouped['errors'] == 2
    assert grouped['duplicates'] == 3
    assert grouped['skipped'] == 3
    assert grouped['review'] == 1


def test_render_dashboard_html_contains_main_sections() -> None:
    html = render_dashboard_html(
        summary=make_summary(),
        days=1,
        include_all=False,
        top=5,
        failure_limit=5,
        refresh_seconds=30,
    )
    assert 'Telegram MT5 Dashboard' in html
    assert 'Robot activity, execution health, and parser pressure in one view.' in html
    assert 'Action Breakdown' in html
    assert 'Recent Execution Failures' in html
    assert 'demo_executed' in html
    assert 'Invalid stops' in html


def test_dashboard_api_returns_json(monkeypatch) -> None:
    summary = make_summary()

    def fake_build_dashboard_summary(database_path, query):
        return summary, {
            'days': 1,
            'include_all': False,
            'top': 5,
            'failure_limit': 5,
            'refresh_seconds': 30,
        }

    monkeypatch.setattr('dashboard_server.build_dashboard_summary', fake_build_dashboard_summary)
    app = make_dashboard_app(Path('robot.db'))

    captured = {}

    def start_response(status, headers):
        captured['status'] = status
        captured['headers'] = dict(headers)

    body = b''.join(app({'PATH_INFO': '/api/summary', 'QUERY_STRING': ''}, start_response)).decode('utf-8')

    assert captured['status'] == '200 OK'
    assert 'application/json' in captured['headers']['Content-Type']
    assert '"total_messages": 12' in body
    assert '"demo_executed": 4' in body
