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
from .syntax import detect_language, get_rules, get_file_icon
from .widgets import SlimScrollbar

HISTORY_MAX = 200
HISTORY_WINDOW = timedelta(hours=1)
HISTORY_DEBOUNCE_MS = 1200
TAIL_POLL_MS = 800
TYPING_WINDOW_SECONDS = 3.0
TYPING_REFRESH_MS = 200


def fix_surrogate_pairs(text):
    """Combine UTF-16 surrogate pairs (emoji typed via Win+. picker on Tk 8.6
    arrives as two halves) into single code points; lone surrogates become U+FFFD."""
    if not text or not any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        return text
    out = []
    i = 0
    while i < len(text):
        o = ord(text[i])
        if 0xD800 <= o <= 0xDBFF and i + 1 < len(text) and 0xDC00 <= ord(text[i + 1]) <= 0xDFFF:
            out.append(chr(0x10000 + ((o - 0xD800) << 10) + (ord(text[i + 1]) - 0xDC00)))
            i += 2
        elif 0xD800 <= o <= 0xDFFF:
            out.append("\ufffd")
            i += 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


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
        zoom_level=0,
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
        self.zoom_level = zoom_level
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

        # Syntax tags will be configured in _configure_syntax_tags
        self._configure_syntax_tags(c)

        self.text.insert("1.0", content)
        if self.typewriter:
            self.text.tag_add("dimmed", "1.0", "end")
        self.text.edit_modified(False)

        # Syntax highlighting
        self.language = detect_language(self.path, content)
        self.file_icon = get_file_icon(self.language)
        self._highlight_after = None
        self._configure_syntax_tags(c)

        self.caret = SmoothCaret(
            self.text, c, app.state, is_active=lambda: self.app.active_tab is self
        )
        self.caret.set_native(not self.caret.enabled())

        self._scroll_after = None
        self._pending_high_surrogate = ""
        self._alt_click_pending = False
        self._bind_events()

        # Multi-cursor support
        self.cursors = []  # list of (line, col) for each cursor
        self._multi_cursor_active = False
        self._multi_cursor_tag = "multicursor"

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
        self.text.bind("<Alt-Button-1>", self._add_cursor_at_click)
        self.text.bind("<Control-d>", self._select_next_occurrence)
        self.text.bind("<Escape>", self._clear_multi_cursor)
        self.text.bind("<Configure>", lambda e: self.redraw_gutter())
        # NOTE: bracket handling lives inside _on_key_press. Binding "<Key>"
        # separately would replace the "<KeyPress>" binding (same sequence)
        # and silently disable typing-speed/multi-cursor handling.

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

    # -------------------------------------------------------- multi-cursor
    def _add_cursor_at_click(self, event=None):
        """Alt+Click: add a cursor at the clicked position."""
        if event is None:
            return "break"
        text = self.text
        index = text.index(f"@{event.x},{event.y}")
        # The ButtonRelease that ends this Alt+Click must not clear the
        # multi-cursor set (modifier-state bits are unreliable on Windows).
        self._alt_click_pending = True
        self._add_cursor(index)
        return "break"

    def _add_cursor(self, index):
        """Add a cursor at the given index."""
        text = self.text
        index = text.index(index)  # canonical form, for reliable dedupe
        if not self._multi_cursor_active:
            # First extra cursor - save main cursor position
            main = text.index("insert")
            self.cursors = [main]
            self._multi_cursor_active = True
            self._setup_multi_cursor_tags()

        if index not in self.cursors:
            self.cursors.append(index)
            self._update_multi_cursor_display()

    def _setup_multi_cursor_tags(self):
        """Configure tags for multi-cursor display."""
        c = self.app.colors
        self.text.tag_configure(self._multi_cursor_tag, background=c["accent"])
        self.text.tag_configure("multicursor_caret", background=c["cursor"])

    def _update_multi_cursor_display(self):
        """Update visual indicators for all cursors."""
        text = self.text
        text.tag_remove(self._multi_cursor_tag, "1.0", "end")
        text.tag_remove("multicursor_caret", "1.0", "end")
        for idx in self.cursors:
            line, col = idx.split(".")
            end = f"{line}.{int(col) + 1}"
            text.tag_add(self._multi_cursor_tag, idx, end)
            # Draw caret-like indicator
            text.tag_add("multicursor_caret", idx, idx)

    def _clear_multi_cursor(self, event=None):
        """Escape: clear all extra cursors."""
        if self._multi_cursor_active:
            self.text.tag_remove(self._multi_cursor_tag, "1.0", "end")
            self.text.tag_remove("multicursor_caret", "1.0", "end")
            self.cursors = []
            self._multi_cursor_active = False
        return "break"

    def _select_next_occurrence(self, event=None):
        """Ctrl+D: select next occurrence of current word/selection."""
        text = self.text
        # If there's a selection, use it as the search term
        if text.tag_ranges("sel"):
            sel_start = text.index("sel.first")
            sel_end = text.index("sel.last")
            search_text = text.get(sel_start, sel_end)
            if "\n" in search_text:
                return "break"
        else:
            # No selection - select current word
            index = text.index("insert")
            line, col = index.split(".")
            line_start = f"{line}.0"
            line_end = f"{line}.end"
            line_text = text.get(line_start, line_end)
            col = int(col)
            # Find word boundaries
            import re
            word_match = None
            for m in re.finditer(r"\w+", line_text):
                if m.start() <= col <= m.end():
                    word_match = m
                    break
            if not word_match:
                return "break"
            search_text = word_match.group()
            sel_start = f"{line}.{word_match.start()}"
            sel_end = f"{line}.{word_match.end()}"
            text.tag_remove("sel", "1.0", "end")
            text.tag_add("sel", sel_start, sel_end)
            text.mark_set("insert", sel_end)

        # Find next occurrence after current selection
        content = text.get("1.0", "end")
        start_offset = text.count("1.0", sel_end, "chars")[0]
        idx = content.find(search_text, start_offset)
        if idx == -1:
            # Wrap around
            idx = content.find(search_text)
            if idx == -1:
                return "break"

        new_start = text.index(f"1.0+{idx}c")
        new_end = text.index(f"1.0+{idx + len(search_text)}c")

        if self._multi_cursor_active:
            # Add as new cursor
            self._add_cursor(new_start)
            text.tag_add("sel", new_start, new_end)
        else:
            # Enter multi-cursor mode: keep current selection, add new one
            self._add_cursor(text.index("insert"))
            # Also add the new occurrence as a cursor
            self._add_cursor(new_start)
            text.tag_add("sel", new_start, new_end)

        return "break"

    def _on_ctrl_wheel(self, event=None):
        if event.delta > 0:
            self.app.zoom(1)
        else:
            self.app.zoom(-1)
        return "break"

    # -------------------------------------------------------- bracket matching
    BRACKET_PAIRS = {
        "(": ")",
        "[": "]",
        "{": "}",
        '"': '"',
        "'": "'",
        "`": "`",
    }

    def _on_key_for_brackets(self, event=None):
        """Auto-close brackets and quotes."""
        if event is None:
            return None
        char = event.char
        if char not in self.BRACKET_PAIRS:
            return None

        text = self.text
        # Don't auto-close if there's a selection (wrap selection instead)
        if text.tag_ranges("sel"):
            return self._wrap_selection_with_brackets(char)

        insert = text.index("insert")
        # Check if next char is the closing bracket - if so, skip over it
        next_char = text.get(insert, f"{insert}+1c")
        if next_char == self.BRACKET_PAIRS[char]:
            text.mark_set("insert", f"{insert}+1c")
            return "break"

        # Insert both opening and closing bracket
        closing = self.BRACKET_PAIRS[char]
        text.insert(insert, char + closing)
        text.mark_set("insert", f"{insert}+1c")
        return "break"

    def _wrap_selection_with_brackets(self, opening):
        """Wrap current selection with bracket pair."""
        text = self.text
        closing = self.BRACKET_PAIRS[opening]
        sel_start = text.index("sel.first")
        sel_end = text.index("sel.last")
        selected = text.get(sel_start, sel_end)
        text.delete(sel_start, sel_end)
        text.insert(sel_start, opening + selected + closing)
        # Restore selection around the wrapped content
        text.tag_remove("sel", "1.0", "end")
        text.tag_add("sel", sel_start, f"{sel_start}+{len(opening)+len(selected)+len(closing)}c")
        text.mark_set("insert", sel_end)
        return "break"

    def _on_key_press(self, event=None):
        if event is None:
            return None

        raw = event.char or ""

        # --- Emoji via Windows picker / IME: Tk 8.6 delivers astral chars as
        # UTF-16 surrogate halves in separate events. Buffer a high half,
        # combine it with the following low half, and insert manually so the
        # lone halves never reach the Text class binding.
        if self._pending_high_surrogate:
            high = self._pending_high_surrogate
            self._pending_high_surrogate = ""
            if len(raw) == 1 and 0xDC00 <= ord(raw) <= 0xDFFF:
                combined = chr(0x10000 + ((ord(high) - 0xD800) << 10) + (ord(raw) - 0xDC00))
                return self._insert_typed_text(combined)
            # Not a low half: drop the lone surrogate, process this key below.
        if len(raw) == 1 and 0xD800 <= ord(raw) <= 0xDBFF:
            self._pending_high_surrogate = raw
            return "break"

        char = fix_surrogate_pairs(raw)
        if char != raw and char:
            # Pair arrived inside a single event: insert the combined char.
            return self._insert_typed_text(char)

        # --- Multi-cursor keys: every cursor must get the edit, and the
        # cursor list must be moved along with it (otherwise stale positions
        # make the next keystroke land in the wrong place / duplicated).
        if self._multi_cursor_active:
            if event.keysym in ("Return", "KP_Enter"):
                return self._multi_cursor_insert("\n")
            if event.keysym == "Tab":
                return self._multi_cursor_insert("\t")
            if event.keysym in ("BackSpace", "Delete"):
                return self._multi_cursor_delete(event.keysym == "BackSpace")
            if event.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next"):
                # Movement collapses to the main cursor (VS Code behaviour
                # for plain arrows); keeping stale cursors would corrupt edits.
                self._clear_multi_cursor()
                return None
            if char and char.isprintable():
                return self._multi_cursor_insert(char)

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
        # Bracket auto-close runs after typing-speed recording, in the same
        # handler (a separate "<Key>" bind would replace this binding).
        if char and char in self.BRACKET_PAIRS:
            return self._on_key_for_brackets(event)
        return None

    def _insert_typed_text(self, char):
        """Manually insert typed text (emoji path): replaces any selection,
        honours multi-cursor, and prevents the default class insertion."""
        self._record_typing(char)
        if self._multi_cursor_active:
            return self._multi_cursor_insert(char)
        text = self.text
        if text.tag_ranges("sel"):
            start, end = text.index("sel.first"), text.index("sel.last")
            text.delete(start, end)
            text.mark_set("insert", start)
        pos = text.index("insert")
        # Right-gravity mark lands after the inserted text regardless of
        # Tcl char counting for astral characters.
        text.mark_set("_typed_tmp", pos)
        text.mark_gravity("_typed_tmp", "right")
        text.insert(pos, char)
        text.mark_set("insert", text.index("_typed_tmp"))
        text.mark_unset("_typed_tmp")
        return "break"

    def _record_typing(self, char):
        now = time.monotonic()
        self._typing_events.append((now, len(char)))
        if self._last_type_time is not None:
            gap = min(max(now - self._last_type_time, 0.0), TYPING_WINDOW_SECONDS)
            self._session_active += gap
        self._last_type_time = now
        self._session_keys += 1
        self._session_net = max(0, self._session_net + len(char))
        self._prune_typing(now)
        self._schedule_wpm_refresh()
        if self.app.active_tab is self:
            self.app.update_statusbar()

    # --------------------------------------------------------------- content
    def content(self):
        return fix_surrogate_pairs(self.text.get("1.0", "end-1c"))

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
            self.language = detect_language(self.path, self.content())
            self.file_icon = get_file_icon(self.language)
            self._schedule_highlight()

    def clear_find_tags(self):
        self.text.tag_remove("find_match", "1.0", "end")

    # --------------------------------------------------------------- typing speed
    def _edit_points(self):
        """(start, end) ranges to edit at: selection ranges if any (Ctrl+D
        occurrences), otherwise one empty range per cursor."""
        text = self.text
        sel = text.tag_ranges("sel")
        if sel:
            return [
                (text.index(sel[i]), text.index(sel[i + 1]))
                for i in range(0, len(sel), 2)
            ]
        return [(text.index(p), text.index(p)) for p in self.cursors]

    def _multi_cursor_insert(self, char):
        """Insert char at every cursor, replacing selection ranges if present.
        Cursors are advanced past the inserted text (right-gravity mark, so
        astral characters are handled correctly)."""
        text = self.text
        bracket_pair = (
            len(char) == 1
            and char in self.BRACKET_PAIRS
            and not text.tag_ranges("sel")
        )
        points = sorted(
            {p for p in self._edit_points()}, key=lambda p: text.index(p[0])
        )
        text.tag_remove("sel", "1.0", "end")
        # Track each point with a right-gravity mark for the whole edit: a
        # recorded "line.col" string goes stale when an earlier point inserts
        # or deletes a newline and shifts all later line numbers.
        marks = []
        for i, (start, _end) in enumerate(points):
            mark = f"_mc_tmp_{i}"
            text.mark_set(mark, start)
            text.mark_gravity(mark, "right")
            marks.append(mark)
        # Reverse order: edits at later positions don't shift earlier ones
        # (their stored range strings stay valid throughout).
        for i in range(len(points) - 1, -1, -1):
            start, end = points[i]
            cur = text.index(marks[i])
            if end != start:
                text.delete(cur, end)
            if bracket_pair:
                text.insert(text.index(marks[i]), char + self.BRACKET_PAIRS[char])
            else:
                text.insert(text.index(marks[i]), char)

        new_cursors = []
        for i, mark in enumerate(marks):
            idx = text.index(f"{mark}-1c") if bracket_pair else text.index(mark)
            text.mark_unset(mark)
            new_cursors.append(idx)

        self.cursors = sorted(new_cursors, key=lambda p: text.index(p))
        self._multi_cursor_active = True
        self._update_multi_cursor_display()
        if self.cursors:
            text.mark_set("insert", self.cursors[-1])
            text.see(self.cursors[-1])
        return "break"

    def _multi_cursor_delete(self, is_backspace):
        """Delete at all cursor positions (backspace or delete); with a
        selection, deletes the selected ranges (VS Code behaviour)."""
        text = self.text
        has_sel = bool(text.tag_ranges("sel"))
        points = sorted(
            {p for p in self._edit_points()}, key=lambda p: text.index(p[0])
        )
        text.tag_remove("sel", "1.0", "end")
        # Mark each point's intended final position up front and let the
        # marks ride through the edits (line numbers shift as we delete).
        ranges = []  # (del_start, del_end) per point, computed pre-edit
        marks = []
        for i, (start, end) in enumerate(points):
            if has_sel:
                del_start, del_end = start, end
                final = start
            else:
                line, col = (int(v) for v in start.split("."))
                if is_backspace and col == 0 and line > 1:
                    del_start, del_end = text.index(f"{line - 1}.end"), start
                    final = del_start
                elif is_backspace and col > 0:
                    del_start, del_end = text.index(f"{start}-1c"), start
                    final = del_start
                elif is_backspace:
                    del_start = del_end = start
                    final = start
                else:
                    del_start, del_end = start, text.index(f"{start}+1c")
                    final = start
            mark = f"_mc_del_{i}"
            text.mark_set(mark, final)
            marks.append(mark)
            ranges.append((del_start, del_end))

        for del_start, del_end in reversed(ranges):
            if del_end != del_start:
                text.delete(del_start, del_end)

        new_cursors = []
        for mark in marks:
            new_cursors.append(text.index(mark))
            text.mark_unset(mark)

        self.cursors = sorted(new_cursors, key=lambda p: text.index(p))
        self._update_multi_cursor_display()
        if self.cursors:
            text.mark_set("insert", self.cursors[-1])
            text.see(self.cursors[-1])
        return "break"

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
        self.text.tag_configure("bracket_match", background=colors.get("match_bg", "#3A3D41"))
        self._configure_syntax_tags(colors)
        self.gutter.configure(bg=colors["gutter_bg"])
        self.vscroll.set_colors(colors, bg=colors["text_bg"])
        self.hscroll.set_colors(colors, bg=colors["text_bg"])
        self.caret.set_colors(colors)
        self._schedule_highlight()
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

    # -------------------------------------------------------- syntax highlighting
    def _configure_syntax_tags(self, colors):
        """Create/update text tags for syntax highlighting."""
        tag_colors = {
            "keyword": colors.get("keyword", colors["accent"]),
            "function": colors.get("function", "#DCDCAA"),
            "string": colors.get("string", "#CE9178"),
            "number": colors.get("number", "#B5CEA8"),
            "comment": colors.get("comment", colors["muted"]),
            "type": colors.get("type", "#4EC9B0"),
            "operator": colors.get("operator", colors["fg"]),
            "constant": colors.get("constant", "#569CD6"),
            "variable": colors.get("variable", "#9CDCFE"),
            "tag": colors.get("tag", "#569CD6"),
            "attribute": colors.get("attribute", "#9CDCFE"),
            "regex": colors.get("regex", "#D16969"),
            "escape": colors.get("escape", "#D7BA7D"),
        }
        for tag, color in tag_colors.items():
            self.text.tag_configure(tag, foreground=color)

    def _schedule_highlight(self):
        """Debounced syntax highlight."""
        if self._highlight_after is not None:
            try:
                self.frame.after_cancel(self._highlight_after)
            except tk.TclError:
                pass
        self._highlight_after = self.frame.after(150, self._do_highlight)

    def _do_highlight(self):
        """Run syntax highlighting on visible lines + a buffer."""
        if not self.frame.winfo_exists():
            return
        self._highlight_after = None
        try:
            first = int(self.text.index("@0,0").split(".")[0])
            last = int(self.text.index(f"@0,{self.text.winfo_height()}").split(".")[0])
        except (tk.TclError, ValueError):
            first, last = 1, int(self.text.index("end-1c").split(".")[0])

        # Expand range slightly for context
        first = max(1, first - 10)
        last = min(int(self.text.index("end-1c").split(".")[0]), last + 10)

        content = self.text.get(f"{first}.0", f"{last + 1}.0")
        rules = get_rules(self.language)
        if not rules:
            return

        # Remove existing syntax tags in range (except selection/find/currentline)
        for tag in ["keyword", "function", "string", "number", "comment", "type",
                    "operator", "constant", "variable", "tag", "attribute", "regex", "escape"]:
            self.text.tag_remove(tag, f"{first}.0", f"{last + 1}.0")

        # Apply rules
        for rule in sorted(rules, key=lambda r: r.priority):
            for match in rule.pattern.finditer(content):
                start, end = match.span()
                # If rule has capture group, use group 1 for function names
                if rule.pattern.groups >= 1 and rule.tag == "function":
                    for i in range(1, rule.pattern.groups + 1):
                        g_start, g_end = match.span(i)
                        if g_start >= 0:
                            s = self.text.index(f"{first}.0+{start + g_start}c")
                            e = self.text.index(f"{first}.0+{start + g_end}c")
                            self.text.tag_add(rule.tag, s, e)
                else:
                    s = self.text.index(f"{first}.0+{start}c")
                    e = self.text.index(f"{first}.0+{end}c")
                    self.text.tag_add(rule.tag, s, e)

        # Ensure syntax tags stay under selection/find/currentline
        self.text.tag_lower("keyword")
        self.text.tag_lower("function")
        self.text.tag_lower("string")
        self.text.tag_lower("number")
        self.text.tag_lower("comment")
        self.text.tag_lower("type")
        self.text.tag_lower("operator")
        self.text.tag_lower("constant")
        self.text.tag_lower("variable")
        self.text.tag_lower("tag")
        self.text.tag_lower("attribute")
        self.text.tag_lower("regex")
        self.text.tag_lower("escape")

    def _on_modified(self, event=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            before = self.dirty
            self.refresh_dirty()
            self.caret.target_changed()
            self.redraw_gutter()
            self._schedule_gutter_redraw()
            self._schedule_highlight()
            if not self._restoring:
                self._schedule_history_capture()
                self.app.request_state_save()
            if before != self.dirty:
                self.app.on_tab_modified(self)
            else:
                self.app.update_statusbar()
                self.app.update_bookmark_cursor(self)

    def activate(self):
        self.caret.activate()

    def deactivate(self):
        self.caret.hide()

    def cancel_animations(self):
        self.deactivate()
        if self._cursor_after is not None:
            try:
                self.frame.after_cancel(self._cursor_after)
            except tk.TclError:
                pass
            self._cursor_after = None
        if self._scroll_after is not None:
            try:
                self.frame.after_cancel(self._scroll_after)
            except tk.TclError:
                pass
            self._scroll_after = None
        if self._highlight_after is not None:
            try:
                self.frame.after_cancel(self._highlight_after)
            except tk.TclError:
                pass
            self._highlight_after = None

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
            "zoom_level": self.zoom_level,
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
        # Clear multi-cursor on a normal (non-Alt) click. The release that
        # ends an Alt+Click is flagged in _add_cursor_at_click so it does
        # not clear the cursors it just added.
        if event and event.type == tk.EventType.ButtonRelease:
            if getattr(self, "_alt_click_pending", False):
                self._alt_click_pending = False
            elif self._multi_cursor_active:
                self._clear_multi_cursor()
        line, _ = self.cursor()
        self.text.tag_remove("currentline", "1.0", "end")
        self.text.tag_add("currentline", f"{line}.0", f"{line + 1}.0")
        if self.typewriter:
            self.text.tag_raise("currentline")
        else:
            self.text.tag_lower("currentline")
        self.text.tag_raise("sel")
        self.text.tag_raise("find_match")
        self._highlight_matching_bracket()
        self.caret.target_changed()
        self.center_current_line()
        self._schedule_gutter_redraw()
        self.app.update_statusbar()
        self.app.update_bookmark_cursor(self)

    def _highlight_matching_bracket(self):
        """Highlight the matching bracket when cursor is next to one."""
        text = self.text
        text.tag_remove("bracket_match", "1.0", "end")
        insert = text.index("insert")
        line, col = insert.split(".")
        col = int(col)

        # Check char before cursor
        if col > 0:
            before = text.get(f"{line}.{col-1}", insert)
            if before in self.BRACKET_PAIRS:
                match = self._find_matching_bracket(before, insert, forward=True)
                if match:
                    text.tag_add("bracket_match", match, f"{match}+1c")
                    text.tag_configure("bracket_match", background=self.app.colors.get("match_bg", "#3A3D41"))
                    return
            if before in self.BRACKET_PAIRS.values():
                match = self._find_matching_bracket(before, insert, forward=False)
                if match:
                    text.tag_add("bracket_match", match, f"{match}+1c")
                    text.tag_configure("bracket_match", background=self.app.colors.get("match_bg", "#3A3D41"))
                    return

        # Check char at cursor
        at_cursor = text.get(insert, f"{insert}+1c")
        if at_cursor in self.BRACKET_PAIRS:
            match = self._find_matching_bracket(at_cursor, insert, forward=True)
            if match:
                text.tag_add("bracket_match", match, f"{match}+1c")
                text.tag_configure("bracket_match", background=self.app.colors.get("match_bg", "#3A3D41"))
        elif at_cursor in self.BRACKET_PAIRS.values():
            match = self._find_matching_bracket(at_cursor, insert, forward=False)
            if match:
                text.tag_add("bracket_match", match, f"{match}+1c")
                text.tag_configure("bracket_match", background=self.app.colors.get("match_bg", "#3A3D41"))

    def _find_matching_bracket(self, bracket, start_index, forward=True):
        """Find matching bracket position."""
        text = self.text
        pairs = {v: k for k, v in self.BRACKET_PAIRS.items()}
        pairs.update(self.BRACKET_PAIRS)

        if bracket not in pairs:
            return None

        target = pairs[bracket]
        is_opening = bracket in self.BRACKET_PAIRS
        depth = 1

        content = text.get("1.0", "end")
        start_offset = text.count("1.0", start_index, "chars")[0]

        if forward:
            search_range = content[start_offset + 1:]
            for i, ch in enumerate(search_range):
                if ch == bracket:
                    depth += 1
                elif ch == target:
                    depth -= 1
                    if depth == 0:
                        return text.index(f"1.0+{start_offset + 1 + i}c")
        else:
            search_range = content[:start_offset]
            for i in range(len(search_range) - 1, -1, -1):
                ch = search_range[i]
                if ch == target:
                    depth += 1
                elif ch == bracket:
                    depth -= 1
                    if depth == 0:
                        return text.index(f"1.0+{i}c")
        return None
