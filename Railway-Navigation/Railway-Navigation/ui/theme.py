from tkinter import ttk

# Modern dark-only palette inspired by RailRadar.in / Linear / dark travel web apps
PALETTE = {
    "bg_root": "#090E1A",        # Deep night slate canvas
    "bg_sidebar": "#0F172A",     # Elevated left sidebar
    "bg_surface": "#131C31",     # Section panels & bars
    "bg_card": "#1A253D",        # Elevated train & metric cards
    "bg_card_hover": "#22304F",
    "bg_input": "#0D1424",       # Crisp input boxes
    "border": "#263554",         # Subtle 1px card outline
    "border_strong": "#384D75",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent": "#3B82F6",         # Electric rail blue
    "accent_hover": "#2563EB",
    "accent_soft": "#172554",
    "success": "#10B981",        # On Time emerald
    "success_bg": "#064E3B",
    "warning": "#F59E0B",        # Minor delay amber
    "warning_bg": "#451A03",
    "danger": "#EF4444",         # Delayed / Cancelled rose
    "danger_bg": "#450A0A",
    "purple": "#8B5CF6",
}


def apply_dark_treeview_style():
    """Configures sleek dark-only styling for ttk.Treeview tables."""
    style = ttk.Style()
    style.theme_use("clam")

    style.configure(
        "RailDark.Treeview",
        background=PALETTE["bg_surface"],
        foreground=PALETTE["text_primary"],
        fieldbackground=PALETTE["bg_surface"],
        rowheight=34,
        borderwidth=0,
        relief="flat",
        font=("Segoe UI", 10),
    )
    style.configure(
        "RailDark.Treeview.Heading",
        background=PALETTE["bg_sidebar"],
        foreground="#93C5FD",
        relief="flat",
        borderwidth=0,
        font=("Segoe UI", 10, "bold"),
        padding=(8, 8),
    )
    style.map(
        "RailDark.Treeview",
        background=[("selected", PALETTE["accent"])],
        foreground=[("selected", "#FFFFFF")],
    )
    style.map(
        "RailDark.Treeview.Heading",
        background=[("active", PALETTE["bg_card"])],
    )
