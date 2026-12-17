"""Smooth, VS Code-style caret rendering for Slate."""

import math
import tkinter as tk

from .widgets import mix


class SmoothCaret:
    """Draws an animated caret above the Text widget's native one."""

    def __init__(self, text, colors, state, is_active):
        self.text = text
        self.colors = colors
        self.state = state
        self.is_active = is_active

        self.bar = tk.Frame(
            text,
            width=2,
            height=18,
            bg=colors.get("cursor", "#AEAFAD"),
            bd=0,
            highlightthickness=0,
        )
        self.bar.place_forget()

        # Text.bbox() coordinates include the widget's padx/pady, while
        # place() coordinates are relative to the padded content area.
        self.padx = self._to_pixels(text.cget("padx"))
        self.pady = self._to_pixels(text.cget("pady"))

        self.x = 0.0
        self.y = 0.0
        self.target_x = 0.0
        self.target_y = 0.0
        self.line_h = 18
        self.tick_count = 0
        self.placed = False
        self._after = None

    @staticmethod
    def _to_pixels(value):
        """Tk padding values may be '12', '12p', or '0'."""
        try:
            return int(str(value).rstrip("p"))
        except ValueError:
            return 0

    def enabled(self):
        return bool(
            self.state.get("cursor_smooth_caret", True)
            and self.state.get("ui_motion", True)
        )

    def set_colors(self, colors):
        self.colors = colors

    def set_native(self, enabled):
        """Show/hide the plain native caret (used when animation is off)."""
        try:
            self.text.configure(insertwidth=2 if enabled else 0)
        except tk.TclError:
            pass

    def target_changed(self):
        if not self.enabled():
            self.hide()
            return
        bbox = self.text.bbox("insert")
        if bbox:
            self.target_x = float(bbox[0]) - self.padx
            self.target_y = float(bbox[1]) - self.pady
            self.line_h = max(10, int(bbox[3]))
        else:
            # At end of line, anchor against the previous character.
            try:
                line, col = self.text.index("insert").split(".")
                if int(col) > 0:
                    prev = self.text.bbox(f"{line}.{int(col) - 1}")
                    if prev:
                        self.target_x = float(prev[0]) + float(prev[2]) - self.padx
                        self.target_y = float(prev[1]) - self.pady
                        self.line_h = max(10, int(prev[3]))
                    else:
                        self.hide()
                        return
                else:
                    self.hide()
                    return
            except (ValueError, tk.TclError):
                self.hide()
                return
        if not self.placed:
            self.x, self.y = self.target_x, self.target_y
            self.bar.place(in_=self.text, x=int(self.x), y=int(self.y))
            self.placed = True
        if self._after is None:
            self._loop()

    def activate(self):
        if self.enabled():
            self.target_changed()
        else:
            self.hide()

    def hide(self):
        if self.placed:
            self.bar.place_forget()
            self.placed = False
        if self._after is not None:
            try:
                self.bar.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def _loop(self):
        if not self.is_active() or not self.enabled() or not self.placed:
            self._after = None
            return

        self.tick_count += 1
        speed = 0.34 * max(0.4, float(self.state.get("animation_speed", 1.0)))
        self.x += (self.target_x - self.x) * speed
        self.y += (self.target_y - self.y) * speed

        style = self.state.get("cursor_blinking", "smooth")
        phase = (self.tick_count % 60) / 60.0
        scale = 1.0

        if style == "solid":
            alpha = 1.0
        elif style == "blink":
            alpha = 1.0 if phase < 0.5 else 0.12
        elif style == "phase":
            alpha = 0.18 + 0.82 * phase
        elif style == "expand":
            alpha = 1.0
            scale = 0.35 + 0.65 * (0.5 + 0.5 * math.cos(phase * 2 * math.pi))
        else:  # smooth
            alpha = 0.12 + 0.88 * (0.5 + 0.5 * math.cos(phase * 2 * math.pi))

        bg = self.colors.get("text_bg", "#1F1F1F")
        fg = self.colors.get("cursor", "#AEAFAD")
        color = mix(bg, fg, alpha)
        height = max(2, int(self.line_h * scale))

        try:
            self.bar.configure(bg=color, height=height, width=2)
            self.bar.place(in_=self.text, x=int(self.x), y=int(self.y))
        except tk.TclError:
            self._after = None
            return

        self._after = self.bar.after(16, self._loop)
