"""Time-machine undo: scrub snapshots from the last hour and restore any point."""

import tkinter as tk
from datetime import datetime
from tkinter import ttk

from .widgets import RoundedButton


def _ago(when, now):
    seconds = max(0, int((now - when).total_seconds()))
    if seconds < 10:
        return "just now"
    if seconds < 60:
        return f"{seconds}s ago"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    return f"{seconds // 3600}h ago"


class TimeMachineDialog:
    def __init__(self, app, tab):
        self.app = app
        self.tab = tab
        self.snapshots = tab.history_snapshots()
        c = app.colors

        self.top = tk.Toplevel(app.root)
        self.top.title(f"Time Machine - {tab.label}")
        self.top.transient(app.root)
        self.top.geometry("640x520")
        self.top.minsize(480, 360)
        self.top.configure(bg=c["app_bg"])
        self.top.protocol("WM_DELETE_WINDOW", self.close)

        frm = ttk.Frame(self.top, padding=14)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(0, weight=1)
        frm.rowconfigure(3, weight=1)

        ttk.Label(
            frm,
            text="Scrub through the last hour of typing, preview a point, then restore it.",
            style="Subtle.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.when_var = tk.StringVar(value="")
        self.meta_var = tk.StringVar(value="")
        ttk.Label(frm, textvariable=self.when_var, font=("Segoe UI", 11, "bold")).grid(
            row=1, column=0, sticky="w"
        )
        ttk.Label(frm, textvariable=self.meta_var, style="Subtle.TLabel").grid(
            row=2, column=0, sticky="w", pady=(0, 8)
        )

        self.preview = tk.Text(
            frm,
            wrap="word",
            font=app.font_tuple(),
            bg=c["text_bg"],
            fg=c["text_fg"],
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=8,
        )
        self.preview.grid(row=3, column=0, sticky="nsew")
        self.preview.configure(state="disabled")

        self.scale_var = tk.DoubleVar(value=float(len(self.snapshots) - 1))
        self.scale = ttk.Scale(
            frm,
            from_=0,
            to=max(0, len(self.snapshots) - 1),
            orient="horizontal",
            variable=self.scale_var,
            command=self._on_scrub,
        )
        self.scale.grid(row=4, column=0, sticky="ew", pady=(10, 2))
        ttk.Label(
            frm,
            text="Older  <- scrub ->  Now",
            style="Subtle.TLabel",
            anchor="center",
        ).grid(row=5, column=0, sticky="ew")

        btns = ttk.Frame(frm)
        btns.grid(row=6, column=0, sticky="e", pady=(12, 0))
        app.make_button(
            btns, "Close", command=self.close, kind="ghost", height=28,
            parent_bg=c["app_bg"],
        ).pack(side="left", padx=(0, 6))
        app.make_button(
            btns, "Restore This Point", command=self.restore, kind="primary",
            height=28, parent_bg=c["app_bg"],
        ).pack(side="left")

        self.top.bind("<Escape>", lambda e: self.close())
        self.top.bind("<Left>", lambda e: self._step(-1))
        self.top.bind("<Right>", lambda e: self._step(1))
        self._show(len(self.snapshots) - 1)
        self.scale.focus_set()
        try:
            self.top.grab_set()
        except tk.TclError:
            pass

    def refresh_theme(self):
        c = self.app.colors
        self.top.configure(bg=c["app_bg"])
        self.preview.configure(
            bg=c["text_bg"], fg=c["text_fg"],
            insertbackground=c["cursor"],
            selectbackground=c["select_bg"],
            selectforeground=c["select_fg"],
        )

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, RoundedButton):
                    child.set_colors(c, parent_bg=c["app_bg"])
                walk(child)

        walk(self.top)

    def _index(self):
        return max(0, min(len(self.snapshots) - 1, int(round(self.scale_var.get()))))

    def _on_scrub(self, _value=None):
        self._show(self._index())

    def _step(self, delta):
        idx = max(0, min(len(self.snapshots) - 1, self._index() + delta))
        self.scale_var.set(float(idx))
        self._show(idx)
        return "break"

    def _show(self, idx):
        if not self.snapshots:
            return
        snap = self.snapshots[idx]
        now = datetime.now()
        when = snap["time"]
        self.when_var.set(f"{when.strftime('%H:%M:%S')}  ({_ago(when, now)})")
        text = snap["text"]
        self.meta_var.set(
            f"Snapshot {idx + 1} of {len(self.snapshots)}  ·  "
            f"{len(text.split())} words · {len(text)} chars"
        )
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", text)
        self.preview.configure(state="disabled")
        self.preview.yview_moveto(0.0)

    def restore(self):
        if not self.snapshots:
            return
        snap = self.snapshots[self._index()]
        self.tab.restore_snapshot(snap["text"], snap.get("cursor", 0))
        self.close()

    def close(self):
        try:
            self.top.grab_release()
        except tk.TclError:
            pass
        self.app.tm_dialog = None
        self.top.destroy()
        if self.tab.frame.winfo_exists():
            self.tab.text.focus_set()
