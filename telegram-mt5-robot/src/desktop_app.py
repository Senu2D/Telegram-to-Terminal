from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
import webbrowser
from pathlib import Path
import os

from app_config import grouped_fields, is_configuration_ready, load_config_values, missing_required_fields, save_config_values
from desktop_process_manager import (
    DASHBOARD_LOG_PATH,
    ROUTER_LOG_PATH,
    get_desktop_state,
    open_dashboard_in_browser,
    start_background_services,
    stop_background_services,
)


APP_TITLE = "Telegram MT5 Robot"


def _open_file(path: Path) -> None:
    if not path.exists():
        messagebox.showinfo(APP_TITLE, f"File not found yet:\n{path}")
        return
    try:
        os.startfile(str(path))  # type: ignore[attr-defined]
    except OSError as exc:
        messagebox.showerror(APP_TITLE, f"Could not open file:\n{path}\n\n{exc}")


class SettingsDialog:
    def __init__(self, parent: tk.Tk, on_saved) -> None:
        self.parent = parent
        self.on_saved = on_saved
        self.values = load_config_values()
        self.window = tk.Toplevel(parent)
        self.window.title("Robot Settings")
        self.window.geometry("760x680")
        self.window.minsize(700, 620)
        self.window.transient(parent)
        self.window.grab_set()

        self.entries: dict[str, tk.Entry] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.window, padding=16)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Robot Settings", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Fill these values once and save. After that, the desktop app can start the background services without terminal commands.",
            wraplength=700,
            justify="left",
        ).pack(anchor="w", pady=(6, 14))

        canvas = tk.Canvas(outer, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        form_frame = ttk.Frame(canvas)
        form_frame.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=form_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        for section, fields in grouped_fields():
            card = ttk.LabelFrame(form_frame, text=section, padding=14)
            card.pack(fill="x", expand=True, pady=(0, 12))
            for index, field in enumerate(fields):
                row = ttk.Frame(card)
                row.pack(fill="x", expand=True, pady=5)
                ttk.Label(row, text=field.label, width=24).pack(side="left", anchor="nw")
                entry = ttk.Entry(row, show="*" if field.secret else "")
                entry.insert(0, self.values.get(field.key, ""))
                entry.pack(side="left", fill="x", expand=True)
                self.entries[field.key] = entry
                if field.help_text:
                    ttk.Label(card, text=field.help_text, foreground="#6b6259", wraplength=640, justify="left").pack(anchor="w", padx=(170, 0))

        button_row = ttk.Frame(self.window, padding=(16, 0, 16, 16))
        button_row.pack(fill="x")
        ttk.Button(button_row, text="Save Settings", command=self.save).pack(side="left")
        ttk.Button(button_row, text="Cancel", command=self.window.destroy).pack(side="left", padx=(10, 0))

    def save(self) -> None:
        values = load_config_values()
        for key, entry in self.entries.items():
            values[key] = entry.get().strip()

        missing = missing_required_fields(values)
        if missing:
            labels = "\n".join(f"- {field.label}" for field in missing)
            messagebox.showerror(APP_TITLE, f"Please fill the required fields before saving:\n\n{labels}")
            return

        save_config_values(values)
        messagebox.showinfo(APP_TITLE, "Settings saved successfully.")
        self.window.destroy()
        self.on_saved()


class DesktopApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("780x560")
        self.root.minsize(720, 500)
        self.root.configure(bg="#efe6d6")

        self.status_var = tk.StringVar(value="Checking configuration...")
        self.router_var = tk.StringVar(value="Router: checking")
        self.dashboard_var = tk.StringVar(value="Dashboard: checking")
        self.started_var = tk.StringVar(value="Started: -")
        self.config_var = tk.StringVar(value="Configuration: checking")

        self._build_ui()
        self.refresh_state()
        self.root.after(600, self._auto_prepare)

    def _build_ui(self) -> None:
        wrapper = ttk.Frame(self.root, padding=18)
        wrapper.pack(fill="both", expand=True)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Card.TFrame", background="#fffaf2")
        style.configure("Title.TLabel", background="#efe6d6", foreground="#1d1a16", font=("Segoe UI", 22, "bold"))
        style.configure("Body.TLabel", background="#efe6d6", foreground="#5f544a", font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background="#fffaf2", foreground="#1d1a16", font=("Segoe UI", 12, "bold"))
        style.configure("CardBody.TLabel", background="#fffaf2", foreground="#3e3933", font=("Segoe UI", 10))

        ttk.Label(wrapper, text="Telegram MT5 Robot", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            wrapper,
            text="Desktop control shell for non-technical users: configure once, then start the router and dashboard when you are ready without terminal commands.",
            style="Body.TLabel",
            wraplength=720,
            justify="left",
        ).pack(anchor="w", pady=(6, 18))

        status_card = ttk.Frame(wrapper, style="Card.TFrame", padding=16)
        status_card.pack(fill="x")
        ttk.Label(status_card, text="Service Status", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(status_card, textvariable=self.status_var, style="CardBody.TLabel", wraplength=700, justify="left").pack(anchor="w", pady=(10, 8))
        ttk.Label(status_card, textvariable=self.config_var, style="CardBody.TLabel").pack(anchor="w", pady=2)
        ttk.Label(status_card, textvariable=self.router_var, style="CardBody.TLabel").pack(anchor="w", pady=2)
        ttk.Label(status_card, textvariable=self.dashboard_var, style="CardBody.TLabel").pack(anchor="w", pady=2)
        ttk.Label(status_card, textvariable=self.started_var, style="CardBody.TLabel").pack(anchor="w", pady=(2, 0))

        button_row = ttk.Frame(wrapper)
        button_row.pack(fill="x", pady=(18, 12))
        ttk.Button(button_row, text="Settings", command=self.open_settings).pack(side="left", padx=(0, 10))
        ttk.Button(button_row, text="Start Background Services", command=self.start_services).pack(side="left", padx=(0, 10))
        ttk.Button(button_row, text="Stop Background Services", command=self.stop_services).pack(side="left", padx=(0, 10))
        ttk.Button(button_row, text="Open Dashboard", command=self.open_dashboard).pack(side="left")

        tools_card = ttk.Frame(wrapper, style="Card.TFrame", padding=16)
        tools_card.pack(fill="both", expand=True)
        ttk.Label(tools_card, text="Operator Tools", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            tools_card,
            text="These buttons help support users without exposing Python or terminal commands.",
            style="CardBody.TLabel",
            wraplength=700,
            justify="left",
        ).pack(anchor="w", pady=(8, 14))

        tools_grid = ttk.Frame(tools_card, style="Card.TFrame")
        tools_grid.pack(fill="both", expand=True)
        ttk.Button(tools_grid, text="Open Router Log", command=lambda: _open_file(ROUTER_LOG_PATH)).grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))
        ttk.Button(tools_grid, text="Open Dashboard Log", command=lambda: _open_file(DASHBOARD_LOG_PATH)).grid(row=0, column=1, sticky="ew", pady=(0, 10))
        ttk.Button(tools_grid, text="Refresh Status", command=self.refresh_state).grid(row=1, column=0, sticky="ew", padx=(0, 10))
        ttk.Button(tools_grid, text="Open API Summary", command=lambda: webbrowser.open("http://127.0.0.1:8787/api/summary")).grid(row=1, column=1, sticky="ew")
        tools_grid.columnconfigure(0, weight=1)
        tools_grid.columnconfigure(1, weight=1)

        footer = ttk.Label(
            wrapper,
            text="Next product step: pair this desktop app with a Windows installer so users only go through setup once.",
            style="Body.TLabel",
            wraplength=720,
            justify="left",
        )
        footer.pack(anchor="w", pady=(12, 0))

    def _auto_prepare(self) -> None:
        if not is_configuration_ready():
            self.status_var.set("Configuration is required before the robot can start.")
            self.refresh_state()
            self.open_settings()
            return
        self.refresh_state()
        self.status_var.set("Configuration is ready. Click Start Background Services when you want the robot to run.")

    def refresh_state(self) -> None:
        configured = is_configuration_ready()
        self.config_var.set(f"Configuration: {'ready' if configured else 'incomplete'}")
        state = get_desktop_state()
        self.router_var.set(f"Router: {'running' if state.router.running else 'stopped'}" + (f" (pid {state.router.pid})" if state.router.pid else ""))
        self.dashboard_var.set(f"Dashboard: {'running' if state.dashboard.running else 'stopped'}" + (f" (pid {state.dashboard.pid})" if state.dashboard.pid else ""))
        self.started_var.set(f"Started: {state.started_at_utc or '-'}")

        if not configured:
            self.status_var.set("Configuration is incomplete. Open Settings to finish setup.")
        elif state.router.running and state.dashboard.running:
            self.status_var.set("Background services are running.")
        elif state.router.running or state.dashboard.running:
            self.status_var.set("One background service is running. Use Refresh Status if needed.")
        else:
            self.status_var.set("Configuration is ready. Background services are stopped until you start them.")

    def start_services(self) -> None:
        if not is_configuration_ready():
            messagebox.showwarning(APP_TITLE, "Please complete the Settings form before starting the robot.")
            self.open_settings()
            return
        result = start_background_services()
        self.status_var.set(result.message)
        self.refresh_state()

    def stop_services(self) -> None:
        result = stop_background_services()
        self.status_var.set(result.message)
        self.refresh_state()

    def open_dashboard(self) -> None:
        if not is_configuration_ready():
            messagebox.showwarning(APP_TITLE, "Please complete the Settings form before opening the dashboard.")
            self.open_settings()
            return
        start_background_services()
        self.refresh_state()
        open_dashboard_in_browser()

    def open_settings(self) -> None:
        SettingsDialog(self.root, self.refresh_state)


def main() -> None:
    root = tk.Tk()
    DesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
