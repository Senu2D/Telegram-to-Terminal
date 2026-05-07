# Desktop Distribution Plan

## Goal

Package the Telegram MT5 Robot so non-technical users can install and run it like a normal Windows application without typing Python commands in a terminal.

## What Is Implemented Now

### Desktop Launcher

- `src/desktop_app.py`
- `src/desktop_process_manager.py`

This desktop app does three important things:

1. opens as a normal Windows GUI instead of a terminal program
2. starts the router and dashboard in the background only when the user explicitly clicks Start Background Services
3. gives buttons for opening the dashboard and logs

### Windows Auto-Start Helper

- `src/configure_autostart.py`

This helper can later register the packaged desktop app in the Windows login auto-start list.

### EXE Build Script

- `build/build_desktop_exe.ps1`

This script builds a no-terminal Windows executable using PyInstaller.

## End-User Experience Goal

The intended experience is:

1. user runs a setup installer or packaged executable
2. user enters required settings in a friendly configuration step
3. robot desktop app opens normally
4. user clicks Start Background Services when ready
5. user can open the dashboard without terminal commands
6. on future logins, the robot can auto-start if enabled

## Current Packaging Path

### Step 1

Build the desktop EXE:

```powershell
powershell -ExecutionPolicy Bypass -File D:ottttt	elegram-mt5-robotuilduild_desktop_exe.ps1
```

### Step 2

After build, the GUI executable should be available in:

- `dist/TelegramMt5Robot/TelegramMt5Robot.exe`

### Step 3

Run the EXE by double-clicking it.

This should open the desktop control panel. From there, the user can review settings and explicitly start the background services.

## What Still Needs To Reach A Real Installer Product

This project now has the desktop runtime shell, but a polished commercial installer still needs these next pieces:

### 1. Friendly Configuration Screen

Status: implemented in the desktop app.

Instead of editing `.env`, users can now fill fields like:

- Telegram API ID
- Telegram API hash
- session path or login flow
- source channel
- MT5 terminal path
- MT5 broker login
- lot size
- allowed symbols

That should save into a safe config file automatically.

### 2. First-Run Validation Wizard

The app should check:

- Telegram login works
- MT5 terminal path exists
- MT5 account is reachable
- the source channel can be read

### 3. Installer Wrapper

For a polished customer product, use one of these later:

- Inno Setup
- NSIS

That installer can:

- copy files into `Program Files` or a chosen folder
- create Start Menu shortcuts
- create desktop shortcuts
- optionally enable start-on-login

### 4. Auto-Update Strategy

Later, if you sell this product, you will probably want a controlled update process so users do not manually replace files.

## Recommended Productization Order

1. desktop launcher GUI
2. settings/config wizard
3. validation wizard
4. packaged EXE build
5. installer wrapper
6. start-on-login option
7. customer-friendly branding and icons

## Important Caution

The desktop shell removes the need for terminal commands, but the robot still depends on correct MT5 and Telegram credentials. So the zero-knowledge user experience must be built around safe configuration and clear validation, not just around packaging the Python files.
