# Next Steps

## Step 1

Activate `.venv_clean`.

## Step 2

Install the Python dependencies from `requirements.txt`.

## Step 3

Create `.env` from `.env.example` and fill in:

- Telegram API ID
- Telegram API hash
- Telegram phone or session details
- source channel name or ID
- MT5 terminal path
- MT5 demo account details

## Step 4

Run two separate smoke tests later:

- Telegram-only connectivity test
- MT5-only connectivity test

## Step 5

Only after both tests pass should the actual robot logic be written.
