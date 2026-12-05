# HASS Companion

A small Windows desktop companion for [Home Assistant](https://www.home-assistant.io/), built with PySide6.

> **Proof of concept.** This is the Windows port, on the `windows` branch. It is a port of the KDE Plasma / Wayland version on `main`, which is the version that has been tested. This one has not been run on a real Windows machine yet.

It is a cut-down take on [HASS.Agent](https://github.com/LAB02-Research/HASS.Agent), a Windows client for Home Assistant. HASS.Agent was the inspiration for the feature set; this project is not affiliated with it.

## Purpose

- Open your Home Assistant dashboard as a panel that appears under the tray icon, centred on the icon, and stays out of the way.
- Control entities from anywhere on the desktop with global keyboard shortcuts, including while a game or browser has focus.

## Features

- **Tray panel.** Left-click the tray icon to show or hide the Home Assistant panel. The panel appears just inside the taskbar, centred on the icon. The taskbar can be on any screen edge: set its edge and thickness in Settings.
- **Tray menu.** Right-click for: Open Home Assistant, Restore Default Size, Shortcuts and settings, and Quit.
- **Resizable panel.** Drag an edge to resize; the size is remembered. The tray panel cannot be resized from the taskbar's side, and a shortcut panel cannot be resized from the sides it is anchored to. Settings can also set the size exactly, restore the default size (900 × 650 px), or turn mouse resizing off.
- **Persistent login.** The web session is kept between restarts.
- **Global shortcuts.** Bind a key combination to an action on an entity. Shortcuts are registered with Windows (`RegisterHotKey`), so they work while any other application has focus. `Ctrl+Alt+Del` and `Win+L` are reserved by Windows and cannot be used.
- **Redirects and plain http.** A redirect from Home Assistant is refused by default, because it would send your access token to wherever the redirect points. Settings has a checkbox to follow redirects (off by default, with a warning). Entering an `http://` address that is not on a private network warns you, because the token would travel unencrypted.
- **Shortcut settings.** Choose a category, entity, and action, then press the key combination. The list of entities loads automatically when Settings opens. Categories are listed alphabetically.
- **Duplicate keys.** Settings warns before you add a key combination that another program already uses, and asks whether to add it anyway. A key used by another HASS Companion shortcut is refused. Disabled panel shortcuts are not checked. Windows does not say which program owns a key.
- **Supported categories and actions:**

  | Category | Actions |
  |---|---|
  | Lights, Switches, Input booleans, Fans, Climate | Toggle, Turn on, Turn off |
  | Scripts | Run |
  | Scenes | Activate |
  | Automations | Trigger, Toggle, Turn on, Turn off |
  | Buttons, Input buttons | Press |

- **First run.** The app asks for your Home Assistant address. You can change it later in Settings.
- **Panel shortcut.** Bind a key combination to show or hide the panel at one of nine screen positions (corners, edges and centre), chosen on a 3×3 picker in Settings.
- **Behaviour (optional).** Stop the panel process after it is hidden, with a delay (default 5 s, 0 = immediately). This frees about 150 MB while hidden, and reopening takes a few seconds. Close the panel on an outside click, separately for panels opened from the tray icon and from a shortcut. All of these are off by default.
- **Browser memory limit.** The Home Assistant page can use a lot of memory because the browser delays cleaning up. This Settings option caps how much memory the page's scripts may use, so the browser cleans up earlier and the panel uses less memory while open. It is on by default at 512 MB, and the value is adjustable, because the right limit depends on your dashboards: too low a limit makes the page use much more CPU or run out of memory. If the page runs out of memory, the panel reloads it, at most three times a minute. It takes effect when the panel next starts. Flags you set yourself in the `QTWEBENGINE_CHROMIUM_FLAGS` environment variable are kept, and a `--js-flags` there takes priority.
- **Icon.** The tray and window icon are your own instance's Home Assistant favicon, fetched at runtime and cached in `%LOCALAPPDATA%\hass-companion`. The Home Assistant logo is not part of this repository.

## Requirements

- Windows 11 with Python 3.10 or newer (`winget install Python.Python.3.12`). **Not yet tested on real hardware.**
- The Visual C++ runtime, which Qt needs (`winget install Microsoft.VCRedist.2015+.x64`). Most PCs have it already.
- PySide6 from pip (includes Qt and QtWebEngine) and `truststore`, which makes HTTPS checks use the Windows certificate store. `install.cmd` installs both.
- A Home Assistant instance. For normal use, signing in to Home Assistant in the panel is enough.
- A long-lived access token is **only needed for shortcuts**: the Settings window uses it to list your entities and to run actions. Create one in your Home Assistant profile under Security → Long-lived access tokens. The app does not need it to show the dashboard.

## Install and run

Run this from the repository folder. It finds Python, checks for the Visual C++ runtime, creates the Python environment, installs the dependencies and adds a Start Menu entry:

```bat
install.cmd
```

Then start **HASS Companion** from the Start menu, or run `hass-companion.cmd` (no console window). Use `hass-companion-debug.cmd` to see the app's output in a console. The app lives in the tray; the icon may be hidden behind the `^` arrow until you drag it onto the taskbar.

To move it to another PC without internet, copy the repository folder and run `install.cmd` there when online. The environment is created on the target machine, so do not copy `.venv` between PCs.

## Uninstall

1. Turn off "Start HASS Companion when I log in" in Settings, then quit the app from the tray menu.
2. Delete the repository folder and the Start Menu shortcut `HASS Companion` (in `%APPDATA%\Microsoft\Windows\Start Menu\Programs`).
3. Remove the saved token, if you kept it in Credential Manager: `cmdkey /delete:HASSCompanion/HomeAssistantToken`.
4. Optional leftovers: `%APPDATA%\hass-companion` (settings), `%LOCALAPPDATA%\hass-companion` (cache and log), `%LOCALAPPDATA%\HASS Companion` (browser login data), and the registry key `HKEY_CURRENT_USER\Software\HASS Companion` (window size).

## Troubleshooting

For troubleshooting, turn on **Write a debug log file** in Settings → Behaviour. The app then writes its output to `%LOCALAPPDATA%\hass-companion\app.log`, including every shortcut press it receives. The option is off by default, and with it off the app writes no log file. The log stays on your machine and is never sent anywhere. Turn it on, reproduce the problem, then check the log.

## Configuration and security

Settings and shortcut bindings are stored in `%APPDATA%\hass-companion\config.json`, in your user profile. The file is outside the repository and is never committed.

The Home Assistant access token is stored in **Windows Credential Manager** by default for new setups. You can choose "Config file" instead in Settings → Home Assistant → Token stored in. In that case the token is in plain text in the config file, and any program running as your user can read it.

The Home Assistant login cookies for the panel are kept by the web engine in `%LOCALAPPDATA%\HASS Companion`. They are not encrypted.

## How it is built

The tray process (`src/main.py`) owns the tray icon, the menu, Settings, the shortcuts and the config. The Home Assistant panel runs in a separate process (`src/panel.py`), started on the first click or shortcut. The two talk over stdin and stdout.

## Project status

This is a personal prototype. It is not packaged or tested beyond the author's own setup.

## AI-generated code disclaimer

This project was written with AI assistance (Claude Code). The author is lazy and has not reviewed all of the code. Read it before relying on it, especially the ctypes parts (hotkeys and Credential Manager) and the handling of the access token. Use at your own risk.

## License

Copyright (C) 2026 Shainure.

HASS Companion is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. See [LICENSE](LICENSE).

It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.
