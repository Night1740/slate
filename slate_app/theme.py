"""Windows 11 Fluent-inspired color themes and ttk styling for Slate."""

from tkinter import ttk

THEMES = {
    "light": {
        "app_bg": "#F3F3F3",
        "panel_bg": "#F3F3F3",
        "sidebar_bg": "#F3F3F3",
        "sidebar_hover": "#E7E7E7",
        "sidebar_active": "#DDDDDD",
        "activity_bg": "#EDEDED",
        "fg": "#1B1B1B",
        "muted": "#616161",
        "border": "#E0E0E0",
        "field_bg": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "button_bg": "#FFFFFF",
        "button_hover": "#F5F5F5",
        "button_press": "#EDEDED",
        "button_active": "#E7E7E7",
        "hover_bg": "#E7E7E7",
        "press_bg": "#DADADA",
        "selected_bg": "#EDEDED",
        "accent": "#005FB8",
        "accent_hover": "#1A6AC9",
        "accent_press": "#004E96",
        "accent_fg": "#FFFFFF",
        "text_bg": "#FFFFFF",
        "text_fg": "#1B1B1B",
        "select_bg": "#BCD6FA",
        "select_fg": "#1B1B1B",
        "cursor": "#1B1B1B",
        "current_line": "#F7F7F7",
        "gutter_bg": "#FFFFFF",
        "gutter_fg": "#9E9E9E",
        "tab_active": "#FFFFFF",
        "tab_inactive": "#F3F3F3",
        "tab_hover": "#E7E7E7",
        "tab_top": "#005FB8",
        "group_bg": "#FFFFFF",
        "card_bg": "#FFFFFF",
        "card_border": "#E0E0E0",
        "match_bg": "#FFEC99",
        "danger": "#C42B1C",
        "danger_hover": "#D13438",
        "success": "#107C10",
        "link": "#005FB8",
        "scrollbar": "#C4C4C4",
        "scrollbar_hover": "#9E9E9E",
        "status_bg": "#F3F3F3",
        "status_fg": "#424242",
        "title_bg": "#F3F3F3",
    },
    "dark": {
        "app_bg": "#202020",
        "panel_bg": "#202020",
        "sidebar_bg": "#252526",
        "sidebar_hover": "#2A2D2E",
        "sidebar_active": "#37373D",
        "activity_bg": "#1A1A1A",
        "fg": "#F3F3F3",
        "muted": "#A3A3A3",
        "border": "#3A3A3A",
        "field_bg": "#2C2C2C",
        "input_bg": "#2C2C2C",
        "button_bg": "#2C2C2C",
        "button_hover": "#333333",
        "button_press": "#2A2A2A",
        "button_active": "#383838",
        "hover_bg": "#2E2E2E",
        "press_bg": "#262626",
        "selected_bg": "#2E2E2E",
        "accent": "#4CC2FF",
        "accent_hover": "#66CDFF",
        "accent_press": "#2FA9E0",
        "accent_fg": "#0B1C2C",
        "text_bg": "#202020",
        "text_fg": "#F3F3F3",
        "select_bg": "#2E5A88",
        "select_fg": "#FFFFFF",
        "cursor": "#F3F3F3",
        "current_line": "#262626",
        "gutter_bg": "#202020",
        "gutter_fg": "#767676",
        "tab_active": "#2B2B2B",
        "tab_inactive": "#202020",
        "tab_hover": "#2E2E2E",
        "tab_top": "#4CC2FF",
        "group_bg": "#2C2C2C",
        "card_bg": "#2C2C2C",
        "card_border": "#3A3A3A",
        "match_bg": "#665500",
        "danger": "#C42B1C",
        "danger_hover": "#D13438",
        "success": "#6CCB5F",
        "link": "#4CC2FF",
        "scrollbar": "#666666",
        "scrollbar_hover": "#8A8A8A",
        "status_bg": "#2B2B2B",
        "status_fg": "#C8C8C8",
        "title_bg": "#202020",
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
        foreground=c["fg"],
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
        padding=(10, 4),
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
        bordercolor=c["app_bg"],
        borderwidth=0,
        relief="flat",
    )
    style.configure(
        "Horizontal.TScrollbar",
        background=c["scrollbar"],
        troughcolor=c["app_bg"],
        arrowcolor=c["fg"],
        bordercolor=c["app_bg"],
        borderwidth=0,
        relief="flat",
    )
    return c
