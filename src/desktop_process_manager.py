from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any
import webbrowser


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RUNTIME_DIR = DATA_DIR / "runtime"
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
STATE_PATH = RUNTIME_DIR / "desktop_state.json"
ROUTER_LOG_PATH = DATA_DIR / "logs" / "desktop_router_stdout.log"
DASHBOARD_LOG_PATH = DATA_DIR / "logs" / "desktop_dashboard_stdout.log"
DEFAULT_DASHBOARD_HOST = "127.0.0.1"
DEFAULT_DASHBOARD_PORT = 8787
WINDOWS_NO_WINDOW = 0x08000000


@dataclass
class ManagedProcess:
    name: str
    pid: int | None
    running: bool
    command: list[str]
    log_path: str | None = None


@dataclass
class DesktopState:
    started_at_utc: str | None
    router: ManagedProcess
    dashboard: ManagedProcess

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LaunchResult:
    started: bool
    message: str


def _is_frozen() -> bool:
    return bool(getattr(sys, 'frozen', False))


def _python_executable() -> str:
    return sys.executable


def _app_entry_script() -> str:
    return str(ROOT_DIR / "src" / "app_entry.py")


def _base_command(role: str) -> list[str]:
    if _is_frozen():
        return [_python_executable(), '--role', role]
    return [_python_executable(), _app_entry_script(), '--role', role]


def _router_command() -> list[str]:
    return _base_command('router')


def _dashboard_command(host: str = DEFAULT_DASHBOARD_HOST, port: int = DEFAULT_DASHBOARD_PORT) -> list[str]:
    return [
        *_base_command('dashboard'),
        '--host',
        host,
        '--port',
        str(port),
    ]


def _creationflags() -> int:
    return WINDOWS_NO_WINDOW if os.name == "nt" else 0


def _load_state() -> DesktopState:
    if not STATE_PATH.exists():
        return DesktopState(
            started_at_utc=None,
            router=ManagedProcess(name="router", pid=None, running=False, command=_router_command(), log_path=str(ROUTER_LOG_PATH)),
            dashboard=ManagedProcess(name="dashboard", pid=None, running=False, command=_dashboard_command(), log_path=str(DASHBOARD_LOG_PATH)),
        )
    try:
        raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return DesktopState(
            started_at_utc=None,
            router=ManagedProcess(name="router", pid=None, running=False, command=_router_command(), log_path=str(ROUTER_LOG_PATH)),
            dashboard=ManagedProcess(name="dashboard", pid=None, running=False, command=_dashboard_command(), log_path=str(DASHBOARD_LOG_PATH)),
        )

    def _proc(name: str, default_command: list[str], default_log: Path) -> ManagedProcess:
        item = raw.get(name, {}) if isinstance(raw, dict) else {}
        return ManagedProcess(
            name=name,
            pid=item.get("pid") if isinstance(item.get("pid"), int) else None,
            running=bool(item.get("running")),
            command=item.get("command") if isinstance(item.get("command"), list) else default_command,
            log_path=item.get("log_path") if isinstance(item.get("log_path"), str) else str(default_log),
        )

    return DesktopState(
        started_at_utc=raw.get("started_at_utc") if isinstance(raw, dict) else None,
        router=_proc("router", _router_command(), ROUTER_LOG_PATH),
        dashboard=_proc("dashboard", _dashboard_command(), DASHBOARD_LOG_PATH),
    )


def _save_state(state: DesktopState) -> None:
    STATE_PATH.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def _pid_running(pid: int | None) -> bool:
    if pid is None:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _refresh_process_status(process: ManagedProcess) -> ManagedProcess:
    running = _pid_running(process.pid)
    return ManagedProcess(
        name=process.name,
        pid=process.pid if running else None,
        running=running,
        command=process.command,
        log_path=process.log_path,
    )


def get_desktop_state() -> DesktopState:
    state = _load_state()
    state.router = _refresh_process_status(state.router)
    state.dashboard = _refresh_process_status(state.dashboard)
    if not state.router.running and not state.dashboard.running:
        state.started_at_utc = None
    _save_state(state)
    return state


def _spawn_background(command: list[str], log_path: Path) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n[{datetime.now(timezone.utc).isoformat()}] starting: {' '.join(command)}\n")
    output = log_path.open("a", encoding="utf-8")
    process = subprocess.Popen(
        command,
        cwd=str(ROOT_DIR),
        stdout=output,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        creationflags=_creationflags(),
        close_fds=False,
    )
    output.close()
    return process.pid


def start_background_services() -> LaunchResult:
    state = get_desktop_state()
    changed = False
    messages: list[str] = []

    if not state.router.running:
        state.router.pid = _spawn_background(_router_command(), ROUTER_LOG_PATH)
        state.router.running = True
        state.router.command = _router_command()
        state.router.log_path = str(ROUTER_LOG_PATH)
        changed = True
        messages.append("router started")
    else:
        messages.append("router already running")

    if not state.dashboard.running:
        state.dashboard.pid = _spawn_background(_dashboard_command(), DASHBOARD_LOG_PATH)
        state.dashboard.running = True
        state.dashboard.command = _dashboard_command()
        state.dashboard.log_path = str(DASHBOARD_LOG_PATH)
        changed = True
        messages.append("dashboard started")
    else:
        messages.append("dashboard already running")

    if changed:
        state.started_at_utc = datetime.now(timezone.utc).isoformat()
    _save_state(state)
    return LaunchResult(started=changed, message=", ".join(messages))


def _terminate_pid(pid: int | None) -> None:
    if pid is None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], check=False, capture_output=True)
        else:
            os.kill(pid, 15)
    except OSError:
        pass


def stop_background_services() -> LaunchResult:
    state = get_desktop_state()
    messages: list[str] = []

    if state.router.running:
        _terminate_pid(state.router.pid)
        messages.append("router stopped")
    else:
        messages.append("router already stopped")

    if state.dashboard.running:
        _terminate_pid(state.dashboard.pid)
        messages.append("dashboard stopped")
    else:
        messages.append("dashboard already stopped")

    state.router = ManagedProcess(name="router", pid=None, running=False, command=_router_command(), log_path=str(ROUTER_LOG_PATH))
    state.dashboard = ManagedProcess(name="dashboard", pid=None, running=False, command=_dashboard_command(), log_path=str(DASHBOARD_LOG_PATH))
    state.started_at_utc = None
    _save_state(state)
    return LaunchResult(started=False, message=", ".join(messages))


def open_dashboard_in_browser(host: str = DEFAULT_DASHBOARD_HOST, port: int = DEFAULT_DASHBOARD_PORT) -> None:
    webbrowser.open(f"http://{host}:{port}")
