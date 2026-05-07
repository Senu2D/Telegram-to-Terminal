from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient, events


ROOT_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT_DIR / "data" / "logs"
TEXT_LOG_PATH = LOG_DIR / "telegram_listener.log"
JSONL_LOG_PATH = LOG_DIR / "telegram_messages.jsonl"


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def ensure_log_dir() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def ensure_log_files() -> None:
    TEXT_LOG_PATH.touch(exist_ok=True)
    JSONL_LOG_PATH.touch(exist_ok=True)


def append_text_log(message: str) -> None:
    with TEXT_LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def append_jsonl_log(payload: dict[str, object]) -> None:
    with JSONL_LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def normalize_message_text(raw_text: str | None) -> str:
    text = (raw_text or "").strip()
    return text if text else "<empty message>"


async def main() -> None:
    load_dotenv()
    ensure_log_dir()
    ensure_log_files()

    api_id = int(require_env("TELEGRAM_API_ID"))
    api_hash = require_env("TELEGRAM_API_HASH")
    session_path = Path(require_env("TELEGRAM_SESSION_PATH"))
    source_channel = require_env("TELEGRAM_SOURCE_CHANNEL")
    session_path.parent.mkdir(parents=True, exist_ok=True)

    client = TelegramClient(str(session_path), api_id, api_hash)
    await client.connect()

    if not await client.is_user_authorized():
        print("Telegram session is not authorized yet.")
        print("Run: python src/telegram_login.py")
        await client.disconnect()
        return

    channel = await client.get_entity(source_channel)
    me = await client.get_me()

    print("Telegram listener is running.")
    print(f"Authorized user id: {me.id}")
    print(f"Listening to channel: {getattr(channel, 'title', source_channel)}")
    print(f"Channel id: {channel.id}")
    print(f"Text log: {TEXT_LOG_PATH}")
    print(f"JSONL log: {JSONL_LOG_PATH}")
    print("Press Ctrl+C to stop.")
    append_text_log(
        "\n".join(
            [
                "",
                "=" * 80,
                f"listener_started_utc: {datetime.now(timezone.utc).isoformat()}",
                f"channel_id: {channel.id}",
                f"channel_title: {getattr(channel, 'title', source_channel)}",
            ]
        )
    )

    @client.on(events.NewMessage(chats=channel))
    async def handle_new_message(event: events.NewMessage.Event) -> None:
        now_utc = datetime.now(timezone.utc).isoformat()
        message = event.message
        message_text = normalize_message_text(message.message)

        lines = [
            "",
            "=" * 80,
            f"received_at_utc: {now_utc}",
            f"chat_id: {event.chat_id}",
            f"message_id: {message.id}",
            f"message_date_utc: {message.date.isoformat() if message.date else 'unknown'}",
            "message_text:",
            message_text,
        ]
        block = "\n".join(lines)
        print(block, flush=True)
        append_text_log(block)

        append_jsonl_log(
            {
                "received_at_utc": now_utc,
                "chat_id": event.chat_id,
                "message_id": message.id,
                "message_date_utc": message.date.isoformat() if message.date else None,
                "message_text": message_text,
            }
        )

    await client.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nTelegram listener stopped.")
