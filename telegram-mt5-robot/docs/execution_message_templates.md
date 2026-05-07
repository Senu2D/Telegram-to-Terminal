# Execution Message Templates

## Goal

Teach the Telegram-to-MT5 robot to understand multiple execution-style message families while ignoring unrelated chatty text around the real trade instruction.

## Core Rule

The robot should not try to understand the whole message like a human essay reader.
It should search for the structured trading pieces that matter:

- symbol
- direction
- order type
- entry or trigger price
- stop loss
- take profit

Everything else should be treated as optional noise unless it changes one of those five items.

## Vocabulary Strategy

The parser now uses a controlled trading vocabulary file:

- `config/signal_vocabulary.json`

That file lets us map common trader wording into the same internal meaning.

Examples:

- `BUY`, `LONG`, `BULLISH` -> buy direction
- `SELL`, `SHORT`, `BEARISH` -> sell direction
- `TP`, `TARGET`, `GOAL`, `TAKE PROFIT` -> target
- `SL`, `STOP LOSS`, `SAFE STOP LOSS`, `RECOMMENDED STOP LOSS` -> stop loss
- `LIMIT`, `LIMIT ORDER` -> pending limit
- `STOP`, `STOP ORDER` -> pending stop

## Supported Template Families

### 1. Exact Entry

Example:

```text
ENTRY BUY EURUSD Entry: 1.15445 SL: 1.15076 TP: 1.15823
```

Also supported with broader labels:

```text
ENTRY LONG EURUSD Open: 1.15445 Stop Loss: 1.15076 Take Profit: 1.15823
```

Current status:

- parseable
- executable on demo

### 2. Narrative Level Entry

Example:

```text
#EURUSD The Target Is DOWN! SELL!
The price is coiling around a solid key level - 1.1505
Goal - 1.1486
My Stop Loss - 1.1519
```

Also supported with bias vocabulary:

```text
#GBPUSD London Setup
The instrument tests an important psychological level 1.2540
Outlook - Bullish
Take Profit - 1.2595
Stop Loss - 1.2510
```

Current status:

- parseable
- executable on demo

### 3. Single-Price Pending Stop Order

Example:

```text
EURUSD BUY STOP 1.1600
Stop Loss 1.1550
Take Profit 1.1680
```

Current status:

- parseable
- executable on demo

### 4. Single-Price Pending Limit Order

Example:

```text
XAUUSD SELL LIMIT 4728
SL 4735
TP 4712
```

Current status:

- parseable
- executable on demo

### 5. Range-Based Limit Order

Example:

```text
GOLD SHORT LIMIT ORDER 4679-4680
Take Profit 4673
Take Profit 4630
Stop Loss 4686
```

Current status:

- parseable
- not yet executable

Reason:

The parser understands it, but the execution layer still needs a final rule for how to convert a range into one or more MT5 pending orders.

## Noise Tolerance Examples

These should still parse because the robot focuses on the trade fields:

```text
Good morning traders
Watch this one carefully
EURUSD BUY STOP 1.1600
Stop Loss 1.1550
Take Profit 1.1680
This is not financial advice
Manage risk wisely
```

```text
Hello team
Gold idea for today
XAUUSD SELL LIMIT 4728
SL 4735
TP 4712
Be patient and wait for confirmation
Good luck everyone
```

## What Still Stays Blocked

The robot should still reject or skip these until we teach them properly:

- messages with conflicting symbols
- messages with no take profit
- messages with no stop loss for live-capable execution
- vague breakout text without an exact executable trigger rule
- unsupported asset classes outside the planned scope
- contradictory price geometry such as invalid stop-loss and take-profit placement

## Next Template Families To Teach

These are the best next candidates:

1. `BUY STOP LIMIT` and `SELL STOP LIMIT`
2. explicit market execution like `BUY NOW` or `SELL NOW`
3. close-order messages like `close half`, `close full`, `book profit`
4. modification messages like `move SL to BE` or `trail stop`
5. multi-target templates with `TP1`, `TP2`, `TP3`

## Safe Teaching Workflow

Whenever a new message family appears:

1. capture real examples from Telegram
2. group them into one message family
3. add vocabulary only if the meaning is stable
4. add parser rules for that family
5. add tests before enabling execution
6. allow demo execution first
7. only then trust it for higher-risk stages
