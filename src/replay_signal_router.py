from __future__ import annotations

import json
from pathlib import Path

from signal_router import SignalStore, load_settings, process_message


ROOT_DIR = Path(__file__).resolve().parent.parent
CAPTURED_LOG_PATH = ROOT_DIR / "data" / "logs" / "telegram_messages.jsonl"


def load_messages(path: Path) -> list[dict[str, object]]:
    messages: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            messages.append(json.loads(line))
    return messages


def main() -> None:
    settings = load_settings()
    replay_db = ROOT_DIR / "data" / "router_replay.db"
    if replay_db.exists():
        replay_db.unlink()

    store = SignalStore(replay_db)
    messages = load_messages(CAPTURED_LOG_PATH)
    print(f"Replaying {len(messages)} messages from: {CAPTURED_LOG_PATH}")
    for item in messages:
        decision = process_message(
            message_id=int(item["message_id"]),
            chat_id=int(item["chat_id"]),
            message_text=str(item["message_text"]),
            message_date_utc=str(item["message_date_utc"]) if item.get("message_date_utc") else None,
            processed_at_utc=str(item["received_at_utc"]),
            store=store,
            settings=settings,
        )
        print(f"message_id={item['message_id']} action={decision.action} format={decision.parse_result.source_format}")
    store.close()
    print(f"Replay database written to: {replay_db}")


if __name__ == "__main__":
    main()
