"""Command Palette (Ctrl+Shift+P) - fuzzy search over all actions."""

import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass
from typing import Callable, List, Optional


@dataclass
class Command:
    title: str
    category: str
    shortcut: str
    action: Callable
    keywords: List[str] = None

    def __post_init__(self):
        if self.keywords is None:
            self.keywords = []
        self.keywords.extend(self.title.lower().split())


class CommandPalette:
    def __init__(self, app):
        self.app = app
        self.commands: List[Command] = []
        self.top = None
        self.listbox = None
        self.entry = None
        self.filtered = []
        self._build_commands()

    def _build_commands(self):
        a = self.app
        self.commands = [
            # File
            Command("New Tab", "File", "Ctrl+N", lambda: a.new_tab(), ["new", "tab", "file"]),
            Command("Open File...", "File", "Ctrl+O", lambda: a.open_file_dialog(), ["open", "file"]),
            Command("Save", "File", "Ctrl+S", lambda: a.save(), ["save"]),
            Command("Save As...", "File", "Ctrl+Shift+S", lambda: a.save_as(), ["save", "as"]),
            Command("Close Tab", "File", "Ctrl+W", lambda: a.close_tab(), ["close", "tab"]),
            # Edit
            Command("Undo", "Edit", "Ctrl+Z", lambda: a.edit_undo(), ["undo"]),
            Command("Redo", "Edit", "Ctrl+Y", lambda: a.edit_redo(), ["redo"]),
            Command("Cut", "Edit", "Ctrl+X", lambda: a._event("<<Cut>>"), ["cut"]),
            Command("Copy", "Edit", "Ctrl+C", lambda: a._event("<<Copy>>"), ["copy"]),
            Command("Paste", "Edit", "Ctrl+V", lambda: a._event("<<Paste>>"), ["paste"]),
            Command("Find...", "Edit", "Ctrl+F", lambda: a.show_find(False), ["find", "search"]),
            Command("Replace...", "Edit", "Ctrl+H", lambda: a.show_find(True), ["replace", "find"]),
            Command("Find Next", "Edit", "F3", lambda: a.find_next(), ["find", "next"]),
            Command("Select All", "Edit", "Ctrl+A", lambda: a.select_all(), ["select", "all"]),
            Command("Search in Files...", "Edit", "Ctrl+Shift+F", lambda: a.show_search(), ["search", "files", "grep"]),
            # View
            Command("Toggle Sidebar", "View", "Ctrl+B", lambda: a.toggle_sidebar(), ["sidebar", "toggle", "bookmarks"]),
            Command("Toggle Dark Mode", "View", "Ctrl+Shift+D", lambda: a.toggle_theme(), ["dark", "mode", "theme"]),
            Command("Toggle Word Wrap", "View", "", lambda: a.toggle_wrap(), ["wrap", "word"]),
            Command("Toggle Status Bar", "View", "", lambda: a.toggle_statusbar(), ["status", "bar"]),
            Command("Zoom In", "View", "Ctrl++", lambda: a.zoom(1), ["zoom", "in"]),
            Command("Zoom Out", "View", "Ctrl+-", lambda: a.zoom(-1), ["zoom", "out"]),
            Command("Reset Zoom", "View", "Ctrl+0", lambda: a.reset_zoom(), ["zoom", "reset"]),
            Command("Font...", "View", "", lambda: a.show_font_dialog(), ["font"]),
            Command("Settings...", "View", "", lambda: a.show_settings(), ["settings", "preferences"]),
            # Bookmarks
            Command("Bookmark Current File", "Bookmarks", "Ctrl+D", lambda: a.sidebar.add_current(), ["bookmark", "star", "pin"]),
            Command("Add to Reel", "Bookmarks", "", lambda: a.add_to_reel(), ["reel", "add", "bookmark"]),
            Command("Toggle List/Reel", "Bookmarks", "", lambda: a.sidebar.set_mode("reel" if a.sidebar.mode == "list" else "list"), ["list", "reel", "mode"]),
            Command("Add Group", "Bookmarks", "", lambda: a.sidebar.add_group(), ["group", "add"]),
            # Navigation
            Command("Next Tab", "Navigation", "Ctrl+Tab", lambda: a.cycle_tab(1), ["next", "tab"]),
            Command("Previous Tab", "Navigation", "Ctrl+Shift+Tab", lambda: a.cycle_tab(-1), ["prev", "previous", "tab"]),
            Command("Go to Tab 1", "Navigation", "Ctrl+1", lambda: a.select_nth(0), ["tab", "1"]),
            Command("Go to Tab 2", "Navigation", "Ctrl+2", lambda: a.select_nth(1), ["tab", "2"]),
            Command("Go to Tab 3", "Navigation", "Ctrl+3", lambda: a.select_nth(2), ["tab", "3"]),
            Command("Go to Tab 4", "Navigation", "Ctrl+4", lambda: a.select_nth(3), ["tab", "4"]),
            Command("Go to Tab 5", "Navigation", "Ctrl+5", lambda: a.select_nth(4), ["tab", "5"]),
            Command("Go to Tab 6", "Navigation", "Ctrl+6", lambda: a.select_nth(5), ["tab", "6"]),
            Command("Go to Tab 7", "Navigation", "Ctrl+7", lambda: a.select_nth(6), ["tab", "7"]),
            Command("Go to Tab 8", "Navigation", "Ctrl+8", lambda: a.select_nth(7), ["tab", "8"]),
            Command("Go to Tab 9", "Navigation", "Ctrl+9", lambda: a.select_nth(8), ["tab", "9"]),
            # Tools
            Command("Insert Date/Time", "Tools", "F5", lambda: a.insert_datetime(), ["date", "time", "insert"]),
            Command("New Window", "Tools", "", lambda: a._new_window(), ["window", "new"]),
            # Developer
            Command("Developer: Reload Theme", "Developer", "", lambda: a.toggle_theme() or a.toggle_theme(), ["reload", "theme"]),
        ]

    def show(self):
        if self.top and self.top.winfo_exists():
            self.top.lift()
            self.entry.focus_set()
            return

        c = self.app.colors
        self.top = tk.Toplevel(self.app.root)
        self.top.title("Command Palette")
        self.top.transient(self.app.root)
        self.top.resizable(False, False)
        self.top.configure(bg=c["app_bg"])
        self.top.geometry("600x400")
        self.top.protocol("WM_DELETE_WINDOW", self.close)

        # Center on parent
        self.top.update_idletasks()
        x = self.app.root.winfo_rootx() + (self.app.root.winfo_width() - 600) // 2
        y = self.app.root.winfo_rooty() + (self.app.root.winfo_height() - 400) // 2
        self.top.geometry(f"+{x}+{y}")

        # Search entry
        entry_frame = tk.Frame(self.top, bg=c["app_bg"])
        entry_frame.pack(fill="x", padx=16, pady=16)
        tk.Label(entry_frame, text="⌘", bg=c["app_bg"], fg=c["accent"], font=("Segoe UI", 14)).pack(side="left", padx=(0, 8))
        self.entry = tk.Entry(
            entry_frame,
            font=("Segoe UI", 12),
            bg=c["field_bg"],
            fg=c["fg"],
            insertbackground=c["fg"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=c["border"],
            highlightcolor=c["accent"],
        )
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<KeyRelease>", lambda e: self._filter())
        self.entry.bind("<Return>", lambda e: self._execute_selected())
        self.entry.bind("<Escape>", lambda e: self.close())
        self.entry.bind("<Down>", lambda e: self._move_selection(1))
        self.entry.bind("<Up>", lambda e: self._move_selection(-1))
        self.entry.focus_set()

        # Results list
        list_frame = tk.Frame(self.top, bg=c["app_bg"])
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        self.listbox = tk.Listbox(
            list_frame,
            font=("Segoe UI", 10),
            bg=c["field_bg"],
            fg=c["fg"],
            selectbackground=c["select_bg"],
            selectforeground=c["select_fg"],
            relief="flat",
            highlightthickness=0,
            activestyle="none",
            exportselection=False,
        )
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<Double-Button-1>", lambda e: self._execute_selected())
        self.listbox.bind("<Return>", lambda e: self._execute_selected())
        self.listbox.bind("<Escape>", lambda e: self.close())

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.listbox.configure(yscrollcommand=scrollbar.set)

        self._filter()

    def _filter(self):
        query = self.entry.get().lower().strip()
        self.listbox.delete(0, tk.END)
        self.filtered = []

        if not query:
            self.filtered = self.commands
        else:
            for cmd in self.commands:
                score = self._fuzzy_score(query, cmd.title.lower())
                if score > 0:
                    # Also check category, shortcut, keywords
                    if query in cmd.category.lower() or query in cmd.shortcut.lower():
                        score += 10
                    for kw in cmd.keywords:
                        if query in kw:
                            score += 5
                            break
                    self.filtered.append((score, cmd))

            self.filtered.sort(key=lambda x: -x[0])
            self.filtered = [cmd for _, cmd in self.filtered]

        for cmd in self.filtered:
            display = f"{cmd.title}"
            if cmd.shortcut:
                display += f"  \t{cmd.shortcut}"
            if cmd.category:
                display += f"  \t{cmd.category}"
            self.listbox.insert(tk.END, display)

        if self.filtered:
            self.listbox.selection_set(0)
            self.listbox.see(0)

    def _fuzzy_score(self, query: str, target: str) -> int:
        """Simple fuzzy match score."""
        if query == target:
            return 100
        if target.startswith(query):
            return 90
        if query in target:
            return 80
        # Character sequence match
        ti = 0
        for c in query:
            ti = target.find(c, ti)
            if ti == -1:
                return 0
            ti += 1
        return 50

    def _move_selection(self, delta: int):
        if not self.filtered:
            return
        cur = self.listbox.curselection()
        if cur:
            idx = cur[0] + delta
        else:
            idx = 0 if delta > 0 else len(self.filtered) - 1
        idx = max(0, min(idx, len(self.filtered) - 1))
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(idx)
        self.listbox.see(idx)

    def _execute_selected(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        cmd = self.filtered[sel[0]]
        self.close()
        try:
            cmd.action()
        except Exception as e:
            print(f"Command error: {e}")

    def close(self):
        if self.top:
            try:
                self.top.destroy()
            except tk.TclError:
                pass
            self.top = None
            self.entry = None
            self.listbox = None