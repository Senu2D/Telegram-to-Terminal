# Telegram MT5 Robot

Windows-first Telegram-to-MetaTrader 5 automation project.

This system reads trading instructions from a Telegram channel, parses the signal, applies safety checks, and can open trades in MT5 automatically.

## What This Project Does

- Reads Telegram channel messages in real time.
- Extracts trade intent (`BUY/SELL`, symbol, entry, `SL`, `TP`).
- Blocks risky/unusable messages (unknown format, invalid levels, duplicates).
- Enforces allowed symbols and execution rules.
- Sends valid trades to MT5 (demo-first recommended).
- Stores all decisions in SQLite and logs for auditing.

## Core Flow

`Telegram -> listener -> parser -> router -> safety checks -> MT5 executor -> database/logs`

## Key Features

- Multiple message-template support (explicit, narrative, pending style, simple symbol-side-price).
- Vocabulary-based keyword handling (`buy`, `long`, `bullish`, `tp`, `take profit`, etc.).
- Duplicate signal protection.
- Geometry validation for `SL/TP` vs trade side.
- Dry-run mode and demo-execution mode.
- Local dashboard for monitoring.
- Desktop GUI launcher and packaged EXE support.

## Project Structure

- `src/` main application code
- `tests/` automated tests
- `config/` parser vocabulary and config files
- `data/` runtime DB and logs
- `docs/` setup, roadmap, templates, distribution notes

## Requirements

- Windows 10/11
- Python 3.11+ (project currently runs with 3.14 in this environment)
- MetaTrader 5 terminal installed
- Telegram `api_id` + `api_hash`

## Setup (Windows PowerShell)

From this local path:

`D:\telegram to terminal bot\telegram-mt5-robot`

```powershell
cd "D:\telegram to terminal bot\telegram-mt5-robot"
.\.venv_clean\Scripts\Activate.ps1
```

If activation is blocked:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv_clean\Scripts\Activate.ps1
```

Create `.env` from `.env.example` and fill your values.

Important: `.env.example` currently has older path samples. Update paths in your real `.env` to this machine/project location.

## Credentials (.env)

This project uses local credentials from `.env`.

Current project `.env` path:

`D:\telegram to terminal bot\telegram-mt5-robot\.env`

Use this structure:

```env
# Telegram
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=your_telegram_api_hash
TELEGRAM_PHONE=+94xxxxxxxxx
TELEGRAM_SESSION_PATH=D:\telegram to terminal bot\telegram-mt5-robot\data\sessions\telegram_user
TELEGRAM_SOURCE_CHANNEL=@your_channel_or_id

# MetaTrader 5
MT5_TERMINAL_PATH=C:\Program Files\MetaTrader 5\terminal64.exe
MT5_LOGIN=12345678
MT5_PASSWORD=your_mt5_password
MT5_SERVER=YourBroker-Server
DEFAULT_LOT_SIZE=0.01

# Application
APP_ENV=local
APP_MODE=dry_run
DATABASE_PATH=D:\telegram to terminal bot\telegram-mt5-robot\data\robot.db
LOG_LEVEL=INFO
ALLOWED_SYMBOLS=EURUSD,XAUUSD,GBPUSD
MAX_TRADES_PER_DAY=10
MAX_RISK_PER_TRADE_PERCENT=1.0
```

Security note: never commit real credentials to GitHub. Keep real secrets only in local `.env`.

## Telegram Authorization (First Time)

```powershell
python .\src\telegram_login.py
python .\src\check_telegram.py
```

Expected verification:

- `Telegram connection OK`
- `Authorized user id: ...`
- `Source channel resolved: ...`

If you see `Telegram session is not authorized yet`, run `telegram_login.py` again.

## MT5 Verification (First Time)

1. Open MetaTrader 5 manually.
2. Log into your broker account.
3. Ensure `Algo Trading` / `AutoTrading` is ON.
4. In MT5: `Tools -> Options -> Expert Advisors -> Allow algorithmic trading`.

Then verify from Python:

```powershell
python .\src\check_mt5.py
```

Expected verification:

- `Connected: True`
- `Trade allowed: True`

## Run Commands

### Main Router (Telegram -> MT5)

```powershell
python .\src\run_signal_router.py
```

### Telegram Listener Only

```powershell
python .\src\listen_telegram.py
```

### Dashboard

```powershell
python .\src\dashboard_server.py
```

Open:

- [http://127.0.0.1:8787](http://127.0.0.1:8787)
- [http://127.0.0.1:8787/api/summary](http://127.0.0.1:8787/api/summary)

### Daily Report

```powershell
python .\src\daily_report.py --all --top 5 --limit-failures 5
python .\src\daily_report.py --days 1
```

## Execution Modes

Use `.env`:

- `APP_MODE=dry_run` -> parse and validate only, no MT5 order send.
- `APP_MODE=demo_execute` -> send eligible trades to MT5.

Always start with `dry_run`, then `demo_execute`.

## Testing

```powershell
python -m pytest .\tests -q
```

The project includes `pytest.ini` to avoid local cacheprovider hangs and runtime-folder recursion.

## Desktop App and EXE

Run desktop app from source:

```powershell
python .\src\desktop_app.py
```

Build EXE:

```powershell
powershell -ExecutionPolicy Bypass -File .\build\build_desktop_exe.ps1
```

EXE output:

`D:\telegram to terminal bot\telegram-mt5-robot\dist\TelegramMt5Robot\TelegramMt5Robot.exe`

Distribute the whole folder:

`D:\telegram to terminal bot\telegram-mt5-robot\dist\TelegramMt5Robot`

## Important Runtime Files

- `data\robot.db` decision and execution history
- `data\logs\signal_router.log` router + execution logs
- `data\logs\telegram_listener.log` listener logs
- `data\logs\telegram_messages.jsonl` raw Telegram message capture

## Supported Signal Logic (Current)

- Explicit entry templates.
- Narrative level-entry templates.
- Pending single-entry limit/stop templates.
- Simple template: `SYMBOL SIDE ENTRY + TP + SL`.

Unknown or unsafe messages are rejected by design.

## Safety and Scope

- This is an execution automation tool, not financial advice.
- Use demo first.
- Do not run live capital until your own validation criteria are met.
- Keep strict symbol whitelist, lot-size limits, and risk controls.

## Documentation

- `docs/environment_setup.md`
- `docs/execution_message_templates.md`
- `docs/project_roadmap.md`
- `docs/desktop_distribution.md`
