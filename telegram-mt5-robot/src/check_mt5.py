import os
from pathlib import Path

from dotenv import load_dotenv
import MetaTrader5 as mt5


def require_env(name: str) -> str:
    value = os.getenv(name, '').strip()
    if not value:
        raise RuntimeError(f'Missing required environment variable: {name}')
    return value


def main() -> None:
    load_dotenv()
    terminal_path = Path(require_env('MT5_TERMINAL_PATH'))
    login = int(require_env('MT5_LOGIN'))
    password = require_env('MT5_PASSWORD')
    server = require_env('MT5_SERVER')

    if not terminal_path.exists():
        raise RuntimeError(f'MT5 terminal path does not exist: {terminal_path}')

    print(f'Connecting to MT5 terminal: {terminal_path}')
    ok = mt5.initialize(path=str(terminal_path), login=login, password=password, server=server)
    if not ok:
        code, message = mt5.last_error()
        raise RuntimeError(f'MT5 initialize failed: {code} {message}')

    terminal = mt5.terminal_info()
    account = mt5.account_info()
    version = mt5.version()

    print('MT5 connection OK')
    print(f'Terminal build: {version}')
    if terminal:
        print(f'Terminal company: {terminal.company}')
        print(f'Trade allowed: {terminal.trade_allowed}')
        print(f'Connected: {terminal.connected}')
    if account:
        print(f'Account login: {account.login}')
        print(f'Account server: {account.server}')
        print(f'Account name: {account.name}')
        print(f'Account balance: {account.balance}')

    mt5.shutdown()


if __name__ == '__main__':
    main()
