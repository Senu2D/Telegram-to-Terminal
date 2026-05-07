from pathlib import Path

from signal_router import RouterSettings, SignalStore, process_message


def make_settings(database_path: Path, allowed_symbols: set[str] | None = None, app_mode: str = "dry_run") -> RouterSettings:
    return RouterSettings(
        app_mode=app_mode,
        database_path=database_path,
        allowed_symbols=allowed_symbols or {"EURUSD", "XAUUSD", "GBPUSD"},
    )


def test_router_marks_first_explicit_signal_as_dry_run_ready(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db")
    decision = process_message(
        message_id=100,
        chat_id=-1,
        message_text="ENTRY BUY EURUSD Entry: 1.15445 SL: 1.15076 TP: 1.15823",
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "dry_run_ready"
    assert decision.preview is not None
    assert decision.preview["symbol"] == "EURUSD"
    store.close()


def test_router_marks_first_explicit_signal_as_demo_execute_ready(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db", app_mode="demo_execute")
    decision = process_message(
        message_id=101,
        chat_id=-1,
        message_text="ENTRY BUY EURUSD Entry: 1.15445 SL: 1.15076 TP: 1.15823",
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "demo_execute_ready"
    store.close()


def test_router_marks_narrative_level_signal_as_dry_run_ready(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db")
    text = """#EURUSD The Target Is DOWN! SELL!\nThe price is coiling around a solid key level - 1.1505\nGoal - 1.1486\nMy Stop Loss - 1.1519"""
    decision = process_message(
        message_id=110,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "dry_run_ready"
    assert decision.preview is not None
    assert decision.preview["order_kind"] == "level_entry"
    store.close()


def test_router_keeps_missing_stop_loss_signal_in_dry_run_only(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db", allowed_symbols={"GBPJPY"})
    text = """GBPJPY Technical Analysis! BUY!\nThe instrument tests an important psychological level 211.11\nTarget - 211.84\n#GBPJPY"""
    decision = process_message(
        message_id=120,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "dry_run_ready"
    assert decision.preview is not None
    assert decision.preview["stop_loss"] is None
    assert "No explicit stop loss" in decision.preview["execution_note"]
    store.close()


def test_router_marks_conflicting_symbol_signal_for_review(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db", allowed_symbols={"EURUSD", "EURAUD"})
    text = """EURUSD On The Rise! BUY!\nI analysed this chart on EURAUD and concluded the following:\nThe market is trading on 1.6707 pivot level.\nTarget - 1.6739\nSafe Stop Loss - 1.6690\n#EURUSD"""
    decision = process_message(
        message_id=130,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "skip_review"
    assert decision.parse_result.source_format == "narrative_symbol_conflict"
    assert "EURAUD" in decision.reasons[0]
    store.close()


def test_router_marks_duplicate_body(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db")
    text = "ENTRY BUY EURUSD Entry: 1.15445 SL: 1.15076 TP: 1.15823"
    process_message(
        message_id=100,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    duplicate = process_message(
        message_id=102,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:02+00:00",
        processed_at_utc="2026-04-01T00:00:03+00:00",
        store=store,
        settings=settings,
    )
    assert duplicate.action == "duplicate_body"
    assert duplicate.duplicate_of_message_id == 100
    store.close()


def test_router_blocks_symbol_outside_whitelist(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db", allowed_symbols={"EURUSD"})
    decision = process_message(
        message_id=200,
        chat_id=-1,
        message_text="ENTRY BUY GBPUSD Entry: 1.32328 SL: 1.31752 TP: 1.32836",
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "skip_symbol_not_allowed"
    store.close()

def test_router_blocks_invalid_sell_levels_before_execution(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db", allowed_symbols={"XAUUSD"}, app_mode="demo_execute")
    text = """XAUUSD Technical Analysis! SELL!\nThe instrument tests an important psychological level 4720.0\nTarget - 4727.0\nSafe Stop Loss - 4715.0\n#XAUUSD"""
    decision = process_message(
        message_id=300,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "skip_invalid_levels"
    assert "Invalid SELL" in decision.reasons[0]
    store.close()


def test_router_accepts_bullish_bias_even_if_headline_says_sell(tmp_path: Path) -> None:
    store = SignalStore(tmp_path / "router.db")
    settings = make_settings(tmp_path / "router.db", allowed_symbols={"XAUUSD"}, app_mode="demo_execute")
    text = """XAUUSD Technical Analysis! SELL!\nMy dear subscribers,\nThis is my opinion on the XAUUSD next move:\nThe instrument tests an important psychological level 4719\nBias - Bullish\nTarget - 4727\nMy Stop Loss - 4715\n#XAUUSD"""
    decision = process_message(
        message_id=301,
        chat_id=-1,
        message_text=text,
        message_date_utc="2026-04-01T00:00:00+00:00",
        processed_at_utc="2026-04-01T00:00:01+00:00",
        store=store,
        settings=settings,
    )
    assert decision.action == "demo_execute_ready"
    assert decision.preview is not None
    assert decision.preview["side"] == "BUY"
    assert decision.preview["entry"] == 4719.0
    store.close()
