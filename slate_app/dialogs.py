"""Find/replace, font, and motion settings dialogs for Slate."""

import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from .widgets import RoundedButton


def _refresh_dialog_colors(top, app):
    """Recolor tk widgets inside an open dialog after a theme switch.

    ttk widgets follow the global styles automatically; tk widgets with
    explicit bg/fg captured at creation time need this walk.
    """
    c = app.colors
    top.configure(bg=c["app_bg"])

    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, RoundedButton):
                child.set_colors(c, parent_bg=c["app_bg"])
            elif isinstance(child, tk.Scale):
                child.configure(
                    bg=c["app_bg"], fg=c["fg"],
                    troughcolor=c["button_bg"], highlightbackground=c["app_bg"],
                )
            elif isinstance(child, tk.Listbox):
                child.configure(
                    bg=c["field_bg"], fg=c["fg"],
                    selectbackground=c["select_bg"],
                    selectforeground=c["select_fg"],
                )
            elif isinstance(child, tk.Text):
                child.configure(
                    bg=c["text_bg"], fg=c["text_fg"],
                    insertbackground=c["cursor"],
                    selectbackground=c["select_bg"],
                    selectforeground=c["select_fg"],
                )
            elif isinstance(child, tk.Label):
                fg = c["accent"] if "bold" in str(child.cget("font")).lower() else c["fg"]
                child.configure(bg=c["app_bg"], fg=fg)
            walk(child)

    walk(top)


class FindReplaceDialog:
    def __init__(self, app):
        self.app = app
        c = app.colors
        self.top = tk.Toplevel(app.root)
        self.top.title("Find and Replace")
        self.top.transient(app.root)
        self.top.resizable(False, False)
        self.top.configure(bg=c["app_bg"])
        self.top.protocol("WM_DELETE_WINDOW", self.close)

        self.find_var = tk.StringVar()
        self.replace_var = tk.StringVar()
        self.case_var = tk.BooleanVar(value=False)
        self.word_var = tk.BooleanVar(value=False)
        self.regex_var = tk.BooleanVar(value=False)
        self.wrap_var = tk.BooleanVar(value=True)
        self.count_var = tk.StringVar(value="No search yet")

        frm = ttk.Frame(self.top, padding=12)
        frm.grid(row=0, column=0, sticky="nsew")

        ttk.Label(frm, text="Find:").grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.find_entry = ttk.Entry(frm, textvariable=self.find_var, width=34)
        self.find_entry.grid(row=0, column=1, columnspan=3, sticky="ew", pady=(0, 4))
        self.find_entry.focus_set()

        ttk.Label(frm, text="Replace with:").grid(row=1, column=0, sticky="w", pady=(0, 6))
        ttk.Entry(frm, textvariable=self.replace_var, width=34).grid(
            row=1, column=1, columnspan=3, sticky="ew", pady=(0, 6)
        )

        opts = ttk.Frame(frm)
        opts.grid(row=2, column=0, columnspan=4, sticky="w", pady=(0, 8))
        ttk.Checkbutton(opts, text="Match case", variable=self.case_var).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(opts, text="Whole word", variable=self.word_var).grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Checkbutton(opts, text="Regex", variable=self.regex_var).grid(row=0, column=2, sticky="w", padx=(10, 0))
        ttk.Checkbutton(opts, text="Wrap around", variable=self.wrap_var).grid(row=0, column=3, sticky="w", padx=(10, 0))

        def button(parent, text, command, kind="normal"):
            return app.make_button(
                parent, text, command=command, kind=kind, height=26,
                radius=8, parent_bg=c["app_bg"],
            )

        buttons = ttk.Frame(frm)
        buttons.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(0, 8))
        button(buttons, "Find Next (F3)", self.find_next, "primary").grid(row=0, column=0, padx=(0, 5))
        button(buttons, "Replace", self.replace_one).grid(row=0, column=1, padx=(0, 5))
        button(buttons, "Replace All", self.replace_all).grid(row=0, column=2, padx=(0, 5))
        button(buttons, "Highlight All", self.highlight_all).grid(row=0, column=3)

        secondary = ttk.Frame(frm)
        secondary.grid(row=4, column=0, columnspan=4, sticky="ew")
        button(secondary, "Clear highlights", self.clear_highlights, "ghost").grid(row=0, column=0, padx=(0, 5))
        button(secondary, "Close", self.close, "ghost").grid(row=0, column=1)
        ttk.Label(frm, textvariable=self.count_var, style="Subtle.TLabel").grid(
            row=5, column=0, columnspan=4, sticky="w", pady=(8, 0)
        )

        self.find_var.trace_add("write", lambda *args: self.highlight_all())
        for var in (self.case_var, self.word_var, self.regex_var):
            var.trace_add("write", lambda *args: self.highlight_all())

        self.top.bind("<Return>", lambda e: self.find_next())
        self.top.bind("<Escape>", lambda e: self.close())

    def refresh_theme(self):
        _refresh_dialog_colors(self.top, self.app)

    # ---------- helpers ----------
    def _tab(self):
        return self.app.active_tab

    def _pattern(self):
        p = self.find_var.get()
        if not p:
            return None
        if not self.regex_var.get():
            p = re.escape(p)
        if self.word_var.get():
            p = r"\b(?:" + p + r")\b"
        flags = 0 if self.case_var.get() else re.IGNORECASE
        try:
            return re.compile(p, flags)
        except re.error:
            return None

    def _matches(self, content, pattern=None):
        pat = pattern or self._pattern()
        if pat is None:
            return []
        return list(pat.finditer(content))

    def _offset(self, index):
        tab = self._tab()
        if tab is None:
            return 0
        try:
            return int(tab.text.count("1.0", index, "chars")[0])
        except Exception:
            return 0

    def _replacement(self, match):
        r = self.replace_var.get()
        if self.regex_var.get():
            try:
                return match.expand(r)
            except Exception:
                return r
        return r

    # ---------- actions ----------
    def highlight_all(self):
        tab = self._tab()
        if tab is None:
            return
        tab.clear_find_tags()
        matches = self._matches(tab.content())
        for m in matches:
            s = tab.text.index(f"1.0+{m.start()}c")
            e = tab.text.index(f"1.0+{m.end()}c")
            tab.text.tag_add("find_match", s, e)
        self.count_var.set(f"{len(matches)} match(es)" if matches else "No matches")

    def clear_highlights(self):
        tab = self._tab()
        if tab:
            tab.clear_find_tags()

    def find_next(self):
        tab = self._tab()
        if tab is None:
            return
        matches = self._matches(tab.content())
        if not matches:
            self.count_var.set("No matches")
            return
        start = self._offset("insert")
        candidates = [m for m in matches if m.start() >= start]
        if not candidates:
            candidates = matches if self.wrap_var.get() else []
        if not candidates:
            self.count_var.set("No further matches")
            return
        m = candidates[0]
        tab.select_offsets(m.start(), m.end())
        self.count_var.set(f"Match {matches.index(m) + 1} of {len(matches)}")

    def replace_one(self):
        tab = self._tab()
        if tab is None:
            return
        ranges = tab.text.tag_ranges("sel")
        content = tab.content()
        replaced = False
        if ranges:
            s, e = self._offset(ranges[0]), self._offset(ranges[1])
            pat = self._pattern()
            if pat:
                m = pat.match(content, s, e)
                if m and m.end() == e:
                    tab.text.delete(ranges[0], ranges[1])
                    tab.text.insert(ranges[0], self._replacement(m))
                    replaced = True
        if not replaced:
            self.find_next()
            ranges = tab.text.tag_ranges("sel")
            if not ranges:
                return
            s, e = self._offset(ranges[0]), self._offset(ranges[1])
            content = tab.content()
            pat = self._pattern()
            if pat:
                m = pat.match(content, s, e)
                if m and m.end() == e:
                    tab.text.delete(ranges[0], ranges[1])
                    tab.text.insert(ranges[0], self._replacement(m))
        self.highlight_all()

    def replace_all(self):
        tab = self._tab()
        if tab is None:
            return
        content = tab.content()
        matches = self._matches(content)
        if not matches:
            self.count_var.set("Nothing to replace")
            return
        pieces = []
        cursor = 0
        for m in matches:
            pieces.append(content[cursor:m.start()])
            pieces.append(self._replacement(m))
            cursor = m.end()
        pieces.append(content[cursor:])
        tab.clear_find_tags()
        tab.text.delete("1.0", "end")
        tab.text.insert("1.0", "".join(pieces))
        tab.text.edit_modified(False)
        self.count_var.set(f"Replaced {len(matches)} match(es)")
        self.app.on_tab_modified(tab)

    def close(self):
        tab = self._tab()
        if tab:
            tab.clear_find_tags()
        self.app.find_dialog = None
        self.top.destroy()


class FontDialog:
    def __init__(self, app):
        self.app = app
        c = app.colors
        self.top = tk.Toplevel(app.root)
        self.top.title("Font")
        self.top.transient(app.root)
        self.top.resizable(False, False)
        self.top.configure(bg=c["app_bg"])

        current = app.state["font"]
        self.size_var = tk.StringVar(value=str(current["size"]))
        self.bold_var = tk.BooleanVar(value=current["bold"])
        self.italic_var = tk.BooleanVar(value=current["italic"])

        frm = ttk.Frame(self.top, padding=12)
        frm.grid(row=0, column=0, sticky="nsew")

        ttk.Label(frm, text="Font:").grid(row=0, column=0, sticky="nw")
        families = sorted(set(tkfont.families()))
        self.listbox = tk.Listbox(
            frm,
            height=8,
            width=24,
            bg=c["field_bg"],
            fg=c["fg"],
            selectbackground=c["select_bg"],
            selectforeground=c["select_fg"],
            relief="flat",
            exportselection=False,
        )
        for family in families:
            self.listbox.insert(tk.END, family)
        if current["family"] in families:
            idx = families.index(current["family"])
            self.listbox.selection_set(idx)
            self.listbox.see(idx)
        self.listbox.grid(row=1, column=0, rowspan=3, sticky="nsew", padx=(0, 10))

        ttk.Label(frm, text="Size:").grid(row=0, column=1, sticky="w")
        ttk.Entry(frm, textvariable=self.size_var, width=8).grid(row=0, column=2, sticky="w")
        ttk.Checkbutton(frm, text="Bold", variable=self.bold_var).grid(row=1, column=1, columnspan=2, sticky="w")
        ttk.Checkbutton(frm, text="Italic", variable=self.italic_var).grid(row=2, column=1, columnspan=2, sticky="w")

        btns = ttk.Frame(frm)
        btns.grid(row=4, column=0, columnspan=3, sticky="e", pady=(10, 0))
        app.make_button(btns, "Cancel", self.top.destroy, kind="ghost", height=26,
                        parent_bg=c["app_bg"]).grid(row=0, column=0, padx=(0, 6))
        app.make_button(btns, "Apply", self.apply, kind="primary", height=26,
                        parent_bg=c["app_bg"]).grid(row=0, column=1)

        self.top.bind("<Escape>", lambda e: self.top.destroy())

    def refresh_theme(self):
        _refresh_dialog_colors(self.top, self.app)

    def apply(self):
        selection = self.listbox.curselection()
        family = self.listbox.get(selection[0]) if selection else self.app.state["font"]["family"]
        try:
            size = int(self.size_var.get())
        except ValueError:
            messagebox.showerror("Slate", "Font size must be a number.", parent=self.top)
            return
        self.app.set_font(family, size, self.bold_var.get(), self.italic_var.get())
        self.top.destroy()


class SettingsDialog:
    """ VS Code-style motion / caret settings for Slate."""

    def __init__(self, app):
        self.app = app
        c = app.colors
        s = app.state
        self.top = tk.Toplevel(app.root)
        self.top.title("Settings")
        self.top.transient(app.root)
        self.top.resizable(False, False)
        self.top.configure(bg=c["app_bg"])
        self.top.protocol("WM_DELETE_WINDOW", self.top.destroy)

        self.caret_var = tk.BooleanVar(value=bool(s.get("cursor_smooth_caret", True)))
        self.blink_var = tk.StringVar(value=s.get("cursor_blinking", "smooth"))
        self.editor_scroll_var = tk.BooleanVar(
            value=bool(s.get("editor_smooth_scrolling", True))
        )
        self.list_scroll_var = tk.BooleanVar(
            value=bool(s.get("list_smooth_scrolling", True))
        )
        self.motion_var = tk.BooleanVar(value=bool(s.get("ui_motion", True)))
        self.speed_var = tk.DoubleVar(value=float(s.get("animation_speed", 1.0)))
        self.auto_save_var = tk.BooleanVar(value=bool(s.get("auto_save", True)))
        self.auto_save_interval_var = tk.IntVar(value=int(s.get("auto_save_interval", 5)))
        self.zoom_per_tab_var = tk.BooleanVar(value=bool(s.get("zoom_per_tab", True)))

        outer = ttk.Frame(self.top, padding=14)
        outer.grid(row=0, column=0, sticky="nsew")

        def section(parent, title, row):
            tk.Label(
                parent, text=title, bg=c["app_bg"], fg=c["accent"],
                font=("Segoe UI", 9, "bold"),
            ).grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 4))

        section(outer, "Editor", 0)
        self._check(
            outer, 1, "Editor: Cursor Smooth Caret Animation", self.caret_var
        )
        self._combo(
            outer,
            2,
            "Editor: Cursor Blinking",
            self.blink_var,
            ["smooth", "blink", "phase", "expand", "solid"],
        )
        self._check(
            outer, 3, "Editor: Smooth Scrolling", self.editor_scroll_var
        )

        section(outer, "Workbench", 4)
        self._check(
            outer, 5, "Workbench › List: Smooth Scrolling", self.list_scroll_var
        )

        section(outer, "Appearance", 6)
        self._check(outer, 7, "UI Motion (animations everywhere)", self.motion_var)
        tk.Label(outer, text="Animation speed", bg=c["app_bg"], fg=c["fg"]).grid(
            row=8, column=0, sticky="w"
        )
        tk.Scale(
            outer,
            from_=0.4,
            to_=2.0,
            resolution=0.1,
            orient="horizontal",
            variable=self.speed_var,
            bg=c["app_bg"],
            fg=c["fg"],
            highlightbackground=c["app_bg"],
            troughcolor=c["button_bg"],
            length=220,
            showvalue=True,
        ).grid(row=8, column=1, columnspan=2, sticky="w")

        section(outer, "Files", 9)
        self._check(outer, 10, "Auto Save", self.auto_save_var)
        tk.Label(outer, text="Auto Save Interval (seconds)", bg=c["app_bg"], fg=c["fg"]).grid(
            row=11, column=0, sticky="w"
        )
        tk.Scale(
            outer,
            from_=1,
            to_=60,
            resolution=1,
            orient="horizontal",
            variable=self.auto_save_interval_var,
            bg=c["app_bg"],
            fg=c["fg"],
            highlightbackground=c["app_bg"],
            troughcolor=c["button_bg"],
            length=220,
            showvalue=True,
        ).grid(row=11, column=1, columnspan=2, sticky="w")

        section(outer, "Editor", 12)
        self._check(outer, 13, "Zoom Per Tab", self.zoom_per_tab_var)

        btns = ttk.Frame(outer)
        btns.grid(row=9, column=0, columnspan=3, sticky="e", pady=(14, 0))
        app.make_button(btns, "Cancel", self.top.destroy, kind="ghost",
                        height=28, parent_bg=c["app_bg"]).grid(row=0, column=0, padx=(0, 6))
        app.make_button(btns, "OK", self._ok, kind="primary",
                        height=28, parent_bg=c["app_bg"]).grid(row=0, column=1)

        self.top.bind("<Escape>", lambda e: self.top.destroy())

    def refresh_theme(self):
        _refresh_dialog_colors(self.top, self.app)

    def _check(self, parent, row, text, variable):
        tk.Label(parent, text=text, bg=self.app.colors["app_bg"],
                 fg=self.app.colors["fg"]).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Checkbutton(parent, variable=variable).grid(row=row, column=1, sticky="w")

    def _combo(self, parent, row, text, variable, values):
        tk.Label(parent, text=text, bg=self.app.colors["app_bg"],
                 fg=self.app.colors["fg"]).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Combobox(
            parent, textvariable=variable, values=values, state="readonly", width=14
        ).grid(row=row, column=1, sticky="w")

    def _ok(self):
        s = self.app.state
        s["cursor_smooth_caret"] = bool(self.caret_var.get())
        s["cursor_blinking"] = self.blink_var.get()
        s["editor_smooth_scrolling"] = bool(self.editor_scroll_var.get())
        s["list_smooth_scrolling"] = bool(self.list_scroll_var.get())
        s["ui_motion"] = bool(self.motion_var.get())
        s["animation_speed"] = float(self.speed_var.get())
        s["auto_save"] = bool(self.auto_save_var.get())
        s["auto_save_interval"] = int(self.auto_save_interval_var.get())
        s["zoom_per_tab"] = bool(self.zoom_per_tab_var.get())
        self.app.apply_settings()
        self.top.destroy()
