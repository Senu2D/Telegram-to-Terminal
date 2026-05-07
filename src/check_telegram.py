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
    session_path = Path(require_env('TELEGRAM_SESSION_PATH'))
    source_channel = require_env('TELEGRAM_SOURCE_CHANNEL')

    client = TelegramClient(str(session_path), api_id, api_hash)
    await client.connect()

    if not await client.is_user_authorized():
        print('Telegram session is not authorized yet.')
        print('Run: python src/telegram_login.py')
        await client.disconnect()
        return

    me = await client.get_me()
    entity = await client.get_entity(source_channel)
    print('Telegram connection OK')
    print(f'Authorized user id: {me.id}')
    print(f'Source channel resolved: {getattr(entity, "title", source_channel)}')
    print(f'Source channel id: {entity.id}')
    await client.disconnect()


if __name__ == '__main__':
    asyncio.run(main())
