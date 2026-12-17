"""A single editor tab in Slate, with VS Code-like motion and gutter."""

import codecs
import re
import time
import tkinter as tk
from collections import deque
from datetime import datetime, timedelta
from tkinter import ttk
from pathlib import Path

from .caret import SmoothCaret
from .state import new_id
from .widgets import SlimScrollbar

HISTORY_MAX = 200
HISTORY_WINDOW = timedelta(hours=1)
HISTORY_DEBOUNCE_MS = 1200
TAIL_POLL_MS = 800
TYPING_WINDOW_SECONDS = 3.0
TYPING_REFRESH_MS = 200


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
        scroll_top=None,
    ):
        self.app = app
        self.id = tab_id or new_id()
        self.path = path
        self.label = label or (Path(path).name if path else "Untitled")
        self.encoding = encoding
        self.line_ending = line_ending
        self.typewriter = bool(app.state.get("typewriter_mode", False))
        self.live_tail = False
        self._tail_after = None
        self._tail_offset = 0
        self._tail_decoder = None
        self._restoring = False
        self._history_after = None
        self._typing_events = deque()
        self._wpm_after = None
        self._gutter_pending = False
        self._session_net = 0
        self._session_keys = 0
        self._session_active = 0.0
        self._last_type_time = None
        _before = content.split("\n")[:max(0, line - 1)]
        _start_offset = sum(len(part) + 1 for part in _before) + max(0, column)
        self.history = [{
            "time": datetime.now(),
            "text": content,
            "cursor": _start_offset,
        }]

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
            padx=16,
            pady=10,
            spacing3=2,
            tabs="4c",
        )
        self.vscroll = SlimScrollbar(
            self.frame, orient="vertical", command=self.text.yview_moveto,
            colors=c, bg=c["text_bg"],
        )
        self.hscroll = SlimScrollbar(
            self.frame, orient="horizontal", command=self.text.xview_moveto,
            colors=c, bg=c["text_bg"],
        )
        self.text.configure(yscrollcommand=self._on_yview, xscrollcommand=self.hscroll.set)

        self.text.grid(row=0, column=1, sticky="nsew")
        self.vscroll.grid(row=0, column=2, sticky="ns")
        if not app.state["word_wrap"]:
            self.hscroll.grid(row=1, column=1, sticky="ew")

        self.gutter_font = ("Consolas", max(8, int(app.state["font"]["size"]) - 1))
        self.text.tag_configure(
            "currentline", background=c["current_line"], foreground=c["text_fg"]
        )
        self.text.tag_configure(
            "find_match", background=c["match_bg"], foreground=c["text_fg"]
        )
        self.text.tag_configure("dimmed", foreground=c["muted"])

        self.text.insert("1.0", content)
        if self.typewriter:
            self.text.tag_add("dimmed", "1.0", "end")
        self.text.edit_modified(False)

        self.caret = SmoothCaret(
            self.text, c, app.state, is_active=lambda: self.app.active_tab is self
        )
        self.caret.set_native(not self.caret.enabled())

        self._scroll_after = None
        self._bind_events()

        self._cursor_after = None
        if line > 1 or column > 0 or scroll_top is not None:
            self._cursor_after = self.frame.after_idle(
                self._restore_view, line, column, scroll_top
            )
        self.frame.after_idle(self.redraw_gutter)

    # --------------------------------------------------------------- events
    def _bind_events(self):
        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<KeyPress>", self._on_key_press)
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
        self._schedule_gutter_redraw()

    def _schedule_gutter_redraw(self):
        # dlineinfo is viewport-relative and only available for visible
        # lines, so gutter numbers must be redrawn after scrolling/layout
        # settles rather than synced as a scrolled canvas.
        if self._gutter_pending:
            return
        self._gutter_pending = True

        def _do():
            self._gutter_pending = False
            if self.frame.winfo_exists():
                self.redraw_gutter()

        self.frame.after_idle(_do)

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

    # --------------------------------------------------------------- typing speed
    def _on_key_press(self, event=None):
        if event is None:
            return None
        char = event.char or ""
        if len(char) == 1 and char.isprintable():
            delta = 1
        elif event.keysym in ("BackSpace", "Delete"):
            delta = -1
        else:
            return None
        now = time.monotonic()
        self._typing_events.append((now, delta))
        if self._last_type_time is not None:
            gap = min(max(now - self._last_type_time, 0.0), TYPING_WINDOW_SECONDS)
            self._session_active += gap
        self._last_type_time = now
        self._session_keys += 1
        self._session_net = max(0, self._session_net + delta)
        self._prune_typing(now)
        self._schedule_wpm_refresh()
        if self.app.active_tab is self:
            self.app.update_statusbar()
        return None

    def _prune_typing(self, now=None):
        now = time.monotonic() if now is None else now
        cutoff = now - TYPING_WINDOW_SECONDS
        while self._typing_events and self._typing_events[0][0] <= cutoff:
            self._typing_events.popleft()
        return max(0, sum(delta for _, delta in self._typing_events))

    def typing_wpm(self):
        chars = self._prune_typing()
        if chars <= 0:
            return 0
        count = len(self._typing_events)
        if count < 2:
            effective = 1.0
        else:
            span = time.monotonic() - self._typing_events[0][0]
            effective = span * count / (count - 1) if span > 0 else 0.5
            effective = max(0.5, min(TYPING_WINDOW_SECONDS, effective))
        return int(round(chars * 60.0 / (5.0 * effective)))

    def session_typing_wpm(self):
        if self._session_net <= 0:
            return 0
        effective = self._session_active
        if self._session_keys > 1 and effective > 0:
            effective *= self._session_keys / (self._session_keys - 1)
        effective = max(1.0, effective)
        return int(round(self._session_net * 60.0 / (5.0 * effective)))

    def _schedule_wpm_refresh(self):
        if self._wpm_after is not None:
            try:
                self.frame.after_cancel(self._wpm_after)
            except tk.TclError:
                pass
        self._wpm_after = self.frame.after(TYPING_REFRESH_MS, self._wpm_tick)

    def _wpm_tick(self):
        self._wpm_after = None
        if not self.frame.winfo_exists():
            return
        self._prune_typing()
        if self.app.active_tab is self:
            self.app.update_statusbar()
        if self._typing_events:
            self._schedule_wpm_refresh()

    # --------------------------------------------------------------- history
    def _cursor_offset(self):
        try:
            return int(self.text.count("1.0", "insert", "chars")[0])
        except (tk.TclError, ValueError, IndexError):
            return 0

    def _schedule_history_capture(self):
        if self._history_after is not None:
            try:
                self.frame.after_cancel(self._history_after)
            except tk.TclError:
                pass
        self._history_after = self.frame.after(
            HISTORY_DEBOUNCE_MS, self._capture_history_soon
        )

    def _capture_history_soon(self):
        self._history_after = None
        self.capture_history()

    def capture_history(self):
        if self._restoring or not self.frame.winfo_exists():
            return
        text = self.content()
        if self.history and self.history[-1]["text"] == text:
            self.history[-1]["cursor"] = self._cursor_offset()
            return
        self.history.append({
            "time": datetime.now(),
            "text": text,
            "cursor": self._cursor_offset(),
        })
        self.prune_history()

    def prune_history(self):
        cutoff = datetime.now() - HISTORY_WINDOW
        kept = [s for s in self.history if s["time"] >= cutoff]
        if not kept and self.history:
            kept = [self.history[-1]]
        if len(kept) > HISTORY_MAX:
            kept = kept[-HISTORY_MAX:]
        self.history = kept
        return list(self.history)

    def history_snapshots(self):
        return self.prune_history()

    def restore_snapshot(self, text, cursor_offset=0):
        self._restoring = True
        try:
            self.text.delete("1.0", "end")
            self.text.insert("1.0", text)
            self.text.edit_modified(False)
            try:
                self.text.mark_set(
                    "insert", self.text.index(f"1.0+{max(0, int(cursor_offset))}c")
                )
            except (tk.TclError, ValueError):
                pass
        finally:
            self._restoring = False
        self.refresh_dirty()
        self.redraw_gutter()
        self.caret.target_changed()
        self.app.on_tab_modified(self)
        self.capture_history()

    # --------------------------------------------------------------- typewriter
    def set_typewriter(self, enabled):
        self.typewriter = bool(enabled)
        if self.typewriter:
            self.text.tag_add("dimmed", "1.0", "end")
        else:
            self.text.tag_remove("dimmed", "1.0", "end")
        self._on_cursor_change()

    def center_current_line(self):
        if not self.typewriter:
            return
        try:
            info = self.text.dlineinfo(f"{self.cursor()[0]}.0")
            view_h = self.text.winfo_height()
            if not info or view_h <= 1:
                return
            first, last = self.text.yview()
            span = last - first
            if span <= 0:
                return
            y, h = info[1], info[3]
            target = first + ((y + h / 2) - view_h / 2) * (span / view_h)
            self.text.yview_moveto(max(0.0, min(1.0, target)))
        except tk.TclError:
            return

    # --------------------------------------------------------------- live tail
    def set_live_tail(self, enabled):
        if self._tail_after is not None:
            try:
                self.frame.after_cancel(self._tail_after)
            except tk.TclError:
                pass
            self._tail_after = None
        self.live_tail = False
        if not enabled:
            self._tail_decoder = None
            return True
        if not self.path:
            return False
        try:
            self._tail_offset = Path(self.path).stat().st_size
            self._tail_decoder = codecs.getincrementaldecoder(
                self.encoding or "utf-8"
            )(errors="replace")
        except (OSError, LookupError):
            return False
        self.live_tail = True
        self._tail_after = self.frame.after(TAIL_POLL_MS, self._tail_tick)
        return True

    def _tail_schedule(self):
        if self.live_tail:
            self._tail_after = self.frame.after(TAIL_POLL_MS, self._tail_tick)

    def _tail_tick(self):
        self._tail_after = None
        if not self.live_tail or not self.frame.winfo_exists():
            return
        try:
            if self.refresh_dirty():
                return
            size = Path(self.path).stat().st_size
            if size < self._tail_offset:
                self._tail_reload(size)
            elif size > self._tail_offset:
                with open(self.path, "rb") as fh:
                    fh.seek(self._tail_offset)
                    chunk = fh.read(size - self._tail_offset)
                self._tail_offset = size
                new_text = self._tail_decoder.decode(chunk)
                new_text = new_text.replace("\r\n", "\n").replace("\r", "\n")
                if new_text:
                    was_bottom = self.text.yview()[1] >= 0.999
                    self._restoring = True
                    try:
                        self.text.insert("end-1c", new_text)
                        self.text.edit_modified(False)
                    finally:
                        self._restoring = False
                    self.mark_clean()
                    if was_bottom:
                        self.text.see("end-1c")
                    self.app.update_statusbar()
        except (OSError, tk.TclError):
            pass
        finally:
            self._tail_schedule()

    def _tail_reload(self, size):
        content, encoding, line_ending = self.app._read_file(self.path)
        was_bottom = self.text.yview()[1] >= 0.999
        self._restoring = True
        try:
            self.text.delete("1.0", "end")
            self.text.insert("1.0", content)
            self.text.edit_modified(False)
        finally:
            self._restoring = False
        self.encoding = encoding
        self.line_ending = line_ending
        self._tail_offset = size
        self._tail_decoder = codecs.getincrementaldecoder(
            self.encoding or "utf-8"
        )(errors="replace")
        self.mark_clean()
        if was_bottom:
            self.text.see("end-1c")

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

    def _restore_view(self, line, column, scroll_top):
        self._cursor_after = None
        try:
            self.text.mark_set("insert", f"{max(1, int(line))}.{max(0, int(column))}")
            if scroll_top is not None:
                self.text.yview_moveto(max(0.0, min(1.0, float(scroll_top))))
            else:
                self.text.see("insert")
        except (tk.TclError, TypeError, ValueError):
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
        self.text.tag_configure(
            "currentline", background=colors["current_line"], foreground=colors["text_fg"]
        )
        self.text.tag_configure(
            "find_match", background=colors["match_bg"], foreground=colors["text_fg"]
        )
        self.text.tag_configure("dimmed", foreground=colors["muted"])
        self.gutter.configure(bg=colors["gutter_bg"])
        self.vscroll.set_colors(colors, bg=colors["text_bg"])
        self.hscroll.set_colors(colors, bg=colors["text_bg"])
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
        try:
            current_line = int(self.text.index("insert").split(".")[0])
        except (tk.TclError, ValueError):
            current_line = -1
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
                fill=c["fg"] if line == current_line else c["gutter_fg"],
                font=self.gutter_font,
            )
        self.gutter.create_line(
            self.gutter_width - 1, 0, self.gutter_width - 1, max_y + 20,
            fill=c["border"], width=1,
        )
        self.gutter.configure(
            scrollregion=(0, 0, self.gutter_width, max_y + 20)
        )
        try:
            self.gutter.yview_moveto(0.0)
        except tk.TclError:
            pass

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
            "scroll_top": round(float(self.text.yview()[0]), 4),
        }

    # --------------------------------------------------------------- teardown
    def destroy(self):
        self.caret.hide()
        for attr in ("_scroll_after", "_history_after", "_tail_after", "_wpm_after"):
            after_id = getattr(self, attr, None)
            if after_id is not None:
                try:
                    self.frame.after_cancel(after_id)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        self.frame.destroy()

    # -------------------------------------------------------------- handlers
    def _on_modified(self, event=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            before = self.dirty
            self.refresh_dirty()
            self.caret.target_changed()
            self.redraw_gutter()
            self._schedule_gutter_redraw()
            if not self._restoring:
                self._schedule_history_capture()
                self.app.request_state_save()
            if before != self.dirty:
                self.app.on_tab_modified(self)
            else:
                self.app.update_statusbar()
                self.app.update_bookmark_cursor(self)

    def _on_cursor_change(self, event=None):
        line, _ = self.cursor()
        self.text.tag_remove("currentline", "1.0", "end")
        self.text.tag_add("currentline", f"{line}.0", f"{line + 1}.0")
        if self.typewriter:
            self.text.tag_raise("currentline")
        else:
            self.text.tag_lower("currentline")
        self.text.tag_raise("sel")
        self.text.tag_raise("find_match")
        self.caret.target_changed()
        self.center_current_line()
        self._schedule_gutter_redraw()
        self.app.update_statusbar()
        self.app.update_bookmark_cursor(self)
