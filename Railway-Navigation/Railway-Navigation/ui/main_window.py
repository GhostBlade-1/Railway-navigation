import threading
from datetime import datetime, timedelta
from tkinter import messagebox
import customtkinter as ctk

from api import railradar_client
from database import db_manager
from services import live_service, train_service
from ui.components import (
    DataTable,
    MetricTile,
    RunningDaysBar,
    TrainResultCard,
    show_raw_json_popup,
    show_text_popup,
)
from ui.theme import PALETTE, apply_dark_treeview_style


class RailwayApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Dark-only modern appearance
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")

        self.title("RailRadar — Railway Schedule & Journey Assistant")
        self.geometry("1240x780")
        self.minsize(1020, 660)
        self.configure(fg_color=PALETTE["bg_root"])

        db_manager.setup_database()
        apply_dark_treeview_style()

        # App state
        self.state_live = {"train_no": None, "train_name": None, "raw": None}
        self.state_schedule = {"train_no": None, "train_name": None, "export_rows": [], "raw": None}
        self.state_between = {"cards": [], "card_widgets": [], "raw": None}
        self.state_station = {"raw": None}

        self.nav_buttons = {}
        self.pages = {}

        self._build_layout()
        self._select_page("between")

    # =========================================================================
    # WEBSITE-STYLE SIDEBAR + MAIN VIEWPORT LAYOUT (NO THEME TOGGLE, NO TIP BAR)
    # =========================================================================
    def _build_layout(self):
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ---- LEFT SIDEBAR ----
        sidebar = ctk.CTkFrame(
            self,
            width=230,
            corner_radius=0,
            fg_color=PALETTE["bg_sidebar"],
            border_color=PALETTE["border"],
            border_width=1,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(22, 18))

        ctk.CTkLabel(
            brand,
            text="RAILRADAR",
            font=("Segoe UI", 21, "bold"),
            text_color="#60A5FA",
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand,
            text="Journey & Live Tracker",
            font=("Segoe UI", 11),
            text_color=PALETTE["text_muted"],
        ).pack(anchor="w")

        ctk.CTkFrame(sidebar, height=1, fg_color=PALETTE["border"]).pack(fill="x", padx=16, pady=(0, 14))

        nav_items = [
            ("between", "⇄   Between Stations"),
            ("live", "●   Live Train Status"),
            ("schedule", "☰   Train Schedule"),
            ("station", "▤   Station Board"),
            ("lookup", "⌕   Find Train / Station"),
            ("saved", "★   Saved & History"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                sidebar,
                text=label,
                anchor="w",
                height=42,
                corner_radius=10,
                font=("Segoe UI", 13, "bold"),
                fg_color="transparent",
                hover_color=PALETTE["bg_card"],
                text_color=PALETTE["text_secondary"],
                command=lambda k=key: self._select_page(k),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = btn

        # Bottom of sidebar: compact API status & quota card
        quota_box = ctk.CTkFrame(
            sidebar,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=12,
        )
        quota_box.pack(side="bottom", fill="x", padx=14, pady=16)

        self.badge_label = ctk.CTkLabel(
            quota_box,
            text="READY",
            font=("Segoe UI", 10, "bold"),
            fg_color=PALETTE["bg_card"],
            text_color="#93C5FD",
            corner_radius=6,
            padx=8,
            pady=2,
        )
        self.badge_label.pack(anchor="w", padx=12, pady=(10, 4))

        self.quota_label = ctk.CTkLabel(
            quota_box,
            text="API Quota: --",
            font=("Segoe UI", 11, "bold"),
            text_color=PALETTE["text_primary"],
        )
        self.quota_label.pack(anchor="w", padx=12, pady=(2, 4))

        self.quota_bar = ctk.CTkProgressBar(
            quota_box,
            height=6,
            progress_color=PALETTE["accent"],
            fg_color=PALETTE["bg_input"],
        )
        self.quota_bar.set(1.0)
        self.quota_bar.pack(fill="x", padx=12, pady=(0, 12))

        # ---- MAIN CONTENT CONTAINER ----
        self.main_area = ctk.CTkFrame(self, fg_color=PALETTE["bg_root"], corner_radius=0)
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(0, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self.pages["between"] = self._build_between_page()
        self.pages["live"] = self._build_live_page()
        self.pages["schedule"] = self._build_schedule_page()
        self.pages["station"] = self._build_station_page()
        self.pages["lookup"] = self._build_lookup_page()
        self.pages["saved"] = self._build_saved_page()

    def _select_page(self, page_key):
        for key, frame in self.pages.items():
            if key == page_key:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_forget()

        for key, btn in self.nav_buttons.items():
            if key == page_key:
                btn.configure(fg_color=PALETTE["accent_soft"], text_color="#60A5FA")
            else:
                btn.configure(fg_color="transparent", text_color=PALETTE["text_secondary"])

        if page_key == "saved":
            self.refresh_saved_page()

    def _update_badge_and_quota(self, badge_text=None, badge_bg=None, badge_fg=None):
        if badge_text:
            self.badge_label.configure(
                text=badge_text,
                fg_color=badge_bg or PALETTE["bg_card"],
                text_color=badge_fg or "#93C5FD",
            )
        quota = railradar_client.get_last_quota()
        rem = quota.get("month_remaining")
        lim = quota.get("month_limit")
        if rem is not None:
            self.quota_label.configure(text=f"Quota: {rem}/{lim or 500} left")
            try:
                ratio = max(0.0, min(1.0, float(rem) / float(lim or 500)))
                self.quota_bar.set(ratio)
                bar_col = PALETTE["danger"] if ratio < 0.15 else (PALETTE["warning"] if ratio < 0.35 else PALETTE["accent"])
                self.quota_bar.configure(progress_color=bar_col)
            except ValueError:
                pass

    def run_in_background(self, task, on_done, button=None, loading_text="LOADING..."):
        if button is not None:
            button.configure(state="disabled")
        self._update_badge_and_quota(loading_text, PALETTE["warning_bg"], "#FBBF24")

        def worker():
            try:
                result = task()
            except Exception as exc:
                result = {"error": f"Unexpected error: {exc}"}

            def finish():
                if not self.winfo_exists():
                    return
                if button is not None:
                    button.configure(state="normal")
                on_done(result)

            self.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    # =========================================================================
    # PAGE 1: TRAINS BETWEEN STATIONS (WEBSITE CARD VIEW)
    # =========================================================================
    def _build_between_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color="transparent")

        # Hero Search Panel
        hero = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        hero.pack(fill="x", padx=20, pady=(18, 10))

        title_row = ctk.CTkFrame(hero, fg_color="transparent")
        title_row.pack(fill="x", padx=18, pady=(14, 8))
        ctk.CTkLabel(
            title_row,
            text="Trains Between Stations",
            font=("Segoe UI", 20, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            title_row,
            text="Raw JSON",
            width=88,
            height=28,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_card_hover"],
            text_color=PALETTE["text_secondary"],
            font=("Segoe UI", 11),
            command=lambda: self._open_raw_json("Between Stations Raw JSON", self.state_between["raw"]),
        ).pack(side="right")

        # Main inputs row
        row1 = ctk.CTkFrame(hero, fg_color="transparent")
        row1.pack(fill="x", padx=18, pady=(0, 8))

        self.from_entry = ctk.CTkEntry(
            row1,
            placeholder_text="From (Code or City, e.g. PUNE or Pune)",
            width=235,
            height=38,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.from_entry.pack(side="left")
        self.from_entry.bind("<Return>", lambda _e: self.on_search_between())

        ctk.CTkButton(
            row1,
            text="⇄",
            width=40,
            height=38,
            corner_radius=10,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_card_hover"],
            font=("Segoe UI", 16, "bold"),
            command=self._swap_stations,
        ).pack(side="left", padx=8)

        self.to_entry = ctk.CTkEntry(
            row1,
            placeholder_text="To (Code or City, e.g. CSMT or Mumbai)",
            width=235,
            height=38,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.to_entry.pack(side="left")
        self.to_entry.bind("<Return>", lambda _e: self.on_search_between())

        self.between_date_entry = ctk.CTkEntry(
            row1,
            placeholder_text="Date YYYY-MM-DD",
            width=145,
            height=38,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.between_date_entry.pack(side="left", padx=(10, 6))
        self.between_date_entry.bind("<Return>", lambda _e: self.on_search_between())

        self.between_search_btn = ctk.CTkButton(
            row1,
            text="Search Trains",
            width=135,
            height=38,
            corner_radius=10,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            font=("Segoe UI", 13, "bold"),
            command=self.on_search_between,
        )
        self.between_search_btn.pack(side="left", padx=4)

        # Options & Quick Date Chips row
        row2 = ctk.CTkFrame(hero, fg_color="transparent")
        row2.pack(fill="x", padx=18, pady=(0, 14))

        ctk.CTkButton(
            row2, text="Today", width=62, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"], font=("Segoe UI", 11),
            command=lambda: self._set_between_date(0),
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            row2, text="Tomorrow", width=78, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"], font=("Segoe UI", 11),
            command=lambda: self._set_between_date(1),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            row2, text="Any Day", width=68, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"], font=("Segoe UI", 11),
            command=lambda: self._set_between_date(None),
        ).pack(side="left", padx=(4, 14))

        ctk.CTkLabel(row2, text="Type:", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(side="left", padx=(0, 4))
        self.between_type_menu = ctk.CTkOptionMenu(
            row2,
            values=list(train_service.TRAIN_TYPE_OPTIONS.keys()),
            width=130,
            height=28,
            fg_color=PALETTE["bg_card"],
            button_color=PALETTE["border_strong"],
            font=("Segoe UI", 11),
        )
        self.between_type_menu.set("All Types")
        self.between_type_menu.pack(side="left", padx=(0, 14))

        self.between_city_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            row2, text="All City Stations", variable=self.between_city_var,
            font=("Segoe UI", 11), checkbox_width=18, checkbox_height=18,
        ).pack(side="left", padx=6)

        self.between_live_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            row2, text="Include Live Delay", variable=self.between_live_var,
            font=("Segoe UI", 11), checkbox_width=18, checkbox_height=18,
        ).pack(side="left", padx=10)

        # Results Toolbar (Summary + Instant Filter + Sort + Compare)
        toolbar = ctk.CTkFrame(page, fg_color="transparent")
        toolbar.pack(fill="x", padx=20, pady=(2, 6))

        self.between_summary_label = ctk.CTkLabel(
            toolbar,
            text="Search for trains between any two Indian Railways stations.",
            font=("Segoe UI", 13, "bold"),
            text_color=PALETTE["text_secondary"],
        )
        self.between_summary_label.pack(side="left")

        self.between_compare_btn = ctk.CTkButton(
            toolbar,
            text="Compare Selected (0)",
            width=155,
            height=30,
            corner_radius=8,
            fg_color=PALETTE["success_bg"],
            hover_color="#065F46",
            text_color="#34D399",
            font=("Segoe UI", 11, "bold"),
            command=self.on_compare_cards,
        )
        self.between_compare_btn.pack(side="right", padx=(8, 0))

        self.between_sort_menu = ctk.CTkOptionMenu(
            toolbar,
            values=["Departure Time", "Fastest Duration", "Arrival Time", "Train Name"],
            width=145,
            height=30,
            fg_color=PALETTE["bg_surface"],
            button_color=PALETTE["border_strong"],
            font=("Segoe UI", 11),
            command=lambda _v: self._render_between_cards(),
        )
        self.between_sort_menu.set("Departure Time")
        self.between_sort_menu.pack(side="right", padx=6)

        self.between_filter_entry = ctk.CTkEntry(
            toolbar,
            placeholder_text="Filter results by name/no...",
            width=185,
            height=30,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border"],
        )
        self.between_filter_entry.pack(side="right", padx=6)
        self.between_filter_entry.bind("<KeyRelease>", lambda _e: self._render_between_cards())

        # Scrollable Cards Viewport
        self.between_scroll = ctk.CTkScrollableFrame(
            page,
            fg_color="transparent",
            corner_radius=0,
        )
        self.between_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self._show_between_empty_state(
            "Enter From & To stations above (station codes like PUNE / CSMT or city names like Pune / Mumbai) and click Search Trains."
        )
        return page

    def _set_between_date(self, days_offset):
        self.between_date_entry.delete(0, "end")
        if days_offset is not None:
            dt = datetime.now() + timedelta(days=days_offset)
            self.between_date_entry.insert(0, dt.strftime("%Y-%m-%d"))

    def _swap_stations(self):
        src = self.from_entry.get()
        dst = self.to_entry.get()
        self.from_entry.delete(0, "end")
        self.from_entry.insert(0, dst)
        self.to_entry.delete(0, "end")
        self.to_entry.insert(0, src)

    def _show_between_empty_state(self, message):
        for child in self.between_scroll.winfo_children():
            child.destroy()
        self.state_between["card_widgets"] = []
        box = ctk.CTkFrame(
            self.between_scroll,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        box.pack(fill="x", padx=8, pady=24)
        ctk.CTkLabel(
            box,
            text=message,
            font=("Segoe UI", 13),
            text_color=PALETTE["text_secondary"],
            wraplength=680,
        ).pack(pady=36, padx=24)

    def on_search_between(self):
        src = self.from_entry.get().strip()
        dst = self.to_entry.get().strip()
        date_val = self.between_date_entry.get().strip()
        type_label = self.between_type_menu.get()
        by_city = self.between_city_var.get()
        include_live = self.between_live_var.get()

        self._show_between_empty_state(f"Searching trains from {src} to {dst}...")

        def on_done(result):
            if "error" in result:
                self._update_badge_and_quota("ERROR", PALETTE["danger_bg"], "#F87171")
                self._show_between_empty_state(result["error"])
                return

            self.state_between["cards"] = result["cards"]
            self.state_between["raw"] = result["raw"]
            meta = result["meta"]
            self.between_summary_label.configure(
                text=f"{meta['from_label']}  →  {meta['to_label']}   •   {meta['count']} Trains ({result['date']})"
            )
            self._update_badge_and_quota(
                result["source_badge"],
                PALETTE["success_bg"] if include_live else PALETTE["accent_soft"],
                "#34D399" if include_live else "#93C5FD",
            )
            self._render_between_cards()

        self.run_in_background(
            lambda: train_service.search_trains_between(
                src, dst, date_val, train_type_label=type_label, by_city=by_city, include_live=include_live
            ),
            on_done,
            button=self.between_search_btn,
            loading_text="SEARCHING...",
        )

    def _render_between_cards(self):
        for child in self.between_scroll.winfo_children():
            child.destroy()
        self.state_between["card_widgets"] = []

        cards = list(self.state_between["cards"])
        q = self.between_filter_entry.get().strip().lower()
        if q:
            cards = [
                c for c in cards
                if q in c["train_number"].lower()
                or q in c["train_name"].lower()
                or q in c["train_type"].lower()
            ]

        sort_mode = self.between_sort_menu.get()
        if sort_mode == "Departure Time":
            cards.sort(key=lambda c: c["dep_sort"])
        elif sort_mode == "Arrival Time":
            cards.sort(key=lambda c: c["arr_sort"])
        elif sort_mode == "Fastest Duration":
            cards.sort(key=lambda c: c["duration_mins"] if c["duration_mins"] is not None else 99999)
        elif sort_mode == "Train Name":
            cards.sort(key=lambda c: c["train_name"].lower())

        if not cards:
            self._show_between_empty_state("No direct trains found for this route / filter.")
            self._update_compare_counter()
            return

        for card_data in cards:
            fav = db_manager.is_favourite(card_data["train_number"])
            widget = TrainResultCard(
                self.between_scroll,
                card_data,
                is_fav=fav,
                on_track_live=self._jump_to_live,
                on_view_schedule=self._jump_to_schedule,
                on_toggle_fav=self._toggle_favourite,
                on_compare_change=self._update_compare_counter,
            )
            widget.pack(fill="x", padx=6, pady=6)
            self.state_between["card_widgets"].append(widget)

        self._update_compare_counter()

    def _update_compare_counter(self):
        count = sum(1 for w in self.state_between["card_widgets"] if w.compare_var.get())
        self.between_compare_btn.configure(text=f"Compare Selected ({count})")

    def on_compare_cards(self):
        selected = [w.card_data for w in self.state_between["card_widgets"] if w.compare_var.get()]
        text = train_service.build_comparison_text(selected)
        if len(selected) < 2:
            messagebox.showinfo("Compare Trains", text)
            return
        show_text_popup(self, "Train Comparison", text)

    # =========================================================================
    # PAGE 2: LIVE TRAIN STATUS
    # =========================================================================
    def _build_live_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color="transparent")

        # Search Header
        top = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        top.pack(fill="x", padx=20, pady=(18, 10))

        ctk.CTkLabel(
            top, text="Live Train Running Status",
            font=("Segoe UI", 18, "bold"), text_color=PALETTE["text_primary"],
        ).pack(anchor="w", padx=18, pady=(12, 8))

        controls = ctk.CTkFrame(top, fg_color="transparent")
        controls.pack(fill="x", padx=18, pady=(0, 14))

        self.live_entry = ctk.CTkEntry(
            controls, placeholder_text="Train Number (e.g. 12951)",
            width=195, height=36, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.live_entry.pack(side="left")
        self.live_entry.bind("<Return>", lambda _e: self.on_locate_train(False))

        self.live_date_entry = ctk.CTkEntry(
            controls, placeholder_text="Start Date YYYY-MM-DD",
            width=155, height=36, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.live_date_entry.pack(side="left", padx=8)
        self.live_date_entry.bind("<Return>", lambda _e: self.on_locate_train(False))

        self.live_btn = ctk.CTkButton(
            controls, text="Track Live", width=115, height=36, corner_radius=10,
            fg_color=PALETTE["accent"], hover_color=PALETTE["accent_hover"], font=("Segoe UI", 12, "bold"),
            command=lambda: self.on_locate_train(False),
        )
        self.live_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Force Refresh", width=110, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self.on_locate_train(True),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="★ Save", width=85, height=36, corner_radius=10,
            fg_color=PALETTE["success_bg"], hover_color="#065F46", text_color="#34D399",
            font=("Segoe UI", 12, "bold"), command=self.on_save_live_favourite,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Schedule", width=90, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self._jump_to_schedule(self.live_entry.get().strip()),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Raw JSON", width=85, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            text_color=PALETTE["text_secondary"],
            command=lambda: self._open_raw_json("Live Train Raw JSON", self.state_live["raw"]),
        ).pack(side="right")

        # Hero Train Banner Card
        banner = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        banner.pack(fill="x", padx=20, pady=(0, 8))

        banner_top = ctk.CTkFrame(banner, fg_color="transparent")
        banner_top.pack(fill="x", padx=16, pady=(12, 4))

        self.live_train_title = ctk.CTkLabel(
            banner_top,
            text="No train tracked yet",
            font=("Segoe UI", 18, "bold"),
            text_color=PALETTE["text_primary"],
        )
        self.live_train_title.pack(side="left")

        self.live_delay_pill = ctk.CTkLabel(
            banner_top,
            text="--",
            font=("Segoe UI", 12, "bold"),
            fg_color=PALETTE["bg_surface"],
            text_color=PALETTE["text_secondary"],
            corner_radius=8,
            padx=12,
            pady=4,
        )
        self.live_delay_pill.pack(side="right")

        self.live_route_subtitle = ctk.CTkLabel(
            banner,
            text="Enter a 5-digit train number above to check live GPS position, delay, platform, and route progress.",
            font=("Segoe UI", 12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.live_route_subtitle.pack(fill="x", padx=16, pady=(0, 8))

        # Journey Progress Bar
        prog_row = ctk.CTkFrame(banner, fg_color="transparent")
        prog_row.pack(fill="x", padx=16, pady=(0, 12))
        self.live_progress_bar = ctk.CTkProgressBar(
            prog_row, height=8, progress_color=PALETTE["accent"], fg_color=PALETTE["bg_input"]
        )
        self.live_progress_bar.set(0)
        self.live_progress_bar.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.live_progress_label = ctk.CTkLabel(
            prog_row, text="0 / 0 stops", font=("Segoe UI", 11, "bold"), text_color=PALETTE["text_secondary"]
        )
        self.live_progress_label.pack(side="right")

        # Alerts Banner (hidden unless alerts exist)
        self.live_alerts_frame = ctk.CTkFrame(
            page, fg_color=PALETTE["danger_bg"], border_color=PALETTE["danger"], border_width=1, corner_radius=10
        )
        self.live_alerts_label = ctk.CTkLabel(
            self.live_alerts_frame, text="", font=("Segoe UI", 12, "bold"), text_color="#FCA5A5", anchor="w", wraplength=920
        )
        self.live_alerts_label.pack(fill="x", padx=14, pady=8)

        # 4 Metric Tiles
        tiles = ctk.CTkFrame(page, fg_color="transparent")
        tiles.pack(fill="x", padx=16, pady=(0, 8))
        for col in range(4):
            tiles.grid_columnconfigure(col, weight=1)

        self.tile_live_loc = MetricTile(tiles, "Current Location")
        self.tile_live_loc.grid(row=0, column=0, padx=4, sticky="nsew")

        self.tile_live_next = MetricTile(tiles, "Next Halt & ETA")
        self.tile_live_next.grid(row=0, column=1, padx=4, sticky="nsew")

        self.tile_live_pf = MetricTile(tiles, "Platform & Status")
        self.tile_live_pf.grid(row=0, column=2, padx=4, sticky="nsew")

        self.tile_live_updated = MetricTile(tiles, "Last Updated")
        self.tile_live_updated.grid(row=0, column=3, padx=4, sticky="nsew")

        # Live Route Progress Table
        live_cols = [
            ("seq", "#", 45, "center"),
            ("station", "Station Name", 195, "w"),
            ("code", "Code", 65, "center"),
            ("sch_arr", "Sch Arr", 72, "center"),
            ("act_arr", "Act/Est Arr", 82, "center"),
            ("sch_dep", "Sch Dep", 72, "center"),
            ("act_dep", "Act/Est Dep", 82, "center"),
            ("delay", "Delay", 80, "center"),
            ("pf", "PF", 45, "center"),
            ("dist", "Dist", 75, "center"),
            ("status", "Status", 115, "center"),
        ]
        self.live_table = DataTable(page, live_cols)
        self.live_table.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        return page

    def on_locate_train(self, authoritative=False):
        train_no = self.live_entry.get().strip()
        date_val = self.live_date_entry.get().strip()

        def on_done(result):
            if "error" in result:
                self._update_badge_and_quota("ERROR", PALETTE["danger_bg"], "#F87171")
                messagebox.showerror("Live Status Error", result["error"])
                return

            s = result["summary"]
            self.state_live = {
                "train_no": s["train_number"],
                "train_name": s["train_name"],
                "raw": result["raw"],
            }

            title = f"{s['train_number']}  •  {s['train_name']}"
            if s["train_type"]:
                title += f"  ({s['train_type']})"
            self.live_train_title.configure(text=title)

            sub_parts = [p for p in [s["route_span"], f"Start Date: {s['start_date']}" if s["start_date"] else ""] if p]
            self.live_route_subtitle.configure(text="   |   ".join(sub_parts) or s["status"])

            delay_styles = {
                "ontime": (PALETTE["success_bg"], "#34D399"),
                "minor_delay": (PALETTE["warning_bg"], "#FBBF24"),
                "delayed": (PALETTE["danger_bg"], "#F87171"),
                "neutral": (PALETTE["bg_surface"], PALETTE["text_secondary"]),
            }
            d_bg, d_fg = delay_styles.get(s["delay_tag"], delay_styles["neutral"])
            self.live_delay_pill.configure(text=s["delay_text"], fg_color=d_bg, text_color=d_fg)

            self.live_progress_bar.set(s["progress_ratio"])
            self.live_progress_label.configure(
                text=f"{s['passed_stops']} / {s['total_stops']} stops ({int(s['progress_ratio'] * 100)}%)"
            )

            if s["alerts"]:
                self.live_alerts_label.configure(text="⚠  " + "   |   ".join(s["alerts"]))
                self.live_alerts_frame.pack(fill="x", padx=20, pady=(0, 8), before=self.live_table)
            else:
                self.live_alerts_frame.pack_forget()

            self.tile_live_loc.set_data(s["location"], subtext=f"Speed: {s['speed']}" if s["speed"] else "")
            self.tile_live_next.set_data(s["next_halt"])
            self.tile_live_pf.set_data(f"PF: {s['platform']}", subtext=s["status"])
            self.tile_live_updated.set_data(
                s["updated_at"],
                subtext=f"Mode: {s['tracking_mode']}" if s["tracking_mode"] else "",
            )

            self.live_table.load_rows(result["rows"])
            self._update_badge_and_quota(result["source_badge"], PALETTE["success_bg"], "#34D399")

        self.run_in_background(
            lambda: live_service.locate_train_live(train_no, date_val, authoritative=authoritative),
            on_done,
            button=self.live_btn,
            loading_text="LOCATING...",
        )

    def on_save_live_favourite(self):
        train_no = self.live_entry.get().strip()
        if not train_no:
            messagebox.showwarning("Missing Train Number", "Enter a train number first.")
            return
        name = (
            self.state_live["train_name"]
            if self.state_live["train_no"] == train_no
            else f"Train {train_no}"
        )
        db_manager.add_favourite(train_no, name)
        messagebox.showinfo("Saved", f"{train_no} ({name}) saved to Favourites!")

    # =========================================================================
    # PAGE 3: TRAIN SCHEDULE & TIMETABLE
    # =========================================================================
    def _build_schedule_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color="transparent")

        top = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        top.pack(fill="x", padx=20, pady=(18, 10))

        ctk.CTkLabel(
            top, text="Train Schedule & Route Timetable",
            font=("Segoe UI", 18, "bold"), text_color=PALETTE["text_primary"],
        ).pack(anchor="w", padx=18, pady=(12, 8))

        controls = ctk.CTkFrame(top, fg_color="transparent")
        controls.pack(fill="x", padx=18, pady=(0, 14))

        self.sched_entry = ctk.CTkEntry(
            controls, placeholder_text="Train Number (e.g. 12124)",
            width=195, height=36, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.sched_entry.pack(side="left")
        self.sched_entry.bind("<Return>", lambda _e: self.on_get_schedule(False))

        self.halts_only_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            controls, text="Halts Only", variable=self.halts_only_var,
            font=("Segoe UI", 11), checkbox_width=18, checkbox_height=18,
        ).pack(side="left", padx=10)

        self.sched_btn = ctk.CTkButton(
            controls, text="Get Schedule", width=115, height=36, corner_radius=10,
            fg_color=PALETTE["accent"], hover_color=PALETTE["accent_hover"], font=("Segoe UI", 12, "bold"),
            command=lambda: self.on_get_schedule(False),
        )
        self.sched_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Refresh", width=85, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self.on_get_schedule(True),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Export CSV", width=100, height=36, corner_radius=10,
            fg_color=PALETTE["success_bg"], hover_color="#065F46", text_color="#34D399",
            font=("Segoe UI", 12, "bold"), command=self.on_export_csv,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Track Live", width=95, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self._jump_to_live(self.sched_entry.get().strip() or self.state_schedule.get("train_no") or ""),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            controls, text="Raw JSON", width=85, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            text_color=PALETTE["text_secondary"],
            command=lambda: self._open_raw_json("Train Schedule Raw JSON", self.state_schedule["raw"]),
        ).pack(side="right")

        # Train Schedule Header Card
        header_card = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        header_card.pack(fill="x", padx=20, pady=(0, 8))

        h_top = ctk.CTkFrame(header_card, fg_color="transparent")
        h_top.pack(fill="x", padx=16, pady=(12, 4))

        self.sched_title_label = ctk.CTkLabel(
            h_top, text="Enter a train number to load its complete route timetable",
            font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"],
        )
        self.sched_title_label.pack(side="left")

        self.sched_days_bar = RunningDaysBar(h_top)
        self.sched_days_bar.pack(side="right")

        self.sched_meta_label = ctk.CTkLabel(
            header_card, text="--", font=("Segoe UI", 12), text_color=PALETTE["text_secondary"], anchor="w"
        )
        self.sched_meta_label.pack(fill="x", padx=16, pady=(0, 12))

        # Stop filter bar
        filter_row = ctk.CTkFrame(page, fg_color="transparent")
        filter_row.pack(fill="x", padx=20, pady=(0, 6))
        self.sched_filter_entry = ctk.CTkEntry(
            filter_row, placeholder_text="Filter stops by station name or code...",
            width=260, height=30, fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.sched_filter_entry.pack(side="right")
        self.sched_filter_entry.bind("<KeyRelease>", lambda _e: self.sched_table.filter_rows(self.sched_filter_entry.get()))

        sched_cols = [
            ("seq", "#", 50, "center"),
            ("station", "Station Name", 245, "w"),
            ("code", "Code", 75, "center"),
            ("arr", "Arrival", 85, "center"),
            ("dep", "Departure", 85, "center"),
            ("halt", "Halt", 70, "center"),
            ("day", "Day", 55, "center"),
            ("dist", "Distance", 95, "center"),
            ("pf", "Platform", 75, "center"),
        ]
        self.sched_table = DataTable(page, sched_cols)
        self.sched_table.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        return page

    def on_get_schedule(self, force_refresh=False):
        train_no = self.sched_entry.get().strip()
        halts_only = self.halts_only_var.get()

        def on_done(result):
            if "error" in result:
                self._update_badge_and_quota("ERROR", PALETTE["danger_bg"], "#F87171")
                messagebox.showerror("Schedule Error", result["error"])
                return

            s = result["summary"]
            self.state_schedule = {
                "train_no": s["train_number"],
                "train_name": s["train_name"],
                "export_rows": result["export_rows"],
                "raw": result["raw"],
            }
            self.sched_title_label.configure(text=f"{s['train_number']}  •  {s['train_name']}")
            self.sched_days_bar.set_days(s["active_days"])

            meta_bits = [
                s["route_text"],
                f"Type: {s['train_type']}",
                f"Duration: {s['duration']}",
                f"Distance: {s['distance']}",
                f"Stops: {s['total_stops']}",
            ]
            if s["classes"]:
                meta_bits.append(f"Classes: {s['classes']}")
            self.sched_meta_label.configure(text="   |   ".join(meta_bits))

            self.sched_filter_entry.delete(0, "end")
            self.sched_table.load_rows(result["rows"])
            is_cached = "CACHED" in result["source_badge"]
            self._update_badge_and_quota(
                result["source_badge"],
                PALETTE["accent_soft"] if is_cached else PALETTE["success_bg"],
                "#93C5FD" if is_cached else "#34D399",
            )

        self.run_in_background(
            lambda: train_service.get_train_schedule(train_no, halts_only=halts_only, force_refresh=force_refresh),
            on_done,
            button=self.sched_btn,
            loading_text="FETCHING...",
        )

    def on_export_csv(self):
        if not self.state_schedule["train_no"] or not self.state_schedule["export_rows"]:
            messagebox.showwarning("No Schedule", "Load a train schedule first before exporting.")
            return
        filepath, err = train_service.export_schedule_csv(
            self.state_schedule["train_no"], self.state_schedule["export_rows"]
        )
        if err:
            messagebox.showerror("Export Failed", err)
        else:
            messagebox.showinfo("CSV Exported", f"Saved schedule to:\n{filepath}")

    # =========================================================================
    # PAGE 4: LIVE STATION BOARD
    # =========================================================================
    def _build_station_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color="transparent")

        top = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        top.pack(fill="x", padx=20, pady=(18, 10))

        ctk.CTkLabel(
            top, text="Live Station Arrivals & Departures",
            font=("Segoe UI", 18, "bold"), text_color=PALETTE["text_primary"],
        ).pack(anchor="w", padx=18, pady=(12, 8))

        controls = ctk.CTkFrame(top, fg_color="transparent")
        controls.pack(fill="x", padx=18, pady=(0, 14))

        self.station_entry = ctk.CTkEntry(
            controls, placeholder_text="Station Code or City (e.g. PUNE or Pune)",
            width=250, height=36, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.station_entry.pack(side="left")
        self.station_entry.bind("<Return>", lambda _e: self.on_station_board())

        ctk.CTkLabel(controls, text="Window:", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(side="left", padx=(12, 4))
        self.hours_menu = ctk.CTkOptionMenu(
            controls, values=["2h", "4h", "6h", "8h"], width=75, height=36,
            fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"],
        )
        self.hours_menu.set("4h")
        self.hours_menu.pack(side="left", padx=4)

        self.station_pass_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            controls, text="Pass-through", variable=self.station_pass_var,
            font=("Segoe UI", 11), checkbox_width=18, checkbox_height=18,
        ).pack(side="left", padx=10)

        self.station_btn = ctk.CTkButton(
            controls, text="Load Live Board", width=130, height=36, corner_radius=10,
            fg_color=PALETTE["accent"], hover_color=PALETTE["accent_hover"], font=("Segoe UI", 12, "bold"),
            command=self.on_station_board,
        )
        self.station_btn.pack(side="left", padx=6)

        ctk.CTkButton(
            controls, text="Raw JSON", width=85, height=36, corner_radius=10,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            text_color=PALETTE["text_secondary"],
            command=lambda: self._open_raw_json("Station Board Raw JSON", self.state_station["raw"]),
        ).pack(side="right")

        # Station Header & Filter
        bar = ctk.CTkFrame(page, fg_color="transparent")
        bar.pack(fill="x", padx=20, pady=(0, 6))

        self.station_info_label = ctk.CTkLabel(
            bar, text="Enter a station code or city above to view live arrivals and departures.",
            font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_secondary"],
        )
        self.station_info_label.pack(side="left")

        self.station_filter_entry = ctk.CTkEntry(
            bar, placeholder_text="Filter board...", width=200, height=30,
            fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.station_filter_entry.pack(side="right")
        self.station_filter_entry.bind("<KeyRelease>", lambda _e: self.station_table.filter_rows(self.station_filter_entry.get()))

        station_cols = [
            ("num", "Train No", 85, "center"),
            ("name", "Train Name", 230, "w"),
            ("type", "Type", 105, "center"),
            ("arr", "Sch Arr", 75, "center"),
            ("dep", "Sch Dep", 75, "center"),
            ("exp", "Expected", 82, "center"),
            ("delay", "Delay", 82, "center"),
            ("pf", "PF", 52, "center"),
            ("status", "Status", 125, "center"),
        ]
        self.station_table = DataTable(
            page,
            station_cols,
            on_double_click=lambda row: self._jump_to_live(row["values"][0]),
        )
        self.station_table.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        return page

    def on_station_board(self):
        station_input = self.station_entry.get().strip()
        hours = int(self.hours_menu.get().replace("h", ""))
        inc_pass = self.station_pass_var.get()

        def on_done(result):
            if "error" in result:
                self._update_badge_and_quota("ERROR", PALETTE["danger_bg"], "#F87171")
                messagebox.showerror("Station Board Error", result["error"])
                return

            self.state_station["raw"] = result["raw"]
            s = result["summary"]
            self.station_info_label.configure(
                text=f"{s['station_name']} ({s['station_code']})   •   Window: {s['window']}   •   {s['count']} Trains"
            )
            self.station_filter_entry.delete(0, "end")
            self.station_table.load_rows(result["rows"])
            self._update_badge_and_quota(result["source_badge"], PALETTE["success_bg"], "#34D399")

        self.run_in_background(
            lambda: live_service.get_station_live_board(station_input, hours=hours, include_intermediate=inc_pass),
            on_done,
            button=self.station_btn,
            loading_text="LOADING BOARD...",
        )

    # =========================================================================
    # PAGE 5: DIRECTORY LOOKUP (FIND TRAIN OR STATION BY NAME)
    # =========================================================================
    def _build_lookup_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color="transparent")

        top = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        top.pack(fill="x", padx=20, pady=(18, 10))

        ctk.CTkLabel(
            top, text="Find Trains & Stations by Name",
            font=("Segoe UI", 18, "bold"), text_color=PALETTE["text_primary"],
        ).pack(anchor="w", padx=18, pady=(12, 8))

        controls = ctk.CTkFrame(top, fg_color="transparent")
        controls.pack(fill="x", padx=18, pady=(0, 14))

        self.lookup_kind = ctk.CTkSegmentedButton(
            controls, values=["Trains", "Stations"], height=36,
            selected_color=PALETTE["accent"], unselected_color=PALETTE["bg_card"],
        )
        self.lookup_kind.set("Trains")
        self.lookup_kind.pack(side="left", padx=(0, 10))

        self.lookup_entry = ctk.CTkEntry(
            controls, placeholder_text="Search e.g. Rajdhani, Deccan Queen, Pune, Mumbai...",
            width=360, height=36, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.lookup_entry.pack(side="left", padx=(0, 8))
        self.lookup_entry.bind("<Return>", lambda _e: self.on_lookup_search())

        self.lookup_btn = ctk.CTkButton(
            controls, text="Search", width=110, height=36, corner_radius=10,
            fg_color=PALETTE["accent"], hover_color=PALETTE["accent_hover"], font=("Segoe UI", 12, "bold"),
            command=self.on_lookup_search,
        )
        self.lookup_btn.pack(side="left")

        # Quick action strip for selected lookup result
        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(0, 6))

        ctk.CTkButton(
            actions, text="Track Live", width=105, height=30, corner_radius=8,
            fg_color=PALETTE["accent"], hover_color=PALETTE["accent_hover"],
            command=lambda: self._lookup_action("live"),
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions, text="View Schedule", width=115, height=30, corner_radius=8,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self._lookup_action("schedule"),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="Open Station Board", width=140, height=30, corner_radius=8,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self._lookup_action("station"),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="Use as From", width=105, height=30, corner_radius=8,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self._lookup_action("from"),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="Use as To", width=95, height=30, corner_radius=8,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=lambda: self._lookup_action("to"),
        ).pack(side="left", padx=4)

        lookup_cols = [
            ("code", "Number / Code", 140, "center"),
            ("name", "Full Name", 430, "w"),
            ("extra", "Type / City / State", 260, "w"),
        ]
        self.lookup_table = DataTable(
            page,
            lookup_cols,
            on_double_click=self._on_lookup_double_click,
        )
        self.lookup_table.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        return page

    def on_lookup_search(self):
        kind = self.lookup_kind.get().lower()
        query = self.lookup_entry.get().strip()

        def on_done(result):
            if "error" in result:
                self._update_badge_and_quota("ERROR", PALETTE["danger_bg"], "#F87171")
                messagebox.showerror("Search Error", result["error"])
                return
            self.lookup_table.load_rows(result["rows"])
            self._update_badge_and_quota(result["source_badge"], PALETTE["accent_soft"], "#93C5FD")

        self.run_in_background(
            lambda: train_service.lookup_trains_or_stations(kind, query),
            on_done,
            button=self.lookup_btn,
            loading_text="SEARCHING...",
        )

    def _on_lookup_double_click(self, row):
        code = row["values"][0]
        if code == "--":
            return
        if self.lookup_kind.get() == "Trains":
            self._jump_to_live(code)
        else:
            self._jump_to_station(code)

    def _lookup_action(self, action):
        selected = self.lookup_table.get_selected_rows()
        if not selected:
            messagebox.showinfo("Select a Result", "Click a row in the directory first.")
            return
        code, name, _ = selected[0]["values"]
        if action == "live":
            self._jump_to_live(code)
        elif action == "schedule":
            self._jump_to_schedule(code)
        elif action == "station":
            self._jump_to_station(code)
        elif action == "from":
            self._select_page("between")
            self.from_entry.delete(0, "end")
            self.from_entry.insert(0, f"{name} ({code})")
        elif action == "to":
            self._select_page("between")
            self.to_entry.delete(0, "end")
            self.to_entry.insert(0, f"{name} ({code})")

    # =========================================================================
    # PAGE 6: SAVED FAVOURITES & RECENT HISTORY
    # =========================================================================
    def _build_saved_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color="transparent")

        top = ctk.CTkFrame(
            page,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=14,
        )
        top.pack(fill="x", padx=20, pady=(18, 10))

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=14)

        ctk.CTkLabel(
            row, text="Saved Trains & Search History",
            font=("Segoe UI", 18, "bold"), text_color=PALETTE["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            row, text="Clear Cache", width=105, height=32, corner_radius=8,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=self.on_clear_cache,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            row, text="Clear History", width=110, height=32, corner_radius=8,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_card_hover"],
            command=self.on_clear_recent,
        ).pack(side="right", padx=6)
        ctk.CTkButton(
            row, text="Remove Selected Favourite", width=180, height=32, corner_radius=8,
            fg_color=PALETTE["danger_bg"], hover_color="#7F1D1D", text_color="#FCA5A5",
            command=self.on_remove_favourite,
        ).pack(side="right", padx=6)

        split = ctk.CTkFrame(page, fg_color="transparent")
        split.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        split.grid_columnconfigure(0, weight=1)
        split.grid_columnconfigure(1, weight=1)
        split.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            split, text="Favourite Trains", font=("Segoe UI", 14, "bold"), text_color=PALETTE["text_primary"]
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))
        ctk.CTkLabel(
            split, text="Recent Searches", font=("Segoe UI", 14, "bold"), text_color=PALETTE["text_primary"]
        ).grid(row=0, column=1, sticky="w", padx=(10, 0), pady=(0, 6))

        fav_cols = [
            ("num", "Train No", 95, "center"),
            ("name", "Train Name", 230, "w"),
            ("added", "Saved On", 130, "center"),
        ]
        self.fav_table = DataTable(
            split, fav_cols, on_double_click=lambda r: self._jump_to_live(r["values"][0])
        )
        self.fav_table.grid(row=1, column=0, sticky="nsew", padx=(0, 8))

        rec_cols = [
            ("type", "Type", 110, "center"),
            ("query", "Query", 210, "w"),
            ("date", "When", 130, "center"),
        ]
        self.recent_table = DataTable(
            split, rec_cols, on_double_click=self._on_recent_clicked
        )
        self.recent_table.grid(row=1, column=1, sticky="nsew", padx=(8, 0))

        self.refresh_saved_page()
        return page

    def refresh_saved_page(self):
        favs = [{"values": row, "tag": "normal"} for row in db_manager.get_favourites()]
        recents = [{"values": row, "tag": "normal"} for row in db_manager.get_recent_searches()]
        self.fav_table.load_rows(favs)
        self.recent_table.load_rows(recents)

    def _toggle_favourite(self, train_no, train_name):
        if db_manager.is_favourite(train_no):
            db_manager.remove_favourite(train_no)
            return False
        db_manager.add_favourite(train_no, train_name)
        return True

    def on_remove_favourite(self):
        selected = self.fav_table.get_selected_rows()
        if not selected:
            messagebox.showinfo("Select Favourite", "Click a train in Favourite Trains first.")
            return
        db_manager.remove_favourite(selected[0]["values"][0])
        self.refresh_saved_page()

    def on_clear_recent(self):
        db_manager.clear_recent_searches()
        self.refresh_saved_page()

    def on_clear_cache(self):
        db_manager.clear_cache()
        self._update_badge_and_quota("CACHE CLEARED", PALETTE["bg_card"], PALETTE["text_secondary"])

    def _on_recent_clicked(self, row):
        s_type, query, _ = row["values"]
        if s_type == "Live Status":
            self._jump_to_live(query)
        elif s_type == "Schedule":
            self._jump_to_schedule(query)
        elif s_type == "Station Board":
            self._jump_to_station(query)
        elif s_type == "Route" and "->" in query:
            parts = [p.strip() for p in query.split("->")]
            if len(parts) == 2:
                self._select_page("between")
                self.from_entry.delete(0, "end")
                self.from_entry.insert(0, parts[0])
                self.to_entry.delete(0, "end")
                self.to_entry.insert(0, parts[1])
                self.on_search_between()

    # =========================================================================
    # CROSS-PAGE NAVIGATION & RAW JSON VIEWER
    # =========================================================================
    def _jump_to_live(self, train_no):
        if not train_no:
            return
        self._select_page("live")
        self.live_entry.delete(0, "end")
        self.live_entry.insert(0, str(train_no))
        self.on_locate_train(False)

    def _jump_to_schedule(self, train_no):
        if not train_no:
            return
        self._select_page("schedule")
        self.sched_entry.delete(0, "end")
        self.sched_entry.insert(0, str(train_no))
        self.on_get_schedule(False)

    def _jump_to_station(self, station_code):
        if not station_code:
            return
        self._select_page("station")
        self.station_entry.delete(0, "end")
        self.station_entry.insert(0, str(station_code))
        self.on_station_board()

    def _open_raw_json(self, title, raw_data):
        if not raw_data:
            messagebox.showinfo("No Data", "Run a search first to inspect the API JSON response.")
            return
        show_raw_json_popup(self, title, raw_data)
