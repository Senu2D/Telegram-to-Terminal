from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from signal_parser import parse_signal


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG_PATH = ROOT_DIR / "data" / "logs" / "telegram_messages.jsonl"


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
    messages = load_messages(DEFAULT_LOG_PATH)
    if not messages:
        print(f"No messages found in {DEFAULT_LOG_PATH}")
        return

    status_counter: Counter[str] = Counter()
    format_counter: Counter[str] = Counter()
    seen_texts: dict[str, int] = {}

    print(f"Reviewing {len(messages)} captured messages from: {DEFAULT_LOG_PATH}")
    for item in messages:
        message_text = str(item.get("message_text", ""))
        result = parse_signal(message_text)
        status_counter[result.status] += 1
        format_counter[result.source_format] += 1

        duplicate_of = seen_texts.get(message_text)
        if duplicate_of is None:
            seen_texts[message_text] = int(item.get("message_id", 0))

        print()
        print("-" * 80)
        print(f"message_id: {item.get('message_id')}")
        print(f"status: {result.status}")
        print(f"format: {result.source_format}")
        if duplicate_of is not None:
            print(f"duplicate_of_message_id: {duplicate_of}")
        print(f"parsed: {result.to_json()}")

    print()
    print("=" * 80)
    print("Summary")
    print(f"status_counts: {dict(status_counter)}")
    print(f"format_counts: {dict(format_counter)}")
    print(f"unique_message_bodies: {len(seen_texts)}")
    print(f"duplicate_message_bodies: {len(messages) - len(seen_texts)}")


if __name__ == "__main__":
    main()
