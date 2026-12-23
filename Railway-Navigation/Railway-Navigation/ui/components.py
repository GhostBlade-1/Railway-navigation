import json
from tkinter import ttk
import customtkinter as ctk
from ui.theme import PALETTE
from utils.formatters import ALL_DAYS


class MetricTile(ctk.CTkFrame):
    """Elevated website-style KPI card with label, bold value, and optional subtitle."""

    def __init__(self, master, label, value="--", subtext="", accent=None, **kwargs):
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=12,
            **kwargs,
        )
        self.label_widget = ctk.CTkLabel(
            self,
            text=label.upper(),
            font=("Segoe UI", 10, "bold"),
            text_color=PALETTE["text_muted"],
        )
        self.label_widget.pack(anchor="w", padx=14, pady=(10, 2))

        self.value_widget = ctk.CTkLabel(
            self,
            text=value,
            font=("Segoe UI", 15, "bold"),
            text_color=accent or PALETTE["text_primary"],
            wraplength=240,
            justify="left",
        )
        self.value_widget.pack(anchor="w", padx=14, pady=(0, 2))

        self.sub_widget = ctk.CTkLabel(
            self,
            text=subtext,
            font=("Segoe UI", 11),
            text_color=PALETTE["text_secondary"],
            wraplength=240,
            justify="left",
        )
        self.sub_widget.pack(anchor="w", padx=14, pady=(0, 10))

    def set_data(self, value, subtext="", color=None):
        self.value_widget.configure(
            text=value,
            text_color=color or PALETTE["text_primary"],
        )
        self.sub_widget.configure(text=subtext)


class RunningDaysBar(ctk.CTkFrame):
    """Website-style M T W T F S S day-of-week pills."""

    def __init__(self, master, active_days=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.pills = {}
        letters = [("Mon", "M"), ("Tue", "T"), ("Wed", "W"), ("Thu", "T"), ("Fri", "F"), ("Sat", "S"), ("Sun", "S")]
        for day_name, letter in letters:
            pill = ctk.CTkLabel(
                self,
                text=letter,
                width=22,
                height=22,
                corner_radius=5,
                font=("Segoe UI", 10, "bold"),
                fg_color=PALETTE["bg_input"],
                text_color=PALETTE["text_muted"],
            )
            pill.pack(side="left", padx=2)
            self.pills[day_name] = pill
        self.set_days(active_days or [])

    def set_days(self, active_days):
        active_set = set(active_days or [])
        for day_name, pill in self.pills.items():
            if day_name in active_set:
                pill.configure(fg_color=PALETTE["accent_soft"], text_color="#60A5FA")
            else:
                pill.configure(fg_color=PALETTE["bg_input"], text_color="#475569")


class TrainResultCard(ctk.CTkFrame):
    """
    Modern travel-website style train card for Between Stations search.
    Shows train number, full train name, type, running-days pills, live badge,
    departure/arrival times, station names, platforms, duration, distance,
    and quick action buttons (Track Live, Schedule, Save, Compare).
    """

    def __init__(
        self,
        master,
        card_data,
        is_fav=False,
        on_track_live=None,
        on_view_schedule=None,
        on_toggle_fav=None,
        on_compare_change=None,
        **kwargs,
    ):
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
            **kwargs,
        )
        self.card_data = card_data
        self.compare_var = ctk.BooleanVar(value=False)

        # ---- TOP ROW: Train No + Name + Type + Running Days + Live Status ----
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 6))

        ctk.CTkLabel(
            top,
            text=card_data["train_number"],
            font=("Consolas", 13, "bold"),
            fg_color=PALETTE["accent_soft"],
            text_color="#93C5FD",
            corner_radius=6,
            padx=9,
            pady=3,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            top,
            text=card_data["train_name"],
            font=("Segoe UI", 16, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left", padx=(0, 10))

        if card_data["train_type"] and card_data["train_type"] != "--":
            ctk.CTkLabel(
                top,
                text=card_data["train_type"],
                font=("Segoe UI", 10, "bold"),
                fg_color="#1E293B",
                text_color=PALETTE["text_secondary"],
                corner_radius=6,
                padx=8,
                pady=2,
            ).pack(side="left", padx=4)

        # Right side of top row: Live/Status badge + Running days pills
        live_colors = {
            "ontime": (PALETTE["success_bg"], "#34D399"),
            "minor_delay": (PALETTE["warning_bg"], "#FBBF24"),
            "delayed": (PALETTE["danger_bg"], "#F87171"),
            "neutral": ("#1E293B", PALETTE["text_secondary"]),
        }
        bg_l, fg_l = live_colors.get(card_data["live_tag"], live_colors["neutral"])
        ctk.CTkLabel(
            top,
            text=card_data["live_text"],
            font=("Segoe UI", 11, "bold"),
            fg_color=bg_l,
            text_color=fg_l,
            corner_radius=6,
            padx=10,
            pady=3,
        ).pack(side="right", padx=(8, 0))

        RunningDaysBar(top, active_days=card_data["active_days"]).pack(side="right", padx=6)

        # ---- MIDDLE ROW: Visual Journey Timeline (Dep -> Duration/Dist -> Arr) ----
        mid = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], corner_radius=10)
        mid.pack(fill="x", padx=16, pady=4)
        mid.grid_columnconfigure(0, weight=2)
        mid.grid_columnconfigure(1, weight=3)
        mid.grid_columnconfigure(2, weight=2)

        # Departure Block
        dep_box = ctk.CTkFrame(mid, fg_color="transparent")
        dep_box.grid(row=0, column=0, sticky="w", padx=14, pady=10)
        ctk.CTkLabel(
            dep_box,
            text=card_data["dep_time"],
            font=("Segoe UI", 22, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(anchor="w")
        dep_sub = f"{card_data['from_name']} ({card_data['from_code']})"
        if card_data["from_platform"] != "--":
            dep_sub += f"  •  PF {card_data['from_platform']}"
        ctk.CTkLabel(
            dep_box,
            text=dep_sub,
            font=("Segoe UI", 11),
            text_color=PALETTE["text_secondary"],
        ).pack(anchor="w")

        # Center Route Connector
        center_box = ctk.CTkFrame(mid, fg_color="transparent")
        center_box.grid(row=0, column=1, sticky="ew", padx=10, pady=10)
        meta_parts = [card_data["duration_text"]]
        if card_data["distance_text"] != "--":
            meta_parts.append(card_data["distance_text"])
        if card_data["halts_count"] is not None:
            meta_parts.append(f"{card_data['halts_count']} halts")
        ctk.CTkLabel(
            center_box,
            text="  •  ".join(meta_parts),
            font=("Segoe UI", 11, "bold"),
            text_color="#93C5FD",
        ).pack()
        ctk.CTkLabel(
            center_box,
            text="●━━━━━━━━━━━━━━━━━━━━━●",
            font=("Segoe UI", 11),
            text_color=PALETTE["border_strong"],
        ).pack()
        if card_data["classes"]:
            ctk.CTkLabel(
                center_box,
                text="Classes: " + "  ".join(card_data["classes"]),
                font=("Segoe UI", 10),
                text_color=PALETTE["text_muted"],
            ).pack()

        # Arrival Block
        arr_box = ctk.CTkFrame(mid, fg_color="transparent")
        arr_box.grid(row=0, column=2, sticky="e", padx=14, pady=10)
        arr_title = card_data["arr_time"]
        if card_data["day_offset"] > 0:
            arr_title += f"  (+{card_data['day_offset']}d)"
        ctk.CTkLabel(
            arr_box,
            text=arr_title,
            font=("Segoe UI", 22, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(anchor="e")
        arr_sub = f"{card_data['to_name']} ({card_data['to_code']})"
        if card_data["to_platform"] != "--":
            arr_sub += f"  •  PF {card_data['to_platform']}"
        ctk.CTkLabel(
            arr_box,
            text=arr_sub,
            font=("Segoe UI", 11),
            text_color=PALETTE["text_secondary"],
        ).pack(anchor="e")

        # ---- BOTTOM ACTION BAR ----
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=16, pady=(6, 12))

        ctk.CTkCheckBox(
            bottom,
            text="Compare",
            variable=self.compare_var,
            font=("Segoe UI", 11),
            checkbox_width=18,
            checkbox_height=18,
            command=lambda: on_compare_change() if on_compare_change else None,
        ).pack(side="left")

        ctk.CTkButton(
            bottom,
            text="Track Live",
            width=105,
            height=30,
            corner_radius=8,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            font=("Segoe UI", 12, "bold"),
            command=lambda: on_track_live(card_data["train_number"]) if on_track_live else None,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            bottom,
            text="View Schedule",
            width=115,
            height=30,
            corner_radius=8,
            fg_color="#1E293B",
            hover_color="#334155",
            border_width=1,
            border_color=PALETTE["border_strong"],
            font=("Segoe UI", 12),
            command=lambda: on_view_schedule(card_data["train_number"]) if on_view_schedule else None,
        ).pack(side="right", padx=6)

        self.fav_btn = ctk.CTkButton(
            bottom,
            text="★ Saved" if is_fav else "☆ Save",
            width=85,
            height=30,
            corner_radius=8,
            fg_color=PALETTE["success_bg"] if is_fav else "#1E293B",
            hover_color="#065F46" if is_fav else "#334155",
            text_color="#34D399" if is_fav else PALETTE["text_secondary"],
            font=("Segoe UI", 11, "bold"),
            command=self._clicked_fav,
        )
        self.fav_btn.pack(side="right", padx=4)
        self._on_toggle_fav = on_toggle_fav
        self._is_fav = is_fav

    def _clicked_fav(self):
        if not self._on_toggle_fav:
            return
        self._is_fav = self._on_toggle_fav(
            self.card_data["train_number"], self.card_data["train_name"]
        )
        self.fav_btn.configure(
            text="★ Saved" if self._is_fav else "☆ Save",
            fg_color=PALETTE["success_bg"] if self._is_fav else "#1E293B",
            text_color="#34D399" if self._is_fav else PALETTE["text_secondary"],
        )


class DataTable(ctk.CTkFrame):
    """Dark-styled scrollable, sortable ttk.Treeview table."""

    def __init__(self, master, columns, on_double_click=None, selectmode="browse", **kwargs):
        super().__init__(
            master,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=12,
            **kwargs,
        )
        self.rows_meta = {}
        self._all_rows = []

        col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(
            self,
            columns=col_ids,
            show="headings",
            style="RailDark.Treeview",
            selectmode=selectmode,
        )

        for col_id, heading, width, anchor in columns:
            self.tree.heading(
                col_id,
                text=heading,
                command=lambda c=col_id: self.sort_by_column(c, False),
            )
            self.tree.column(col_id, width=width, minwidth=45, anchor=anchor)

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=(4, 0))
        y_scroll.grid(row=0, column=1, sticky="ns", pady=(4, 0))
        x_scroll.grid(row=1, column=0, sticky="ew", padx=(4, 0))

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Dark row highlights
        self.tree.tag_configure("alt", background="#18233B")
        self.tree.tag_configure("current", background="#1D4ED8", foreground="#FFFFFF")
        self.tree.tag_configure("passed", foreground="#64748B")
        self.tree.tag_configure("ontime", foreground="#34D399")
        self.tree.tag_configure("minor_delay", foreground="#FBBF24")
        self.tree.tag_configure("delayed", foreground="#F87171")

        if on_double_click:
            self.tree.bind("<Double-1>", lambda _e: self._on_dbl(on_double_click))

    def clear(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.rows_meta.clear()

    def load_rows(self, rows, store_master=True):
        if store_master:
            self._all_rows = list(rows)
        self.clear()
        for idx, row in enumerate(rows):
            tag = row.get("tag", "normal")
            tags = ("alt",) if (idx % 2 == 1 and tag == "normal") else (() if tag == "normal" else (tag,))
            iid = self.tree.insert("", "end", values=row["values"], tags=tags)
            self.rows_meta[iid] = row

    def filter_rows(self, query):
        q = (query or "").strip().lower()
        if not q:
            self.load_rows(self._all_rows, store_master=False)
            return
        filtered = [
            row for row in self._all_rows
            if any(q in str(val).lower() for val in row["values"])
        ]
        self.load_rows(filtered, store_master=False)

    def get_selected_rows(self):
        return [self.rows_meta[iid] for iid in self.tree.selection() if iid in self.rows_meta]

    def _on_dbl(self, callback):
        selected = self.get_selected_rows()
        if selected:
            callback(selected[0])

    def sort_by_column(self, col_id, descending):
        items = [(self.tree.set(iid, col_id), iid) for iid in self.tree.get_children("")]

        def sort_key(pair):
            cleaned = pair[0].replace(" km", "").replace("+", "").replace(" min", "").strip()
            try:
                return (0, float(cleaned))
            except ValueError:
                return (1, cleaned.lower())

        items.sort(key=sort_key, reverse=descending)
        for index, (_, iid) in enumerate(items):
            self.tree.move(iid, "", index)
        self.tree.heading(col_id, command=lambda: self.sort_by_column(col_id, not descending))


def show_raw_json_popup(parent, title, raw_data):
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.geometry("760x560")
    win.configure(fg_color=PALETTE["bg_root"])
    win.grab_set()

    box = ctk.CTkTextbox(
        win,
        font=("Consolas", 12),
        fg_color=PALETTE["bg_surface"],
        text_color=PALETTE["text_primary"],
    )
    box.pack(fill="both", expand=True, padx=14, pady=14)
    box.insert("1.0", json.dumps(raw_data, indent=2, ensure_ascii=False))
    box.configure(state="disabled")

    ctk.CTkButton(win, text="Close", width=110, fg_color=PALETTE["accent"], command=win.destroy).pack(pady=(0, 14))


def show_text_popup(parent, title, text_content):
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.geometry("780x400")
    win.configure(fg_color=PALETTE["bg_root"])
    win.grab_set()

    box = ctk.CTkTextbox(
        win,
        font=("Consolas", 12),
        fg_color=PALETTE["bg_surface"],
        text_color=PALETTE["text_primary"],
    )
    box.pack(fill="both", expand=True, padx=14, pady=14)
    box.insert("1.0", text_content)
    box.configure(state="disabled")

    ctk.CTkButton(win, text="Close", width=110, fg_color=PALETTE["accent"], command=win.destroy).pack(pady=(0, 14))
