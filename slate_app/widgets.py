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


def animate_bg(widget, from_color, to_color, ms=220, steps=12):
    """Softly transition a tk widget's background color."""
    if steps <= 0:
        return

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
        self.radius = radius
        self.padx = padx

        palette = self._palette(kind, colors or {})
        self.base_color = palette["selected"] if selected else palette["bg"]
        self.hover_color = palette["hover"]
        self.press_color = palette["press"]
        self.fg_color = palette["fg_selected"] if selected else palette["fg"]
        self.current_color = self.base_color

        if width is None:
            measure = tkfont.Font(family=self.font[0], size=self.font[1]).measure(text)
            width = max(22, measure + padx * 2)
        self.btn_width = int(width)
        self.btn_height = int(height)

        bg = parent_bg or colors.get("app_bg", "#1F1F1F") if colors else "#1F1F1F"
        super().__init__(
            parent,
            width=self.btn_width,
            height=self.btn_height,
            bg=bg,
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
        if kind == "primary":
            return {
                "bg": c.get("accent", "#007ACC"),
                "selected": c.get("accent_hover", "#1A8AD4"),
                "hover": c.get("accent_hover", "#1A8AD4"),
                "press": c.get("accent_press", "#0063A6"),
                "fg": c.get("accent_fg", "#FFFFFF"),
                "fg_selected": c.get("accent_fg", "#FFFFFF"),
            }
        if kind == "ghost":
            return {
                "bg": c.get("app_bg", "#1F1F1F"),
                "selected": c.get("button_bg", "#2A2D2E"),
                "hover": c.get("button_bg", "#2A2D2E"),
                "press": c.get("button_active", "#31363B"),
                "fg": c.get("fg", "#D4D4D4"),
                "fg_selected": c.get("accent", "#007ACC"),
            }
        if kind == "icon":
            return {
                "bg": c.get("button_bg", "#2A2D2E"),
                "selected": c.get("accent", "#007ACC"),
                "hover": c.get("button_hover", "#31363B"),
                "press": c.get("button_press", "#3A4148"),
                "fg": c.get("fg", "#D4D4D4"),
                "fg_selected": c.get("accent_fg", "#FFFFFF"),
            }
        if kind == "tab":
            return {
                "bg": c.get("tab_inactive", "#181818"),
                "selected": c.get("tab_active", "#1F1F1F"),
                "hover": c.get("tab_hover", "#252526"),
                "press": c.get("tab_active", "#1F1F1F"),
                "fg": c.get("muted", "#8A8A8A"),
                "fg_selected": c.get("fg", "#D4D4D4"),
            }
        if kind == "danger":
            return {
                "bg": c.get("danger", "#F14C4C"),
                "selected": c.get("danger", "#F14C4C"),
                "hover": c.get("danger_hover", "#FF6B6B"),
                "press": c.get("danger", "#F14C4C"),
                "fg": c.get("accent_fg", "#FFFFFF"),
                "fg_selected": c.get("accent_fg", "#FFFFFF"),
            }
        return {
            "bg": c.get("button_bg", "#2A2D2E"),
            "selected": c.get("accent", "#007ACC"),
            "hover": c.get("button_hover", "#31363B"),
            "press": c.get("button_press", "#3A4148"),
            "fg": c.get("fg", "#D4D4D4"),
            "fg_selected": c.get("accent_fg", "#FFFFFF"),
        }

    # ------------------------------------------------------------ drawing
    def _draw_round_rect(self, color):
        w, h, r = self.btn_width, self.btn_height, min(self.radius, self.btn_height // 2)
        items = [
            self.create_rectangle(r, 0, w - r, h, fill=color, outline=""),
            self.create_rectangle(0, r, w, h - r, fill=color, outline=""),
            self.create_arc(0, 0, 2 * r, 2 * r, start=90, extent=90, fill=color, outline=""),
            self.create_arc(w - 2 * r, 0, w, 2 * r, start=0, extent=90, fill=color, outline=""),
            self.create_arc(0, h - 2 * r, 2 * r, h, start=180, extent=90, fill=color, outline=""),
            self.create_arc(w - 2 * r, h - 2 * r, w, h, start=270, extent=90, fill=color, outline=""),
        ]
        return items

    def _fill(self, color):
        self.current_color = color
        for item in self._shape:
            self.itemconfigure(item, fill=color)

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
        palette = self._palette(self.kind, self.colors)
        self.base_color = palette["selected"] if selected else palette["bg"]
        fg = palette["fg_selected"] if selected else palette["fg"]
        self.itemconfigure(self._text_item, fill=fg)
        self._animate_to(self.base_color)

    def set_text(self, text):
        self.text_value = text
        self.itemconfigure(self._text_item, text=text)

    def animate_in(self, ms=260):
        start = mix(self.base_color, self.colors.get("accent", "#007ACC"), 0.45)
        self._fill(start)
        self._animate_to(self.base_color, ms=ms)

    def set_colors(self, colors, selected=None):
        self.colors = colors
        if selected is not None:
            self.selected = selected
        palette = self._palette(self.kind, colors)
        self.base_color = palette["selected"] if self.selected else palette["bg"]
        self.hover_color = palette["hover"]
        self.press_color = palette["press"]
        palette_fg = palette["fg_selected"] if self.selected else palette["fg"]
        self.itemconfigure(self._text_item, fill=palette_fg, font=self.font)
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
        self._animate_to(self.hover_color, ms=110)
        if self.command:
            self.command()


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
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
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
        self.bg = colors.get(bg_key, "#181818")
        self.canvas.configure(bg=self.bg)
        self.inner.configure(bg=self.bg)

    def set_smooth(self, get_smooth):
        self.get_smooth = get_smooth
