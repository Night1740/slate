"""Search panel: find a plain string in open tabs or a chosen folder."""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from .widgets import ScrollFrame, animate_bg, mix

TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".log", ".json", ".jsonl", ".csv", ".tsv",
    ".xml", ".yaml", ".yml", ".ini", ".cfg", ".conf", ".toml", ".env",
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".html", ".htm",
    ".css", ".scss", ".less", ".java", ".c", ".h", ".cpp", ".hpp", ".cs",
    ".go", ".rs", ".rb", ".php", ".sql", ".sh", ".bat", ".ps1", ".vue",
    ".svelte", ".rst", ".tex", ".properties", ".gradle", ".lua", ".pl",
}

EXCLUDED_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", ".idea", ".vscode", ".pytest_cache", ".mypy_cache",
    "AppData", "Windows", "Program Files", "Program Files (x86)",
    "ProgramData", "$Recycle.Bin", "System Volume Information",
}

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_RESULTS = 500


class SearchPanel:
    def __init__(self, app, parent):
        self.app = app
        self.frame = tk.Frame(parent, bg=app.colors["sidebar_bg"])
        self.query_var = tk.StringVar()
        self.scope_var = tk.StringVar(value=app.state.get("search_scope", "open"))
        self.folder_var = tk.StringVar(value=app.state.get("search_folder", ""))
        self.case_var = tk.BooleanVar(value=False)
        self.count_var = tk.StringVar(value="")

        self.cancel_flag = threading.Event()
        self.queue = queue.Queue()
        self.worker = None
        self.poll_after = None
        self.results = []
        self.total = 0

        self._build()

    # ------------------------------------------------------------ UI
    def _build(self):
        for child in self.frame.winfo_children():
            child.destroy()
        c = self.app.colors

        tk.Label(
            self.frame, text="SEARCH", bg=c["sidebar_bg"], fg=c["muted"],
            font=("Segoe UI", 8, "bold"), anchor="w",
        ).pack(fill="x", padx=10, pady=(10, 4))

        head = tk.Frame(self.frame, bg=c["sidebar_bg"])
        head.pack(fill="x", padx=10, pady=(0, 6))
        self.scope_buttons = {}
        for text, scope in (("Open files", "open"), ("Folder", "folder")):
            btn = self.app.make_button(
                head,
                text,
                command=lambda s=scope: self.set_scope(s),
                kind="ghost",
                parent_bg=c["sidebar_bg"],
            )
            btn.pack(side="left", padx=(0, 4))
            self.scope_buttons[scope] = btn

        self.folder_row = tk.Frame(self.frame, bg=c["sidebar_bg"])
        self.folder_label = tk.Label(
            self.folder_row,
            text=self._folder_text(),
            bg=c["sidebar_bg"],
            fg=c["muted"],
            font=("Segoe UI", 8),
            anchor="w",
        )
        self.folder_label.pack(side="left", fill="x", expand=True, padx=(10, 4))
        self.app.make_button(
            self.folder_row,
            "Folder…",
            command=self.choose_folder,
            kind="ghost",
            parent_bg=c["sidebar_bg"],
        ).pack(side="right", padx=(0, 10))
        self.folder_row.pack(fill="x", pady=(0, 4))

        entry_row = tk.Frame(self.frame, bg=c["sidebar_bg"])
        entry_row.pack(fill="x", padx=10, pady=(4, 4))
        self.entry = ttk.Entry(entry_row, textvariable=self.query_var)
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.entry.bind("<Return>", lambda e: self.search())
        self.search_btn = self.app.make_button(
            entry_row, "Search", command=self.search, kind="primary",
            parent_bg=c["sidebar_bg"], height=26,
        )
        self.search_btn.pack(side="left", padx=(0, 4))
        self.cancel_btn = self.app.make_button(
            entry_row, "×", command=self.cancel, kind="icon",
            parent_bg=c["sidebar_bg"], width=26, height=26,
        )
        self.cancel_btn.pack(side="left")

        case_row = tk.Frame(self.frame, bg=c["sidebar_bg"])
        case_row.pack(anchor="w", padx=10, pady=(0, 4))
        self.case_btn = self.app.make_button(
            case_row, "Aa", kind="ghost", width=30, height=22, radius=6,
            parent_bg=c["sidebar_bg"], command=self._toggle_case,
        )
        self.case_btn.pack(side="left")
        self.case_btn.set_selected(bool(self.case_var.get()))
        tk.Label(
            case_row, text="Match case", bg=c["sidebar_bg"], fg=c["muted"],
            font=("Segoe UI", 8),
        ).pack(side="left", padx=(6, 0))

        tk.Label(
            self.frame, textvariable=self.count_var, bg=c["sidebar_bg"],
            fg=c["muted"], font=("Segoe UI", 8), anchor="w",
        ).pack(fill="x", padx=10, pady=(2, 4))

        self.results_scroll = ScrollFrame(
            self.frame,
            c,
            get_smooth=lambda: bool(
                self.app.state.get("ui_motion", True)
                and self.app.state.get("list_smooth_scrolling", True)
            ),
        )
        self.results_scroll.pack(fill="both", expand=True)
        self.results_inner = self.results_scroll.inner
        self._sync_scope()

    def _toggle_case(self):
        self.case_var.set(not self.case_var.get())
        if hasattr(self, "case_btn"):
            self.case_btn.set_selected(bool(self.case_var.get()))

    def refresh_theme(self):
        query = self.query_var.get()
        case = self.case_var.get()
        self.cancel()
        self._build()
        self.query_var.set(query)
        self.case_var.set(case)
        self._render_results()

    def focus(self):
        try:
            self.entry.focus_set()
        except tk.TclError:
            pass

    def _folder_text(self):
        folder = self.app.state.get("search_folder", "")
        if not folder:
            return "No folder selected"
        if len(folder) > 38:
            return "…" + folder[-37:]
        return folder

    def _sync_scope(self):
        scope = self.scope_var.get()
        for key, btn in self.scope_buttons.items():
            btn.set_selected(key == scope)
        if scope == "folder":
            self.folder_row.pack(fill="x", pady=(0, 4))
        else:
            self.folder_row.pack_forget()

    def set_scope(self, scope):
        self.scope_var.set(scope)
        self.app.state["search_scope"] = scope
        self._sync_scope()
        self.app.request_state_save()

    def choose_folder(self):
        folder = filedialog.askdirectory(
            parent=self.frame, title="Choose folder to search",
            initialdir=self.app.state.get("search_folder") or None,
        )
        if folder:
            self.app.state["search_folder"] = folder
            self.folder_label.configure(text=self._folder_text())
            self.app.request_state_save()

    # ------------------------------------------------------------ search
    def search(self):
        query = self.query_var.get()
        self.cancel()
        for child in self.results_inner.winfo_children():
            child.destroy()
        self.results = []
        self.total = 0
        if not query:
            self.count_var.set("Type something to search")
            return
        if self.scope_var.get() == "open":
            self._search_open(query)
        else:
            folder = self.app.state.get("search_folder", "")
            if not folder or not os.path.isdir(folder):
                self.count_var.set("Choose a folder first")
                return
            self._start_folder_search(folder, query)

    def _needle(self, query):
        return query if self.case_var.get() else query.lower()

    def _matches_in_line(self, line, needle, query):
        hay = line if self.case_var.get() else line.lower()
        start = 0
        while True:
            idx = hay.find(needle, start)
            if idx < 0:
                break
            yield idx
            start = idx + max(1, len(needle))

    def _search_open(self, query):
        needle = self._needle(query)
        for tab in self.app.tabs:
            try:
                content = tab.content()
            except tk.TclError:
                continue
            for line_no, line in enumerate(content.splitlines(), start=1):
                for col in self._matches_in_line(line, needle, query):
                    self.results.append(
                        {
                            "path": tab.path,
                            "tab_id": tab.id,
                            "label": tab.label,
                            "line": line_no,
                            "col": col,
                            "line_text": line,
                            "length": len(query),
                        }
                    )
        self.total = len(self.results)
        self.count_var.set(
            f"{self.total} match(es) in {len(self.app.tabs)} open file(s)"
        )
        self._render_results()

    def _start_folder_search(self, folder, query):
        self.cancel_flag.clear()
        self.count_var.set("Searching…")
        self.worker = threading.Thread(
            target=self._folder_worker,
            args=(folder, query, self.case_var.get(), self.cancel_flag, self.queue),
            daemon=True,
        )
        self.worker.start()
        self._poll()

    @staticmethod
    def _folder_worker(folder, query, case_sensitive, flag, out):
        needle = query if case_sensitive else query.lower()
        found = 0
        shown = 0
        try:
            for root, dirs, files in os.walk(folder, topdown=True):
                if flag.is_set():
                    break
                dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
                for name in files:
                    if flag.is_set():
                        break
                    ext = os.path.splitext(name)[1].lower()
                    if ext not in TEXT_EXTENSIONS:
                        continue
                    path = os.path.join(root, name)
                    try:
                        if os.path.getsize(path) > MAX_FILE_BYTES:
                            continue
                        data = open(path, "rb").read()
                    except OSError:
                        continue
                    if b"\x00" in data:
                        continue
                    text = None
                    if data.startswith(b"\xef\xbb\xbf"):
                        text = data.decode("utf-8-sig", errors="replace")
                    else:
                        for enc in ("utf-8", "cp1252"):
                            try:
                                text = data.decode(enc)
                                break
                            except UnicodeDecodeError:
                                continue
                    if text is None:
                        continue
                    for line_no, line in enumerate(text.splitlines(), start=1):
                        hay = line if case_sensitive else line.lower()
                        start = 0
                        while True:
                            idx = hay.find(needle, start)
                            if idx < 0:
                                break
                            found += 1
                            if shown < MAX_RESULTS:
                                out.put(
                                    {
                                        "path": path,
                                        "tab_id": None,
                                        "label": name,
                                        "line": line_no,
                                        "col": idx,
                                        "line_text": line,
                                        "length": len(query),
                                    }
                                )
                                shown += 1
                            start = idx + max(1, len(needle))
        except Exception as exc:
            out.put(("error", str(exc)))
        out.put(("done", found, shown))

    def _poll(self):
        if self.poll_after is not None:
            try:
                self.frame.after_cancel(self.poll_after)
            except tk.TclError:
                pass
            self.poll_after = None
        added = False
        done = None
        try:
            while True:
                item = self.queue.get_nowait()
                if isinstance(item, tuple) and item[0] == "done":
                    done = item
                elif isinstance(item, tuple) and item[0] == "error":
                    self.count_var.set(f"Error: {item[1]}")
                else:
                    self.results.append(item)
                    added = True
        except queue.Empty:
            pass

        if added:
            self._render_results()
            self.count_var.set(f"Found {len(self.results)}…")
        if done is not None:
            self.total = done[1]
            shown = done[2]
            if self.total > shown:
                self.count_var.set(
                    f"Showing {shown} of {self.total} match(es)"
                )
            else:
                self.count_var.set(f"{self.total} match(es)")
        if self.worker is not None and self.worker.is_alive():
            self.poll_after = self.frame.after(80, self._poll)
        else:
            self.poll_after = None

    def cancel(self):
        self.cancel_flag.set()
        if self.poll_after is not None:
            try:
                self.frame.after_cancel(self.poll_after)
            except tk.TclError:
                pass
            self.poll_after = None
        while True:
            try:
                self.queue.get_nowait()
            except queue.Empty:
                break

    # ------------------------------------------------------------ results
    def _render_results(self):
        for child in self.results_inner.winfo_children():
            child.destroy()
        c = self.app.colors
        if not self.results:
            tk.Label(
                self.results_inner,
                text="No results yet.",
                bg=c["sidebar_bg"], fg=c["muted"], font=("Segoe UI", 9),
            ).pack(anchor="w", padx=10, pady=8)
            return

        groups = {}
        for result in self.results:
            key = result.get("path") or result.get("tab_id")
            groups.setdefault(key, []).append(result)

        flat_index = 0
        for key, items in groups.items():
            name = items[0].get("label") or "Untitled"
            group = tk.Frame(self.results_inner, bg=c["sidebar_bg"])
            group.pack(fill="x", pady=(8, 0))
            head = tk.Frame(group, bg=c["sidebar_bg"])
            head.pack(fill="x", padx=10)
            tk.Label(
                head, text=name,
                bg=c["sidebar_bg"], fg=c["fg"],
                font=("Segoe UI", 9, "bold"), anchor="w",
            ).pack(side="left")
            tk.Label(
                head, text=str(len(items)),
                bg=c.get("selected_bg", c["sidebar_bg"]), fg=c["muted"],
                font=("Segoe UI", 8), padx=5,
            ).pack(side="left", padx=(6, 0))
            if items[0].get("path"):
                short = items[0]["path"]
                if len(short) > 42:
                    short = "…" + short[-41:]
                tk.Label(
                    group, text=short, bg=c["sidebar_bg"], fg=c["muted"],
                    font=("Segoe UI", 7), anchor="w",
                ).pack(fill="x", padx=10)
            for item in items:
                self._result_row(group, item, flat_index)
                flat_index += 1
        self.results_scroll._on_inner_configure()

    def _result_row(self, parent, item, index=0):
        c = self.app.colors
        base = c["sidebar_bg"]
        hover = c.get("sidebar_hover", c.get("hover_bg", "#2A2D2E"))
        row = tk.Frame(parent, bg=base)
        row.pack(fill="x", pady=1, padx=4)

        line_no = tk.Label(
            row, text=str(item["line"]), bg=base, fg=c["muted"],
            font=("Consolas", 8), width=5, anchor="e",
        )
        line_no.pack(side="left", padx=(4, 5), pady=5)

        line_text = item.get("line_text", "")
        col = item.get("col", 0)
        length = max(1, item.get("length", 1))
        window_start = max(0, col - 28)
        window_end = min(len(line_text), col + length + 60)
        before = line_text[window_start:col].strip() if window_start == 0 else line_text[window_start:col]
        match = line_text[col:col + length]
        after = line_text[col + length:window_end]
        if window_start > 0:
            before = "…" + before
        if window_end < len(line_text):
            after = after + "…"

        snippet = tk.Frame(row, bg=base)
        snippet.pack(side="left", fill="x", expand=True, pady=4)
        match_tint = mix(c["accent"], base, 0.35)
        match_lbl = None
        plain = []
        for text, is_match in ((before, False), (match, True), (after, False)):
            if not text:
                continue
            lbl = tk.Label(
                snippet, text=text,
                bg=match_tint if is_match else base,
                fg=c["fg"] if is_match else c["muted"],
                font=("Consolas", 8, "bold" if is_match else "normal"),
                anchor="w",
            )
            lbl.pack(side="left")
            if is_match:
                match_lbl = lbl
            else:
                plain.append(lbl)

        widgets = [row, line_no, snippet] + plain
        if match_lbl is not None:
            widgets.append(match_lbl)

        def paint(color, tint):
            targets = [(w, color) for w in widgets if w is not match_lbl]
            if match_lbl is not None:
                targets.append((match_lbl, tint))
            for w, target in targets:
                try:
                    if self.app.state.get("ui_motion", True):
                        animate_bg(w, w.cget("bg"), target, ms=120, steps=6)
                    else:
                        w.configure(bg=target)
                except tk.TclError:
                    pass

        def enter(e):
            if getattr(e, "detail", 0) == 1:
                return
            paint(hover, mix(c["accent"], hover, 0.35))

        def leave(e):
            if getattr(e, "detail", 0) == 1:
                return
            paint(base, match_tint)

        for w in widgets:
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
            w.bind("<Button-1>", lambda e, r=item: self._jump(r))

        if self.app.state.get("ui_motion", True):
            def fade():
                for w in widgets:
                    if w is match_lbl:
                        continue
                    try:
                        animate_bg(w, mix(base, c["accent"], 0.2), base, ms=240, steps=7)
                    except tk.TclError:
                        pass
                if match_lbl is not None:
                    try:
                        animate_bg(match_lbl, mix(match_tint, c["accent"], 0.35), match_tint, ms=240, steps=7)
                    except tk.TclError:
                        pass

            row.after(min(index * 20, 300), fade)

    def _jump(self, result):
        app = self.app
        tab = None
        if result.get("tab_id"):
            tab = app.find_tab(tab_id=result["tab_id"])
        if tab is None and result.get("path"):
            tab = app.find_tab(path=result["path"])
        if tab is None and result.get("path") and os.path.exists(result["path"]):
            tab = app.open_file(result["path"], select=False)
        if tab is None:
            return
        app.select_tab(tab)
        tab.set_cursor(result.get("line", 1), result.get("col", 0))

    def destroy(self):
        self.cancel()
        self.frame.destroy()
