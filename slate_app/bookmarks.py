"""The right-hand bookmark shelf: list mode and reel mode, with soft motion."""

import math
import os
import tkinter as tk
from tkinter import colorchooser, messagebox, simpledialog, ttk

from .state import new_id, now_iso
from .widgets import PopupMenu, ScrollFrame, animate_bg, cancel_bg_animation, ease_out, mix


def first_line(content, limit=120):
    for line in content.splitlines():
        if line.strip():
            text = line.strip()
            return text if len(text) <= limit else text[: limit - 1] + "…"
    return "(empty)"


class BookmarkSidebar:
    def __init__(self, app, parent):
        self.app = app
        self.parent = parent
        c = app.colors

        self.frame = tk.Frame(parent, width=app.state["sidebar_width"], bg=c["sidebar_bg"])
        self.frame.pack_propagate(False)

        self.header = tk.Frame(self.frame, bg=c["sidebar_bg"])
        self.header.pack(fill="x", padx=10, pady=(10, 6))

        self.title_lbl = tk.Label(
            self.header,
            text="BOOKMARKS",
            bg=c["sidebar_bg"],
            fg=c["muted"],
            font=("Segoe UI", 8, "bold"),
        )
        self.title_lbl.pack(side="left")

        self.mode = app.state.get("bookmark_mode", "list")
        self.list_btn = app.make_button(
            self.header, "List", command=lambda: self.set_mode("list"),
            kind="ghost", parent_bg=c["sidebar_bg"],
        )
        self.list_btn.pack(side="right", padx=(3, 0))

        self.reel_btn = app.make_button(
            self.header, "Reel", command=lambda: self.set_mode("reel"),
            kind="ghost", parent_bg=c["sidebar_bg"],
        )
        self.reel_btn.pack(side="right", padx=(3, 0))

        sub = tk.Frame(self.header, bg=c["sidebar_bg"])
        sub.pack(side="right", padx=(0, 6))
        self._header_actions = sub
        self.frame.bind("<Configure>", self._on_width_configure)
        self.group_btn = app.make_button(
            sub, "+ Group", command=self.add_group,
            kind="ghost", parent_bg=c["sidebar_bg"],
        )
        self.group_btn.pack(side="left", padx=(0, 3))
        self.star_btn = app.make_button(
            sub, "★", command=self.add_current,
            kind="icon", parent_bg=c["sidebar_bg"], width=24, height=24,
        )
        self.star_btn.pack(side="left")

        self.scroll = ScrollFrame(
            self.frame,
            c,
            get_smooth=lambda: bool(
                app.state.get("ui_motion", True)
                and app.state.get("list_smooth_scrolling", True)
            ),
        )
        self.scroll.pack(fill="both", expand=True)
        self.body = self.scroll.inner

        self.reel_index = 0
        self.reel_group_id = app.state.get("reel_group_id", "__all__")
        self._configure_styles()
        self._sync_mode_buttons()
        self.render()

    def _on_width_configure(self, event):
        # Hide the +Group/star cluster when the sidebar is dragged narrow
        # so the title and List/Reel buttons never get clipped.
        sub = getattr(self, "_header_actions", None)
        if sub is None or not sub.winfo_exists():
            return
        if event.width < 275 and sub.winfo_manager() == "pack":
            sub.pack_forget()
        elif event.width >= 275 and sub.winfo_manager() != "pack":
            sub.pack(side="right", padx=(0, 6))

    # ------------------------------------------------------------ styles
    def _configure_styles(self):
        c = self.app.colors
        st = ttk.Style()
        st.configure("Bookmark.Empty.TLabel", background=c["sidebar_bg"], foreground=c["muted"])
        st.configure("Reel.Counter.TLabel", background=c["card_bg"], foreground=c["muted"])

    def refresh_theme(self):
        c = self.app.colors
        self.frame.configure(bg=c["sidebar_bg"])
        self.header.configure(bg=c["sidebar_bg"])
        sub = self.header.winfo_children()[-1]
        if isinstance(sub, tk.Frame):
            sub.configure(bg=c["sidebar_bg"])
        for widget in self.header.winfo_children():
            if isinstance(widget, tk.Label) and widget is not self.title_lbl:
                widget.configure(bg=c["sidebar_bg"], fg=c["fg"])
        self.title_lbl.configure(bg=c["sidebar_bg"], fg=c["muted"])
        for btn in (self.list_btn, self.reel_btn, self.group_btn, self.star_btn):
            btn.configure(bg=c["sidebar_bg"])
            btn.set_colors(c, parent_bg=c["sidebar_bg"])
        self.scroll.set_colors(c)
        self._configure_styles()
        self._sync_mode_buttons()
        self.render()

    def _sync_mode_buttons(self):
        self.list_btn.set_selected(self.mode == "list")
        self.reel_btn.set_selected(self.mode == "reel")

    # ------------------------------------------------------------ rendering
    def render(self):
        for child in self.body.winfo_children():
            child.destroy()
        self._configure_styles()
        self._sync_mode_buttons()
        if self.mode == "list":
            self._render_list()
        else:
            self._render_reel()
        self.body.update_idletasks()
        self.scroll._on_inner_configure()

    def set_mode(self, mode):
        self.mode = mode
        self.app.state["bookmark_mode"] = mode
        self.render()
        self.app.request_state_save()

    def _fade_in(self, widgets, base, delay=0):
        if not self.app.state.get("ui_motion", True):
            return
        # Neutral lighten-to-base fade (not an accent tint, which reads as
        # "everything turned blue" when the whole list re-renders).
        fg = self.app.colors.get("fg", "#F3F3F3")

        def go():
            for w in widgets:
                try:
                    if w.winfo_exists():
                        animate_bg(w, mix(base, fg, 0.18), base, ms=200, steps=7)
                except tk.TclError:
                    pass

        if delay:
            self.body.after(min(delay, 300), go)
        else:
            go()

    def _bind_hover(self, widgets, base, buttons=()):
        c = self.app.colors
        hover = c.get("sidebar_hover", c.get("hover_bg", "#2A2D2E"))
        bounds_widget = widgets[0]

        def apply(color):
            for w in widgets:
                try:
                    w.configure(bg=color)
                except tk.TclError:
                    pass
            for b in buttons:
                b.set_colors(self.app.colors, parent_bg=color)

        def enter(_e):
            apply(hover)

        def leave(e):
            # Only unpaint when the pointer truly leaves the row bounds;
            # moving between the row's own widgets must not flicker, and
            # moving straight from one row to the next must unpaint the old.
            try:
                x0 = bounds_widget.winfo_rootx()
                y0 = bounds_widget.winfo_rooty()
                x1 = x0 + bounds_widget.winfo_width()
                y1 = y0 + bounds_widget.winfo_height()
                if x0 <= e.x_root < x1 and y0 <= e.y_root < y1:
                    return
            except tk.TclError:
                pass
            apply(base() if callable(base) else base)

        for w in widgets:
            if w in buttons:
                w.bind("<Leave>", leave, add="+")
                continue
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)

    def _make_chevron(self, parent, expanded):
        canvas = tk.Canvas(
            parent, width=14, height=14,
            bg=self.app.colors["sidebar_bg"], highlightthickness=0, bd=0,
        )
        self._draw_chevron(canvas, 90.0 if expanded else 0.0)
        return canvas

    def _draw_chevron(self, canvas, angle):
        canvas.delete("chev")
        rad = math.radians(angle)
        cx = cy = 7.0
        r = 4.5
        tip = (cx + r * math.cos(rad), cy + r * math.sin(rad))
        p1 = (
            tip[0] + r * math.cos(rad + math.radians(140)),
            tip[1] + r * math.sin(rad + math.radians(140)),
        )
        p2 = (
            tip[0] + r * math.cos(rad - math.radians(140)),
            tip[1] + r * math.sin(rad - math.radians(140)),
        )
        canvas.create_line(
            p1[0], p1[1], tip[0], tip[1], p2[0], p2[1],
            fill=self.app.colors.get("muted", "#616161"), width=2,
            capstyle="round", tags="chev",
        )

    def _animate_chevron(self, canvas, from_a, to_a, done=None):
        if not self.app.state.get("ui_motion", True):
            self._draw_chevron(canvas, to_a)
            if done:
                done()
            return

        def step(i):
            try:
                if not canvas.winfo_exists():
                    return
            except tk.TclError:
                return
            self._draw_chevron(canvas, from_a + (to_a - from_a) * ease_out(i / 7))
            if i < 7:
                canvas.after(18, lambda: step(i + 1))
            elif done:
                done()

        step(0)

    def _toggle_group(self, group):
        collapsed = not group.get("collapsed", False)
        group["collapsed"] = collapsed
        self.app.request_state_save()
        canvas = getattr(self, "_chevrons", {}).get(group["id"])
        if not self.app.state.get("ui_motion", True) or canvas is None:
            self.render()
            return
        if collapsed:
            self._animate_chevron(canvas, 90.0, 0.0, done=self.render)
        else:
            self.render()
            new_canvas = getattr(self, "_chevrons", {}).get(group["id"])
            if new_canvas is not None:
                self._animate_chevron(new_canvas, 0.0, 90.0)

    def _render_list(self):
        c = self.app.colors
        if not self.app.state["groups"]:
            tk.Label(
                self.body, text="No groups yet. Add one with + Group.",
                bg=c["sidebar_bg"], fg=c["muted"], font=("Segoe UI", 9),
            ).pack(anchor="w", padx=10, pady=8)
            return

        self._chevrons = {}
        self._row_registry = {}
        for group in self.app.state["groups"]:
            bookmarks = self.bookmarks_for(group["id"])
            collapsed = bool(group.get("collapsed", False))
            section = tk.Frame(self.body, bg=c["sidebar_bg"])
            section.pack(fill="x", pady=(6, 0))

            head = tk.Frame(section, bg=c["sidebar_bg"], height=26)
            head.pack(fill="x")
            head.pack_propagate(False)
            chev = self._make_chevron(head, not collapsed)
            chev.pack(side="left", padx=(8, 2), pady=6)
            self._chevrons[group["id"]] = chev
            dot = tk.Label(
                head, text="●", fg=group.get("color", c["accent"]),
                bg=c["sidebar_bg"], font=("Segoe UI", 8),
            )
            dot.pack(side="left", padx=(0, 4))
            name_lbl = tk.Label(
                head, text=group["name"], bg=c["sidebar_bg"], fg=c["fg"],
                font=("Segoe UI", 9, "bold"),
            )
            name_lbl.pack(side="left")
            count_lbl = tk.Label(
                head, text=str(len(bookmarks)),
                bg=c.get("selected_bg", c["sidebar_bg"]), fg=c["muted"],
                font=("Segoe UI", 8), padx=5,
            )
            count_lbl.pack(side="left", padx=(6, 0))
            star_btn = self.app.make_button(
                head, "★ current", kind="ghost", parent_bg=c["sidebar_bg"],
                height=22, font_size=8,
                command=lambda gid=group["id"]: self.add_current(gid),
            )
            star_btn.pack(side="right", padx=(0, 3), pady=2)
            menu_btn = self.app.make_button(
                head, "⋯", kind="icon", parent_bg=c["sidebar_bg"], width=24, height=22,
                radius=6, font_size=11,
                command=lambda g=group: self._group_menu(g, head),
            )
            menu_btn.pack(side="right", pady=2)

            header_widgets = [head, chev, dot, name_lbl, count_lbl]
            self._bind_hover(
                header_widgets, c["sidebar_bg"], buttons=(star_btn, menu_btn)
            )
            for w in header_widgets:
                w.bind("<Button-1>", lambda e, g=group: self._toggle_group(g))

            if collapsed:
                continue

            rows_wrap = tk.Frame(section, bg=c["sidebar_bg"])
            rows_wrap.pack(fill="x", pady=(0, 4))
            tk.Frame(rows_wrap, bg=c["border"], width=1).pack(
                side="left", fill="y", padx=(15, 0)
            )
            inner = tk.Frame(rows_wrap, bg=c["sidebar_bg"])
            inner.pack(side="left", fill="both", expand=True, padx=(0, 4))

            if not bookmarks:
                tk.Label(
                    inner, text="Pin a file here — Ctrl+D", bg=c["sidebar_bg"],
                    fg=c["muted"], font=("Segoe UI", 8),
                ).pack(anchor="w", padx=(14, 8), pady=(3, 7))
                continue

            for idx, bm in enumerate(bookmarks):
                self._render_row(inner, bm, group, idx)

    def _render_row(self, parent, bm, group, index=0):
        c = self.app.colors
        active_tab = self.app.active_tab
        is_active = active_tab is not None and self.find_for_tab(active_tab) is bm
        base = c.get("sidebar_active", c["sidebar_bg"]) if is_active else c["sidebar_bg"]

        row = tk.Frame(parent, bg=base)
        row.pack(fill="x", pady=1, padx=(2, 6))

        dot = tk.Label(
            row, text="●", fg=group.get("color", c["accent"]), bg=base,
            font=("Segoe UI", 8),
        )
        dot.pack(side="left", padx=(6, 4), fill="y")

        # Pack action buttons before the expanding text frame so their
        # requested widths are reserved first and never squeezed out.
        action_btns = []
        for glyph, cmd in (
            ("↑", lambda b=bm: self.move_order(b, -1)),
            ("↓", lambda b=bm: self.move_order(b, 1)),
            ("×", lambda b=bm: self.remove(b)),
        ):
            btn = self.app.make_button(
                row, glyph, kind="icon", parent_bg=base,
                width=22, height=20, radius=6, font_size=10, command=cmd,
            )
            btn.pack(side="right", padx=1, pady=(4, 0))
            action_btns.append(btn)

        right = tk.Frame(row, bg=base)
        right.pack(side="left", fill="both", expand=True, pady=(3, 4))

        title_text = bm.get("label") or "Untitled"
        if bm.get("line", 1) > 1:
            title_text += f"  ↳ {bm['line']}"
        if len(title_text) > 30:
            title_text = title_text[:29] + "…"
        title = tk.Label(
            right, text=title_text, bg=base, fg=c["fg"],
            font=("Segoe UI", 9, "bold" if is_active else "normal"), anchor="w",
        )
        title.pack(fill="x")
        meta = tk.Label(
            right, text=self._meta_text(bm), bg=base, fg=c["muted"],
            font=("Segoe UI", 8), anchor="w",
        )
        meta.pack(fill="x")
        preview_text = bm.get("preview") or first_line(bm.get("content_snapshot") or "")
        preview = tk.Label(
            right, text=preview_text, bg=base, fg=c["muted"],
            font=("Segoe UI", 8), anchor="w", wraplength=200, justify="left",
        )
        preview.pack(fill="x")

        widgets = [row, dot, right, title, meta, preview]
        self._row_registry[bm.get("id")] = {
            "widgets": widgets,
            "buttons": action_btns,
            "title": title,
            "bm": bm,
            "base": base,
        }
        self._bind_hover(
            widgets,
            lambda b=bm: (
                self.app.colors.get("sidebar_active", self.app.colors["sidebar_bg"])
                if self.app.active_tab is not None
                and self.find_for_tab(self.app.active_tab) is b
                else self.app.colors["sidebar_bg"]
            ),
            buttons=tuple(action_btns),
        )
        for w in widgets:
            w.bind("<Button-1>", lambda e=None, b=bm: self.activate(b))
            w.bind("<Button-3>", lambda e=None, b=bm: self._bookmark_menu(b, e))
        # No fade-in on rows: re-rendering the list (pin/move/collapse)
        # repainted every row through a tint, reading as "all blue".

    def update_active_highlight(self):
        active_bm = None
        if self.app.active_tab is not None:
            active_bm = self.find_for_tab(self.app.active_tab)
        c = self.app.colors
        for entry in getattr(self, "_row_registry", {}).values():
            is_active = entry["bm"] is active_bm
            target = c.get("sidebar_active", c["sidebar_bg"]) if is_active else c["sidebar_bg"]
            entry["base"] = target
            for w in entry["widgets"]:
                cancel_bg_animation(w)
                try:
                    w.configure(bg=target)
                except tk.TclError:
                    pass
            for b in entry["buttons"]:
                b.set_colors(c, parent_bg=target)
            try:
                entry["title"].configure(
                    font=("Segoe UI", 9, "bold" if is_active else "normal")
                )
            except tk.TclError:
                pass

    def _render_reel(self):
        c = self.app.colors
        picker = tk.Frame(self.body, bg=c["sidebar_bg"])
        picker.pack(fill="x", padx=10, pady=(2, 8))
        tk.Label(picker, text="Show:", bg=c["sidebar_bg"], fg=c["muted"],
                 font=("Segoe UI", 8)).pack(side="left")
        current = self._group_name(self.reel_group_id) or "All groups"
        self.reel_filter_btn = self.app.make_button(
            picker, f"{current}  ▾", kind="ghost", height=24, radius=6,
            parent_bg=c["sidebar_bg"],
            command=self._show_reel_filter_menu,
        )
        self.reel_filter_btn.pack(side="left", padx=(6, 0))

        bookmarks = self.reel_bookmarks()
        if not bookmarks:
            tk.Label(
                self.body,
                text="No bookmarks to flip through.\nPress Ctrl+D on a file to pin it.",
                bg=c["sidebar_bg"], fg=c["muted"], font=("Segoe UI", 9),
                justify="center",
            ).pack(expand=True)
            return

        if self.reel_index >= len(bookmarks):
            self.reel_index = len(bookmarks) - 1
        if self.reel_index < 0:
            self.reel_index = 0
        bm = bookmarks[self.reel_index]
        group = self.group(bm.get("group_id")) or self.app.state["groups"][0]

        card = tk.Frame(
            self.body, bg=c["card_bg"],
            highlightbackground=c["card_border"], highlightthickness=1,
        )
        card.pack(fill="both", expand=True, padx=10, pady=4)
        animate_bg(card, mix(c["card_bg"], c["fg"], 0.15), c["card_bg"], ms=260)

        inner = tk.Frame(card, bg=c["card_bg"])
        inner.pack(fill="both", expand=True, padx=14, pady=14)

        bar = tk.Frame(inner, bg=group.get("color", c["accent"]), height=4)
        bar.pack(fill="x", pady=(0, 12))
        bar.pack_propagate(False)

        title_lbl = tk.Label(
            inner, text=bm.get("label") or "Untitled", bg=c["card_bg"], fg=c["fg"],
            font=("Segoe UI", 12, "bold"), anchor="w", justify="left", wraplength=230,
        )
        title_lbl.pack(anchor="w")
        meta_lbl = tk.Label(
            inner,
            text=f"{group['name']}  ·  {self._meta_text(bm)}",
            bg=c["card_bg"], fg=c["muted"], font=("Segoe UI", 8),
            anchor="w", justify="left", wraplength=230,
        )
        meta_lbl.pack(anchor="w", pady=(3, 12))

        preview_lbl = tk.Label(
            inner,
            text=bm.get("preview") or first_line(bm.get("content_snapshot") or ""),
            bg=c["text_bg"], fg=c["text_fg"], font=("Consolas", 9),
            justify="left", anchor="nw", wraplength=210,
            highlightbackground=c["border"], highlightthickness=1,
            padx=10, pady=8,
        )
        preview_lbl.pack(anchor="w", fill="x", pady=(0, 4))

        nav = tk.Frame(inner, bg=c["card_bg"])
        nav.pack(fill="x", side="bottom", pady=(12, 0))
        self.app.make_button(
            nav, "◀", kind="icon", parent_bg=c["card_bg"], width=26, height=24,
            command=lambda: self.flip(-1),
        ).pack(side="left")
        tk.Label(
            nav, text=f"{self.reel_index + 1} / {len(bookmarks)}",
            bg=c["card_bg"], fg=c["muted"], font=("Segoe UI", 8),
        ).pack(side="left", padx=8)
        self.app.make_button(
            nav, "▶", kind="icon", parent_bg=c["card_bg"], width=26, height=24,
            command=lambda: self.flip(1),
        ).pack(side="left")
        self.app.make_button(
            nav, "Open / Jump", kind="primary", parent_bg=c["card_bg"],
            command=lambda: self.activate(bm),
        ).pack(side="right")
        self.app.make_button(
            nav, "×", kind="icon", parent_bg=c["card_bg"], width=26, height=24,
            command=lambda: self.remove(bm),
        ).pack(side="right", padx=(0, 5))

        self._fade_in([card, inner, title_lbl, meta_lbl, nav], c["card_bg"])
        self._fade_in([preview_lbl], c["text_bg"])

        def _flip_card(event):
            self.flip(-1 if event.delta > 0 else 1)
            return "break"

        card.bind("<MouseWheel>", _flip_card)

    # ------------------------------------------------------------ bookmarks
    def bookmarks_for(self, group_id):
        return [b for b in self.app.state["bookmarks"] if b.get("group_id") == group_id]

    def reel_bookmarks(self):
        if self.reel_group_id == "__all__":
            return list(self.app.state["bookmarks"])
        return self.bookmarks_for(self.reel_group_id)

    def find_for_tab(self, tab):
        for bm in self.app.state["bookmarks"]:
            if tab.path and bm.get("path") == tab.path:
                return bm
            if not bm.get("path") and bm.get("tab_id") == tab.id:
                return bm
        return None

    def is_bookmarked(self, tab):
        return self.find_for_tab(tab) is not None

    def add_current(self, group_id=None):
        tab = self.app.active_tab
        if tab is None:
            return
        existing = self.find_for_tab(tab)
        if existing:
            self.remove(existing, render=False)
            return
        if group_id is None or not self.group(group_id):
            group_id = self.app.state.get("active_group_id")
            if not self.group(group_id):
                group_id = self.app.state["groups"][0]["id"]
        line, col = tab.cursor()
        bm = {
            "id": new_id(),
            "path": tab.path,
            "tab_id": tab.id,
            "label": tab.label,
            "group_id": group_id,
            "line": line,
            "column": col,
            "preview": first_line(tab.content()),
            "content_snapshot": tab.content() if not tab.path else None,
            "created": now_iso(),
        }
        self.app.state["bookmarks"].append(bm)
        self.app.state["active_group_id"] = group_id
        self.app.refresh_tabbar()
        self.render()
        self.app.request_state_save()

    def remove(self, bm, render=True):
        self.app.state["bookmarks"] = [
            b for b in self.app.state["bookmarks"] if b.get("id") != bm.get("id")
        ]
        if render:
            self.render()
            self.app.refresh_tabbar()
            self.app.request_state_save()

    def activate(self, bm):
        app = self.app
        tab = None
        if bm.get("path"):
            tab = app.find_tab(path=bm["path"])
        if tab is None:
            tab = app.find_tab(tab_id=bm.get("tab_id"))
        if tab is None:
            if bm.get("path") and os.path.exists(bm["path"]):
                tab = app.open_file(bm["path"], select=False)
            else:
                tab = app.new_tab(
                    label=bm.get("label") or "Untitled",
                    content=bm.get("content_snapshot") or "",
                    dirty=True,
                    select=False,
                )
        app.select_tab(tab)
        line, col = bm.get("line", 1), bm.get("column", 0)
        tab.set_cursor(line, col)
        self.app.state["active_group_id"] = bm.get("group_id")
        self.app.request_state_save()

    def update_cursor(self, tab):
        bm = self.find_for_tab(tab)
        if bm is None:
            return
        line, col = tab.cursor()
        if bm.get("line") == line and bm.get("column") == col:
            return
        bm["line"] = line
        bm["column"] = col
        bm["preview"] = first_line(tab.content())
        if not tab.path:
            bm["content_snapshot"] = tab.content()
        self.app.request_state_save()

    def move_order(self, bm, delta):
        bookmarks = self.app.state["bookmarks"]
        group_id = bm.get("group_id")
        in_group = [b for b in bookmarks if b.get("group_id") == group_id]
        if bm not in in_group:
            return
        idx = in_group.index(bm)
        target = idx + delta
        if target < 0 or target >= len(in_group):
            return
        other = in_group[target]
        i1, i2 = bookmarks.index(bm), bookmarks.index(other)
        bookmarks[i1], bookmarks[i2] = bookmarks[i2], bookmarks[i1]
        self.render()
        self.app.request_state_save()

    def move_to_group(self, bm, group_id):
        bm["group_id"] = group_id
        self.app.state["active_group_id"] = group_id
        self.render()
        self.app.request_state_save()

    def flip(self, delta):
        total = len(self.reel_bookmarks())
        if total == 0:
            return None
        self.reel_index = (self.reel_index + delta) % total
        self.render()
        return None

    # ------------------------------------------------------------ groups
    def group(self, group_id):
        for g in self.app.state["groups"]:
            if g["id"] == group_id:
                return g
        return None

    def _group_name(self, group_id):
        g = self.group(group_id)
        return g["name"] if g else None

    def add_group(self):
        name = simpledialog.askstring("New group", "Group name:", parent=self.frame)
        if not name or not name.strip():
            return
        colors = ["#007ACC", "#4EC9B0", "#CE9178", "#F14C4C", "#C586C0", "#569CD6"]
        group = {
            "id": new_id(),
            "name": name.strip(),
            "color": colors[len(self.app.state["groups"]) % len(colors)],
        }
        self.app.state["groups"].append(group)
        self.app.state["active_group_id"] = group["id"]
        self.render()
        self.app.request_state_save()

    def rename_group(self, group):
        name = simpledialog.askstring(
            "Rename group", "Group name:", initialvalue=group["name"], parent=self.frame
        )
        if name and name.strip():
            group["name"] = name.strip()
            self.render()
            self.app.request_state_save()

    def color_group(self, group):
        chosen = colorchooser.askcolor(
            initialcolor=group.get("color", "#007ACC"), parent=self.frame
        )
        if chosen and chosen[1]:
            group["color"] = chosen[1]
            self.render()
            self.app.request_state_save()

    def delete_group(self, group):
        if len(self.app.state["groups"]) <= 1:
            messagebox.showinfo("Slate", "Keep at least one group.", parent=self.frame)
            return
        fallback = next(g for g in self.app.state["groups"] if g["id"] != group["id"])
        for bm in self.app.state["bookmarks"]:
            if bm.get("group_id") == group["id"]:
                bm["group_id"] = fallback["id"]
        self.app.state["groups"] = [
            g for g in self.app.state["groups"] if g["id"] != group["id"]
        ]
        if self.app.state.get("active_group_id") == group["id"]:
            self.app.state["active_group_id"] = fallback["id"]
        if self.reel_group_id == group["id"]:
            self.reel_group_id = "__all__"
        self.render()
        self.app.request_state_save()

    # ------------------------------------------------------------ menus
    def _bookmark_menu(self, bm, event):
        if event is None:
            return
        move_items = [
            ("command", g["name"], "", lambda gid=g["id"]: self.move_to_group(bm, gid))
            for g in self.app.state["groups"]
        ]
        items = [
            ("command", "Open / Jump", "", lambda: self.activate(bm)),
            ("command", "Rename label", "", lambda: self._rename_bookmark(bm)),
            ("cascade", "Move to group", "", move_items),
            ("separator",),
            ("command", "Copy path", "", lambda: self._copy_path(bm)),
            ("command", "Remove bookmark", "", lambda: self.remove(bm)),
        ]
        self._context_popup = PopupMenu(
            self.frame, event.x_root, event.y_root, items, self.app.colors,
            animate=bool(self.app.state.get("ui_motion", True)),
        )

    def _group_menu(self, group, widget):
        items = [
            ("command", "Rename group", "", lambda: self.rename_group(group)),
            ("command", "Change color", "", lambda: self.color_group(group)),
            ("separator",),
            ("command", "Delete group", "", lambda: self.delete_group(group)),
        ]
        self._context_popup = PopupMenu(
            widget,
            widget.winfo_rootx(),
            widget.winfo_rooty() + widget.winfo_height() + 2,
            items,
            self.app.colors,
            animate=bool(self.app.state.get("ui_motion", True)),
        )

    def _rename_bookmark(self, bm):
        name = simpledialog.askstring(
            "Rename bookmark", "Label:", initialvalue=bm.get("label", ""), parent=self.frame
        )
        if name and name.strip():
            bm["label"] = name.strip()
            self.render()
            self.app.request_state_save()

    def _copy_path(self, bm):
        path = bm.get("path")
        if path:
            self.frame.clipboard_clear()
            self.frame.clipboard_append(path)

    def _meta_text(self, bm):
        line = bm.get("line", 1)
        path = bm.get("path")
        src = path.replace("\\", "/").rsplit("/", 1)[-1] if path else "scratch"
        if len(src) > 24:
            src = src[:23] + "…"
        return f"line {line} · {src}"

    def _show_reel_filter_menu(self):
        btn = getattr(self, "reel_filter_btn", None)
        if btn is None or not btn.winfo_exists():
            return
        current = self._group_name(self.reel_group_id) or "All groups"
        items = []
        for name in ["All groups"] + [g["name"] for g in self.app.state["groups"]]:
            items.append((
                "check", name, "", name == current,
                lambda n=name: self._on_reel_filter(n),
            ))
        self._reel_popup = PopupMenu(
            btn,
            btn.winfo_rootx(),
            btn.winfo_rooty() + btn.winfo_height() + 2,
            items,
            self.app.colors,
            anchor=btn,
            animate=bool(self.app.state.get("ui_motion", True)),
        )

    def _on_reel_filter(self, selected):
        if selected == "All groups":
            self.reel_group_id = "__all__"
        else:
            for g in self.app.state["groups"]:
                if g["name"] == selected:
                    self.reel_group_id = g["id"]
                    break
        self.app.state["reel_group_id"] = self.reel_group_id
        self.reel_index = 0
        self.render()
        self.app.request_state_save()
