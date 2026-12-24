# LOYA NG on macOS

LOYA NG runs on macOS 11 (Big Sur) or newer, on Intel and Apple silicon Macs. The window is pywebview's Cocoa backend, which uses macOS's built-in WebKit (WKWebView); no GTK, WebView2 or browser download is involved.

## Requirements

- Python **3.10 or newer**. The Python that ships with the Xcode command line tools (`/usr/bin/python3`) is 3.9 on many macOS versions and is too old. Install one from [python.org](https://www.python.org/downloads/macos/) or with Homebrew:
  ```bash
  brew install python@3.12
  ```
- Everything else (pywebview with pyobjc, cryptography, sqlcipher3, argon2-cffi and the rest of [`Requirements.json`](../Requirements.json)) is installed into a private virtual environment by `RunLOYA.py` on the first start.

## Run from a checkout

```bash
git clone https://github.com/emaldos/LOYA.git
cd LOYA
python3 RunLOYA.py
```

The launcher creates `.venv_linux` next to `RunLOYA.py` (it is the POSIX environment on both Linux and macOS), installs the packages without the Linux-only `gtk` extra, checks that the Cocoa WebKit backend imports, and opens the app. `python3 RunLOYA.py --install-cli` adds the `loya` / `LOYA` terminal commands, as on Linux.

## LOYA NG.app

```bash
python3 tools/build_macos_app.py            # dist/LOYA NG.app and dist/LOYA-NG_X.Y.Z_macos.dmg
python3 tools/build_macos_app.py --no-dmg   # only the .app
```

The build runs entirely on the Mac with Apple's own tools (`sips`, `iconutil`, `codesign`, `hdiutil`). Open the `.dmg` and drag **LOYA NG** to Applications.

How the app works (the same model as the Kali `.deb`):

| Part | Location |
|---|---|
| Program copy shipped in the app (read-only) | `LOYA NG.app/Contents/Resources/loya` |
| Your copy of the program, the database, notes, logs and backups | `~/Library/Application Support/LOYA NG` |
| Launcher output | `~/Library/Application Support/LOYA NG/Logs/launcher_console.log` |

On the first start, and after you replace the app with a newer version, `Install/macos/loya_ng_launcher.py` copies the program files from the app into Application Support (your `Data`, `Logs` and `Backups` are never touched) and starts `RunLOYA.py` there. The first start takes a few minutes while the packages install; a notification says so.

The app looks for Python in Homebrew (`/opt/homebrew`, `/usr/local`) and python.org (`/Library/Frameworks/Python.framework`) locations. Set `LOYA_PYTHON=/path/to/python3` to choose one.

### Gatekeeper

The app is ad-hoc signed, not signed with an Apple Developer ID or notarized. A copy built on your own Mac opens normally. A copy downloaded from elsewhere is quarantined by macOS; open it the first time with right-click > **Open**, or clear the flag:

```bash
xattr -dr com.apple.quarantine "/Applications/LOYA NG.app"
```

### Privacy of the build

The app and the `.dmg` carry nothing about the Mac that built them: the bundle is ad-hoc signed (no certificate or identity), extended attributes are cleared, files are copied as data only, no `.DS_Store` is written, and local leftovers such as virtual environments are left out.

## What differs from Linux

| Feature | macOS |
|---|---|
| Desktop notifications | `osascript` (Notification Center); the text is passed as arguments, never as script |
| Open a file or folder | `open` |
| GTK-only tweaks (damage tracking, overwrite confirmation, SIGTERM through GLib) | not needed; the native Cocoa dialogs already confirm overwrites |
| Process check for the running instance | `ps` instead of `/proc` |
| Network interfaces for Team chat | address lookup fallback (no `ip` command on macOS) |

## Uninstall

Drag `LOYA NG.app` to the Trash. Your data stays in `~/Library/Application Support/LOYA NG` until you remove that folder yourself.
