from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / '.env'
ENV_EXAMPLE_PATH = ROOT_DIR / '.env.example'
DATA_DIR = ROOT_DIR / 'data'
SESSION_DEFAULT = DATA_DIR / 'sessions' / 'telegram_user'
DATABASE_DEFAULT = DATA_DIR / 'robot.db'


@dataclass(frozen=True)
class ConfigField:
    key: str
    label: str
    group: str
    required: bool = False
    secret: bool = False
    multiline: bool = False
    help_text: str | None = None


FIELD_DEFINITIONS: list[ConfigField] = [
    ConfigField('TELEGRAM_API_ID', 'Telegram API ID', 'Telegram', required=True),
    ConfigField('TELEGRAM_API_HASH', 'Telegram API Hash', 'Telegram', required=True, secret=True),
    ConfigField('TELEGRAM_PHONE', 'Telegram Phone', 'Telegram'),
    ConfigField('TELEGRAM_SESSION_PATH', 'Telegram Session Path', 'Telegram', required=True),
    ConfigField('TELEGRAM_SOURCE_CHANNEL', 'Telegram Source Channel', 'Telegram', required=True, help_text='Example: @channel_name or numeric channel id'),
    ConfigField('MT5_TERMINAL_PATH', 'MT5 Terminal Path', 'MetaTrader 5', required=True),
    ConfigField('MT5_LOGIN', 'MT5 Login', 'MetaTrader 5', required=True),
    ConfigField('MT5_PASSWORD', 'MT5 Password', 'MetaTrader 5', required=True, secret=True),
    ConfigField('MT5_SERVER', 'MT5 Server', 'MetaTrader 5', required=True),
    ConfigField('DEFAULT_LOT_SIZE', 'Default Lot Size', 'Trading', required=True),
    ConfigField('ALLOWED_SYMBOLS', 'Allowed Symbols', 'Trading', required=True, help_text='Comma-separated, for example EURUSD,XAUUSD,GBPUSD'),
    ConfigField('APP_MODE', 'App Mode', 'Application', required=True, help_text='Use dry_run or demo_execute'),
    ConfigField('DATABASE_PATH', 'Database Path', 'Application', required=True),
    ConfigField('LOG_LEVEL', 'Log Level', 'Application'),
    ConfigField('MAX_TRADES_PER_DAY', 'Max Trades Per Day', 'Application'),
    ConfigField('MAX_RISK_PER_TRADE_PERCENT', 'Max Risk Per Trade %', 'Application'),
]


DEFAULT_VALUES = {
    'TELEGRAM_PHONE': '',
    'TELEGRAM_SESSION_PATH': str(SESSION_DEFAULT),
    'DEFAULT_LOT_SIZE': '0.01',
    'APP_ENV': 'local',
    'APP_MODE': 'dry_run',
    'DATABASE_PATH': str(DATABASE_DEFAULT),
    'LOG_LEVEL': 'INFO',
    'ALLOWED_SYMBOLS': 'EURUSD,XAUUSD,GBPUSD',
    'MAX_TRADES_PER_DAY': '10',
    'MAX_RISK_PER_TRADE_PERCENT': '1.0',
}


SECTION_ORDER = ['Telegram', 'MetaTrader 5', 'Trading', 'Application']
SECTION_KEYS = {
    'Telegram': ['TELEGRAM_API_ID', 'TELEGRAM_API_HASH', 'TELEGRAM_PHONE', 'TELEGRAM_SESSION_PATH', 'TELEGRAM_SOURCE_CHANNEL'],
    'MetaTrader 5': ['MT5_TERMINAL_PATH', 'MT5_LOGIN', 'MT5_PASSWORD', 'MT5_SERVER'],
    'Trading': ['DEFAULT_LOT_SIZE', 'ALLOWED_SYMBOLS'],
    'Application': ['APP_ENV', 'APP_MODE', 'DATABASE_PATH', 'LOG_LEVEL', 'MAX_TRADES_PER_DAY', 'MAX_RISK_PER_TRADE_PERCENT'],
}


def _parse_env_lines(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = raw_line.split('=', 1)
        values[key.strip()] = value.split('#', 1)[0].strip()
    return values


def load_config_values() -> dict[str, str]:
    values = dict(DEFAULT_VALUES)
    values.update(_parse_env_lines(ENV_EXAMPLE_PATH))
    values.update(_parse_env_lines(ENV_PATH))
    for field in FIELD_DEFINITIONS:
        values.setdefault(field.key, '')
    values.setdefault('APP_ENV', 'local')
    return values


def save_config_values(values: dict[str, Any]) -> None:
    normalized = {key: str(value).strip() for key, value in values.items()}
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    for section in SECTION_ORDER:
        lines.append(f'# {section}')
        for key in SECTION_KEYS[section]:
            value = normalized.get(key, DEFAULT_VALUES.get(key, ''))
            lines.append(f'{key}={value}')
        lines.append('')

    ENV_PATH.write_text('\n'.join(lines).rstrip() + '\n', encoding='utf-8')


def missing_required_fields(values: dict[str, Any]) -> list[ConfigField]:
    missing: list[ConfigField] = []
    for field in FIELD_DEFINITIONS:
        if field.required and not str(values.get(field.key, '')).strip():
            missing.append(field)
    return missing


def is_configuration_ready() -> bool:
    return not missing_required_fields(load_config_values())


def grouped_fields() -> list[tuple[str, list[ConfigField]]]:
    groups: list[tuple[str, list[ConfigField]]] = []
    for section in SECTION_ORDER:
        fields = [field for field in FIELD_DEFINITIONS if field.group == section]
        groups.append((section, fields))
    return groups
