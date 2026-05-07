from __future__ import annotations

import argparse
from pathlib import Path
import sys
import winreg


RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "TelegramMt5Robot"
ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_EXE = ROOT_DIR / "dist" / "TelegramMt5Robot" / "TelegramMt5Robot.exe"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Enable or disable Telegram MT5 Robot auto-start at Windows login")
    parser.add_argument("action", choices=["enable", "disable", "status"])
    parser.add_argument("--exe", default=str(DEFAULT_EXE), help="Path to the packaged desktop executable.")
    return parser.parse_args()


def set_run_value(value: str) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, value)


def delete_run_value() -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, APP_NAME)
    except FileNotFoundError:
        pass


def get_run_value() -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            return value
    except FileNotFoundError:
        return None


def main() -> None:
    args = parse_args()
    exe_path = Path(args.exe).expanduser()

    if args.action == "enable":
        if not exe_path.exists():
            raise SystemExit(f"Executable not found: {exe_path}")
        set_run_value(str(exe_path))
        print(f"Auto-start enabled for {exe_path}")
        return

    if args.action == "disable":
        delete_run_value()
        print("Auto-start disabled")
        return

    current = get_run_value()
    if current:
        print(f"Auto-start enabled: {current}")
    else:
        print("Auto-start disabled")


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("This helper is Windows-only.")
    main()
