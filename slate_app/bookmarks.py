"""The right-hand bookmark shelf: list mode and reel mode, with soft motion."""

import os
import tkinter as tk
from tkinter import colorchooser, messagebox, simpledialog, ttk

from .state import new_id, now_iso
from .widgets import ScrollFrame, animate_bg, mix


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

        tk.Label(
            self.header,
            text="Bookmarks",
            bg=c["sidebar_bg"],
            fg=c["fg"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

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
            if isinstance(widget, tk.Label):
                widget.configure(bg=c["sidebar_bg"], fg=c["fg"])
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

    def _render_list(self):
        c = self.app.colors
        if not self.app.state["groups"]:
            tk.Label(
                self.body, text="No groups yet. Add one with + Group.",
                bg=c["sidebar_bg"], fg=c["muted"], font=("Segoe UI", 9),
            ).pack(anchor="w", padx=10, pady=8)
            return

        for group in self.app.state["groups"]:
            gf = tk.Frame(self.body, bg=c["group_bg"], highlightbackground=c["border"], highlightthickness=1)
            gf.pack(fill="x", padx=8, pady=5, anchor="n")

            head = tk.Frame(gf, bg=c["group_bg"])
            head.pack(fill="x", padx=8, pady=(7, 3))
            tk.Label(
                head, text=group["name"], bg=c["group_bg"], fg=c["fg"],
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left")
            self.app.make_button(
                head, "★ current", kind="ghost", parent_bg=c["group_bg"],
                command=lambda gid=group["id"]: self.add_current(gid),
            ).pack(side="right", padx=(0, 3))
            self.app.make_button(
                head, "⋯", kind="icon", parent_bg=c["group_bg"], width=24, height=22,
                command=lambda g=group: self._group_menu(g, head),
            ).pack(side="right")

            bookmarks = self.bookmarks_for(group["id"])
            if not bookmarks:
                tk.Label(
                    gf, text="Pin a file here — Ctrl+D", bg=c["group_bg"],
                    fg=c["muted"], font=("Segoe UI", 8),
                ).pack(anchor="w", padx=10, pady=(0, 8))
                continue

            for bm in bookmarks:
                self._render_row(gf, bm, group)

    def _render_row(self, parent, bm, group):
        c = self.app.colors
        row = tk.Frame(parent, bg=c["group_bg"])
        row.pack(fill="x", pady=1, padx=4)
        animate_bg(row, mix(c["group_bg"], c["accent"], 0.28), c["group_bg"], ms=300)

        tk.Label(
            row, text="●", fg=group.get("color", c["accent"]),
            bg=c["group_bg"], font=("Segoe UI", 9), padx=2,
        ).pack(side="left")

        title_text = bm.get("label") or "Untitled"
        if bm.get("line", 1) > 1:
            title_text += f"  ↳ {bm['line']}"
        title = tk.Label(
            row, text=title_text, bg=c["group_bg"], fg=c["fg"],
            font=("Segoe UI", 9, "bold"), anchor="w",
        )
        title.pack(side="left", fill="x", expand=True, padx=(2, 2))
        title.bind("<Button-1>", lambda e, b=bm: self.activate(b))

        meta = tk.Label(
            row, text=self._meta_text(bm), bg=c["group_bg"], fg=c["muted"],
            font=("Segoe UI", 8),
        )
        meta.pack(side="left", padx=(0, 2))
        meta.bind("<Button-1>", lambda e, b=bm: self.activate(b))

        for glyph, cmd in (
            ("↑", lambda b=bm: self.move_order(b, -1)),
            ("↓", lambda b=bm: self.move_order(b, 1)),
            ("×", lambda b=bm: self.remove(b)),
        ):
            self.app.make_button(
                row, glyph, kind="icon", parent_bg=c["group_bg"],
                width=22, height=20, radius=6, font_size=10, command=cmd,
            ).pack(side="right", padx=1)

        row.bind("<Button-3>", lambda e, b=bm: self._bookmark_menu(b, e))

    def _render_reel(self):
        c = self.app.colors
        picker = tk.Frame(self.body, bg=c["sidebar_bg"])
        picker.pack(fill="x", padx=10, pady=(2, 8))
        tk.Label(picker, text="Show:", bg=c["sidebar_bg"], fg=c["muted"],
                 font=("Segoe UI", 8)).pack(side="left")
        values = ["All groups"] + [g["name"] for g in self.app.state["groups"]]
        combo = ttk.Combobox(picker, values=values, state="readonly", width=18)
        combo.set(self._group_name(self.reel_group_id) or "All groups")
        combo.pack(side="left", padx=(6, 0))
        combo.bind("<<ComboboxSelected>>", lambda e: self._on_reel_filter(combo.get()))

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
        animate_bg(card, mix(c["card_bg"], c["accent"], 0.22), c["card_bg"], ms=320)

        inner = tk.Frame(card, bg=c["card_bg"])
        inner.pack(fill="both", expand=True, padx=14, pady=14)

        bar = tk.Frame(inner, bg=group.get("color", c["accent"]), height=4)
        bar.pack(fill="x", pady=(0, 12))
        bar.pack_propagate(False)

        tk.Label(
            inner, text=bm.get("label") or "Untitled", bg=c["card_bg"], fg=c["fg"],
            font=("Segoe UI", 12, "bold"), anchor="w", justify="left", wraplength=230,
        ).pack(anchor="w")
        tk.Label(
            inner,
            text=f"{group['name']}  ·  {self._meta_text(bm)}",
            bg=c["card_bg"], fg=c["muted"], font=("Segoe UI", 8),
            anchor="w", justify="left", wraplength=230,
        ).pack(anchor="w", pady=(3, 12))

        tk.Label(
            inner,
            text=bm.get("preview") or first_line(bm.get("content_snapshot") or ""),
            bg=c["card_bg"], fg=c["fg"], font=("Consolas", 9),
            justify="left", anchor="w", wraplength=230,
        ).pack(anchor="w", fill="x")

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
        c = self.app.colors
        menu = tk.Menu(self.frame, tearoff=0, bg=c["button_bg"], fg=c["fg"],
                       activebackground=c["button_hover"], activeforeground=c["fg"])
        menu.add_command(label="Open / Jump", command=lambda: self.activate(bm))
        menu.add_command(label="Rename label", command=lambda: self._rename_bookmark(bm))
        move = tk.Menu(menu, tearoff=0, bg=c["button_bg"], fg=c["fg"],
                       activebackground=c["button_hover"], activeforeground=c["fg"])
        for g in self.app.state["groups"]:
            move.add_command(
                label=g["name"], command=lambda gid=g["id"]: self.move_to_group(bm, gid)
            )
        menu.add_cascade(label="Move to group", menu=move)
        menu.add_separator()
        menu.add_command(label="Copy path", command=lambda: self._copy_path(bm))
        menu.add_command(label="Remove bookmark", command=lambda: self.remove(bm))
        menu.tk_popup(event.x_root, event.y_root)

    def _group_menu(self, group, widget):
        c = self.app.colors
        menu = tk.Menu(self.frame, tearoff=0, bg=c["button_bg"], fg=c["fg"],
                       activebackground=c["button_hover"], activeforeground=c["fg"])
        menu.add_command(label="Rename group", command=lambda: self.rename_group(group))
        menu.add_command(label="Change color", command=lambda: self.color_group(group))
        menu.add_separator()
        menu.add_command(label="Delete group", command=lambda: self.delete_group(group))
        menu.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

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
        src = path if path else "scratch"
        if len(src) > 34:
            src = "…" + src[-33:]
        return f"line {line} · {src}"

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
