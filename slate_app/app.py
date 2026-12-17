"""Slate main application."""

import os
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .bookmarks import BookmarkSidebar
from .dialogs import FindReplaceDialog, FontDialog, SettingsDialog
from .editor import EditorTab
from .search import SearchPanel
from .state import load_state, save_state
from .timemachine import TimeMachineDialog
from .theme import apply_theme
from .widgets import RoundedButton, cancel_all_widget_animations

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
        self.sidebar_visible = bool(self.state.get("show_sidebar", True))

        self.wrap_var = tk.BooleanVar(value=bool(self.state["word_wrap"]))
        self.status_var = tk.BooleanVar(value=bool(self.state["show_statusbar"]))
        self.sidebar_var = tk.BooleanVar(value=self.sidebar_visible)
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

        # Grid container instead of ttk.PanedWindow: its clam sash grip
        # draws a stray pill in the divider (and the sash wastes 6px).
        # We use a plain draggable divider strip instead.
        self.paned = tk.Frame(self.root, bg=self.colors["app_bg"])
        self.paned.pack(fill="both", expand=True)
        self.paned.columnconfigure(0, weight=1)
        self.paned.columnconfigure(2, minsize=0)
        self.paned.rowconfigure(0, weight=1)

        left = ttk.Frame(self.paned)
        self.tabbar = tk.Frame(left, bg=self.colors["panel_bg"], height=40)
        self.tabbar.pack(fill="x", side="top")
        self.tabbar.pack_propagate(False)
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

        # One host holds both sidebar views; the paned window only ever sees
        # this single frame, so toggling the sidebar stays simple.
        self.sidebar_host = tk.Frame(self.paned, bg=self.colors["sidebar_bg"])
        self._build_sidebar_switcher()

        self.sidebar = BookmarkSidebar(self, self.sidebar_host)
        self.search = SearchPanel(self, self.sidebar_host)
        self.sidebar_view = self.state.get("sidebar_view", "bookmarks")
        self._sync_sidebar_view()

        left.grid(row=0, column=0, sticky="nsew")
        self.pane_divider = tk.Frame(
            self.paned, bg=self.colors["border"], width=6,
            cursor="sb_h_double_arrow",
        )
        self.pane_divider.bind("<B1-Motion>", self._on_divider_drag)
        if self.sidebar_visible:
            self.paned.columnconfigure(
                2, minsize=int(self.state.get("sidebar_width", 300))
            )
            self.pane_divider.grid(row=0, column=1, sticky="ns")
            self.sidebar_host.grid(row=0, column=2, sticky="nsew")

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
        c = self.colors
        created = []

        def menu(parent=None):
            m = tk.Menu(
                parent or anchor,
                tearoff=0,
                bg=c["card_bg"],
                fg=c["fg"],
                activebackground=c["hover_bg"],
                activeforeground=c["fg"],
                relief="flat",
                bd=1,
                activeborderwidth=0,
                font=("Segoe UI", 9),
            )
            created.append(m)
            return m

        file_m = menu()
        file_m.add_command(label="New\tCtrl+N", command=self.new_tab)
        file_m.add_command(label="New Window", command=self._new_window)
        file_m.add_command(label="Open...\tCtrl+O", command=self.open_file_dialog)
        file_m.add_separator()
        file_m.add_command(label="Save\tCtrl+S", command=self.save)
        file_m.add_command(label="Save As...\tCtrl+Shift+S", command=self.save_as)
        file_m.add_separator()
        file_m.add_command(label="Close tab\tCtrl+W", command=self.close_tab)
        file_m.add_command(label="Exit", command=self.on_exit)
        if kind == "file":
            self._post_menu(file_m, anchor)
            return

        edit_m = menu()
        edit_m.add_command(label="Undo\tCtrl+Z", command=self.edit_undo)
        edit_m.add_command(label="Redo\tCtrl+Y", command=self.edit_redo)
        edit_m.add_command(
            label="Time Machine Undo...\tCtrl+Alt+Z", command=self.show_time_machine
        )
        edit_m.add_separator()
        edit_m.add_command(label="Cut\tCtrl+X", command=lambda: self._event("<<Cut>>"))
        edit_m.add_command(label="Copy\tCtrl+C", command=lambda: self._event("<<Copy>>"))
        edit_m.add_command(label="Paste\tCtrl+V", command=lambda: self._event("<<Paste>>"))
        edit_m.add_command(label="Delete", command=self.edit_delete)
        edit_m.add_separator()
        edit_m.add_command(label="Find...\tCtrl+F", command=lambda: self.show_find(False))
        edit_m.add_command(label="Find Next\tF3", command=self.find_next)
        edit_m.add_command(label="Replace...\tCtrl+H", command=lambda: self.show_find(True))
        edit_m.add_command(label="Search in Files...\tCtrl+Shift+F", command=self.show_search)
        edit_m.add_separator()
        edit_m.add_command(label="Select All\tCtrl+A", command=self.select_all)
        edit_m.add_command(label="Time/Date\tF5", command=self.insert_datetime)
        if kind == "edit":
            self._post_menu(edit_m, anchor)
            return

        fmt_m = menu()
        fmt_m.add_checkbutton(
            label="Word Wrap", variable=self.wrap_var, command=self.toggle_wrap
        )
        fmt_m.add_separator()
        fmt_m.add_command(label="Font...", command=self.show_font_dialog)
        fmt_m.add_command(label="Zoom In\tCtrl++", command=lambda: self.zoom(1))
        fmt_m.add_command(label="Zoom Out\tCtrl+-", command=lambda: self.zoom(-1))
        fmt_m.add_command(label="Reset Zoom\tCtrl+0", command=self.reset_zoom)
        fmt_m.add_separator()
        endings = menu(fmt_m)
        endings.add_command(label="Windows (CRLF)", command=lambda: self.set_line_ending("crlf"))
        endings.add_command(label="Unix (LF)", command=lambda: self.set_line_ending("lf"))
        fmt_m.add_cascade(label="Line Endings", menu=endings)
        if kind == "format":
            self._post_menu(fmt_m, anchor)
            return

        view_m = menu()
        view_m.add_checkbutton(
            label="Status Bar", variable=self.status_var, command=self.toggle_statusbar
        )
        view_m.add_checkbutton(
            label="Bookmark Sidebar\tCtrl+B",
            variable=self.sidebar_var,
            command=self.toggle_sidebar,
        )
        view_m.add_checkbutton(
            label="Typewriter Focus Mode\tCtrl+Shift+T",
            variable=self.typewriter_var,
            command=self.toggle_typewriter,
        )
        view_m.add_checkbutton(
            label="Live Tail (follow this file)",
            variable=self.live_tail_var,
            command=self.toggle_live_tail,
        )
        view_m.add_checkbutton(
            label="Show Typing Speed",
            variable=self.typing_speed_var,
            command=self.toggle_typing_speed,
        )
        view_m.add_separator()
        view_m.add_checkbutton(
            label="Dark Mode\tCtrl+Shift+D",
            variable=self.theme_var,
            command=self.toggle_theme,
        )
        view_m.add_separator()
        view_m.add_command(label="Settings...", command=self.show_settings)
        if kind == "view":
            self._post_menu(view_m, anchor)
            return

        bm_m = menu()
        bm_m.add_command(
            label="Bookmark current file\tCtrl+D",
            command=lambda: self.sidebar.add_current(),
        )
        bm_m.add_command(label="Toggle List / Reel", command=self.toggle_bookmark_mode)
        bm_m.add_command(label="Add group", command=lambda: self.sidebar.add_group())
        if kind == "bookmarks":
            self._post_menu(bm_m, anchor)
            return

        help_m = menu()
        help_m.add_command(label="About Slate", command=self.show_about)
        if kind == "help":
            self._post_menu(help_m, anchor)
            return

    def _post_menu(self, menu, anchor):
        # Orphan menus from earlier sections of _show_menu hang off the
        # anchor button; drop them (submenus hang off the menu itself).
        for child in list(anchor.winfo_children()):
            if isinstance(child, tk.Menu) and child is not menu and child.master is anchor:
                try:
                    child.destroy()
                except tk.TclError:
                    pass
        try:
            menu.tk_popup(
                anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + 2
            )
        except tk.TclError:
            pass
        try:
            menu.destroy()
        except tk.TclError:
            pass

    def _build_sidebar_switcher(self):
        """Small Bookmarks / Search switcher at the top of the sidebar."""
        bar = tk.Frame(self.sidebar_host, bg=self.colors["panel_bg"], height=32)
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
                parent_bg=self.colors["panel_bg"],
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

    # --------------------------------------------------------------- tabs
    def refresh_tabbar(self, animate_id=None):
        for child in list(self.tabbar.winfo_children()):
            if child is not self.nav_actions:
                child.destroy()
        for tab in self.tabs:
            frame = tk.Frame(self.tabbar, bg=self.colors["panel_bg"])
            text = ("● " if tab.dirty else "") + tab.label
            if self.sidebar.is_bookmarked(tab):
                text += " ★"
            btn = self.make_button(
                frame,
                text,
                command=lambda t=tab: self.select_tab(t),
                kind="tab",
                selected=tab is self.active_tab,
                height=32,
                radius=9,
                padx=30,
                parent_bg=self.colors["panel_bg"],
            )
            if tab.id == animate_id:
                btn.animate_in()
            btn.pack(side="left", pady=4)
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
            close_btn.place(x=btn.btn_width - 26, y=9)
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
        f = self.state["font"]
        size = min(36, max(6, int(f["size"]) + delta))
        self.set_font(f["family"], size, f.get("bold"), f.get("italic"))

    def reset_zoom(self):
        f = self.state["font"]
        self.set_font(f["family"], 11, f.get("bold"), f.get("italic"))

    def toggle_theme(self):
        self.state["theme"] = "light" if self.state["theme"] == "dark" else "dark"
        self.colors = apply_theme(self.root, self.style, self.state["theme"])
        self.theme_var.set(self.state["theme"] == "dark")

        # Rebuild the command-bar dropdowns and refresh any open dialogs
        # so every surface adopts the new palette consistently.
        self.commandbar.configure(bg=self.colors["panel_bg"])
        self.command_border.configure(bg=self.colors["border"])
        self.pane_divider.configure(bg=self.colors["border"])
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
        self.view_switcher.configure(bg=self.colors["panel_bg"])
        for btn in self.view_buttons.values():
            btn.configure(bg=self.colors["panel_bg"])
            btn.set_colors(self.colors, parent_bg=self.colors["panel_bg"])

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

    def _on_divider_drag(self, event):
        if not self.sidebar_visible:
            return "break"
        right = self.root.winfo_rootx() + self.root.winfo_width()
        desired = max(200, min(640, right - event.x_root))
        self.paned.columnconfigure(2, minsize=desired)
        self.state["sidebar_width"] = desired
        self.request_state_save()
        return "break"

    def toggle_sidebar(self):
        if self.sidebar_visible:
            self.pane_divider.grid_remove()
            self.sidebar_host.grid_remove()
            self.paned.columnconfigure(2, minsize=0)
            self.sidebar_visible = False
        else:
            self.paned.columnconfigure(
                2, minsize=int(self.state.get("sidebar_width", 300))
            )
            self.pane_divider.grid(row=0, column=1, sticky="ns")
            self.sidebar_host.grid(row=0, column=2, sticky="nsew")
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
