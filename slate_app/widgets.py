"""Modern rounded controls and smooth scrolling helpers for Slate."""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk


# ---------------------------------------------------------------- colors
def hex_to_rgb(value):
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(v))) for v in rgb)


def mix(a, b, t):
    """Blend two hex colors. t=0 -> a, t=1 -> b."""
    ca, cb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(ca[i] + (cb[i] - ca[i]) * t for i in range(3)))


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    return 0.5 - 0.5 * __import__("math").cos(3.141592653589793 * t)


_ALL_BUTTONS = []
_ALL_SCROLLFRAMES = []
_ALL_BG_ANIMS = []


def cancel_all_widget_animations():
    """Stop every pending animation timer before the app closes."""
    for widget in list(_ALL_BUTTONS) + list(_ALL_SCROLLFRAMES):
        try:
            widget.cancel()
        except Exception:
            pass
    for holder in list(_ALL_BG_ANIMS):
        try:
            if holder["after"] is not None:
                holder["widget"].after_cancel(holder["after"])
        except Exception:
            pass
        holder["after"] = None


def cancel_bg_animation(widget):
    """Cancel any in-flight background animation for a widget."""
    for holder in list(_ALL_BG_ANIMS):
        if holder["widget"] is widget and holder["after"] is not None:
            try:
                widget.after_cancel(holder["after"])
            except tk.TclError:
                pass
            holder["after"] = None


def animate_bg(widget, from_color, to_color, ms=220, steps=12):
    """Softly transition a tk widget's background color."""
    if steps <= 0:
        return
    cancel_bg_animation(widget)

    holder = {"widget": widget, "after": None}
    _ALL_BG_ANIMS.append(holder)

    def step(i):
        try:
            if not widget.winfo_exists():
                return
            t = ease_out(i / steps)
            widget.configure(bg=mix(from_color, to_color, t))
        except tk.TclError:
            return
        if i < steps:
            holder["after"] = widget.after(
                max(1, ms // steps), lambda: step(i + 1)
            )
        else:
            holder["after"] = None

    step(0)


# ---------------------------------------------------------------- button
class RoundedButton(tk.Canvas):
    """A Canvas-based button with rounded corners and animated hover states."""

    def __init__(
        self,
        parent,
        text="",
        command=None,
        colors=None,
        kind="normal",
        width=None,
        height=26,
        radius=8,
        font_size=9,
        selected=False,
        animate=True,
        parent_bg=None,
        padx=12,
    ):
        self.colors = colors or {}
        self.kind = kind
        self.command = command
        self.animate_enabled = animate
        self.selected = selected
        self.text_value = text
        self.font = ("Segoe UI", font_size)
        self.radius = min(int(radius), 6)
        self.padx = padx
        self.parent_bg = parent_bg or (
            colors.get("app_bg", "#202020") if colors else "#202020"
        )

        palette = self._palette(kind, colors or {})
        self.hover_color = palette["hover"]
        self.press_color = palette["press"]
        self.base_color, self.fg_color, self.outline_color = self._state_colors()
        self.current_color = self.base_color

        if width is None:
            measure = tkfont.Font(family=self.font[0], size=self.font[1]).measure(text)
            width = max(22, measure + padx * 2)
        self.btn_width = int(width)
        self.btn_height = int(height)

        super().__init__(
            parent,
            width=self.btn_width,
            height=self.btn_height,
            bg=self.parent_bg,
            highlightthickness=0,
            bd=0,
        )
        self._after = None
        _ALL_BUTTONS.append(self)
        self._shape = self._draw_round_rect(self.base_color)
        self._text_item = self.create_text(
            self.btn_width / 2,
            self.btn_height / 2,
            text=text,
            fill=self.fg_color,
            font=self.font,
            anchor="center",
        )

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    # ------------------------------------------------------------ palette
    @staticmethod
    def _palette(kind, c):
        border = c.get("border", "#3A3A3A")
        if kind == "primary":
            return {
                "bg": c.get("accent", "#005FB8"),
                "selected": c.get("accent_hover", "#1A6AC9"),
                "hover": c.get("accent_hover", "#1A6AC9"),
                "press": c.get("accent_press", "#004E96"),
                "fg": c.get("accent_fg", "#FFFFFF"),
                "fg_selected": c.get("accent_fg", "#FFFFFF"),
                "outline": c.get("accent_press", "#004E96"),
                "outline_selected": c.get("accent_press", "#004E96"),
            }
        if kind == "ghost":
            return {
                "bg": c.get("app_bg", "#202020"),
                "selected": c.get("selected_bg", "#2E2E2E"),
                "hover": c.get("hover_bg", "#2E2E2E"),
                "press": c.get("press_bg", "#262626"),
                "fg": c.get("fg", "#F3F3F3"),
                "fg_selected": c.get("fg", "#F3F3F3"),
                "outline": "",
                "outline_selected": border,
            }
        if kind == "icon":
            return {
                "bg": c.get("app_bg", "#202020"),
                "selected": c.get("accent", "#005FB8"),
                "hover": c.get("hover_bg", "#2E2E2E"),
                "press": c.get("press_bg", "#262626"),
                "fg": c.get("fg", "#F3F3F3"),
                "fg_selected": c.get("accent_fg", "#FFFFFF"),
                "outline": "",
                "outline_selected": c.get("accent_press", "#004E96"),
            }
        if kind == "tab":
            return {
                "bg": c.get("tab_inactive", "#202020"),
                "selected": c.get("tab_active", "#2B2B2B"),
                "hover": c.get("tab_hover", "#2E2E2E"),
                "press": c.get("tab_active", "#2B2B2B"),
                "fg": c.get("muted", "#A3A3A3"),
                "fg_selected": c.get("fg", "#F3F3F3"),
                "outline": "",
                "outline_selected": border,
            }
        if kind == "danger":
            return {
                "bg": c.get("danger", "#C42B1C"),
                "selected": c.get("danger", "#C42B1C"),
                "hover": c.get("danger_hover", "#D13438"),
                "press": c.get("danger", "#C42B1C"),
                "fg": c.get("accent_fg", "#FFFFFF"),
                "fg_selected": c.get("accent_fg", "#FFFFFF"),
                "outline": "",
                "outline_selected": "",
            }
        return {
            "bg": c.get("button_bg", "#2C2C2C"),
            "selected": c.get("accent", "#005FB8"),
            "hover": c.get("button_hover", "#333333"),
            "press": c.get("button_press", "#2A2A2A"),
            "fg": c.get("fg", "#F3F3F3"),
            "fg_selected": c.get("accent_fg", "#FFFFFF"),
            "outline": border,
            "outline_selected": c.get("accent_press", "#004E96"),
        }

    def _state_colors(self):
        palette = self._palette(self.kind, self.colors or {})
        if self.selected:
            return (
                palette["selected"],
                palette["fg_selected"],
                palette.get("outline_selected", ""),
            )
        bg = palette["bg"]
        # Ghost/icon/tab buttons are transparent at rest: paint them with
        # the parent's background so only hover/selected states show.
        if self.kind in ("ghost", "icon", "tab"):
            bg = self.parent_bg
        return bg, palette["fg"], palette.get("outline", "")

    # ------------------------------------------------------------ drawing
    def _draw_round_rect(self, color):
        w, h, r = self.btn_width, self.btn_height, min(self.radius, self.btn_height // 2)
        outline = getattr(self, "outline_color", "")
        width = 1 if outline else 0
        items = [
            self.create_rectangle(r, 0, w - r, h, fill=color, outline=outline, width=width),
            self.create_rectangle(0, r, w, h - r, fill=color, outline=outline, width=width),
            self.create_arc(0, 0, 2 * r, 2 * r, start=90, extent=90, fill=color, outline=outline, width=width),
            self.create_arc(w - 2 * r, 0, w, 2 * r, start=0, extent=90, fill=color, outline=outline, width=width),
            self.create_arc(0, h - 2 * r, 2 * r, h, start=180, extent=90, fill=color, outline=outline, width=width),
            self.create_arc(w - 2 * r, h - 2 * r, w, h, start=270, extent=90, fill=color, outline=outline, width=width),
        ]
        return items

    def _fill(self, color):
        self.current_color = color
        outline = getattr(self, "outline_color", "")
        width = 1 if outline else 0
        for item in self._shape:
            self.itemconfigure(item, fill=color, outline=outline, width=width)

    def _animate_to(self, color, ms=130):
        if self._after is not None:
            try:
                self.after_cancel(self._after)
            except tk.TclError:
                pass
        if not self.animate_enabled:
            self._fill(color)
            return
        start = self.current_color
        steps = 7

        def step(i):
            if not self.winfo_exists():
                return
            self._fill(mix(start, color, ease_out(i / steps)))
            if i < steps:
                self._after = self.after(max(1, ms // steps), lambda: step(i + 1))
            else:
                self._after = None

        step(0)

    def set_selected(self, selected):
        self.selected = selected
        self.base_color, fg, self.outline_color = self._state_colors()
        self.itemconfigure(self._text_item, fill=fg)
        self._animate_to(self.base_color)

    def set_text(self, text):
        self.text_value = text
        self.itemconfigure(self._text_item, text=text)

    def resize(self, width):
        """Resize the button (used by the dynamic-width tab strip)."""
        width = int(max(10, width))
        self.btn_width = width
        self.configure(width=width)
        for item in self._shape:
            self.delete(item)
        self._shape = self._draw_round_rect(self.current_color)
        self.coords(self._text_item, width / 2, self.btn_height / 2)

    def animate_in(self, ms=260):
        start = mix(self.base_color, self.colors.get("accent", "#007ACC"), 0.45)
        self._fill(start)
        self._animate_to(self.base_color, ms=ms)

    def set_colors(self, colors, selected=None, parent_bg=None):
        self.colors = colors
        if selected is not None:
            self.selected = selected
        if parent_bg is not None:
            self.parent_bg = parent_bg
            self.configure(bg=parent_bg)
        palette = self._palette(self.kind, colors)
        self.hover_color = palette["hover"]
        self.press_color = palette["press"]
        self.base_color, fg, self.outline_color = self._state_colors()
        self.itemconfigure(self._text_item, fill=fg, font=self.font)
        self._fill(self.base_color)

    def cancel(self):
        if self._after is not None:
            try:
                self.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    # ------------------------------------------------------------ events
    def _on_enter(self, event=None):
        self._animate_to(self.hover_color, ms=110)

    def _on_leave(self, event=None):
        self._animate_to(self.base_color, ms=140)

    def _on_press(self, event=None):
        self._animate_to(self.press_color, ms=60)

    def _on_release(self, event=None):
        # Ignore releases outside the button (press started here, dragged
        # away): native buttons cancel in that case.
        if event is not None and not (
            0 <= event.x <= self.btn_width and 0 <= event.y <= self.btn_height
        ):
            self._animate_to(self.base_color, ms=110)
            return
        self._animate_to(self.hover_color, ms=110)
        if self.command:
            self.command()


# ------------------------------------------------------------ popup menu
class PopupMenu:
    """Fluent-style dropdown menu replacing tk.Menu's native rendering.

    Items are tuples:
      ("command", label, shortcut, func)
      ("check", label, shortcut, checked, func)
      ("cascade", label, shortcut, subitems)
      ("separator",)
    """

    def __init__(self, master, x, y, items, colors, parent_menu=None,
                 animate=True, on_close=None, anchor=None):
        self.anchor = anchor
        self.colors = colors or {}
        self.parent_menu = parent_menu
        self.on_close = on_close
        self.anchor = anchor
        self.animate = animate
        self.child = None
        self._closed = False
        self._active = -1
        self._hover_after = None
        self._all_bind = None
        c = self.colors
        self._bg = c.get("card_bg", "#2C2C2C")
        self._hover = c.get("hover_bg", "#2E2E2E")
        self._border = c.get("border", "#3A3A3A")

        self.top = tk.Toplevel(master)
        self.top.overrideredirect(True)
        self.top.configure(
            bg=self._bg, highlightthickness=1, highlightbackground=self._border,
        )
        self.top.attributes("-topmost", True)

        self.rows = []
        for item in items:
            kind = item[0]
            if kind == "separator":
                sep = tk.Frame(self.top, bg=self._bg, height=9)
                sep.pack(fill="x")
                sep.pack_propagate(False)
                tk.Frame(sep, bg=self._border, height=1).pack(fill="x", pady=4)
                self.rows.append({"kind": kind, "widgets": [sep], "item": item})
                continue
            label = item[1] if len(item) > 1 else ""
            shortcut = item[2] if len(item) > 2 else ""
            row = tk.Frame(self.top, bg=self._bg, height=28)
            row.pack(fill="x")
            row.pack_propagate(False)
            check_lbl = tk.Label(
                row, text="", width=2, bg=self._bg,
                fg=c.get("accent", "#005FB8"), font=("Segoe UI", 9, "bold"),
            )
            check_lbl.pack(side="left", padx=(4, 0), fill="y")
            if kind == "cascade":
                tk.Label(
                    row, text="›", bg=self._bg, fg=c.get("muted", "#616161"),
                    font=("Segoe UI", 11),
                ).pack(side="right", padx=(0, 8), fill="y")
            if shortcut:
                tk.Label(
                    row, text=shortcut, bg=self._bg,
                    fg=c.get("muted", "#616161"), font=("Segoe UI", 8),
                ).pack(side="right", padx=(6, 0), fill="y")
            text_lbl = tk.Label(
                row, text=label, bg=self._bg, fg=c.get("fg", "#F3F3F3"),
                font=("Segoe UI", 9), anchor="w",
            )
            text_lbl.pack(side="left", fill="both", expand=True, padx=(2, 8))
            if kind == "check" and len(item) > 3 and item[3]:
                check_lbl.configure(text="✓")
            widgets = [row, check_lbl, text_lbl] + [
                ch for ch in row.winfo_children()
                if ch not in (check_lbl, text_lbl)
            ]
            entry = {"kind": kind, "widgets": widgets, "row": row, "item": item}
            idx = len(self.rows)
            self.rows.append(entry)
            for w in widgets:
                w.bind("<Enter>", lambda e, i=idx: self._activate(i))
                w.bind("<Leave>", lambda e, i=idx: self._on_leave(i, e))
                w.bind("<Button-1>", lambda e, i=idx: self._click(i))

        self.top.update_idletasks()
        width = max(220, self.top.winfo_reqwidth())
        height = self.top.winfo_reqheight()
        sw, sh = self.top.winfo_screenwidth(), self.top.winfo_screenheight()
        x = max(0, min(int(x), max(0, sw - width - 4)))
        y = max(0, min(int(y), max(0, sh - height - 4)))
        self.top.geometry(f"{width}x{height}+{x}+{y}")

        self._all_bind = self.top.bind_all(
            "<ButtonPress-1>", self._on_outside_press, add="+"
        )
        self.top.bind("<Escape>", lambda _e: self.close())
        self.top.bind("<FocusOut>", lambda _e: None if self.child else self.close())
        self.top.bind("<Up>", lambda _e: self._move(-1))
        self.top.bind("<Down>", lambda _e: self._move(1))
        self.top.bind("<Return>", lambda _e: self._activate_key())
        self.top.bind("<space>", lambda _e: self._activate_key())
        self.top.bind("<Right>", lambda _e: self._right())
        self.top.bind("<Left>", lambda _e: self.close() if self.parent_menu else None)
        try:
            self.top.focus_force()
        except tk.TclError:
            pass
        try:
            self.top.grab_set()
        except tk.TclError:
            pass

    # ------------------------------------------------------------ highlight
    def _cancel_hover(self):
        if self._hover_after is not None:
            try:
                self.top.after_cancel(self._hover_after)
            except tk.TclError:
                pass
            self._hover_after = None

    def _paint(self, idx, color):
        if idx < 0 or idx >= len(self.rows):
            return
        for w in self.rows[idx]["widgets"]:
            if self.animate:
                try:
                    current = w.cget("bg")
                except tk.TclError:
                    current = self._bg
                animate_bg(w, current, color, ms=110, steps=6)
            else:
                try:
                    w.configure(bg=color)
                except tk.TclError:
                    pass

    def _activate(self, idx):
        if self._closed or idx == self._active:
            return
        old = self._active
        self._active = idx
        self._cancel_hover()
        if old >= 0:
            self._paint(old, self._bg)
        if idx >= 0:
            self._paint(idx, self._hover)
            if self.rows[idx]["kind"] == "cascade":
                self._hover_after = self.top.after(280, lambda i=idx: self._open_cascade(i))

    def _on_leave(self, idx, event):
        if getattr(event, "detail", 0) == 1:
            return  # moving within the same row hierarchy
        self._cancel_hover()
        if self._active == idx:
            self._active = -1
            self._paint(idx, self._bg)

    # ------------------------------------------------------------ actions
    def _move(self, delta):
        enabled = [i for i, r in enumerate(self.rows) if r["kind"] != "separator"]
        if not enabled:
            return "break"
        if self._active in enabled:
            pos = (enabled.index(self._active) + delta) % len(enabled)
        else:
            pos = 0 if delta > 0 else len(enabled) - 1
        self._activate(enabled[pos])
        return "break"

    def _activate_key(self):
        if self._active >= 0:
            self._click(self._active)
        return "break"

    def _right(self):
        if self._active >= 0 and self.rows[self._active]["kind"] == "cascade":
            self._open_cascade(self._active)
        return "break"

    def _open_cascade(self, idx):
        if self._closed or idx != self._active:
            return
        if self.child is not None:
            self.child.close()
        entry = self.rows[idx]
        subitems = entry["item"][3] if len(entry["item"]) > 3 else []
        row = entry["row"]
        child = PopupMenu(
            self.top,
            row.winfo_rootx() + row.winfo_width() - 4,
            row.winfo_rooty() - 5,
            subitems,
            self.colors,
            parent_menu=self,
            animate=self.animate,
        )
        self.child = child

    def _click(self, idx):
        if self._closed:
            return "break"
        entry = self.rows[idx]
        kind = entry["kind"]
        if kind == "separator":
            return "break"
        if kind == "cascade":
            self._activate(idx)
            self._cancel_hover()
            self._open_cascade(idx)
            return "break"
        command = entry["item"][-1] if kind in ("command", "check") else None
        self.close_all("select")
        if callable(command):
            command()
        return "break"

    def _inside(self, widget, top):
        return widget is top or str(widget).startswith(str(top) + ".")

    def _on_outside_press(self, event):
        if self._closed:
            return None
        x_root = getattr(event, "x_root", None)
        y_root = getattr(event, "y_root", None)
        if x_root is None or y_root is None:
            # Synthetic events without coordinates: fall back to widget tree.
            if self._inside(event.widget, self.top):
                return None
            if self.child is not None and self._inside(event.widget, self.child.top):
                return None
            if self.parent_menu is not None:
                self.close()
            else:
                self.close_all("outside")
            return None

        def contains(top):
            try:
                x0 = top.winfo_rootx()
                y0 = top.winfo_rooty()
                return (
                    x0 <= x_root < x0 + top.winfo_width()
                    and y0 <= y_root < y0 + top.winfo_height()
                )
            except tk.TclError:
                return False

        if contains(self.top):
            return None
        if self.child is not None and contains(self.child.top):
            return None
        # Clicked outside: a submenu closes only itself, a root menu closes all.
        if self.parent_menu is not None:
            self.close()
        else:
            self.close_all("outside")
        return None

    # ------------------------------------------------------------ lifecycle
    def close_all(self, reason="program"):
        if self.parent_menu is not None:
            self.parent_menu.close_all(reason)
        else:
            self.close(reason)

    def close(self, reason="program"):
        if self._closed:
            return
        self._closed = True
        self._cancel_hover()
        if self.child is not None:
            child = self.child
            self.child = None
            child.close()
        if self._all_bind:
            try:
                self.top.unbind_all(self._all_bind)
            except tk.TclError:
                pass
            self._all_bind = None
        try:
            self.top.grab_release()
        except tk.TclError:
            pass
        try:
            self.top.destroy()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close(reason)
        if self.parent_menu is not None:
            if self.parent_menu.child is self:
                self.parent_menu.child = None
            try:
                self.parent_menu.top.grab_set()
            except tk.TclError:
                pass

    def winfo_exists(self):
        return not self._closed and self.top.winfo_exists()


# ------------------------------------------------------------ slim scrollbar
class SlimScrollbar(tk.Canvas):
    """Windows 11-style overlay scrollbar: transparent track, pill thumb.

    ``command`` is called with a single float (the new first-visible
    fraction), e.g. ``command=text.yview_moveto``.
    """

    THICKNESS = 12

    def __init__(self, parent, orient="vertical", command=None, colors=None, bg=None):
        self.orient = orient
        self.command = command or (lambda _frac: None)
        self.colors = colors or {}
        self._bg = bg or self.colors.get("text_bg", "#202020")
        self._first = 0.0
        self._last = 1.0
        self._hover = False
        self._dragging = False
        self._grab_offset = 0.0
        vertical = orient == "vertical"
        super().__init__(
            parent,
            width=self.THICKNESS if vertical else 1,
            height=1 if vertical else self.THICKNESS,
            bg=self._bg,
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_motion)
        self.bind("<ButtonRelease-1>", self._on_release)

    # ------------------------------------------------------------ public API
    def set(self, first, last):
        try:
            first, last = float(first), float(last)
        except (TypeError, ValueError):
            return
        self._first = max(0.0, min(1.0, first))
        self._last = max(self._first, min(1.0, last))
        self._redraw()

    def get(self):
        return (self._first, self._last)

    def set_colors(self, colors, bg=None):
        self.colors = colors or {}
        if bg is not None:
            self._bg = bg
        self.configure(bg=self._bg)
        self._redraw()

    # ------------------------------------------------------------ drawing
    def _thumb_color(self):
        key = "scrollbar_hover" if (self._hover or self._dragging) else "scrollbar"
        color = self.colors.get(key)
        if color:
            return color
        return mix(self._bg, self.colors.get("fg", "#F3F3F3"), 0.35)

    def _redraw(self):
        if not self.winfo_exists():
            return
        self.delete("thumb")
        if self._first <= 0.0 and self._last >= 1.0:
            return  # everything visible: overlay hidden, like Windows 11
        w = self.winfo_width() if self.winfo_width() > 1 else self.winfo_reqwidth()
        h = self.winfo_height() if self.winfo_height() > 1 else self.winfo_reqheight()
        if w <= 1 or h <= 1:
            return
        vertical = self.orient == "vertical"
        span = max(0.0, self._last - self._first)
        thick = 8 if (self._hover or self._dragging) else 5
        color = self._thumb_color()
        if vertical:
            x0 = (w - thick) / 2
            length = min(h, max(20.0, span * h))
            y0 = min(self._first * h, h - length)
            self._pill(x0, y0, x0 + thick, y0 + length, color)
        else:
            y0 = (h - thick) / 2
            length = min(w, max(20.0, span * w))
            x0 = min(self._first * w, w - length)
            self._pill(x0, y0, x0 + length, y0 + thick, color)

    def _pill(self, x0, y0, x1, y1, color):
        r = min((x1 - x0) / 2, (y1 - y0) / 2)
        if r <= 0:
            return
        for item in (
            self.create_rectangle(x0 + r, y0, x1 - r, y1, fill=color, outline="", tags="thumb"),
            self.create_rectangle(x0, y0 + r, x1, y1 - r, fill=color, outline="", tags="thumb"),
            self.create_arc(x0, y0, x0 + 2 * r, y0 + 2 * r, start=90, extent=90, fill=color, outline="", tags="thumb"),
            self.create_arc(x1 - 2 * r, y0, x1, y0 + 2 * r, start=0, extent=90, fill=color, outline="", tags="thumb"),
            self.create_arc(x0, y1 - 2 * r, x0 + 2 * r, y1, start=180, extent=90, fill=color, outline="", tags="thumb"),
            self.create_arc(x1 - 2 * r, y1 - 2 * r, x1, y1, start=270, extent=90, fill=color, outline="", tags="thumb"),
        ):
            _ = item

    # ------------------------------------------------------------ events
    def _fraction(self, event):
        if self.orient == "vertical":
            size = self.winfo_height()
            return max(0.0, min(1.0, event.y / size)) if size > 1 else 0.0
        size = self.winfo_width()
        return max(0.0, min(1.0, event.x / size)) if size > 1 else 0.0

    def _jump(self, fraction):
        max_first = max(0.0, 1.0 - (self._last - self._first))
        self.command(max(0.0, min(max_first, fraction)))

    def _on_enter(self, _event=None):
        self._hover = True
        self._redraw()

    def _on_leave(self, _event=None):
        self._hover = False
        if not self._dragging:
            self._redraw()

    def _on_press(self, event):
        if self._first <= 0.0 and self._last >= 1.0:
            return "break"
        frac = self._fraction(event)
        self._dragging = True
        self._hover = True
        if self._first <= frac <= self._last:
            self._grab_offset = frac - self._first
        else:
            self._grab_offset = (self._last - self._first) / 2
            self._jump(frac - self._grab_offset)
        self._redraw()
        return "break"

    def _on_motion(self, event):
        if not self._dragging:
            return None
        self._jump(self._fraction(event) - self._grab_offset)
        return "break"

    def _on_release(self, _event=None):
        self._dragging = False
        self._redraw()
        return "break"


# ------------------------------------------------------------ scrollframe
class ScrollFrame(ttk.Frame):
    """A scrollable frame with optional animated wheel scrolling."""

    def __init__(self, parent, colors, get_smooth=None, bg_key="sidebar_bg"):
        super().__init__(parent, style="TFrame")
        self.colors = colors
        self.get_smooth = get_smooth or (lambda: False)
        self.bg = colors.get(bg_key, "#181818")
        self._after = None
        _ALL_SCROLLFRAMES.append(self)

        self.canvas = tk.Canvas(
            self, bg=self.bg, highlightthickness=0, bd=0, relief="flat"
        )
        self.vbar = SlimScrollbar(
            self, orient="vertical", command=self.canvas.yview_moveto,
            colors=colors, bg=self.bg,
        )
        self.inner = tk.Frame(self.canvas, bg=self.bg)
        self.window_id = self.canvas.create_window(
            (0, 0), window=self.inner, anchor="nw"
        )

        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vbar.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.inner.bind("<MouseWheel>", self._on_wheel)

    def _on_inner_configure(self, event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event=None):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def _on_wheel(self, event):
        if not self.get_smooth():
            return None
        self._animate(event.delta)
        return "break"

    def _animate(self, delta):
        top, bottom = self.canvas.yview()
        step = 0.04 if delta > 0 else -0.04
        target = max(0.0, min(1.0, top + step))
        if self._after is not None:
            try:
                self.after_cancel(self._after)
            except tk.TclError:
                pass
        start = top
        steps = 9

        def tick(i):
            if not self.winfo_exists():
                return
            t = ease_out(i / steps)
            self.canvas.yview_moveto(start + (target - start) * t)
            if i < steps:
                self._after = self.after(14, lambda: tick(i + 1))
            else:
                self._after = None

        tick(0)

    def cancel(self):
        if self._after is not None:
            try:
                self.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def set_colors(self, colors, bg_key="sidebar_bg"):
        self.colors = colors
        self.bg = colors.get(bg_key, "#202020")
        self.canvas.configure(bg=self.bg)
        self.inner.configure(bg=self.bg)
        self.vbar.set_colors(colors, bg=self.bg)

    def set_smooth(self, get_smooth):
        self.get_smooth = get_smooth
