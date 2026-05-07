from pathlib import Path
import asyncio
import os

from dotenv import load_dotenv
from telethon import TelegramClient


def require_env(name: str) -> str:
    value = os.getenv(name, '').strip()
    if not value:
        raise RuntimeError(f'Missing required environment variable: {name}')
    return value


async def main() -> None:
    load_dotenv()
    api_id = int(require_env('TELEGRAM_API_ID'))
    api_hash = require_env('TELEGRAM_API_HASH')
    phone = require_env('TELEGRAM_PHONE')
    session_path = Path(require_env('TELEGRAM_SESSION_PATH'))
    session_path.parent.mkdir(parents=True, exist_ok=True)

    print('Starting Telegram login...')
    print(f'Session file base: {session_path}')
    print('A Telegram code may be sent to your Telegram app or phone.')

    client = TelegramClient(str(session_path), api_id, api_hash)
    await client.start(phone=phone)
    me = await client.get_me()
    print(f'Login successful. Authorized user id: {me.id}')
    if getattr(me, 'username', None):
        print(f'Username: @{me.username}')
    await client.disconnect()


if __name__ == '__main__':
    asyncio.run(main())
