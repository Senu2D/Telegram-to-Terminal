from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient, events

from mt5_executor import execute_demo_trade
from signal_router import SignalStore, append_router_log, load_settings, process_message


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def normalize_message_text(raw_text: str | None) -> str:
    text = (raw_text or "").strip()
    return text if text else "<empty message>"


async def main() -> None:
    load_dotenv()
    settings = load_settings()

    api_id = int(require_env("TELEGRAM_API_ID"))
    api_hash = require_env("TELEGRAM_API_HASH")
    session_path = Path(require_env("TELEGRAM_SESSION_PATH"))
    source_channel = require_env("TELEGRAM_SOURCE_CHANNEL")
    session_path.parent.mkdir(parents=True, exist_ok=True)

    store = SignalStore(settings.database_path)
    client = TelegramClient(str(session_path), api_id, api_hash)
    await client.connect()

    if not await client.is_user_authorized():
        print("Telegram session is not authorized yet.")
        print("Run: python src/telegram_login.py")
        await client.disconnect()
        store.close()
        return

    channel = await client.get_entity(source_channel)
    me = await client.get_me()

    print("Signal router is running.")
    print(f"Authorized user id: {me.id}")
    print(f"Listening to channel: {getattr(channel, 'title', source_channel)}")
    print(f"Channel id: {channel.id}")
    print(f"Database: {settings.database_path}")
    print(f"Mode: {settings.app_mode}")
    print(f"Allowed symbols: {sorted(settings.allowed_symbols)}")
    print("Press Ctrl+C to stop.")

    @client.on(events.NewMessage(chats=channel))
    async def handle_new_message(event: events.NewMessage.Event) -> None:
        message = event.message
        message_text = normalize_message_text(message.message)
        processed_at_utc = datetime.now(timezone.utc).isoformat()
        message_date_utc = message.date.isoformat() if message.date else None
        decision = process_message(
            message_id=message.id,
            chat_id=event.chat_id,
            message_text=message_text,
            message_date_utc=message_date_utc,
            processed_at_utc=processed_at_utc,
            store=store,
            settings=settings,
        )

        print()
        print("=" * 80)
        print(f"message_id: {message.id}")
        print(f"action: {decision.action}")
        print(f"format: {decision.parse_result.source_format}")
        if decision.parse_result.symbol:
            print(f"symbol: {decision.parse_result.symbol}")
        if decision.preview:
            print(f"preview: {decision.preview}")
        if decision.duplicate_of_message_id is not None:
            print(f"duplicate_of_message_id: {decision.duplicate_of_message_id}")
        if decision.reasons:
            print(f"reasons: {decision.reasons}")

        if settings.app_mode == "demo_execute" and decision.action == "demo_execute_ready":
            execution_result = execute_demo_trade(decision.parse_result)
            final_action = f"demo_{execution_result.status}"
            store.update_execution_result(
                message_id=message.id,
                action=final_action,
                execution_result=execution_result.to_dict(),
            )
            append_router_log(
                f"execution message_id={message.id} status={execution_result.status} payload={execution_result.to_json()}"
            )
            print(f"execution_status: {execution_result.status}")
            print(f"execution_message: {execution_result.message}")
            if execution_result.order_ticket is not None:
                print(f"order_ticket: {execution_result.order_ticket}")

    try:
        await client.run_until_disconnected()
    finally:
        store.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nSignal router stopped.")
