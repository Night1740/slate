"""Slate main application."""

import os
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from .bookmarks import BookmarkSidebar
from .dialogs import FindReplaceDialog, FontDialog, SettingsDialog
from .editor import EditorTab, fix_surrogate_pairs
from .search import SearchPanel
from .command_palette import CommandPalette
from .file_explorer import FileExplorer
from .state import load_state, save_state
from .timemachine import TimeMachineDialog
from .theme import apply_theme
from .widgets import PopupMenu, RoundedButton, cancel_all_widget_animations

FILE_TYPES = [
    ("Text documents", "*.txt"),
    ("All files", "*.*"),
]


class SlateApp:
    def __init__(self, root):
        self.root = root
        self.style = ttk.Style()
        self.state = load_state()
        self.colors = apply_theme(root, self.style, self.state["theme"])

        self.root.title("Slate")
        self.root.geometry("1280x800")
        self.root.minsize(760, 420)
        self.root.after_idle(self._maximize_on_open)

        self.tabs = []
        self.active_tab = None
        self.find_dialog = None
        self.tm_dialog = None
        self.font_dialog = None
        self.settings_dialog = None
        self.command_palette = None
        self.sidebar_visible = bool(self.state.get("show_sidebar", True))
        self.explorer_visible = bool(self.state.get("show_explorer", True))

        self.wrap_var = tk.BooleanVar(value=bool(self.state["word_wrap"]))
        self.status_var = tk.BooleanVar(value=bool(self.state["show_statusbar"]))
        self.sidebar_var = tk.BooleanVar(value=self.sidebar_visible)
        self.explorer_var = tk.BooleanVar(value=self.explorer_visible)
        self.auto_save_var = tk.BooleanVar(value=bool(self.state.get("auto_save", True)))
        self.theme_var = tk.BooleanVar(value=self.state["theme"] == "dark")
        self.typewriter_var = tk.BooleanVar(
            value=bool(self.state.get("typewriter_mode", False))
        )
        self.live_tail_var = tk.BooleanVar(value=False)
        self.typing_speed_var = tk.BooleanVar(
            value=bool(self.state.get("show_typing_speed", True))
        )

        self._build_ui()
        self._restore_session()
        self._bind_keys()
        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)
        self._schedule_save()

    # ------------------------------------------------------------------ UI
    def _maximize_on_open(self):
        try:
            self.root.state("zoomed")
        except tk.TclError:
            pass

    def _build_ui(self):
        # Pack the status bar before the paned window so it always reserves
        # its strip, even in short windows where the paned pane's requested
        # height would otherwise squeeze it off-screen.
        self.statusbar = ttk.Frame(self.root, style="Status.TFrame")
        if self.state.get("show_statusbar", True):
            self.statusbar.pack(fill="x", side="bottom")
        self.status_left = ttk.Label(self.statusbar, style="Status.TLabel")
        self.status_left.pack(side="left")
        self.status_mid = ttk.Label(self.statusbar, style="Status.TLabel")
        self.status_mid.pack(side="left")
        self.status_right = ttk.Label(self.statusbar, style="Status.TLabel")
        self.status_right.pack(side="right")

        # Grid container with three panes: Explorer | Editor | Sidebar
        self.paned = tk.Frame(self.root, bg=self.colors["app_bg"])
        self.paned.pack(fill="both", expand=True)
        self.paned.columnconfigure(2, weight=1)  # editor expands
        self.paned.columnconfigure(4, minsize=0)  # sidebar
        self.paned.rowconfigure(0, weight=1)

        # ---- LEFT: File Explorer ----
        self.explorer_host = tk.Frame(self.paned, bg=self.colors["sidebar_bg"])
        self.explorer_host.pack_propagate(False)
        self.explorer = FileExplorer(self, self.explorer_host)
        self.explorer_visible = bool(self.state.get("show_explorer", True))

        self.explorer_divider = tk.Frame(
            self.paned, bg=self.colors["border"], width=6,
            cursor="sb_h_double_arrow",
        )
        self.explorer_divider.bind("<ButtonPress-1>", self._divider_press)
        self.explorer_divider.bind("<B1-Motion>", self._on_explorer_divider_drag)
        self.explorer_divider.bind("<ButtonRelease-1>", self._divider_release)

        # ---- MIDDLE: Editor ----
        left = ttk.Frame(self.paned)
        self.tabbar = tk.Frame(left, bg=self.colors["panel_bg"], height=40)
        self.tabbar.pack(fill="x", side="top")
        self.tabbar.pack_propagate(False)
        # Dynamic (Chrome-like) tab widths: rebuild when the strip resizes.
        self._tabbar_last_w = 0
        self._tabbar_refresh_after = None
        self.tabbar.bind("<Configure>", self._on_tabbar_resize)
        self.tab_border = tk.Frame(left, bg=self.colors["border"], height=1)
        self.tab_border.pack(fill="x", side="top")
        # Windows 11 Notepad-style command bar under the tab strip:
        # dropdown menus on the left, quick actions on the right.
        self.commandbar = tk.Frame(left, bg=self.colors["panel_bg"], height=38)
        self.commandbar.pack(fill="x", side="top")
        self.commandbar.pack_propagate(False)
        self.command_border = tk.Frame(left, bg=self.colors["border"], height=1)
        self.command_border.pack(fill="x", side="top")
        self.editor_area = ttk.Frame(left)
        self.editor_area.pack(fill="both", expand=True)
        self._build_nav_actions()

        # ---- RIGHT: Sidebar (Bookmarks/Search) ----
        self.sidebar_host = tk.Frame(self.paned, bg=self.colors["sidebar_bg"])
        # No width propagation: the grid column's minsize (set by dragging
        # the divider) must be free to shrink below the sidebar's own
        # requested width, otherwise the column can never get narrower.
        self.sidebar_host.pack_propagate(False)
        self._build_sidebar_switcher()

        self.sidebar = BookmarkSidebar(self, self.sidebar_host)
        self.search = SearchPanel(self, self.sidebar_host)
        self.sidebar_view = self.state.get("sidebar_view", "bookmarks")
        self._sync_sidebar_view()

        self.sidebar_divider = tk.Frame(
            self.paned, bg=self.colors["border"], width=6,
            cursor="sb_h_double_arrow",
        )
        self.sidebar_divider.bind("<ButtonPress-1>", self._divider_press)
        self.sidebar_divider.bind("<B1-Motion>", self._on_divider_drag)
        self.sidebar_divider.bind("<ButtonRelease-1>", self._divider_release)

        # Fixed columns: 0 explorer | 1 divider | 2 editor | 3 divider | 4 sidebar.
        # (Assigning columns dynamically at build time broke toggling later:
        # widgets landed in overlapping cells.)
        left.grid(row=0, column=2, sticky="nsew")
        if self.explorer_visible:
            self.paned.columnconfigure(
                0, minsize=int(self.state.get("explorer_width", 280))
            )
            self.explorer_host.grid(row=0, column=0, sticky="nsew")
            self.explorer_divider.grid(row=0, column=1, sticky="ns")
        if self.sidebar_visible:
            self.paned.columnconfigure(
                4, minsize=int(self.state.get("sidebar_width", 300))
            )
            self.sidebar_divider.grid(row=0, column=3, sticky="ns")
            self.sidebar_host.grid(row=0, column=4, sticky="nsew")

        self.refresh_tabbar()
        self.update_statusbar()

    def make_button(
        self,
        parent,
        text,
        command=None,
        kind="normal",
        width=None,
        height=26,
        radius=6,
        font_size=9,
        selected=False,
        parent_bg=None,
        padx=12,
    ):
        return RoundedButton(
            parent,
            text=text,
            command=command,
            colors=self.colors,
            kind=kind,
            width=width,
            height=height,
            radius=radius,
            font_size=font_size,
            selected=selected,
            animate=bool(self.state.get("ui_motion", True)),
            parent_bg=parent_bg or self.colors["app_bg"],
            padx=padx,
        )

    def _build_command_menus(self):
        """Rebuild the dropdown menu buttons in the command bar."""
        for child in list(self.menu_actions.winfo_children()):
            child.destroy()
        self.menu_buttons = {}
        for label, kind in (
            ("File", "file"),
            ("Edit", "edit"),
            ("Format", "format"),
            ("View", "view"),
            ("Bookmarks", "bookmarks"),
            ("Help", "help"),
        ):
            btn = self.make_button(
                self.menu_actions, label, kind="ghost", height=28, radius=6,
                parent_bg=self.colors["panel_bg"],
            )
            btn.command = lambda k=kind, b=btn: self._show_menu(k, b)
            btn.pack(side="left", padx=(0, 2))
            self.menu_buttons[kind] = btn

    def _show_menu(self, kind, anchor):
        # Swallow the ButtonRelease half of an outside click that just
        # closed this anchor's popup, so it doesn't instantly reopen.
        if getattr(self, "_suppress_menu_anchor", None) is anchor:
            self._suppress_menu_anchor = None
            return
        items = self._menu_items(kind)
        if not items:
            return
        self._popup = PopupMenu(
            anchor,
            anchor.winfo_rootx(),
            anchor.winfo_rooty() + anchor.winfo_height() + 2,
            items,
            self.colors,
            animate=bool(self.state.get("ui_motion", True)),
            anchor=anchor,
            on_close=lambda reason="", a=anchor: self._on_popup_closed(reason, a),
        )

    def _on_popup_closed(self, reason, anchor):
        self._suppress_menu_anchor = anchor if reason == "outside" else None

    def _menu_items(self, kind):
        def check(label, shortcut, var, command, preset=False):
            checked = bool(var.get())

            def run(v=var, c=command, p=preset, was=checked):
                if p:
                    v.set(not was)
                c()

            return ("check", label, shortcut, checked, run)

        cmd = lambda label, shortcut, func: ("command", label, shortcut, func)  # noqa: E731
        sep = ("separator",)

        if kind == "file":
            return [
                cmd("New", "Ctrl+N", self.new_tab),
                cmd("New Window", "", self._new_window),
                cmd("Open...", "Ctrl+O", self.open_file_dialog),
                sep,
                cmd("Save", "Ctrl+S", self.save),
                cmd("Save As...", "Ctrl+Shift+S", self.save_as),
                sep,
                cmd("Close tab", "Ctrl+W", self.close_tab),
                cmd("Exit", "", self.on_exit),
            ]
        if kind == "edit":
            return [
                cmd("Undo", "Ctrl+Z", self.edit_undo),
                cmd("Redo", "Ctrl+Y", self.edit_redo),
                cmd("Time Machine Undo...", "Ctrl+Alt+Z", self.show_time_machine),
                sep,
                cmd("Cut", "Ctrl+X", lambda: self._event("<<Cut>>")),
                cmd("Copy", "Ctrl+C", lambda: self._event("<<Copy>>")),
                cmd("Paste", "Ctrl+V", lambda: self._event("<<Paste>>")),
                cmd("Delete", "", self.edit_delete),
                sep,
                cmd("Find...", "Ctrl+F", lambda: self.show_find(False)),
                cmd("Find Next", "F3", self.find_next),
                cmd("Replace...", "Ctrl+H", lambda: self.show_find(True)),
                cmd("Search in Files...", "Ctrl+Shift+F", self.show_search),
                sep,
                cmd("Select All", "Ctrl+A", self.select_all),
                cmd("Time/Date", "F5", self.insert_datetime),
            ]
        if kind == "format":
            return [
                check("Word Wrap", "", self.wrap_var, self.toggle_wrap, preset=True),
                sep,
                cmd("Font...", "", self.show_font_dialog),
                cmd("Zoom In", "Ctrl++", lambda: self.zoom(1)),
                cmd("Zoom Out", "Ctrl+-", lambda: self.zoom(-1)),
                cmd("Reset Zoom", "Ctrl+0", self.reset_zoom),
                sep,
                (
                    "cascade",
                    "Line Endings",
                    "",
                    [
                        cmd("Windows (CRLF)", "", lambda: self.set_line_ending("crlf")),
                        cmd("Unix (LF)", "", lambda: self.set_line_ending("lf")),
                    ],
                ),
            ]
        if kind == "view":
            return [
                check("Status Bar", "", self.status_var, self.toggle_statusbar, preset=True),
                check("Bookmark Sidebar", "Ctrl+B", self.sidebar_var, self.toggle_sidebar),
                check("File Explorer", "Ctrl+Shift+E", self.explorer_var, self.toggle_explorer, preset=True),
                check("Typewriter Focus Mode", "Ctrl+Shift+T", self.typewriter_var, self.toggle_typewriter),
                check("Live Tail (follow this file)", "", self.live_tail_var, self.toggle_live_tail),
                check("Show Typing Speed", "", self.typing_speed_var, self.toggle_typing_speed, preset=True),
                sep,
                check("Dark Mode", "Ctrl+Shift+D", self.theme_var, self.toggle_theme),
                sep,
                check("Auto Save", "", self.auto_save_var, self.toggle_auto_save, preset=True),
                sep,
                cmd("Command Palette...", "Ctrl+Shift+P", self.show_command_palette),
                cmd("Settings...", "", self.show_settings),
            ]
        if kind == "bookmarks":
            return [
                cmd("Bookmark current file", "Ctrl+D", lambda: self.sidebar.add_current()),
                cmd("Add to Reel", "", self.add_to_reel),
                cmd("Toggle List / Reel", "", self.toggle_bookmark_mode),
                cmd("Add group", "", lambda: self.sidebar.add_group()),
            ]
        if kind == "help":
            return [cmd("About Slate", "", self.show_about)]
        return []
    def _build_sidebar_switcher(self):
        """Small Bookmarks / Search switcher at the top of the sidebar."""
        bar = tk.Frame(self.sidebar_host, bg=self.colors["sidebar_bg"], height=32)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)
        self.view_switcher = bar
        self.view_buttons = {}
        for text, view in (("Bookmarks", "bookmarks"), ("Search", "search")):
            btn = self.make_button(
                bar,
                text,
                command=lambda v=view: self.set_sidebar_view(v),
                kind="ghost",
                height=28,
                parent_bg=self.colors["sidebar_bg"],
            )
            btn.pack(side="left", padx=(6, 2))
            self.view_buttons[view] = btn

    def set_sidebar_view(self, view):
        self.sidebar_view = view
        self.state["sidebar_view"] = view
        self._sync_sidebar_view()
        self.request_state_save()

    def _sync_sidebar_view(self):
        for key, btn in self.view_buttons.items():
            btn.set_selected(key == self.sidebar_view)
        if self.sidebar_view == "search":
            self.sidebar.frame.pack_forget()
            self.search.frame.pack(fill="both", expand=True)
            self.search.focus()
        else:
            self.search.frame.pack_forget()
            self.sidebar.frame.pack(fill="both", expand=True)

    def show_search(self):
        """Reveal the sidebar with the Search view active."""
        if not self.sidebar_visible:
            self.toggle_sidebar()
        self.set_sidebar_view("search")

    def add_to_reel(self):
        """Add current file to bookmarks and switch to Reel view."""
        self.sidebar.add_current()
        if self.sidebar.mode != "reel":
            self.sidebar.set_mode("reel")
        if not self.sidebar_visible:
            self.toggle_sidebar()
        self.set_sidebar_view("bookmarks")

    def _build_nav_actions(self):
        """Dropdown menus (left) and quick actions (right) in the command bar."""
        self.menu_actions = tk.Frame(self.commandbar, bg=self.colors["panel_bg"])
        self.menu_actions.pack(side="left", fill="y", padx=(6, 0))
        self._build_command_menus()

        self.nav_actions = tk.Frame(self.commandbar, bg=self.colors["panel_bg"])
        self.nav_actions.pack(side="right", fill="y", padx=(6, 6))
        self.toolbar_buttons = []

        def btn(text, command, kind="ghost", width=None, font_size=9):
            b = self.make_button(
                self.nav_actions,
                text,
                command=command,
                kind=kind,
                width=width,
                height=28,
                radius=6,
                font_size=font_size,
                parent_bg=self.colors["panel_bg"],
            )
            b.pack(side="left", padx=(0, 4))
            self.toolbar_buttons.append(b)
            return b

        btn("+", self.new_tab, kind="icon", width=26, font_size=12)
        btn("Open", self.open_file_dialog)
        btn("Save", self.save)

        sep = tk.Frame(self.nav_actions, width=1, bg=self.colors["border"])
        sep.pack(side="left", fill="y", pady=6, padx=5)

        btn("Find", lambda: self.show_find(False))
        btn("Search", self.show_search)
        btn("Reel", self.add_to_reel)
        btn("★", lambda: self.sidebar.add_current(), kind="icon", width=26, font_size=12)
        btn("Side", self.toggle_sidebar)
        btn("List/Reel", self.toggle_bookmark_mode)
        btn("Theme", self.toggle_theme)
        btn("⚙", self.show_settings, kind="icon", width=26, font_size=12)

    def _bind_keys(self):
        r = self.root
        r.bind("<Control-n>", lambda e: self.new_tab())
        r.bind("<Control-t>", lambda e: self.new_tab())
        r.bind("<Control-o>", lambda e: self.open_file_dialog())
        r.bind("<Control-s>", lambda e: self.save())
        r.bind("<Control-Shift-S>", lambda e: self.save_as())
        r.bind("<Control-w>", lambda e: self.close_tab())
        r.bind("<Control-Tab>", lambda e: self.cycle_tab(1))
        r.bind("<Control-Shift-Tab>", lambda e: self.cycle_tab(-1))
        for i in range(1, 10):
            r.bind(f"<Control-{i}>", lambda e, n=i: self.select_nth(n - 1))
        r.bind("<Control-f>", lambda e: self.show_find(False))
        r.bind("<Control-h>", lambda e: self.show_find(True))
        r.bind("<Control-Shift-F>", lambda e: self.show_search())
        r.bind("<F3>", lambda e: self.find_next())
        r.bind("<F5>", lambda e: self.insert_datetime())
        r.bind("<Control-d>", lambda e: self.sidebar.add_current())
        r.bind("<Control-b>", lambda e: self.toggle_sidebar())
        r.bind("<Control-plus>", lambda e: self.zoom(1))
        r.bind("<Control-equal>", lambda e: self.zoom(1))
        r.bind("<Control-minus>", lambda e: self.zoom(-1))
        r.bind("<Control-0>", lambda e: self.reset_zoom())
        r.bind("<Control-Shift-D>", lambda e: self.toggle_theme())
        r.bind("<Control-Shift-T>", lambda e: self.toggle_typewriter())
        r.bind("<Control-Alt-z>", lambda e: self.show_time_machine())
        r.bind("<Control-Shift-p>", lambda e: self.show_command_palette())
        r.bind("<Control-Shift-P>", lambda e: self.show_command_palette())
        r.bind("<Control-Shift-e>", lambda e: (self.toggle_explorer(), "break")[1])
        r.bind("<Control-Shift-E>", lambda e: (self.toggle_explorer(), "break")[1])

    # --------------------------------------------------------------- tabs
    def _on_tabbar_resize(self, event=None):
        if event is None or event.widget is not getattr(self, "tabbar", None):
            return
        width = event.width
        if width < 80 or abs(width - self._tabbar_last_w) <= 2:
            return
        self._tabbar_last_w = width
        if self._tabbar_refresh_after is not None:
            try:
                self.root.after_cancel(self._tabbar_refresh_after)
            except tk.TclError:
                pass
        self._tabbar_refresh_after = self.root.after_idle(self._refresh_tabbar_idle)

    def _refresh_tabbar_idle(self):
        self._tabbar_refresh_after = None
        if self.tabbar.winfo_exists():
            self.refresh_tabbar()

    def refresh_tabbar(self, animate_id=None):
        for child in list(self.tabbar.winfo_children()):
            if child is not self.nav_actions:
                child.destroy()

        tabs = self.tabs
        font = tkfont.Font(family="Segoe UI", size=10)
        ellipsis_w = font.measure("…")

        # Available width for tabs (reserve room for the "+" button).
        total_w = self.tabbar.winfo_width()
        if total_w < 80:
            total_w = max(600, self.root.winfo_width() or 1000)
        avail = max(120, total_w - 40)

        # Natural width per tab: full decorated label, capped Chrome-style.
        MAX_W = 220
        decorated = []
        for tab in tabs:
            icon = getattr(tab, "file_icon", "") or ""
            parts = ("● " if tab.dirty else "") + ((icon + " ") if icon else "") + tab.label
            if self.sidebar.is_bookmarked(tab):
                parts += " ★"
            decorated.append((tab, icon, parts))
        naturals = [min(MAX_W, font.measure(text) + 52) for _, _, text in decorated]

        # Allocate: natural widths if they fit, otherwise shrink evenly
        # (never below a floor that drops further only when tabs are tiny).
        widths = []
        if sum(naturals) <= avail:
            widths = list(naturals)
        else:
            n = len(tabs)
            floor_w = 54 if n == 0 or avail // max(n, 1) >= 54 else max(30, avail // max(n, 1))
            remaining = avail
            for i, nat in enumerate(naturals):
                fair = remaining / max(1, n - i)
                w = int(max(floor_w, min(nat, fair)))
                widths.append(w)
                remaining -= w

        for (tab, icon, _full), alloc in zip(decorated, widths):
            frame = tk.Frame(self.tabbar, bg=self.colors["panel_bg"])
            show_close = alloc >= 72
            prefix = "● " if tab.dirty else ""
            if icon and alloc >= 104:
                prefix += icon + " "
            suffix = " ★" if (self.sidebar.is_bookmarked(tab) and alloc >= 64) else ""
            # Text budget: side padding + room for the close button.
            text_budget = alloc - (52 if show_close else 22)
            fixed_w = font.measure(prefix + suffix)
            label_budget = max(0, text_budget - fixed_w)
            label = tab.label
            if font.measure(label) > label_budget:
                trunc = label
                while trunc and font.measure(trunc) + ellipsis_w > label_budget:
                    trunc = trunc[:-1]
                label = (trunc + "…") if (trunc and label_budget >= ellipsis_w) else ""
            text = prefix + label + suffix

            btn = self.make_button(
                frame,
                text,
                command=lambda t=tab: self.select_tab(t),
                kind="tab",
                selected=tab is self.active_tab,
                width=int(alloc),
                height=32,
                radius=9,
                padx=12,
                font_size=10,
                parent_bg=self.colors["panel_bg"],
            )
            if tab.id == animate_id:
                btn.animate_in()
            btn.pack(side="left", pady=4)
            if show_close:
                close_btn = self.make_button(
                    frame,
                    "×",
                    command=lambda t=tab: self.close_tab(t),
                    kind="icon",
                    width=22,
                    height=22,
                    radius=6,
                    font_size=11,
                    parent_bg=(
                        self.colors["tab_active"]
                        if tab is self.active_tab
                        else self.colors["panel_bg"]
                    ),
                )
                close_btn.place(x=int(alloc) - 26, y=9)
            frame.pack(side="left")

        self.make_button(
            self.tabbar,
            "+",
            command=self.new_tab,
            kind="icon",
            width=26,
            height=26,
            radius=6,
            font_size=12,
            parent_bg=self.colors["panel_bg"],
        ).pack(side="left", padx=(6, 0), pady=7)

    def new_tab(
        self,
        label=None,
        content="",
        dirty=False,
        path=None,
        encoding="utf-8",
        line_ending="crlf",
        line=1,
        column=0,
        select=True,
        tab_id=None,
        scroll_top=None,
        zoom_level=0,
    ):
        tab = EditorTab(
            self,
            tab_id=tab_id,
            path=path,
            label=label,
            content=content,
            encoding=encoding,
            line_ending=line_ending,
            dirty=dirty,
            line=line,
            column=column,
            scroll_top=scroll_top,
            zoom_level=zoom_level,
        )
        self.tabs.append(tab)
        if select:
            self.select_tab(tab)
        else:
            tab.frame.pack_forget()
        self.refresh_tabbar(animate_id=tab.id)
        return tab

    def select_tab(self, tab):
        if tab is None or tab not in self.tabs:
            return
        if self.active_tab is not None and self.active_tab is not tab:
            self.active_tab.frame.pack_forget()
            self.active_tab.deactivate()
        self.active_tab = tab
        tab.frame.pack(fill="both", expand=True)
        self.refresh_tabbar()
        tab.activate()
        if getattr(self, "live_tail_var", None) is not None:
            self.live_tail_var.set(bool(tab.live_tail))
        self.update_statusbar()
        if getattr(self, "sidebar", None) is not None:
            try:
                self.sidebar.update_active_highlight()
            except Exception:
                pass
        # Apply per-tab zoom
        if self.state.get("zoom_per_tab", True):
            tab.apply_font(self._font_tuple_for_tab(tab))
        tab.text.focus_set()

    def close_tab(self, tab=None):
        tab = tab or self.active_tab
        if tab is None:
            return
        if tab.dirty:
            answer = messagebox.askyesnocancel(
                "Slate", f"Save changes to {tab.label}?", parent=self.root
            )
            if answer is None:
                return
            if answer and not self.save_tab(tab):
                return
        index = self.tabs.index(tab)
        self.tabs.remove(tab)
        tab.destroy()
        if self.active_tab is tab:
            self.active_tab = None
            if self.tabs:
                self.select_tab(self.tabs[min(index, len(self.tabs) - 1)])
            else:
                self.new_tab()
        else:
            self.refresh_tabbar()
        self.update_statusbar()

    def cycle_tab(self, delta):
        if len(self.tabs) < 2:
            return
        index = self.tabs.index(self.active_tab) if self.active_tab else 0
        self.select_tab(self.tabs[(index + delta) % len(self.tabs)])

    def select_nth(self, n):
        if n < len(self.tabs):
            self.select_tab(self.tabs[n])

    def find_tab(self, path=None, tab_id=None):
        for tab in self.tabs:
            if path and tab.path and self._same_path(tab.path, path):
                return tab
            if tab_id and tab.id == tab_id:
                return tab
        return None

    @staticmethod
    def _same_path(a, b):
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))

    # --------------------------------------------------------------- files
    def open_file_dialog(self):
        paths = filedialog.askopenfilenames(
            parent=self.root, title="Open", filetypes=FILE_TYPES
        )
        for path in paths:
            self.open_file(path)

    def open_file(self, path, select=True):
        existing = self.find_tab(path=path)
        if existing:
            if select:
                self.select_tab(existing)
            return existing
        try:
            content, encoding, line_ending = self._read_file(path)
        except Exception as exc:
            messagebox.showerror("Slate", f"Could not open file:\n{exc}", parent=self.root)
            return None
        tab = self.new_tab(
            path=path,
            label=Path(path).name,
            content=content,
            encoding=encoding,
            line_ending=line_ending,
            dirty=False,
            select=select,
        )
        return tab

    @staticmethod
    def _read_file(path):
        data = Path(path).read_bytes()
        if data.startswith(b"\xef\xbb\xbf"):
            content = data.decode("utf-8-sig")
            encoding = "utf-8-sig"
        else:
            content = None
            encoding = "utf-8"
            for enc in ("utf-8", "cp1252"):
                try:
                    content = data.decode(enc)
                    encoding = enc
                    break
                except UnicodeDecodeError:
                    continue
            if content is None:
                content = data.decode("utf-8", errors="replace")
                encoding = "utf-8"
        if "\r\n" in content or "\r" in content:
            line_ending = "crlf"
        else:
            line_ending = "lf"
        content = content.replace("\r\n", "\n").replace("\r", "\n")
        return content, encoding, line_ending

    def save(self):
        return self.save_tab(self.active_tab)

    def save_tab(self, tab):
        if tab is None:
            return True
        if not tab.path:
            return self.save_as(tab)
        try:
            self._write_file(tab.path, tab)
        except Exception as exc:
            messagebox.showerror("Slate", f"Could not save file:\n{exc}", parent=self.root)
            return False
        tab.mark_clean()
        self._after_content_change(tab)
        return True

    def save_as(self, tab=None):
        tab = tab or self.active_tab
        if tab is None:
            return False
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save As",
            defaultextension=".txt",
            initialfile=tab.label if tab.path else "Untitled.txt",
            filetypes=FILE_TYPES,
        )
        if not path:
            return False
        path = fix_surrogate_pairs(path)
        try:
            self._write_file(path, tab)
        except Exception as exc:
            messagebox.showerror("Slate", f"Could not save file:\n{exc}", parent=self.root)
            return False
        old_id = tab.id
        tab.mark_clean(path)
        for bm in self.state["bookmarks"]:
            if bm.get("tab_id") == old_id and not bm.get("path"):
                bm["path"] = tab.path
                bm["label"] = tab.label
                bm["content_snapshot"] = None
        self._after_content_change(tab)
        self.request_state_save()
        return True

    @staticmethod
    def _write_file(path, tab):
        # Normalise surrogate pairs in both the path (emoji filenames typed
        # in the save dialog) and the text, so encoding can never fail on them.
        path = fix_surrogate_pairs(path)
        text = tab.content().replace("\n", "\r\n" if tab.line_ending == "crlf" else "\n")
        Path(path).write_bytes(text.encode(tab.encoding))

    # ------------------------------------------------------------ editing
    def _event(self, virtual):
        if self.active_tab:
            self.active_tab.text.event_generate(virtual)

    def edit_undo(self):
        if self.active_tab:
            try:
                self.active_tab.text.edit_undo()
            except tk.TclError:
                pass

    def edit_redo(self):
        if self.active_tab:
            try:
                self.active_tab.text.edit_redo()
            except tk.TclError:
                pass

    def edit_delete(self):
        tab = self.active_tab
        if tab and tab.text.tag_ranges("sel"):
            tab.text.delete("sel.first", "sel.last")
            self.on_tab_modified(tab)

    def select_all(self):
        if self.active_tab:
            self.active_tab.text.tag_add("sel", "1.0", "end")

    def insert_datetime(self):
        tab = self.active_tab
        if tab:
            now = datetime.now().strftime("%H:%M %d-%m-%Y")
            tab.text.insert("insert", now)
            self.on_tab_modified(tab)

    def set_line_ending(self, value):
        tab = self.active_tab
        if tab:
            tab.line_ending = value
            tab._saved_snapshot = None
            self.on_tab_modified(tab)

    def show_find(self, replace=False):
        if self.find_dialog is None:
            self.find_dialog = FindReplaceDialog(self)
        self.find_dialog.top.lift()
        self.find_dialog.find_entry.focus_set()
        if replace:
            self.find_dialog.highlight_all()

    def find_next(self):
        if self.find_dialog is None:
            self.show_find(False)
        else:
            self.find_dialog.find_next()

    def show_font_dialog(self):
        self.font_dialog = FontDialog(self)

    def show_about(self):
        messagebox.showinfo(
            "About Slate",
            "Slate\nA Notepad-style editor with a bookmark shelf.\n\n"
            "List and reel modes, groups, and deep cursor memory.",
            parent=self.root,
        )

    def show_settings(self):
        self.settings_dialog = SettingsDialog(self)

    def show_command_palette(self):
        if self.command_palette is None:
            self.command_palette = CommandPalette(self)
        self.command_palette.show()

    def apply_settings(self):
        """Re-apply motion settings to every open editor and the sidebar."""
        for tab in self.tabs:
            tab.apply_settings()
        smooth = lambda: bool(
            self.state.get("ui_motion", True)
            and self.state.get("list_smooth_scrolling", True)
        )
        self.sidebar.scroll.set_smooth(smooth)
        if getattr(self, "search", None) is not None:
            scroll = getattr(self.search, "results_scroll", None)
            if scroll is not None:
                scroll.set_smooth(smooth)
        for button in self.toolbar_buttons:
            button.animate_enabled = bool(self.state.get("ui_motion", True))
        self.request_state_save()

    # ---------------------------------------------------------- appearance
    def font_tuple(self):
        f = self.state["font"]
        styles = []
        if f.get("bold"):
            styles.append("bold")
        if f.get("italic"):
            styles.append("italic")
        return (f["family"], int(f["size"]), *styles)

    def set_font(self, family, size, bold, italic):
        self.state["font"] = {
            "family": family,
            "size": int(size),
            "bold": bool(bold),
            "italic": bool(italic),
        }
        ft = self.font_tuple()
        for tab in self.tabs:
            tab.apply_font(ft)
        self.request_state_save()

    def zoom(self, delta):
        tab = self.active_tab
        if tab is None:
            return
        if self.state.get("zoom_per_tab", True):
            tab.zoom_level = min(10, max(-10, tab.zoom_level + delta))
            tab.apply_font(self._font_tuple_for_tab(tab))
        else:
            f = self.state["font"]
            size = min(36, max(6, int(f["size"]) + delta))
            self.set_font(f["family"], size, f.get("bold"), f.get("italic"))

    def reset_zoom(self):
        tab = self.active_tab
        if tab is None:
            return
        if self.state.get("zoom_per_tab", True):
            tab.zoom_level = 0
            tab.apply_font(self._font_tuple_for_tab(tab))
        else:
            f = self.state["font"]
            self.set_font(f["family"], 11, f.get("bold"), f.get("italic"))

    def _font_tuple_for_tab(self, tab):
        f = self.state["font"]
        size = min(36, max(6, int(f["size"]) + tab.zoom_level))
        styles = []
        if f.get("bold"):
            styles.append("bold")
        if f.get("italic"):
            styles.append("italic")
        return (f["family"], size, *styles)

    def toggle_theme(self):
        self.state["theme"] = "light" if self.state["theme"] == "dark" else "dark"
        self.colors = apply_theme(self.root, self.style, self.state["theme"])
        self.theme_var.set(self.state["theme"] == "dark")

        # Rebuild the command-bar dropdowns and refresh any open dialogs
        # so every surface adopts the new palette consistently.
        self.commandbar.configure(bg=self.colors["panel_bg"])
        self.command_border.configure(bg=self.colors["border"])
        if self.explorer_visible:
            self.explorer_divider.configure(bg=self.colors["border"])
        if self.sidebar_visible:
            self.sidebar_divider.configure(bg=self.colors["border"])
        self.menu_actions.configure(bg=self.colors["panel_bg"])
        self._build_command_menus()
        for attr in ("find_dialog", "settings_dialog", "font_dialog", "tm_dialog"):
            dialog = getattr(self, attr, None)
            if dialog is None:
                continue
            try:
                if dialog.top.winfo_exists():
                    dialog.refresh_theme()
                else:
                    setattr(self, attr, None)
            except tk.TclError:
                setattr(self, attr, None)

        self.nav_actions.configure(bg=self.colors["panel_bg"])
        for child in self.nav_actions.winfo_children():
            if isinstance(child, tk.Frame):
                child.configure(bg=self.colors["border"])
        for button in self.toolbar_buttons:
            button.configure(bg=self.colors["panel_bg"])
            button.set_colors(self.colors, parent_bg=self.colors["panel_bg"])
        self.tabbar.configure(bg=self.colors["panel_bg"])
        self.tab_border.configure(bg=self.colors["border"])
        for child in self.tabbar.winfo_children():
            if isinstance(child, tk.Frame):
                child.configure(bg=self.colors["panel_bg"])

        self.sidebar_host.configure(bg=self.colors["sidebar_bg"])
        self.view_switcher.configure(bg=self.colors["sidebar_bg"])
        for btn in self.view_buttons.values():
            btn.configure(bg=self.colors["sidebar_bg"])
            btn.set_colors(self.colors, parent_bg=self.colors["sidebar_bg"])

        for tab in self.tabs:
            tab.apply_theme(self.colors)
        self.sidebar.refresh_theme()
        self.search.refresh_theme()
        self._sync_sidebar_view()
        self.refresh_tabbar()
        self.update_statusbar()
        self.request_state_save()

    def toggle_wrap(self):
        self.state["word_wrap"] = bool(self.wrap_var.get())
        for tab in self.tabs:
            tab.set_wrap(self.state["word_wrap"])
        self.request_state_save()

    def toggle_statusbar(self):
        self.state["show_statusbar"] = bool(self.status_var.get())
        if self.state["show_statusbar"]:
            self.statusbar.pack(fill="x", side="bottom")
        else:
            self.statusbar.pack_forget()
        self.request_state_save()

    def _divider_press(self, event):
        try:
            event.widget.grab_set()
        except tk.TclError:
            pass
        return "break"

    def _divider_release(self, event):
        try:
            event.widget.grab_release()
        except tk.TclError:
            pass
        return "break"

    def _on_explorer_divider_drag(self, event):
        if not self.explorer_visible:
            return "break"
        left = self.root.winfo_rootx()
        desired = max(180, min(400, event.x_root - left))
        self.paned.columnconfigure(0, minsize=desired)
        self.state["explorer_width"] = desired
        self.request_state_save()
        return "break"

    def _on_divider_drag(self, event):
        if not self.sidebar_visible:
            return "break"
        right = self.root.winfo_rootx() + self.root.winfo_width()
        desired = max(200, min(640, right - event.x_root))
        self.paned.columnconfigure(4, minsize=desired)
        self.state["sidebar_width"] = desired
        self.request_state_save()
        return "break"

    def toggle_explorer(self):
        if self.explorer_visible:
            self.explorer_divider.grid_remove()
            self.explorer_host.grid_remove()
            self.paned.columnconfigure(0, minsize=0)
            self.explorer_visible = False
        else:
            self.paned.columnconfigure(
                0, minsize=int(self.state.get("explorer_width", 280))
            )
            self.explorer_host.grid(row=0, column=0, sticky="nsew")
            self.explorer_divider.grid(row=0, column=1, sticky="ns")
            self.explorer_visible = True
        self.state["show_explorer"] = self.explorer_visible
        self.explorer_var.set(self.explorer_visible)
        self.request_state_save()

    def toggle_auto_save(self):
        self.state["auto_save"] = bool(self.auto_save_var.get())
        self._schedule_auto_save()
        self.request_state_save()

    def toggle_sidebar(self):
        if self.sidebar_visible:
            self.sidebar_divider.grid_remove()
            self.sidebar_host.grid_remove()
            self.paned.columnconfigure(4, minsize=0)
            self.sidebar_visible = False
        else:
            self.paned.columnconfigure(
                4, minsize=int(self.state.get("sidebar_width", 300))
            )
            self.sidebar_divider.grid(row=0, column=3, sticky="ns")
            self.sidebar_host.grid(row=0, column=4, sticky="nsew")
            self.sidebar_visible = True
        self.state["show_sidebar"] = self.sidebar_visible
        self.sidebar_var.set(self.sidebar_visible)
        self.request_state_save()

    def toggle_bookmark_mode(self):
        self.sidebar.set_mode("reel" if self.sidebar.mode == "list" else "list")

    def toggle_typewriter(self):
        enabled = not bool(self.state.get("typewriter_mode", False))
        self.state["typewriter_mode"] = enabled
        self.typewriter_var.set(enabled)
        for tab in self.tabs:
            tab.set_typewriter(enabled)
        self.request_state_save()
        self.update_statusbar()

    def toggle_typing_speed(self):
        self.state["show_typing_speed"] = bool(self.typing_speed_var.get())
        self.request_state_save()
        self.update_statusbar()

    def toggle_live_tail(self):
        tab = self.active_tab
        if tab is None:
            self.live_tail_var.set(False)
            return
        if tab.live_tail:
            tab.set_live_tail(False)
            self.live_tail_var.set(False)
            self.update_statusbar()
            return
        if not tab.path:
            messagebox.showinfo(
                "Slate", "Live Tail needs a saved file. Save this tab first.",
                parent=self.root,
            )
            self.live_tail_var.set(False)
            return
        if tab.refresh_dirty():
            messagebox.showinfo(
                "Slate",
                "Save your changes first, then turn on Live Tail.",
                parent=self.root,
            )
            self.live_tail_var.set(False)
            return
        if tab.set_live_tail(True):
            self.live_tail_var.set(True)
        else:
            self.live_tail_var.set(False)
            messagebox.showerror(
                "Slate", "Could not start Live Tail for this file.", parent=self.root
            )
        self.update_statusbar()

    def show_time_machine(self):
        tab = self.active_tab
        if tab is None:
            return
        tab.capture_history()
        if self.tm_dialog is None:
            self.tm_dialog = TimeMachineDialog(self, tab)

    # -------------------------------------------------------------- state
    def on_tab_modified(self, tab):
        self.refresh_tabbar()
        self.update_statusbar()
        self.update_bookmark_cursor(tab)

    def update_bookmark_cursor(self, tab):
        if hasattr(self, "sidebar") and tab:
            self.sidebar.update_cursor(tab)

    def update_statusbar(self):
        tab = self.active_tab
        if tab is None:
            self.status_left.configure(text="Ln 1, Col 1")
            self.status_mid.configure(text="UTF-8")
            none_text = "Words 0 · Chars 0 · Lines 0 · ~0 min read"
            if self.state.get("show_typing_speed", True):
                none_text += " · 0 wpm"
            self.status_right.configure(text=none_text)
            return
        line, col = tab.cursor()
        content = tab.content()
        self.status_left.configure(text=f"Ln {line}, Col {col}")
        self.status_mid.configure(
            text=f"{tab.encoding.upper()} · {tab.line_ending.upper()}"
            + (" · Modified" if tab.dirty else "")
            + (" · Tail" if tab.live_tail else "")
        )
        words = len(content.split())
        lines = 0 if not content else content.count("\n") + 1
        minutes = max(1, round(words / 200)) if words else 0
        text = (
            f"Words {words} · Chars {len(content)} · "
            f"Lines {lines} · ~{minutes} min read"
        )
        sel_ranges = tab.text.tag_ranges("sel")
        if sel_ranges:
            try:
                selected = tab.text.get(sel_ranges[0], sel_ranges[1])
            except tk.TclError:
                selected = ""
            if selected:
                text = (
                    f"Sel {len(selected.split())} words · {len(selected)} chars | "
                    + text
                )
        if self.state.get("show_typing_speed", True):
            text += f" · {tab.typing_wpm()} wpm"
            avg = tab.session_typing_wpm()
            if avg:
                text += f" (avg {avg})"
        self.status_right.configure(text=text)

    def _after_content_change(self, tab):
        self.refresh_tabbar()
        self.update_statusbar()
        self.update_bookmark_cursor(tab)

    def _new_window(self):
        root = tk.Toplevel(self.root)
        root.title("Slate")
        SlateApp(root)

    def request_state_save(self):
        # State is captured and written by the periodic saver / on exit.
        self._state_pending = True

    def _schedule_save(self):
        self._save_after = self.root.after(5000, self._periodic_save)
        self._schedule_auto_save()

    def _schedule_auto_save(self):
        if hasattr(self, "_auto_save_after") and self._auto_save_after:
            try:
                self.root.after_cancel(self._auto_save_after)
            except tk.TclError:
                pass
        if self.state.get("auto_save", True):
            interval = int(self.state.get("auto_save_interval", 5)) * 1000
            self._auto_save_after = self.root.after(interval, self._auto_save_dirty_tabs)

    def _auto_save_dirty_tabs(self):
        """Auto-save dirty tabs to disk."""
        for tab in self.tabs:
            if tab.dirty and tab.path:
                try:
                    self.save_tab(tab)
                except Exception:
                    pass
        self._schedule_auto_save()

    def _periodic_save(self):
        self._capture_state()
        try:
            save_state(self.state)
        except Exception:
            pass
        self._schedule_save()

    def _capture_state(self):
        self.state["session"]["tabs"] = [tab.snapshot() for tab in self.tabs]
        self.state["session"]["active"] = (
            self.tabs.index(self.active_tab) if self.active_tab in self.tabs else 0
        )
        self.state["show_sidebar"] = self.sidebar_visible
        self.state["show_statusbar"] = bool(self.status_var.get())
        self.state["word_wrap"] = bool(self.wrap_var.get())
        self.state["theme"] = "dark" if self.theme_var.get() else "light"
        self.state["bookmark_mode"] = self.sidebar.mode
        self.state["reel_group_id"] = self.sidebar.reel_group_id
        width = self.sidebar_host.winfo_width()
        if width > 50:
            self.state["sidebar_width"] = width
        self.state["sidebar_view"] = self.sidebar_view

    def _restore_session(self):
        tabs_data = self.state.get("session", {}).get("tabs", [])
        if tabs_data:
            for data in tabs_data:
                self.new_tab(
                    tab_id=data.get("id"),
                    label=data.get("label"),
                    content=data.get("content", ""),
                    path=data.get("path"),
                    encoding=data.get("encoding", "utf-8"),
                    line_ending=data.get("line_ending", "crlf"),
                    dirty=bool(data.get("dirty")),
                    line=data.get("line", 1),
                    column=data.get("column", 0),
                    scroll_top=data.get("scroll_top"),
                    zoom_level=data.get("zoom_level", 0),
                    select=False,
                )
            active = int(self.state["session"].get("active", 0))
            self.select_tab(self.tabs[min(active, len(self.tabs) - 1)])
        else:
            self.new_tab()
        self.refresh_tabbar()
        self.update_statusbar()

    def on_exit(self):
        if self.find_dialog is not None:
            try:
                self.find_dialog.close()
            except Exception:
                pass
        if getattr(self, "_save_after", None):
            try:
                self.root.after_cancel(self._save_after)
            except tk.TclError:
                pass
        for tab in self.tabs:
            try:
                tab.deactivate()
                tab.cancel_animations()
            except Exception:
                pass
        if getattr(self, "search", None) is not None:
            try:
                self.search.cancel()
            except Exception:
                pass
        cancel_all_widget_animations()
        self._capture_state()
        try:
            save_state(self.state)
        except Exception:
            pass
        self.root.destroy()
