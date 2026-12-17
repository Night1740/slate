"""File Explorer - left sidebar with project tree."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .widgets import ScrollFrame
from .syntax import get_file_icon


class FileExplorer:
    def __init__(self, app, parent):
        self.app = app
        self.parent = parent
        self.root_path = None
        self.tree_items = {}  # path -> (frame, children_frame, expanded)

        c = app.colors
        self.frame = tk.Frame(parent, width=280, bg=c["sidebar_bg"])
        self.frame.pack_propagate(False)

        # Header
        header = tk.Frame(self.frame, bg=c["panel_bg"], height=32)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        tk.Label(
            header, text="EXPLORER", bg=c["panel_bg"], fg=c["fg"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=10, pady=4)

        self.open_folder_btn = app.make_button(
            header, "Open Folder", command=self.open_folder_dialog,
            kind="ghost", parent_bg=c["panel_bg"], height=24,
        )
        self.open_folder_btn.pack(side="right", padx=(0, 6))

        # Tree area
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

        self._configure_styles()
        self._render_empty()
        self.frame.pack(fill="both", expand=True)

    def _configure_styles(self):
        c = self.app.colors
        st = ttk.Style()
        st.configure("Explorer.Empty.TLabel", background=c["sidebar_bg"], foreground=c["muted"])

    def _render_empty(self):
        for child in self.body.winfo_children():
            child.destroy()
        c = self.app.colors
        tk.Label(
            self.body, text="No folder opened\nClick 'Open Folder' to start",
            bg=c["sidebar_bg"], fg=c["muted"], font=("Segoe UI", 9),
            justify="center",
        ).pack(expand=True, pady=40)

    def open_folder_dialog(self):
        folder = filedialog.askdirectory(parent=self.frame, title="Open Folder")
        if folder:
            self.open_folder(folder)

    def open_folder(self, path):
        """Open a folder as the workspace root."""
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            return
        self.root_path = path
        self.tree_items.clear()
        self._render_tree()
        self.app.request_state_save()

    def _render_tree(self):
        for child in self.body.winfo_children():
            child.destroy()
        if not self.root_path:
            self._render_empty()
            return

        c = self.app.colors
        # Root folder
        root_name = os.path.basename(self.root_path) or self.root_path
        self._render_node(self.body, self.root_path, root_name, depth=0, is_root=True)
        self.scroll._on_inner_configure()

    def _render_node(self, parent, path, name, depth=0, is_root=False):
        c = self.app.colors
        is_dir = os.path.isdir(path)
        node_id = path

        frame = tk.Frame(parent, bg=c["sidebar_bg"])
        frame.pack(fill="x", padx=(depth * 16, 0))

        # Expand/collapse button for directories
        if is_dir:
            expanded = self.tree_items.get(path, (None, None, False))[2]
            exp_btn = self.app.make_button(
                frame, "▼" if expanded else "▶",
                kind="icon", width=18, height=18, radius=4,
                parent_bg=c["sidebar_bg"], font_size=8,
                command=lambda p=path: self._toggle_expand(p),
            )
            exp_btn.pack(side="left", padx=(2, 0), pady=1)
        else:
            # Spacer for files
            tk.Frame(frame, width=18, bg=c["sidebar_bg"]).pack(side="left")

        # Icon
        icon = get_file_icon(self._detect_language(path)) if not is_dir else ""
        tk.Label(
            frame, text=icon, bg=c["sidebar_bg"], fg=c["fg"],
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(2, 4))

        # Name label
        label = tk.Label(
            frame, text=name, bg=c["sidebar_bg"], fg=c["fg"],
            font=("Segoe UI", 9), anchor="w",
            cursor="hand2" if not is_dir else "arrow",
        )
        label.pack(side="left", fill="x", expand=True, pady=2)

        if not is_dir:
            label.bind("<Button-1>", lambda e, p=path: self._open_file(p))
            label.bind("<Double-Button-1>", lambda e, p=path: self._open_file(p))
        else:
            label.bind("<Button-1>", lambda e, p=path: self._toggle_expand(p))

        # Context menu
        frame.bind("<Button-3>", lambda e, p=path: self._show_context_menu(p, e))
        label.bind("<Button-3>", lambda e, p=path: self._show_context_menu(p, e))

        # Children container
        children_frame = tk.Frame(parent, bg=c["sidebar_bg"])
        if is_dir and self.tree_items.get(path, (None, None, False))[2]:
            children_frame.pack(fill="x", padx=(16, 0))
            self._populate_children(path, children_frame)

        self.tree_items[path] = (frame, children_frame, self.tree_items.get(path, (None, None, False))[2])

    def _populate_children(self, path, children_frame):
        """Populate children of a directory."""
        c = self.app.colors
        try:
            entries = sorted(os.listdir(path))
        except OSError:
            return

        for name in entries:
            full = os.path.join(path, name)
            # Skip hidden/system files
            if name.startswith(".") and name not in (".gitignore", ".env", ".dockerignore"):
                continue
            self._render_node(children_frame, full, name, depth=0)

    def _toggle_expand(self, path):
        item = self.tree_items.get(path)
        if not item:
            return
        frame, children_frame, expanded = item
        expanded = not expanded
        self.tree_items[path] = (frame, children_frame, expanded)

        if expanded:
            self._populate_children(path, children_frame)
            children_frame.pack(fill="x", padx=(16, 0))
        else:
            for child in children_frame.winfo_children():
                child.destroy()
            children_frame.pack_forget()

        # Update expand button
        for widget in frame.winfo_children():
            if isinstance(widget, tk.Canvas):  # RoundedButton
                widget.itemconfigure(widget._text_item, text="▼" if expanded else "▶")

        self.scroll._on_inner_configure()

    def _detect_language(self, path):
        from .syntax import detect_language
        return detect_language(path)

    def _open_file(self, path):
        """Open a file in the editor."""
        try:
            self.app.open_file(path)
        except Exception as e:
            messagebox.showerror("Slate", f"Could not open file:\n{e}", parent=self.frame)

    def _show_context_menu(self, path, event):
        c = self.app.colors
        is_dir = os.path.isdir(path)
        menu = tk.Menu(self.frame, tearoff=0, bg=c["button_bg"], fg=c["fg"],
                       activebackground=c["button_hover"], activeforeground=c["fg"])

        if is_dir:
            menu.add_command(label="New File", command=lambda: self._new_file(path))
            menu.add_command(label="New Folder", command=lambda: self._new_folder(path))
            menu.add_separator()
            menu.add_command(label="Delete", command=lambda: self._delete(path))
        else:
            menu.add_command(label="Open", command=lambda: self._open_file(path))
            menu.add_separator()
            menu.add_command(label="Delete", command=lambda: self._delete(path))

        menu.add_separator()
        menu.add_command(label="Copy Path", command=lambda: self._copy_path(path))
        menu.add_command(label="Reveal in Explorer", command=lambda: self._reveal_in_explorer(path))

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _new_file(self, dir_path):
        name = self.app.simple_dialog("New File", "File name:", parent=self.frame)
        if name:
            full = os.path.join(dir_path, name)
            try:
                Path(full).touch()
                self._refresh_parent(dir_path)
            except OSError as e:
                messagebox.showerror("Slate", f"Could not create file:\n{e}", parent=self.frame)

    def _new_folder(self, dir_path):
        name = self.app.simple_dialog("New Folder", "Folder name:", parent=self.frame)
        if name:
            full = os.path.join(dir_path, name)
            try:
                os.makedirs(full, exist_ok=True)
                self._refresh_parent(dir_path)
            except OSError as e:
                messagebox.showerror("Slate", f"Could not create folder:\n{e}", parent=self.frame)

    def _delete(self, path):
        name = os.path.basename(path)
        if not messagebox.askyesno("Slate", f"Delete '{name}'?", parent=self.frame):
            return
        try:
            if os.path.isdir(path):
                import shutil
                shutil.rmtree(path)
            else:
                os.remove(path)
            parent = os.path.dirname(path)
            self._refresh_parent(parent)
        except OSError as e:
            messagebox.showerror("Slate", f"Could not delete:\n{e}", parent=self.frame)

    def _copy_path(self, path):
        self.frame.clipboard_clear()
        self.frame.clipboard_append(path)

    def _reveal_in_explorer(self, path):
        try:
            if os.name == "nt":
                import subprocess
                subprocess.run(["explorer", "/select,", path], check=False)
        except Exception:
            pass

    def _refresh_parent(self, path):
        """Refresh the tree for a parent directory."""
        if path in self.tree_items:
            frame, children_frame, expanded = self.tree_items[path]
            for child in children_frame.winfo_children():
                child.destroy()
            if expanded:
                self._populate_children(path, children_frame)
            self.scroll._on_inner_configure()

    def refresh_theme(self):
        c = self.app.colors
        self.frame.configure(bg=c["sidebar_bg"])
        self.scroll.set_colors(c)
        self._configure_styles()
        self._render_tree()

    def simple_dialog(self, title, prompt, parent=None):
        """Simple input dialog - reuse from app."""
        from tkinter import simpledialog
        return simpledialog.askstring(title, prompt, parent=parent or self.frame)

    def destroy(self):
        self.frame.destroy()