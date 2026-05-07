from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from typing import Any

from dotenv import load_dotenv

from signal_parser import ParseResult, parse_signal


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_PATH = ROOT_DIR / "data" / "robot.db"
DEFAULT_LOG_DIR = ROOT_DIR / "data" / "logs"
DECISION_LOG_PATH = DEFAULT_LOG_DIR / "signal_router.log"


@dataclass
class RouterSettings:
    app_mode: str
    database_path: Path
    allowed_symbols: set[str]


@dataclass
class DecisionResult:
    action: str
    parse_result: ParseResult
    duplicate_of_message_id: int | None = None
    preview: dict[str, Any] | None = None
    reasons: list[str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "duplicate_of_message_id": self.duplicate_of_message_id,
            "preview": self.preview,
            "reasons": self.reasons or [],
            "parse_result": self.parse_result.to_dict(),
        }


class SignalStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS processed_messages (
                message_id INTEGER PRIMARY KEY,
                chat_id INTEGER NOT NULL,
                body_hash TEXT NOT NULL,
                message_date_utc TEXT,
                processed_at_utc TEXT NOT NULL,
                action TEXT NOT NULL,
                symbol TEXT,
                side TEXT,
                source_format TEXT NOT NULL,
                raw_text TEXT NOT NULL,
                parse_json TEXT NOT NULL,
                preview_json TEXT,
                reasons_json TEXT NOT NULL,
                execution_json TEXT
            )
            """
        )
        self._ensure_column("processed_messages", "execution_json", "TEXT")
        self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_processed_messages_body_hash ON processed_messages(body_hash)"
        )
        self.connection.commit()

    def _ensure_column(self, table_name: str, column_name: str, column_type: str) -> None:
        existing = {row[1] for row in self.connection.execute(f"PRAGMA table_info({table_name})")}
        if column_name not in existing:
            self.connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")
            self.connection.commit()

    def has_message_id(self, message_id: int) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM processed_messages WHERE message_id = ?",
            (message_id,),
        ).fetchone()
        return row is not None

    def first_message_id_for_body_hash(self, body_hash: str) -> int | None:
        row = self.connection.execute(
            "SELECT message_id FROM processed_messages WHERE body_hash = ? ORDER BY message_id ASC LIMIT 1",
            (body_hash,),
        ).fetchone()
        return None if row is None else int(row["message_id"])

    def record_message(
        self,
        *,
        message_id: int,
        chat_id: int,
        body_hash: str,
        message_date_utc: str | None,
        processed_at_utc: str,
        raw_text: str,
        decision: DecisionResult,
    ) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO processed_messages (
                message_id,
                chat_id,
                body_hash,
                message_date_utc,
                processed_at_utc,
                action,
                symbol,
                side,
                source_format,
                raw_text,
                parse_json,
                preview_json,
                reasons_json,
                execution_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT execution_json FROM processed_messages WHERE message_id = ?), NULL))
            """,
            (
                message_id,
                chat_id,
                body_hash,
                message_date_utc,
                processed_at_utc,
                decision.action,
                decision.parse_result.symbol,
                decision.parse_result.side,
                decision.parse_result.source_format,
                raw_text,
                decision.parse_result.to_json(),
                json.dumps(decision.preview, ensure_ascii=False) if decision.preview else None,
                json.dumps(decision.reasons or [], ensure_ascii=False),
                message_id,
            ),
        )
        self.connection.commit()

    def update_execution_result(self, *, message_id: int, action: str, execution_result: dict[str, Any]) -> None:
        self.connection.execute(
            "UPDATE processed_messages SET action = ?, execution_json = ? WHERE message_id = ?",
            (action, json.dumps(execution_result, ensure_ascii=False), message_id),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()


def load_settings() -> RouterSettings:
    load_dotenv()
    database_path = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DATABASE_PATH))).expanduser()
    allowed_symbols_raw = os.getenv("ALLOWED_SYMBOLS", "")
    allowed_symbols = {item.strip().upper() for item in allowed_symbols_raw.split(",") if item.strip()}
    return RouterSettings(
        app_mode=os.getenv("APP_MODE", "dry_run").strip().lower() or "dry_run",
        database_path=database_path,
        allowed_symbols=allowed_symbols,
    )


def compute_body_hash(text: str) -> str:
    normalized = "\n".join(line.rstrip() for line in text.strip().splitlines())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def append_router_log(message: str) -> None:
    DEFAULT_LOG_DIR.mkdir(parents=True, exist_ok=True)
    with DECISION_LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def build_trade_preview(parse_result: ParseResult, app_mode: str) -> dict[str, Any]:
    preview: dict[str, Any] = {
        "mode": app_mode,
        "symbol": parse_result.symbol,
        "side": parse_result.side,
        "order_kind": parse_result.order_kind,
        "stop_loss": parse_result.stop_loss,
        "take_profits": parse_result.take_profits,
    }
    if parse_result.entry is not None:
        preview["entry"] = parse_result.entry
    if parse_result.entry_low is not None:
        preview["entry_low"] = parse_result.entry_low
    if parse_result.entry_high is not None:
        preview["entry_high"] = parse_result.entry_high

    execution_note: str | None = None
    if parse_result.order_kind == "exact_entry":
        execution_note = "Exact-entry signals will be converted into either a market or pending MT5 order based on current price versus entry."
    elif parse_result.order_kind == "level_entry":
        execution_note = "Narrative level-entry signals assume the published key, pivot, or psychological level is the executable entry price."
    elif parse_result.order_kind in {"buy_limit", "sell_limit"}:
        execution_note = "Limit-range signals need a final MT5 pending-order strategy before live execution."

    if parse_result.stop_loss is None:
        missing_sl_note = "No explicit stop loss was found in the message. Live execution should remain blocked until a fallback stop-loss rule is defined."
        execution_note = f"{execution_note} {missing_sl_note}".strip() if execution_note else missing_sl_note

    if execution_note:
        preview["execution_note"] = execution_note
    return preview


def _validate_price_relationships(parse_result: ParseResult) -> str | None:
    if parse_result.entry is None or parse_result.side is None:
        return None
    if not parse_result.take_profits:
        return "Signal has no take-profit values."

    entry = parse_result.entry
    stop_loss = parse_result.stop_loss
    take_profit = parse_result.take_profits[0]
    side = parse_result.side.upper()

    if side == "BUY":
        if stop_loss is not None and not (stop_loss < entry):
            return f"Invalid BUY stops: stop loss {stop_loss} must be below entry {entry}."
        if not (take_profit > entry):
            return f"Invalid BUY target: take profit {take_profit} must be above entry {entry}."
    if side == "SELL":
        if stop_loss is not None and not (stop_loss > entry):
            return f"Invalid SELL stops: stop loss {stop_loss} must be above entry {entry}."
        if not (take_profit < entry):
            return f"Invalid SELL target: take profit {take_profit} must be below entry {entry}."
    return None

def route_signal(
    *,
    message_id: int,
    message_text: str,
    store: SignalStore,
    settings: RouterSettings,
) -> DecisionResult:
    parse_result = parse_signal(message_text)
    body_hash = compute_body_hash(message_text)

    if store.has_message_id(message_id):
        return DecisionResult(
            action="duplicate_message_id",
            parse_result=parse_result,
            reasons=["Message id has already been processed."],
        )

    first_duplicate_id = store.first_message_id_for_body_hash(body_hash)
    if first_duplicate_id is not None:
        return DecisionResult(
            action="duplicate_body",
            parse_result=parse_result,
            duplicate_of_message_id=first_duplicate_id,
            reasons=["Message body matches an already processed signal."],
        )

    if parse_result.status != "accepted":
        return DecisionResult(
            action=f"skip_{parse_result.status}",
            parse_result=parse_result,
            reasons=parse_result.reasons,
        )

    if settings.allowed_symbols and (parse_result.symbol or "") not in settings.allowed_symbols:
        return DecisionResult(
            action="skip_symbol_not_allowed",
            parse_result=parse_result,
            reasons=[f"Symbol {parse_result.symbol} is not in the allowed symbol list."],
        )

    price_validation_error = _validate_price_relationships(parse_result)
    if price_validation_error is not None:
        return DecisionResult(
            action="skip_invalid_levels",
            parse_result=parse_result,
            reasons=[price_validation_error],
        )

    preview = build_trade_preview(parse_result, settings.app_mode)
    if settings.app_mode == "dry_run":
        action = "dry_run_ready"
        reasons = list(parse_result.reasons)
    elif settings.app_mode == "demo_execute":
        action = "demo_execute_ready"
        reasons = list(parse_result.reasons)
    else:
        action = "execution_blocked"
        reasons = list(parse_result.reasons)
        reasons.append("Only dry_run and demo_execute modes are supported right now.")

    return DecisionResult(
        action=action,
        parse_result=parse_result,
        preview=preview,
        reasons=reasons,
    )


def process_message(
    *,
    message_id: int,
    chat_id: int,
    message_text: str,
    message_date_utc: str | None,
    processed_at_utc: str,
    store: SignalStore,
    settings: RouterSettings,
) -> DecisionResult:
    decision = route_signal(
        message_id=message_id,
        message_text=message_text,
        store=store,
        settings=settings,
    )
    if decision.action != "duplicate_message_id":
        store.record_message(
            message_id=message_id,
            chat_id=chat_id,
            body_hash=compute_body_hash(message_text),
            message_date_utc=message_date_utc,
            processed_at_utc=processed_at_utc,
            raw_text=message_text,
            decision=decision,
        )
    append_router_log(json.dumps({
        "message_id": message_id,
        "chat_id": chat_id,
        "processed_at_utc": processed_at_utc,
        "decision": decision.to_dict(),
    }, ensure_ascii=False))
    return decision


