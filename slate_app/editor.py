"""A single editor tab in Slate, with VS Code-like motion and gutter."""

import re
import tkinter as tk
from tkinter import ttk
from pathlib import Path

from .caret import SmoothCaret
from .state import new_id


class EditorTab:
    def __init__(
        self,
        app,
        tab_id=None,
        path=None,
        label=None,
        content="",
        encoding="utf-8",
        line_ending="crlf",
        dirty=False,
        line=1,
        column=0,
    ):
        self.app = app
        self.id = tab_id or new_id()
        self.path = path
        self.label = label or (Path(path).name if path else "Untitled")
        self.encoding = encoding
        self.line_ending = line_ending

        if dirty:
            self._saved_snapshot = None
            self.dirty = True
        else:
            self._saved_snapshot = content
            self.dirty = False

        c = app.colors
        self.frame = ttk.Frame(app.editor_area)
        self.frame.rowconfigure(0, weight=1)
        self.frame.columnconfigure(1, weight=1)

        self.gutter_width = 52
        self.gutter = tk.Canvas(
            self.frame,
            width=self.gutter_width,
            bg=c["gutter_bg"],
            highlightthickness=0,
            bd=0,
        )
        self.gutter.grid(row=0, column=0, sticky="ns")

        self.text = tk.Text(
            self.frame,
            undo=True,
            maxundo=-1,
            wrap="word" if app.state["word_wrap"] else "none",
            font=app.font_tuple(),
            bg=c["text_bg"],
            fg=c["text_fg"],
            insertbackground=c["cursor"],
            insertwidth=0,
            selectbackground=c["select_bg"],
            selectforeground=c["select_fg"],
            relief="flat",
            borderwidth=0,
            padx=12,
            pady=8,
            spacing3=2,
            tabs="4c",
        )
        self.vscroll = ttk.Scrollbar(
            self.frame, orient="vertical", command=self.text.yview
        )
        self.hscroll = ttk.Scrollbar(
            self.frame, orient="horizontal", command=self.text.xview
        )
        self.text.configure(yscrollcommand=self._on_yview, xscrollcommand=self.hscroll.set)

        self.text.grid(row=0, column=1, sticky="nsew")
        self.vscroll.grid(row=0, column=2, sticky="ns")
        if not app.state["word_wrap"]:
            self.hscroll.grid(row=1, column=1, sticky="ew")

        self.gutter_font = ("Consolas", max(8, int(app.state["font"]["size"]) - 1))
        self.text.tag_configure("currentline", background=c["current_line"])
        self.text.tag_configure(
            "find_match", background=c["match_bg"], foreground=c["text_fg"]
        )

        self.text.insert("1.0", content)
        self.text.edit_modified(False)

        self.caret = SmoothCaret(
            self.text, c, app.state, is_active=lambda: self.app.active_tab is self
        )
        self.caret.set_native(not self.caret.enabled())

        self._scroll_after = None
        self._bind_events()

        self._cursor_after = None
        if line > 1 or column > 0:
            self._cursor_after = self.frame.after_idle(self.set_cursor, line, column)
        self.frame.after_idle(self.redraw_gutter)

    # --------------------------------------------------------------- events
    def _bind_events(self):
        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<KeyRelease>", self._on_cursor_change)
        self.text.bind("<ButtonRelease-1>", self._on_cursor_change)
        self.text.bind("<FocusIn>", self._on_focus_in)
        self.text.bind("<FocusOut>", self._on_focus_out)
        self.text.bind("<MouseWheel>", self._on_wheel)
        self.text.bind("<Control-MouseWheel>", self._on_ctrl_wheel)
        self.text.bind("<Control-BackSpace>", self._delete_prev_word)
        self.text.bind("<Configure>", lambda e: self.redraw_gutter())

    def _on_yview(self, first, last):
        self.vscroll.set(first, last)
        try:
            self.gutter.yview_moveto(float(first))
        except tk.TclError:
            pass

    def _on_focus_in(self, event=None):
        self.caret.activate()

    def _on_focus_out(self, event=None):
        self.caret.hide()

    def _on_wheel(self, event=None):
        if event is None:
            return
        smooth = self.app.state.get("editor_smooth_scrolling", True) and self.app.state.get(
            "ui_motion", True
        )
        if smooth:
            self._animate_scroll(event.delta)
            return "break"
        self._on_cursor_change()
        return None

    def _animate_scroll(self, delta):
        top, bottom = self.text.yview()
        step = 0.045 if delta > 0 else -0.045
        target = max(0.0, min(1.0, top + step))
        if self._scroll_after is not None:
            try:
                self.after_cancel(self._scroll_after)
            except tk.TclError:
                pass
        start = top
        steps = 10

        def tick(i):
            if not self.frame.winfo_exists():
                return
            t = 1 - (1 - i / steps) ** 3
            self.text.yview_moveto(start + (target - start) * t)
            self.caret.target_changed()
            if i < steps:
                self._scroll_after = self.after(14, lambda: tick(i + 1))
            else:
                self._scroll_after = None

        tick(0)

    def _delete_prev_word(self, event=None):
        """Ctrl+Backspace: delete the word (or whitespace run) before caret."""
        text = self.text
        if text.tag_ranges("sel"):
            text.delete("sel.first", "sel.last")
            return "break"

        insert = text.index("insert")
        line, col = (int(part) for part in insert.split("."))
        if line == 1 and col == 0:
            return "break"

        if col == 0 and line > 1:
            # At the start of a line: remove the newline and join the lines.
            text.delete(f"{line - 1}.end", insert)
            return "break"

        prefix = text.get(f"{line}.0", insert)
        last = None
        for match in re.finditer(r"\w+|[^\w\s]+|\s+", prefix):
            last = match
        if last is None:
            return "break"
        text.delete(f"{line}.{last.start()}", insert)
        return "break"

    def _on_ctrl_wheel(self, event=None):
        if event.delta > 0:
            self.app.zoom(1)
        else:
            self.app.zoom(-1)
        return "break"

    # --------------------------------------------------------------- content
    def content(self):
        return self.text.get("1.0", "end-1c")

    def refresh_dirty(self):
        if self._saved_snapshot is None:
            self.dirty = True
        else:
            self.dirty = self.content() != self._saved_snapshot
        return self.dirty

    def mark_clean(self, path=None):
        self._saved_snapshot = self.content()
        self.dirty = False
        if path:
            self.path = path
            self.label = Path(path).name

    def clear_find_tags(self):
        self.text.tag_remove("find_match", "1.0", "end")

    # --------------------------------------------------------------- cursor
    def cursor(self):
        line, col = self.text.index("insert").split(".")
        return int(line), int(col)

    def set_cursor(self, line, column):
        line = max(1, int(line))
        col = max(0, int(column))
        try:
            self.text.mark_set("insert", f"{line}.{col}")
            self.text.see("insert")
            self.text.focus_set()
        except tk.TclError:
            return
        self._on_cursor_change()

    def select_offsets(self, start, end):
        s = self.text.index(f"1.0+{start}c")
        e = self.text.index(f"1.0+{end}c")
        self.text.tag_remove("sel", "1.0", "end")
        self.text.tag_add("sel", s, e)
        self.text.mark_set("insert", e)
        self.text.see("insert")
        self._on_cursor_change()

    def select_indices(self, start_index, end_index):
        self.text.tag_remove("sel", "1.0", "end")
        self.text.tag_add("sel", start_index, end_index)
        self.text.mark_set("insert", end_index)
        self.text.see("insert")
        self._on_cursor_change()

    # ------------------------------------------------------------ appearance
    def apply_theme(self, colors):
        self.text.configure(
            bg=colors["text_bg"],
            fg=colors["text_fg"],
            insertbackground=colors["cursor"],
            selectbackground=colors["select_bg"],
            selectforeground=colors["select_fg"],
        )
        self.text.tag_configure("currentline", background=colors["current_line"])
        self.text.tag_configure(
            "find_match", background=colors["match_bg"], foreground=colors["text_fg"]
        )
        self.gutter.configure(bg=colors["gutter_bg"])
        self.caret.set_colors(colors)
        self.redraw_gutter()

    def apply_font(self, font_tuple):
        self.text.configure(font=font_tuple)
        self.gutter_font = ("Consolas", max(8, int(font_tuple[1]) - 1))
        self.redraw_gutter()

    def set_wrap(self, enabled):
        self.text.configure(wrap="word" if enabled else "none")
        if enabled:
            self.hscroll.grid_remove()
        else:
            self.hscroll.grid(row=1, column=1, sticky="ew")
        self.redraw_gutter()

    def apply_settings(self):
        enabled = self.caret.enabled()
        self.caret.set_native(not enabled)
        if enabled:
            self.caret.target_changed()
        else:
            self.caret.hide()

    def activate(self):
        self.caret.activate()

    def deactivate(self):
        self.caret.hide()

    def cancel_animations(self):
        self.deactivate()
        if self._cursor_after is not None:
            try:
                self.after_cancel(self._cursor_after)
            except tk.TclError:
                pass
            self._cursor_after = None
        if self._scroll_after is not None:
            try:
                self.after_cancel(self._scroll_after)
            except tk.TclError:
                pass
            self._scroll_after = None

    def redraw_gutter(self):
        if not self.gutter.winfo_exists():
            return
        self.gutter.delete("all")
        c = self.app.colors
        try:
            last_line = int(self.text.index("end-1c").split(".")[0])
        except tk.TclError:
            return
        max_y = 20
        for line in range(1, last_line + 1):
            info = self.text.dlineinfo(f"{line}.0")
            if not info:
                continue
            _, y, _, h, _ = info
            max_y = max(max_y, y + h)
            self.gutter.create_text(
                self.gutter_width - 12,
                y + h / 2,
                text=str(line),
                anchor="e",
                fill=c["gutter_fg"],
                font=self.gutter_font,
            )
        self.gutter.configure(
            scrollregion=(0, 0, self.gutter_width, max_y + 20)
        )

    def snapshot(self):
        line, col = self.cursor()
        return {
            "id": self.id,
            "path": self.path,
            "label": self.label,
            "content": self.content(),
            "encoding": self.encoding,
            "line_ending": self.line_ending,
            "dirty": self.dirty,
            "line": line,
            "column": col,
        }

    # --------------------------------------------------------------- teardown
    def destroy(self):
        self.caret.hide()
        if self._scroll_after is not None:
            try:
                self.after_cancel(self._scroll_after)
            except tk.TclError:
                pass
        self.frame.destroy()

    # -------------------------------------------------------------- handlers
    def _on_modified(self, event=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            before = self.dirty
            self.refresh_dirty()
            self.caret.target_changed()
            self.redraw_gutter()
            if before != self.dirty:
                self.app.on_tab_modified(self)
            else:
                self.app.update_statusbar()
                self.app.update_bookmark_cursor(self)

    def _on_cursor_change(self, event=None):
        line, _ = self.cursor()
        self.text.tag_remove("currentline", "1.0", "end")
        self.text.tag_add("currentline", f"{line}.0", f"{line + 1}.0")
        self.text.tag_lower("currentline")
        self.text.tag_raise("sel")
        self.text.tag_raise("find_match")
        self.caret.target_changed()
        self.app.update_statusbar()
        self.app.update_bookmark_cursor(self)
