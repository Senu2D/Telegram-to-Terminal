from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import unicodedata


ROOT_DIR = Path(__file__).resolve().parent.parent
VOCABULARY_PATH = ROOT_DIR / "config" / "signal_vocabulary.json"

DEFAULT_VOCABULARY = {
    "symbol_aliases": {
        "GOLD": "XAUUSD",
        "XAU": "XAUUSD",
        "SILVER": "XAGUSD",
        "XAG": "XAGUSD",
    },
    "side_aliases": {
        "BUY": ["BUY", "LONG", "GO LONG", "LONG POSITION", "BULLISH", "BULLISH BIAS"],
        "SELL": ["SELL", "SHORT", "GO SHORT", "SHORT POSITION", "BEARISH", "BEARISH BIAS"],
    },
    "bias_labels": ["BIAS", "OUTLOOK", "SENTIMENT"],
    "entry_labels": ["ENTRY", "OPEN", "PRICE"],
    "target_labels": ["TP", "TAKE PROFIT", "TARGET", "GOAL"],
    "stop_labels": ["SL", "STOP LOSS", "STOPLOSS", "MY STOP LOSS", "RECOMMENDED STOP LOSS", "SAFE STOP LOSS"],
    "entry_level_labels": ["KEY LEVEL", "PSYCHOLOGICAL LEVEL", "PIVOT LEVEL"],
    "pending_limit_labels": ["LIMIT", "LIMIT ORDER"],
}

FX_CURRENCIES = {
    "AUD",
    "CAD",
    "CHF",
    "EUR",
    "GBP",
    "JPY",
    "NZD",
    "USD",
}

NUMBER_PATTERN = r"[0-9]+(?:\.[0-9]+)?"


@dataclass
class ParseResult:
    status: str
    source_format: str
    confidence: str
    symbol: str | None = None
    side: str | None = None
    order_kind: str | None = None
    entry: float | None = None
    entry_low: float | None = None
    entry_high: float | None = None
    stop_loss: float | None = None
    take_profits: list[float] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


def _merge_vocabulary(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            nested = dict(merged[key])
            nested.update(value)
            merged[key] = nested
        else:
            merged[key] = value
    return merged


def _load_vocabulary() -> dict:
    if not VOCABULARY_PATH.exists():
        return DEFAULT_VOCABULARY
    try:
        override = json.loads(VOCABULARY_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return DEFAULT_VOCABULARY
    if not isinstance(override, dict):
        return DEFAULT_VOCABULARY
    return _merge_vocabulary(DEFAULT_VOCABULARY, override)


VOCABULARY = _load_vocabulary()
SYMBOL_ALIASES = {key.upper(): value.upper() for key, value in VOCABULARY.get("symbol_aliases", {}).items()}
SIDE_ALIASES = {
    side.upper(): [item.upper().strip() for item in values if isinstance(item, str) and item.strip()]
    for side, values in VOCABULARY.get("side_aliases", {}).items()
    if isinstance(values, list)
}
BIAS_LABELS = [item.upper().strip() for item in VOCABULARY.get("bias_labels", []) if isinstance(item, str) and item.strip()]
ENTRY_LABELS = [item.upper().strip() for item in VOCABULARY.get("entry_labels", []) if isinstance(item, str) and item.strip()]
TARGET_LABELS = [item.upper().strip() for item in VOCABULARY.get("target_labels", []) if isinstance(item, str) and item.strip()]
STOP_LABELS = [item.upper().strip() for item in VOCABULARY.get("stop_labels", []) if isinstance(item, str) and item.strip()]
ENTRY_LEVEL_LABELS = [item.upper().strip() for item in VOCABULARY.get("entry_level_labels", []) if isinstance(item, str) and item.strip()]
PENDING_LIMIT_LABELS = [item.upper().strip() for item in VOCABULARY.get("pending_limit_labels", []) if isinstance(item, str) and item.strip()]
PENDING_STOP_LABELS = [item.upper().strip() for item in VOCABULARY.get("pending_stop_labels", []) if isinstance(item, str) and item.strip()]


def _alternation(items: list[str]) -> str:
    escaped = [re.escape(item) for item in sorted(set(items), key=len, reverse=True)]
    return "|".join(escaped)


def _label_pattern(items: list[str], *, allow_tp_series: bool = False) -> str:
    pieces: list[str] = []
    for item in sorted(set(items), key=len, reverse=True):
        if allow_tp_series and item == "TP":
            pieces.append(r"TP\d*")
        else:
            pieces.append(re.escape(item))
    return "(?:" + "|".join(pieces) + ")"


def _all_side_aliases() -> list[str]:
    aliases: list[str] = []
    for values in SIDE_ALIASES.values():
        aliases.extend(values)
    return sorted(set(aliases), key=len, reverse=True)


def normalize_text(text: str) -> str:
    cleaned = unicodedata.normalize("NFKC", text or "")
    cleaned = cleaned.replace("\u00a0", " ")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    return cleaned.strip()


def normalize_symbol(symbol: str | None) -> str | None:
    if not symbol:
        return None
    cleaned = symbol.replace("#", "").upper().strip()
    return SYMBOL_ALIASES.get(cleaned, cleaned)


def _float(value: str | None) -> float | None:
    if value is None:
        return None
    return float(value)


def _first_match(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    return match.group(1).strip()


def _canonicalize_side(text: str | None) -> str | None:
    if not text:
        return None
    upper = text.upper()
    for side, aliases in SIDE_ALIASES.items():
        for alias in sorted(set(aliases), key=len, reverse=True):
            pattern = rf"(?<![A-Z0-9]){re.escape(alias)}(?![A-Z0-9])"
            if re.search(pattern, upper):
                return side
    return None


def _extract_labeled_price(text: str, labels: list[str], *, allow_tp_series: bool = False) -> str | None:
    if not labels:
        return None
    pattern = _label_pattern(labels, allow_tp_series=allow_tp_series)
    return _first_match(rf"{pattern}\s*[:\-]?\s*({NUMBER_PATTERN})", text)


def _extract_take_profits(text: str) -> list[float]:
    values: list[float] = []
    for line in text.splitlines():
        upper_line = line.upper()
        if "TP" not in upper_line and not any(label in upper_line for label in TARGET_LABELS if label != "TP"):
            continue
        numbers = re.findall(NUMBER_PATTERN, line)
        if not numbers:
            continue
        candidate = float(numbers[-1])
        if candidate not in values:
            values.append(candidate)
    if values:
        return values

    fallback = _extract_labeled_price(text, TARGET_LABELS, allow_tp_series=True)
    return [float(fallback)] if fallback is not None else []


def _is_probable_symbol(value: str) -> bool:
    cleaned = normalize_symbol(value)
    if not cleaned:
        return False
    if len(cleaned) == 6 and cleaned[:3] in FX_CURRENCIES and cleaned[3:] in FX_CURRENCIES:
        return True
    return cleaned in {"XAUUSD", "XAGUSD", "NATGAS", "USOIL", "UKOIL"}


def _extract_mentioned_symbols(text: str) -> list[str]:
    matches: set[str] = set()

    for item in re.findall(r"#([A-Z0-9]+)", text.upper()):
        symbol = normalize_symbol(item)
        if _is_probable_symbol(symbol or ""):
            matches.add(symbol)

    title_match = re.search(r"^[^A-Z0-9#]*#?([A-Z0-9]{6,10})\b", text.upper())
    if title_match:
        symbol = normalize_symbol(title_match.group(1))
        if _is_probable_symbol(symbol or ""):
            matches.add(symbol)

    for item in re.findall(r"\b(?:FOR|ON)\s+([A-Z0-9]{6,10})\b", text.upper()):
        symbol = normalize_symbol(item)
        if _is_probable_symbol(symbol or ""):
            matches.add(symbol)

    return sorted(matches)


def _symbol_variants(symbol: str | None) -> list[str]:
    if not symbol:
        return []
    canonical = normalize_symbol(symbol)
    if not canonical:
        return []

    variants = {canonical}
    for alias, mapped in SYMBOL_ALIASES.items():
        if mapped == canonical:
            variants.add(alias)
    return sorted(variants, key=len, reverse=True)


def _extract_symbol_target_line(text: str, symbol: str | None) -> str | None:
    variants = _symbol_variants(symbol)
    if not variants:
        return None

    for line in text.splitlines():
        upper_line = line.upper().strip()
        for variant in variants:
            match = re.search(rf"^#?{re.escape(variant)}\s*[-:]\s*({NUMBER_PATTERN})\b", upper_line)
            if match:
                return match.group(1)
    return None


def _extract_narrative_entry(text: str) -> str | None:
    if not ENTRY_LEVEL_LABELS:
        return None
    level_pattern = _alternation(ENTRY_LEVEL_LABELS)
    patterns = [
        rf"(?:{level_pattern})\s*[-:]?\s*({NUMBER_PATTERN})",
        rf"({NUMBER_PATTERN})\s*(?:{level_pattern})",
    ]
    for pattern in patterns:
        value = _first_match(pattern, text)
        if value is not None:
            return value
    return None


def _resolve_narrative_side(text: str) -> str | None:
    if BIAS_LABELS:
        bias_pattern = _alternation(BIAS_LABELS)
        bias_value = _first_match(rf"(?:{bias_pattern})\s*[-:]\s*([A-Z ]+)", text)
        side = _canonicalize_side(bias_value)
        if side:
            return side
    header = "\n".join(text.splitlines()[:3])
    return _canonicalize_side(header) or _canonicalize_side(text)


def parse_signal(raw_text: str) -> ParseResult:
    text = normalize_text(raw_text)
    upper = text.upper()

    side_pattern = _alternation(_all_side_aliases())
    entry_pattern = _label_pattern(ENTRY_LABELS)
    stop_pattern = _label_pattern(STOP_LABELS)
    target_pattern = _label_pattern(TARGET_LABELS, allow_tp_series=True)
    limit_pattern = _label_pattern(PENDING_LIMIT_LABELS)
    stop_order_pattern = _label_pattern(PENDING_STOP_LABELS)

    explicit_entry_match = re.search(
        rf"(?:ENTRY|SIGNAL)\s+({side_pattern})\s+([A-Z0-9#]+).*?(?:{entry_pattern})\s*[:\-]?\s*({NUMBER_PATTERN}).*?(?:{stop_pattern})\s*[:\-]?\s*({NUMBER_PATTERN}).*?(?:{target_pattern})\s*[:\-]?\s*({NUMBER_PATTERN})",
        upper,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if explicit_entry_match:
        raw_side, symbol, entry, stop_loss, take_profit = explicit_entry_match.groups()
        side = _canonicalize_side(raw_side)
        return ParseResult(
            status="accepted",
            source_format="explicit_entry",
            confidence="high",
            symbol=normalize_symbol(symbol),
            side=side,
            order_kind="exact_entry",
            entry=_float(entry),
            stop_loss=_float(stop_loss),
            take_profits=[float(take_profit)],
        )

    simple_entry_match = re.search(
        rf"^\s*([A-Z0-9#]+)\s+({side_pattern})\s+({NUMBER_PATTERN})\b.*?(?:{target_pattern})\s*[:\-]?\s*({NUMBER_PATTERN}).*?(?:{stop_pattern})\s*[:\-]?\s*({NUMBER_PATTERN})",
        upper,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if simple_entry_match:
        symbol, raw_side, entry, take_profit, stop_loss = simple_entry_match.groups()
        side = _canonicalize_side(raw_side)
        return ParseResult(
            status="accepted",
            source_format="simple_entry",
            confidence="high",
            symbol=normalize_symbol(symbol),
            side=side,
            order_kind="exact_entry",
            entry=_float(entry),
            stop_loss=_float(stop_loss),
            take_profits=[float(take_profit)],
        )

    limit_match = re.search(
        rf"\b([A-Z0-9#]+)\s+({side_pattern})\s+(?:{limit_pattern})\s+({NUMBER_PATTERN})\s*[-]\s*({NUMBER_PATTERN})",
        upper,
        flags=re.IGNORECASE,
    )
    if limit_match:
        symbol, raw_side, entry_a, entry_b = limit_match.groups()
        side = _canonicalize_side(raw_side)
        take_profits = _extract_take_profits(text)
        stop_loss = _extract_labeled_price(upper, STOP_LABELS)
        if stop_loss and take_profits and side:
            low, high = sorted([float(entry_a), float(entry_b)])
            return ParseResult(
                status="accepted",
                source_format="limit_range",
                confidence="medium",
                symbol=normalize_symbol(symbol),
                side=side,
                order_kind=f"{side.lower()}_limit",
                entry_low=low,
                entry_high=high,
                stop_loss=float(stop_loss),
                take_profits=take_profits,
            )

        return ParseResult(
            status="review",
            source_format="limit_range",
            confidence="low",
            symbol=normalize_symbol(symbol),
            side=side,
            order_kind=f"{side.lower()}_limit" if side else "limit_order",
            entry_low=min(float(entry_a), float(entry_b)),
            entry_high=max(float(entry_a), float(entry_b)),
            reasons=["Limit signal is missing a stop loss, take profit, or recognizable side alias."],
        )

    pending_single_match = re.search(
        rf"\b([A-Z0-9#]+)\s+({side_pattern})\s+((?:{limit_pattern})|(?:{stop_order_pattern}))\s+({NUMBER_PATTERN}).*?(?:{stop_pattern})\s*[:\-]?\s*({NUMBER_PATTERN}).*?(?:{target_pattern})\s*[:\-]?\s*({NUMBER_PATTERN})",
        upper,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if pending_single_match:
        symbol, raw_side, raw_pending_type, entry, stop_loss, take_profit = pending_single_match.groups()
        side = _canonicalize_side(raw_side)
        pending_type = raw_pending_type.upper().strip()
        if side and any(label == pending_type for label in PENDING_LIMIT_LABELS):
            order_kind = f"{side.lower()}_limit"
        elif side and any(label == pending_type for label in PENDING_STOP_LABELS):
            order_kind = f"{side.lower()}_stop"
        else:
            order_kind = "pending_order"

        return ParseResult(
            status="accepted",
            source_format="pending_single_entry",
            confidence="high",
            symbol=normalize_symbol(symbol),
            side=side,
            order_kind=order_kind,
            entry=_float(entry),
            stop_loss=_float(stop_loss),
            take_profits=[float(take_profit)],
        )

    narrative_symbol = normalize_symbol(_first_match(r"#([A-Z0-9]+)", upper))
    narrative_side = _resolve_narrative_side(upper)
    narrative_entry = _extract_narrative_entry(upper)
    narrative_target = _extract_labeled_price(upper, TARGET_LABELS, allow_tp_series=True) or _extract_symbol_target_line(upper, narrative_symbol)
    narrative_stop = _extract_labeled_price(upper, STOP_LABELS)
    if narrative_symbol and narrative_side and narrative_entry and narrative_target:
        mentioned_symbols = _extract_mentioned_symbols(upper)
        conflicting_symbols = [item for item in mentioned_symbols if item != narrative_symbol]
        if conflicting_symbols:
            return ParseResult(
                status="review",
                source_format="narrative_symbol_conflict",
                confidence="low",
                symbol=narrative_symbol,
                side=narrative_side,
                order_kind="manual_review",
                entry=_float(narrative_entry),
                stop_loss=_float(narrative_stop),
                take_profits=[float(narrative_target)],
                reasons=[
                    f"Signal mentions conflicting symbols: expected {narrative_symbol}, also found {', '.join(conflicting_symbols)}."
                ],
            )

        reasons: list[str] = []
        confidence = "medium"
        if narrative_stop is None:
            confidence = "low"
            reasons.append(
                "Signal has no explicit stop loss. Dry-run is allowed, but live execution should stay blocked until a fallback stop-loss rule is defined."
            )
        return ParseResult(
            status="accepted",
            source_format="narrative_level_entry",
            confidence=confidence,
            symbol=narrative_symbol,
            side=narrative_side,
            order_kind="level_entry",
            entry=_float(narrative_entry),
            stop_loss=_float(narrative_stop),
            take_profits=[float(narrative_target)],
            reasons=reasons,
        )

    if "BUY ZONE ABOVE" in upper or "SELL ZONE BELOW" in upper or "BREAK ABOVE" in upper or "BREAK BELOW" in upper:
        return ParseResult(
            status="rejected",
            source_format="zone_or_breakout",
            confidence="low",
            reasons=["Zone or breakout message is missing a complete symbol, stop loss, or exact executable entry rule."],
        )

    if "PAIR:" in upper and any(label in upper for label in STOP_LABELS):
        symbol = normalize_symbol(_first_match(r"PAIR\s*:\s*#?([A-Z0-9]+)", upper))
        side = _canonicalize_side(_first_match(r"TYPE\s*:\s*([A-Z ]+)", upper))
        stop_loss = _extract_labeled_price(upper, STOP_LABELS)
        take_profits = _extract_take_profits(text)
        return ParseResult(
            status="rejected",
            source_format="crypto_signal",
            confidence="medium",
            symbol=symbol,
            side=side,
            order_kind="market",
            stop_loss=_float(stop_loss),
            take_profits=take_profits,
            reasons=["Crypto signal is outside the current MT5 forex and gold scope."],
        )

    return ParseResult(
        status="rejected",
        source_format="unknown",
        confidence="low",
        reasons=["Message format is not recognized by the current parser."],
    )
