# Slate

A Notepad-style text editor for Windows with one big addition: a **bookmark shelf** on the right for your important files.

All your tabs stay open and behave like normal Notepad tabs. Star the ones that matter and they appear in the shelf, in **List** or **Reel** mode, organized into groups. Each bookmark remembers the exact cursor position inside the file.

## Download (Windows desktop app)

Grab `Slate.exe` from the [latest release (v0.3.0)](https://github.com/Night1740/slate/releases/tag/v0.3.0) — no Python needed, just double-click it. It opens maximized, full-screen. (The [v0.1.0 release](https://github.com/Night1740/slate/releases/tag/v0.1.0) remains the preserved pre-Phase-1 baseline.)

## Run from source

Double-click `run_slate.bat`, or:

```powershell
cd C:\Users\91958\projects\slate
python slate.py
```

Python 3 with Tkinter is required (already available on this machine).

To rebuild the desktop exe yourself: `pip install pyinstaller`, then run `build_exe.bat` (output: `dist\Slate.exe`).

## What's included

### Familiar Notepad features
- Multiple tabs with close buttons, unsaved-change dot, and `Ctrl+1`–`Ctrl+9` quick switching
- Open / Save / Save As, UTF-8 / UTF-8-BOM / CP1252 detection, CRLF vs LF line endings
- Undo / redo, cut / copy / paste, select all, time & date
- Find and Replace with match case, whole word, regex, wrap-around, live highlighting, dry-run before Replace All
- Font picker, zoom, word wrap, status bar with line/column, word count, character count
- VS Code-style light and dark themes
- Session restore: reopen all tabs, unsaved text, and cursor positions after a restart or crash

### The Slate addition
- `Ctrl+D` bookmarks the current file (or removes the bookmark if it's already pinned)
- Right sidebar with **List** and **Reel** views (`List/Reel` button)
- Groups: Work, Personal, Today by default — add, rename, recolor, delete, and move bookmarks between them
- Deep bookmarks: clicking a bookmark jumps to the file and restores the exact line/column where you left off
- Reel mode: flip through bookmarked files one card at a time with arrows or the mouse wheel
- Bookmarked untitled scratch tabs survive being closed — the shelf keeps their content

### Phase 1 additions

- **Time Machine Undo** (`Ctrl+Alt+Z`) — every burst of typing is snapshotted (last hour, up to 200 points per tab). Scrub the slider, preview any point, and restore it; your cursor position comes back too.
- **Typewriter Focus Mode** (`Ctrl+Shift+T`, or View menu) — the current line stays centered while you type and everything else dims.
- **Live Tail** (View menu) — follow a saved log file as it grows: new lines append live and stick to the bottom; it pauses while you have unsaved edits.
- **Finished live stats** — the status bar now shows lines and reading time (~200 wpm) alongside words/chars, plus selection-only stats whenever text is selected.
- **Live typing speed** — the status bar also shows your current typing speed in wpm (momentary, updated on every keystroke) plus your session average, Monkeytype-style. Paste doesn't count. Toggle it in View → Show Typing Speed.
- **Crash-proof sessions, finished** — session restore now also remembers your scroll position, and state is saved every 5 seconds.
- **Opens maximized** — Slate launches full-screen (maximized window) instead of a small floating window; un-maximize anytime with the usual window button.

### Windows 11 Fluent-inspired UI and motion

- Windows 11 Notepad-style layout: tab strip on top, then a slim command bar (File/Edit/Format/View/Bookmarks/Help dropdowns on the left, quick actions on the right) — no classic OS menu bar
- Fluent light/dark palettes with consistent theme switching (every surface, dialog, and scrollbar recolors), rounded buttons with subtle borders, line-number gutter blending into the page, active-line highlight, and a neutral status bar
- Slim overlay-style scrollbars: transparent track, pill thumb that widens on hover — in the editor and in sidebar lists
- Smooth caret with animated movement and configurable blinking style
- Animated editor scrolling and animated bookmark-list scrolling
- Soft fade-in motion for new tabs, bookmark rows, and reel cards
- **View → Settings…** (or the ⚙ button in the command bar) exposes:
  - `Editor: Cursor Smooth Caret Animation`
  - `Editor: Cursor Blinking` — `smooth`, `blink`, `phase`, `expand`, `solid`
  - `Editor: Smooth Scrolling`
  - `Workbench › List: Smooth Scrolling`
  - `UI Motion` master switch and animation-speed slider

## Shortcuts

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
| `Ctrl+Shift+T` | Toggle Typewriter Focus Mode |
| `Ctrl+Alt+Z` | Time Machine Undo (snapshot history) |
| `Ctrl+Shift+D` | Toggle dark mode |
| `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Zoom in / out / reset |
| `Ctrl+Mouse Wheel` | Zoom |

## Where things are stored

Settings, bookmarks, and session data live in:

```
%APPDATA%\Slate\state.json
```

Delete that file to reset Slate to a blank state.

## Notes / limitations

- This is a separate app; the built-in signed Windows Notepad cannot be modified.
- Spell-check is not included yet (Tkinter has no built-in spell checker).
- "All features of Windows Notepad" is interpreted as the practical everyday set above; things like Notepad's cloud integration are not replicated.
