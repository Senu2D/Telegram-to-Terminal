from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
import MetaTrader5 as mt5

from signal_parser import ParseResult


@dataclass
class Mt5Credentials:
    terminal_path: Path
    login: int
    password: str
    server: str


@dataclass
class ExecutionPlan:
    mode: str
    symbol: str
    requested_symbol: str
    side: str
    mt5_order_type: str
    price: float
    stop_loss: float
    take_profit: float
    execution_style: str
    comment: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionResult:
    status: str
    message: str
    request: dict[str, Any] | None = None
    response: dict[str, Any] | None = None
    plan: dict[str, Any] | None = None
    order_ticket: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


def load_mt5_credentials() -> Mt5Credentials:
    load_dotenv()
    return Mt5Credentials(
        terminal_path=Path(_require_env("MT5_TERMINAL_PATH")),
        login=int(_require_env("MT5_LOGIN")),
        password=_require_env("MT5_PASSWORD"),
        server=_require_env("MT5_SERVER"),
    )


def is_supported_for_demo_execution(parse_result: ParseResult) -> tuple[bool, str | None]:
    supported_order_kinds = {"exact_entry", "level_entry", "buy_limit", "sell_limit", "buy_stop", "sell_stop"}
    if parse_result.order_kind not in supported_order_kinds:
        return False, "Only exact-entry, narrative level-entry, and single-price pending order signals are supported for MT5 execution right now."
    if not parse_result.symbol or not parse_result.side or parse_result.entry is None:
        return False, "Signal is missing symbol, side, or entry."
    if parse_result.stop_loss is None:
        return False, "Signal has no explicit stop loss. Demo execution stays blocked."
    if len(parse_result.take_profits) != 1:
        return False, "Demo execution currently supports exactly one take-profit value."
    return True, None


def build_execution_plan(parse_result: ParseResult, *, bid: float, ask: float, actual_symbol: str) -> ExecutionPlan:
    supported, reason = is_supported_for_demo_execution(parse_result)
    if not supported:
        raise ValueError(reason or "Signal is not supported for execution.")

    entry = float(parse_result.entry)
    stop_loss = float(parse_result.stop_loss)
    take_profit = float(parse_result.take_profits[0])
    side = parse_result.side.upper()

    buy_near = abs(entry - ask) <= _market_tolerance(ask)
    sell_near = abs(entry - bid) <= _market_tolerance(bid)

    if parse_result.order_kind in {"buy_limit", "sell_limit", "buy_stop", "sell_stop"}:
        explicit_order_type = parse_result.order_kind.upper()
        explicit_style = "pending_limit" if explicit_order_type.endswith("LIMIT") else "pending_stop"
        return ExecutionPlan(
            mode="pending",
            symbol=actual_symbol,
            requested_symbol=parse_result.symbol or actual_symbol,
            side=side,
            mt5_order_type=explicit_order_type,
            price=entry,
            stop_loss=stop_loss,
            take_profit=take_profit,
            execution_style=explicit_style,
            comment=f"tg:{parse_result.source_format}",
        )

    if side == "BUY":
        if buy_near:
            return ExecutionPlan(
                mode="market",
                symbol=actual_symbol,
                requested_symbol=parse_result.symbol or actual_symbol,
                side=side,
                mt5_order_type="BUY",
                price=ask,
                stop_loss=stop_loss,
                take_profit=take_profit,
                execution_style="market_now",
                comment=f"tg:{parse_result.source_format}",
            )
        order_type = "BUY_LIMIT" if entry < ask else "BUY_STOP"
        style = "pending_limit" if order_type == "BUY_LIMIT" else "pending_stop"
        return ExecutionPlan(
            mode="pending",
            symbol=actual_symbol,
            requested_symbol=parse_result.symbol or actual_symbol,
            side=side,
            mt5_order_type=order_type,
            price=entry,
            stop_loss=stop_loss,
            take_profit=take_profit,
            execution_style=style,
            comment=f"tg:{parse_result.source_format}",
        )

    if side == "SELL":
        if sell_near:
            return ExecutionPlan(
                mode="market",
                symbol=actual_symbol,
                requested_symbol=parse_result.symbol or actual_symbol,
                side=side,
                mt5_order_type="SELL",
                price=bid,
                stop_loss=stop_loss,
                take_profit=take_profit,
                execution_style="market_now",
                comment=f"tg:{parse_result.source_format}",
            )
        order_type = "SELL_LIMIT" if entry > bid else "SELL_STOP"
        style = "pending_limit" if order_type == "SELL_LIMIT" else "pending_stop"
        return ExecutionPlan(
            mode="pending",
            symbol=actual_symbol,
            requested_symbol=parse_result.symbol or actual_symbol,
            side=side,
            mt5_order_type=order_type,
            price=entry,
            stop_loss=stop_loss,
            take_profit=take_profit,
            execution_style=style,
            comment=f"tg:{parse_result.source_format}",
        )

    raise ValueError(f"Unsupported side: {side}")


def execute_demo_trade(parse_result: ParseResult) -> ExecutionResult:
    supported, reason = is_supported_for_demo_execution(parse_result)
    if not supported:
        return ExecutionResult(status="blocked", message=reason or "Signal is not supported for execution.")

    credentials = load_mt5_credentials()
    if not credentials.terminal_path.exists():
        return ExecutionResult(status="error", message=f"MT5 terminal path does not exist: {credentials.terminal_path}")

    initialized = mt5.initialize(
        path=str(credentials.terminal_path),
        login=credentials.login,
        password=credentials.password,
        server=credentials.server,
    )
    if not initialized:
        code, message = mt5.last_error()
        return ExecutionResult(status="error", message=f"MT5 initialize failed: {code} {message}")

    try:
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        if terminal is None or account is None:
            return ExecutionResult(status="error", message="MT5 terminal or account info is unavailable.")
        if not terminal.connected:
            return ExecutionResult(status="error", message="MT5 terminal is not connected.")
        if not terminal.trade_allowed:
            return ExecutionResult(status="blocked", message="MT5 terminal does not allow trading right now.")
        if getattr(account, "trade_mode", None) != getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", object()):
            return ExecutionResult(status="blocked", message="Execution is limited to demo accounts only.")

        requested_symbol = parse_result.symbol or ""
        actual_symbol = resolve_symbol_name(requested_symbol)
        if actual_symbol is None:
            return ExecutionResult(status="blocked", message=f"Could not resolve broker symbol for {requested_symbol}.")
        if not mt5.symbol_select(actual_symbol, True):
            return ExecutionResult(status="blocked", message=f"Could not select symbol {actual_symbol} in MT5.")

        tick = mt5.symbol_info_tick(actual_symbol)
        if tick is None:
            return ExecutionResult(status="blocked", message=f"Could not read live tick data for {actual_symbol}.")

        plan = build_execution_plan(parse_result, bid=float(tick.bid), ask=float(tick.ask), actual_symbol=actual_symbol)
        request = build_mt5_request(plan)
        result = mt5.order_send(request)
        if result is None:
            code, message = mt5.last_error()
            return ExecutionResult(
                status="error",
                message=f"MT5 order_send returned no result: {code} {message}",
                request=request,
                plan=plan.to_dict(),
            )

        response = result._asdict()
        retcode = response.get("retcode")
        done_code = getattr(mt5, "TRADE_RETCODE_DONE", None)
        placed_code = getattr(mt5, "TRADE_RETCODE_PLACED", None)
        if retcode in {done_code, placed_code}:
            order_ticket = response.get("order") or response.get("deal")
            return ExecutionResult(
                status="executed",
                message="MT5 demo order executed successfully.",
                request=request,
                response=response,
                plan=plan.to_dict(),
                order_ticket=int(order_ticket) if order_ticket else None,
            )

        return ExecutionResult(
            status="error",
            message=f"MT5 order_send failed with retcode {retcode}.",
            request=request,
            response=response,
            plan=plan.to_dict(),
        )
    finally:
        mt5.shutdown()


def resolve_symbol_name(requested_symbol: str) -> str | None:
    requested = requested_symbol.upper().strip()
    if not requested:
        return None

    symbols = mt5.symbols_get()
    if not symbols:
        return None

    exact_match = next((item.name for item in symbols if item.name.upper() == requested), None)
    if exact_match:
        return exact_match

    prefixed_matches = [item.name for item in symbols if item.name.upper().startswith(requested)]
    if prefixed_matches:
        return sorted(prefixed_matches, key=len)[0]

    return None


def build_mt5_request(plan: ExecutionPlan) -> dict[str, Any]:
    request: dict[str, Any] = {
        "symbol": plan.symbol,
        "volume": _default_volume(),
        "magic": 20260401,
        "comment": plan.comment[:31],
        "sl": plan.stop_loss,
        "tp": plan.take_profit,
    }

    order_type_map = {
        "BUY": mt5.ORDER_TYPE_BUY,
        "SELL": mt5.ORDER_TYPE_SELL,
        "BUY_LIMIT": mt5.ORDER_TYPE_BUY_LIMIT,
        "BUY_STOP": mt5.ORDER_TYPE_BUY_STOP,
        "SELL_LIMIT": mt5.ORDER_TYPE_SELL_LIMIT,
        "SELL_STOP": mt5.ORDER_TYPE_SELL_STOP,
    }
    request["type"] = order_type_map[plan.mt5_order_type]

    if plan.mode == "market":
        request["action"] = mt5.TRADE_ACTION_DEAL
        request["price"] = plan.price
        request["deviation"] = 20
        request["type_filling"] = mt5.ORDER_FILLING_IOC
    else:
        request["action"] = mt5.TRADE_ACTION_PENDING
        request["price"] = plan.price
        request["type_time"] = mt5.ORDER_TIME_GTC
        request["type_filling"] = mt5.ORDER_FILLING_RETURN
    return request


def _market_tolerance(reference_price: float) -> float:
    if reference_price >= 100:
        return 0.05
    if reference_price >= 10:
        return 0.02
    return 0.0003


def _default_volume() -> float:
    raw = os.getenv("DEFAULT_LOT_SIZE", "0.01").strip()
    return float(raw or "0.01")


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value
