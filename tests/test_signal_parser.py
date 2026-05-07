from signal_parser import parse_signal


def test_parses_explicit_entry_signal() -> None:
    result = parse_signal("ENTRY BUY EURUSD Entry: 1.15445 SL: 1.15076 TP: 1.15823")
    assert result.status == "accepted"
    assert result.source_format == "explicit_entry"
    assert result.symbol == "EURUSD"
    assert result.side == "BUY"
    assert result.entry == 1.15445
    assert result.stop_loss == 1.15076
    assert result.take_profits == [1.15823]


def test_parses_limit_range_signal() -> None:
    text = "GOLD SELL LIMIT 4679-4680\n\nTP 4673\nTP 4630\n\nSL 4686"
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "limit_range"
    assert result.symbol == "XAUUSD"
    assert result.side == "SELL"
    assert result.entry_low == 4679.0
    assert result.entry_high == 4680.0
    assert result.stop_loss == 4686.0
    assert result.take_profits == [4673.0, 4630.0]


def test_parses_narrative_key_level_signal() -> None:
    text = """#EURUSD The Target Is DOWN! SELL!\nThe price is coiling around a solid key level - 1.1505\nGoal - 1.1486\nMy Stop Loss - 1.1519"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "EURUSD"
    assert result.side == "SELL"
    assert result.order_kind == "level_entry"
    assert result.entry == 1.1505
    assert result.stop_loss == 1.1519
    assert result.take_profits == [1.1486]


def test_parses_psychological_level_signal_with_recommended_stop() -> None:
    text = """USDJPY Massive Long! BUY!\nThe instrument tests an important psychological level 158.85\nTarget - 159.37\nRecommended Stop Loss - 158.58\n#USDJPY"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "USDJPY"
    assert result.side == "BUY"
    assert result.entry == 158.85
    assert result.stop_loss == 158.58
    assert result.take_profits == [159.37]


def test_parses_forecast_without_stop_loss_for_dry_run() -> None:
    text = """GBPJPY Technical Analysis! BUY!\nThe instrument tests an important psychological level 211.11\nTarget - 211.84\n#GBPJPY"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "GBPJPY"
    assert result.side == "BUY"
    assert result.entry == 211.11
    assert result.stop_loss is None
    assert result.take_profits == [211.84]
    assert result.reasons


def test_narrative_bias_overrides_conflicting_headline_side() -> None:
    text = """XAUUSD Technical Analysis! SELL!\nMy dear subscribers,\nThis is my opinion on the XAUUSD next move:\nThe instrument tests an important psychological level 4719\nBias - Bullish\nTarget - 4727\nMy Stop Loss - 4715\n#XAUUSD"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "XAUUSD"
    assert result.side == "BUY"
    assert result.entry == 4719.0
    assert result.stop_loss == 4715.0
    assert result.take_profits == [4727.0]


def test_parses_pivot_level_signal_with_safe_stop() -> None:
    text = """NATGAS Technical Analysis! SELL!\nThe market is trading on 3.025 pivot level.\nTarget - 2.994\nSafe Stop Loss - 3.058\n#NATGAS"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "NATGAS"
    assert result.side == "SELL"
    assert result.entry == 3.025
    assert result.stop_loss == 3.058
    assert result.take_profits == [2.994]


def test_marks_conflicting_symbol_signal_for_review() -> None:
    text = """EURUSD On The Rise! BUY!\nI analysed this chart on EURAUD and concluded the following:\nThe market is trading on 1.6707 pivot level.\nTarget - 1.6739\nSafe Stop Loss - 1.6690\n#EURUSD"""
    result = parse_signal(text)
    assert result.status == "review"
    assert result.source_format == "narrative_symbol_conflict"
    assert result.symbol == "EURUSD"
    assert "EURAUD" in result.reasons[0]


def test_rejects_incomplete_zone_signal() -> None:
    text = "Buy Zone Above 4623\nNext strong buy zone break above 4690\n\nTP 4630.4640.4650.4660++"
    result = parse_signal(text)
    assert result.status == "rejected"
    assert result.source_format == "zone_or_breakout"


def test_parses_explicit_entry_with_long_and_verbose_labels() -> None:
    text = "ENTRY LONG EURUSD Open: 1.15445 Stop Loss: 1.15076 Take Profit: 1.15823"
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "explicit_entry"
    assert result.symbol == "EURUSD"
    assert result.side == "BUY"
    assert result.entry == 1.15445
    assert result.stop_loss == 1.15076
    assert result.take_profits == [1.15823]


def test_parses_limit_order_with_limit_order_and_verbose_labels() -> None:
    text = "GOLD SHORT LIMIT ORDER 4679-4680\n\nTake Profit 4673\nTake Profit 4630\n\nStop Loss 4686"
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "limit_range"
    assert result.symbol == "XAUUSD"
    assert result.side == "SELL"
    assert result.entry_low == 4679.0
    assert result.entry_high == 4680.0
    assert result.stop_loss == 4686.0
    assert result.take_profits == [4673.0, 4630.0]


def test_parses_narrative_outlook_bullish_without_buy_keyword() -> None:
    text = """#GBPUSD London Setup\nThe instrument tests an important psychological level 1.2540\nOutlook - Bullish\nTake Profit - 1.2595\nStop Loss - 1.2510"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "GBPUSD"
    assert result.side == "BUY"
    assert result.entry == 1.2540
    assert result.stop_loss == 1.2510
    assert result.take_profits == [1.2595]


def test_parses_single_price_buy_stop_with_noise_text() -> None:
    text = """Good morning traders
Watch this one carefully
EURUSD BUY STOP 1.1600
Stop Loss 1.1550
Take Profit 1.1680
This is not financial advice
Manage risk wisely"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "pending_single_entry"
    assert result.symbol == "EURUSD"
    assert result.side == "BUY"
    assert result.order_kind == "buy_stop"
    assert result.entry == 1.1600
    assert result.stop_loss == 1.1550
    assert result.take_profits == [1.1680]


def test_parses_single_price_sell_limit_with_emojis_and_chatty_text() -> None:
    text = """Hello team
Gold idea for today
XAUUSD SELL LIMIT 4728
SL 4735
TP 4712
Be patient and wait for confirmation
Good luck everyone"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "pending_single_entry"
    assert result.symbol == "XAUUSD"
    assert result.side == "SELL"
    assert result.order_kind == "sell_limit"
    assert result.entry == 4728.0
    assert result.stop_loss == 4735.0
    assert result.take_profits == [4712.0]


def test_parses_narrative_symbol_dash_target_line() -> None:
    text = """XAUUSD Set To Fall! SELL!

My dear followers,
This is my opinion on the GOLD next move:
The asset is approaching an important pivot point 4729.23
Bias - Bearish
Safe Stop Loss - 4754.9
XAUUSD - 4681.3
#XAUUSD
Time Frame : 30m (signal)
WISH YOU ALL LUCK"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "narrative_level_entry"
    assert result.symbol == "XAUUSD"
    assert result.side == "SELL"
    assert result.entry == 4729.23
    assert result.stop_loss == 4754.9
    assert result.take_profits == [4681.3]


def test_parses_simple_symbol_side_price_signal() -> None:
    text = """XAUUSD Buy 4707

Take profit 4720

Stop Loss 4699"""
    result = parse_signal(text)
    assert result.status == "accepted"
    assert result.source_format == "simple_entry"
    assert result.symbol == "XAUUSD"
    assert result.side == "BUY"
    assert result.order_kind == "exact_entry"
    assert result.entry == 4707.0
    assert result.stop_loss == 4699.0
    assert result.take_profits == [4720.0]
