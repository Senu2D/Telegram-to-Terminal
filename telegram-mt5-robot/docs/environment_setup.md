# Environment Setup

## Goal

Prepare a Windows PC so the project can later:

1. read messages from a Telegram channel using a user session
2. parse the message into clean trade data
3. connect to the local MetaTrader 5 terminal
4. place trades only after validation

## What Is Ready

- Base project folders exist
- A working isolated Python environment exists at `.venv_clean`

## What You Still Need On This PC

1. MetaTrader 5 installed and logged in
2. Demo trading account active
3. Telegram account joined to the signal channel
4. `.env` created from `.env.example`
5. Dependencies installed into `.venv_clean`

## Environment Rules

- Keep Telegram session files inside `data/sessions/`
- Never commit `.env`
- Never store live-trading secrets in random text files
- Start in `APP_MODE=dry_run`
- Use a demo account before any live connection

## Recommended Windows Settings

- Do not let the PC sleep during testing
- Keep system time synchronized
- Use a stable internet connection
- Avoid running multiple MT5 terminals until the first version is stable
