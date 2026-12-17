"""VS Code-inspired color themes and ttk styling for Slate."""

from tkinter import ttk

THEMES = {
    "light": {
        "app_bg": "#FFFFFF",
        "panel_bg": "#F3F3F3",
        "sidebar_bg": "#F3F3F3",
        "activity_bg": "#F3F3F3",
        "fg": "#1F1F1F",
        "muted": "#6C6C6C",
        "border": "#E1E1E1",
        "field_bg": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "button_bg": "#E8E8E8",
        "button_hover": "#DFDFDF",
        "button_press": "#D2D2D2",
        "button_active": "#DFDFDF",
        "accent": "#007ACC",
        "accent_hover": "#1A8AD4",
        "accent_press": "#0063A6",
        "accent_fg": "#FFFFFF",
        "text_bg": "#FFFFFF",
        "text_fg": "#1F1F1F",
        "select_bg": "#ADD6FF",
        "select_fg": "#1F1F1F",
        "cursor": "#000000",
        "current_line": "#F2F6FA",
        "gutter_bg": "#FFFFFF",
        "gutter_fg": "#959595",
        "tab_active": "#FFFFFF",
        "tab_inactive": "#F3F3F3",
        "tab_hover": "#ECECEC",
        "tab_top": "#007ACC",
        "sidebar_bg": "#F3F3F3",
        "group_bg": "#FFFFFF",
        "card_bg": "#FFFFFF",
        "card_border": "#E1E1E1",
        "match_bg": "#F5D98B",
        "danger": "#E51400",
        "danger_hover": "#FF4A4A",
        "success": "#008000",
        "warning": "#B38300",
        "link": "#007ACC",
        "scrollbar": "#C1C1C1",
        "scrollbar_hover": "#A0A0A0",
        "status_bg": "#007ACC",
        "status_fg": "#FFFFFF",
        "title_bg": "#F3F3F3",
    },
    "dark": {
        "app_bg": "#1F1F1F",
        "panel_bg": "#181818",
        "sidebar_bg": "#181818",
        "activity_bg": "#181818",
        "fg": "#D4D4D4",
        "muted": "#858585",
        "border": "#2B2B2B",
        "field_bg": "#252526",
        "input_bg": "#3C3C3C",
        "button_bg": "#2A2D2E",
        "button_hover": "#31363B",
        "button_press": "#3A4148",
        "button_active": "#31363B",
        "accent": "#007ACC",
        "accent_hover": "#1A8AD4",
        "accent_press": "#0063A6",
        "accent_fg": "#FFFFFF",
        "text_bg": "#1F1F1F",
        "text_fg": "#D4D4D4",
        "select_bg": "#264F78",
        "select_fg": "#FFFFFF",
        "cursor": "#AEAFAD",
        "current_line": "#282828",
        "gutter_bg": "#1F1F1F",
        "gutter_fg": "#6E7681",
        "tab_active": "#1F1F1F",
        "tab_inactive": "#181818",
        "tab_hover": "#252526",
        "tab_top": "#007ACC",
        "sidebar_bg": "#181818",
        "group_bg": "#252526",
        "card_bg": "#252526",
        "card_border": "#2B2B2B",
        "match_bg": "#6B5315",
        "danger": "#F14C4C",
        "danger_hover": "#FF6B6B",
        "success": "#4EC9B0",
        "warning": "#CE9178",
        "link": "#4FC1FF",
        "scrollbar": "#424242",
        "scrollbar_hover": "#5A5A5A",
        "status_bg": "#007ACC",
        "status_fg": "#FFFFFF",
        "title_bg": "#181818",
    },
}


def apply_theme(root, style, theme_name):
    """Apply a theme to the root window, ttk styles, and return its colors."""
    c = THEMES.get(theme_name, THEMES["dark"]).copy()
    root.configure(bg=c["app_bg"])

    style.theme_use("clam")

    style.configure(
        ".",
        background=c["app_bg"],
        foreground=c["fg"],
        fieldbackground=c["field_bg"],
        bordercolor=c["border"],
        lightcolor=c["border"],
        darkcolor=c["border"],
        insertcolor=c["cursor"],
        font=("Segoe UI", 9),
    )
    style.configure("TFrame", background=c["app_bg"])
    style.configure("TLabel", background=c["app_bg"], foreground=c["fg"])
    style.configure(
        "Subtle.TLabel", background=c["app_bg"], foreground=c["muted"]
    )
    style.configure(
        "TEntry",
        fieldbackground=c["input_bg"],
        foreground=c["fg"],
        insertcolor=c["cursor"],
        bordercolor=c["border"],
    )
    style.configure("TCheckbutton", background=c["app_bg"], foreground=c["fg"])
    style.map("TCheckbutton", background=[("active", c["app_bg"])])
    style.configure("TCombobox", fieldbackground=c["input_bg"], foreground=c["fg"])
    style.configure("TLabelframe", background=c["app_bg"], bordercolor=c["border"])
    style.configure(
        "TLabelframe.Label",
        background=c["app_bg"],
        foreground=c["accent"],
        font=("Segoe UI", 9, "bold"),
    )
    style.configure(
        "Active.Tab.TLabel",
        background=c["tab_active"],
        foreground=c["fg"],
        padding=(11, 7),
        font=("Segoe UI", 9, "bold"),
    )
    style.configure(
        "Inactive.Tab.TLabel",
        background=c["tab_inactive"],
        foreground=c["muted"],
        padding=(11, 7),
        font=("Segoe UI", 9),
    )
    style.configure(
        "Bookmark.Title.TLabel",
        background=c["sidebar_bg"],
        foreground=c["fg"],
        font=("Segoe UI", 9, "bold"),
    )
    style.configure(
        "Bookmark.Meta.TLabel",
        background=c["sidebar_bg"],
        foreground=c["muted"],
        font=("Segoe UI", 8),
    )
    style.configure("Status.TFrame", background=c["status_bg"])
    style.configure(
        "Status.TLabel",
        background=c["status_bg"],
        foreground=c["status_fg"],
        padding=(8, 3),
        font=("Segoe UI", 8),
    )
    style.configure(
        "Card.Title.TLabel",
        background=c["card_bg"],
        foreground=c["fg"],
        font=("Segoe UI", 12, "bold"),
        wraplength=230,
        justify="left",
    )
    style.configure(
        "Card.Meta.TLabel",
        background=c["card_bg"],
        foreground=c["muted"],
        font=("Segoe UI", 8),
        wraplength=230,
        justify="left",
    )
    style.configure(
        "Card.Preview.TLabel",
        background=c["card_bg"],
        foreground=c["fg"],
        font=("Consolas", 9),
        wraplength=230,
        justify="left",
    )
    style.configure(
        "Vertical.TScrollbar",
        background=c["scrollbar"],
        troughcolor=c["app_bg"],
        arrowcolor=c["fg"],
        bordercolor=c["border"],
    )
    style.configure(
        "Horizontal.TScrollbar",
        background=c["scrollbar"],
        troughcolor=c["app_bg"],
        arrowcolor=c["fg"],
        bordercolor=c["border"],
    )
    return c
