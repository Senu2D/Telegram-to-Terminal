from pathlib import Path

import app_config


def test_load_config_values_includes_defaults() -> None:
    values = app_config.load_config_values()
    assert 'APP_MODE' in values
    assert 'DATABASE_PATH' in values
    assert 'TELEGRAM_SESSION_PATH' in values


def test_missing_required_fields_detects_empty_required_values() -> None:
    values = {field.key: '' for field in app_config.FIELD_DEFINITIONS}
    missing = app_config.missing_required_fields(values)
    missing_keys = {field.key for field in missing}
    assert 'TELEGRAM_API_ID' in missing_keys
    assert 'MT5_TERMINAL_PATH' in missing_keys
    assert 'ALLOWED_SYMBOLS' in missing_keys


def test_save_config_values_writes_expected_keys(monkeypatch) -> None:
    target_path = Path('D:/bottttt/telegram-mt5-robot/data/test_settings_output.env')
    if target_path.exists():
        target_path.unlink()

    monkeypatch.setattr(app_config, 'ENV_PATH', target_path)
    values = app_config.load_config_values()
    values.update({
        'TELEGRAM_API_ID': '12345',
        'TELEGRAM_API_HASH': 'abc123',
        'TELEGRAM_SESSION_PATH': 'D:/sessions/test',
        'TELEGRAM_SOURCE_CHANNEL': '@robot',
        'MT5_TERMINAL_PATH': 'C:/Program Files/MetaTrader 5/terminal64.exe',
        'MT5_LOGIN': '1001',
        'MT5_PASSWORD': 'secret',
        'MT5_SERVER': 'FBS-Demo',
        'DEFAULT_LOT_SIZE': '0.01',
        'ALLOWED_SYMBOLS': 'EURUSD,XAUUSD',
        'APP_MODE': 'demo_execute',
        'DATABASE_PATH': 'D:/robot.db',
    })
    app_config.save_config_values(values)

    saved = target_path.read_text(encoding='utf-8')
    assert 'TELEGRAM_API_ID=12345' in saved
    assert 'MT5_SERVER=FBS-Demo' in saved
    assert 'APP_MODE=demo_execute' in saved

    target_path.unlink(missing_ok=True)
