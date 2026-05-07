from signal_parser import ParseResult
from mt5_executor import build_execution_plan, is_supported_for_demo_execution


def make_parse_result(**overrides) -> ParseResult:
    base = ParseResult(
        status="accepted",
        source_format="explicit_entry",
        confidence="high",
        symbol="EURUSD",
        side="BUY",
        order_kind="exact_entry",
        entry=1.1500,
        stop_loss=1.1450,
        take_profits=[1.1550],
    )
    for key, value in overrides.items():
        setattr(base, key, value)
    return base


def test_supports_single_tp_exact_entry() -> None:
    supported, reason = is_supported_for_demo_execution(make_parse_result())
    assert supported is True
    assert reason is None


def test_blocks_missing_stop_loss() -> None:
    supported, reason = is_supported_for_demo_execution(make_parse_result(stop_loss=None))
    assert supported is False
    assert "stop loss" in (reason or "").lower()


def test_builds_market_buy_plan_when_entry_is_near_ask() -> None:
    plan = build_execution_plan(make_parse_result(entry=1.15002), bid=1.14998, ask=1.15000, actual_symbol="EURUSD")
    assert plan.mode == "market"
    assert plan.mt5_order_type == "BUY"


def test_builds_buy_limit_plan_when_entry_is_below_market() -> None:
    plan = build_execution_plan(make_parse_result(entry=1.1450), bid=1.1498, ask=1.1500, actual_symbol="EURUSD")
    assert plan.mode == "pending"
    assert plan.mt5_order_type == "BUY_LIMIT"
    assert plan.price == 1.1450


def test_builds_sell_stop_plan_when_entry_is_below_market() -> None:
    result = make_parse_result(side="SELL", entry=1.1450, stop_loss=1.1490, take_profits=[1.1400])
    plan = build_execution_plan(result, bid=1.1498, ask=1.1500, actual_symbol="EURUSD")
    assert plan.mode == "pending"
    assert plan.mt5_order_type == "SELL_STOP"
    assert plan.price == 1.1450


def test_supports_single_price_buy_stop_signal() -> None:
    supported, reason = is_supported_for_demo_execution(make_parse_result(order_kind="buy_stop"))
    assert supported is True
    assert reason is None


def test_builds_explicit_buy_stop_plan_without_reinferring_type() -> None:
    result = make_parse_result(order_kind="buy_stop", side="BUY", entry=1.1600, stop_loss=1.1550, take_profits=[1.1680])
    plan = build_execution_plan(result, bid=1.1498, ask=1.1500, actual_symbol="EURUSD")
    assert plan.mode == "pending"
    assert plan.mt5_order_type == "BUY_STOP"
    assert plan.execution_style == "pending_stop"
    assert plan.price == 1.1600


def test_builds_explicit_sell_limit_plan_without_reinferring_type() -> None:
    result = make_parse_result(order_kind="sell_limit", side="SELL", entry=1.1600, stop_loss=1.1650, take_profits=[1.1520])
    plan = build_execution_plan(result, bid=1.1498, ask=1.1500, actual_symbol="EURUSD")
    assert plan.mode == "pending"
    assert plan.mt5_order_type == "SELL_LIMIT"
    assert plan.execution_style == "pending_limit"
    assert plan.price == 1.1600
