from __future__ import annotations

import desktop_process_manager as dpm


def test_base_command_uses_app_entry_when_not_frozen(monkeypatch) -> None:
    monkeypatch.setattr(dpm.sys, "executable", r"C:\Python\python.exe")
    monkeypatch.delattr(dpm.sys, "frozen", raising=False)

    command = dpm._base_command("router")

    assert command[0] == r"C:\Python\python.exe"
    assert command[1].endswith(r"src\app_entry.py")
    assert command[2:] == ["--role", "router"]


def test_base_command_uses_packaged_exe_when_frozen(monkeypatch) -> None:
    monkeypatch.setattr(dpm.sys, "executable", r"D:\bottttt\telegram-mt5-robot\dist\TelegramMt5Robot\TelegramMt5Robot.exe")
    monkeypatch.setattr(dpm.sys, "frozen", True, raising=False)

    command = dpm._base_command("dashboard")

    assert command == [
        r"D:\bottttt\telegram-mt5-robot\dist\TelegramMt5Robot\TelegramMt5Robot.exe",
        "--role",
        "dashboard",
    ]
