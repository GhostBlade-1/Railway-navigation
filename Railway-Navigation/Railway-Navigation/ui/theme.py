from tkinter import ttk

# Grounded dark charcoal palette inspired by real railway control/departure boards.
# Deliberately avoids generic neon-indigo/purple "AI dashboard" colors.
PALETTE = {
    "bg_root": "#101214",        # Deep matte charcoal canvas
    "bg_sidebar": "#15181C",     # Navigation rail
    "bg_surface": "#191D23",     # Top bars & subtle containers
    "bg_card": "#20252C",        # Data cards
    "bg_card_alt": "#1B1F26",    # Secondary inner blocks
    "bg_hover": "#2A303A",       # Subtle hover fill
    "bg_input": "#121519",       # Text entry fields
    "border": "#2C323B",         # Crisp 1px hairlines
    "border_strong": "#3C4450",
    "text_primary": "#ECEFF4",
    "text_secondary": "#9BA3AF",
    "text_muted": "#6B7280",
    # Functional Indian Railways signal colors
    "amber": "#E5A00D",          # Primary action & LED train-number accent
    "amber_hover": "#CC8E0B",
    "amber_bg": "#2B210B",
    "amber_text": "#F5B82E",
    "green": "#22C55E",          # On Time / Confirmed / Passed
    "green_bg": "#11281B",
    "green_text": "#4ADE80",
    "red": "#EF4444",            # Delayed / Cancelled / Waitlist
    "red_bg": "#2D1417",
    "red_text": "#F87171",
    "steel": "#60A5FA",          # Neutral informational highlight (running days / info)
    "steel_bg": "#152336",
    "steel_text": "#93C5FD",
}

# Coach category colors for horizontal rake diagram
COACH_COLORS = {
    "LOCO": ("#3A2A14", "#F5B82E"),
    "SLR": ("#272B33", "#9BA3AF"),
    "GS": ("#252A30", "#CBD5E1"),
    "SL": ("#1B2A38", "#7DD3FC"),
    "3A": ("#172C24", "#6EE7B7"),
    "2A": ("#2B2316", "#FCD34D"),
    "1A": ("#311A22", "#FDA4AF"),
    "PC": ("#2E1E16", "#FDBA74"),
    "CC": ("#1B2738", "#93C5FD"),
    "EC": ("#2C1E33", "#D8B4FE"),
    "OTHER": ("#232830", "#CBD5E1"),
}


def apply_dark_treeview_style():
    style = ttk.Style()
    style.theme_use("clam")

    style.configure(
        "RailBoard.Treeview",
        background=PALETTE["bg_surface"],
        foreground=PALETTE["text_primary"],
        fieldbackground=PALETTE["bg_surface"],
        rowheight=32,
        borderwidth=0,
        relief="flat",
        font=("Segoe UI", 10),
    )
    style.configure(
        "RailBoard.Treeview.Heading",
        background=PALETTE["bg_sidebar"],
        foreground=PALETTE["text_secondary"],
        relief="flat",
        borderwidth=0,
        font=("Segoe UI", 9, "bold"),
        padding=(8, 7),
    )
    style.map(
        "RailBoard.Treeview",
        background=[("selected", "#2F3744")],
        foreground=[("selected", PALETTE["amber_text"])],
    )
    style.map(
        "RailBoard.Treeview.Heading",
        background=[("active", PALETTE["bg_card"])],
    )
