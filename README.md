<div align="center">

<img src="assets/banner.gif" alt="Slate — animated banner" width="100%">

**A Notepad-style text editor with one big addition: a bookmark shelf for your important files.**

All your tabs behave like normal Notepad tabs — star the ones that matter and they appear
in the shelf, in **List** or **Reel** mode, organized into groups. Every bookmark
remembers the exact cursor position inside the file.

[![Download](https://img.shields.io/badge/Download-Slate.exe_v0.3.0-2ea44f?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/Night1740/slate/releases/tag/v0.3.0)
[![Python](https://img.shields.io/badge/Python-3%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![Tkinter](https://img.shields.io/badge/GUI-Tkinter-0e7490?style=for-the-badge&logoColor=white)](#-quick-start)
[![Windows](https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![Local](https://img.shields.io/badge/100%25_Local-No_cloud-111827?style=for-the-badge&logoColor=white)](#)

</div>

---

## ✨ Features

| 📑 Familiar Notepad | 🔖 The Bookmark Shelf | 🔎 Search in Files |
| --- | --- | --- |
| Multiple tabs with close buttons, unsaved-change dot, and `Ctrl+1`–`Ctrl+9` quick switching. Open / Save / Save As, UTF-8 / UTF-8-BOM / CP1252 detection, CRLF vs LF. Undo/redo, find & replace (match case, whole word, regex, wrap, live highlight, dry-run Replace All), font picker, zoom, word wrap, live status bar. | `Ctrl+D` bookmarks the current file. **List** and **Reel** views, groups (Work / Personal / Today by default) you can add, rename, recolor, delete, and move between. **Deep bookmarks** restore the exact line/column. Bookmarked untitled scratch tabs survive being closed. | `Ctrl+Shift+F` switches the sidebar to search. Scope: **Open files** (instant) or **Folder** (skips binaries, `.git`, `node_modules`; caps 2 MB/file, 500 results), with optional match-case. Click a result to open that file at that line. |

| 🎨 Windows 11 Fluent UI | 💾 Session Restore | ⚙️ Motion & Settings |
| --- | --- | --- |
| Win11 Notepad-style layout — tab strip plus a slim command bar, no classic menu bar. Fluent light/dark themes recolor every surface, dialog, and scrollbar; slim overlay scrollbars, line-number gutter, active-line highlight. | Reopens all tabs, unsaved text, and cursor positions after a restart or crash — and remembers your sidebar view and search folder/scope too. | Smooth caret with configurable blinking (`smooth`, `blink`, `phase`, `expand`, `solid`), animated scrolling, soft fade-ins for tabs/bookmarks/reel cards. **View → Settings…** exposes a `UI Motion` master switch and speed slider. |

---

## 🔑 How it works

```mermaid
flowchart LR
    A["Open files"] --> B["Edit in tabs<br/>Notepad-style"]
    B -->|"Ctrl+D"| C["Bookmark shelf<br/>List or Reel, in groups"]
    C --> D["Click a bookmark<br/>exact line & column restored"]
    B -->|"Ctrl+Shift+F"| E["Search in Files<br/>open files or a folder"]
    E --> F["Open result<br/>at that line"]
```

---

## 🚀 Quick start

### Download (Windows desktop app)

Grab **`Slate.exe`** from the [latest release (v0.3.0)](https://github.com/Night1740/slate/releases/tag/v0.3.0) —
no Python needed, just double-click it. It opens maximized, full-screen.
(The [v0.1.0 release](https://github.com/Night1740/slate/releases/tag/v0.1.0) remains the preserved pre-Phase-1 baseline.)

### Run from source

```powershell
git clone https://github.com/Night1740/slate.git
cd slate
.\run_slate.bat
```

or directly:

```powershell
python slate.py
```

> Requires Python 3 with Tkinter (included with standard Windows Python installs).

<details>
<summary><b>Rebuild the desktop exe yourself</b> (PyInstaller)</summary>

```powershell
pip install pyinstaller
.\build_exe.bat   # output: dist\Slate.exe
```

</details>

---

## ⌨️ Shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+N` / `Ctrl+T` | New tab |
| `Ctrl+O` | Open file(s) |
| `Ctrl+S` | Save |
| `Ctrl+Shift+S` | Save As |
| `Ctrl+W` | Close tab |
| `Ctrl+Tab` / `Ctrl+Shift+Tab` | Next / previous tab |
| `Ctrl+1` … `Ctrl+9` | Jump to tab N |
| `Ctrl+F` / `Ctrl+H` | Find / Replace |
| `F3` | Find next |
| `F5` | Insert time and date |
| `Ctrl+D` | Bookmark current file |
| `Ctrl+B` | Toggle bookmark sidebar |
| `Ctrl+Shift+F` | Search in Files (sidebar) |
| `Ctrl+Backspace` | Delete previous word |
| `Ctrl+Shift+D` | Toggle dark mode |
| `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Zoom in / out / reset |
| `Ctrl+Mouse Wheel` | Zoom |

---

## 🗂️ Project layout

```
slate/
├── slate.py                Launcher
├── slate_app/              App package (app, editor, bookmarks, search,
│                           state, theme, caret, widgets, ...)
├── run_slate.bat           Run from source
├── build_exe.bat           Build dist\Slate.exe
├── Slate.spec              PyInstaller spec
└── README.md
```

Settings, bookmarks, and session data live in:

```
%APPDATA%\Slate\state.json
```

Delete that file to reset Slate to a blank state.

---

## 📝 Notes & limitations

- Slate is a separate app — the built-in signed Windows Notepad cannot be modified.
- Spell-check is not included yet (Tkinter has no built-in spell checker).
- “All features of Windows Notepad” means the practical everyday set above; things
  like Notepad's cloud integration are not replicated.

---

<div align="center">

**Slate** · Notepad tabs · A bookmark shelf that remembers your cursor · 100% local

</div>
