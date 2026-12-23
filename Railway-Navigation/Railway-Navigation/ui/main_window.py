import threading
from tkinter import messagebox
import customtkinter as ctk

from api import railradar_client
from database import db_manager
from ui.components import show_raw_json_popup
from ui.panels_extras import (
    DirectoryPanel,
    DisruptionsPanel,
    JourneyPlannerPanel,
    PnrPanel,
    SavedPanel,
    StationBoardPanel,
)
from ui.panels_trains import (
    BetweenStationsPanel,
    CoachesDelayPanel,
    LiveStatusPanel,
    SchedulePanel,
)
from ui.theme import PALETTE, apply_dark_treeview_style


class RailwayApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("dark-blue")

        self.title("Indian Railways Journey Assistant")
        self.geometry("1260x800")
        self.minsize(1040, 680)
        self.configure(fg_color=PALETTE["bg_root"])

        db_manager.setup_database()
        apply_dark_treeview_style()

        self.nav_rows = {}
        self.pages = {}

        self._build_shell()
        self.update_sidebar_status("READY")
        self.select_page("between")

    def _build_shell(self):
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ---- LEFT NAVIGATION RAIL (Clean, understated, no emojis, no theme toggle) ----
        sidebar = ctk.CTkFrame(
            self,
            width=218,
            corner_radius=0,
            fg_color=PALETTE["bg_sidebar"],
            border_color=PALETTE["border"],
            border_width=1,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(20, 14))
        ctk.CTkLabel(
            brand, text="RAIL ASSISTANT", font=("Consolas", 16, "bold"), text_color=PALETTE["amber_text"]
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand, text="Indian Railways Desktop", font=("Segoe UI", 10), text_color=PALETTE["text_muted"]
        ).pack(anchor="w")

        ctk.CTkFrame(sidebar, height=1, fg_color=PALETTE["border"]).pack(fill="x", padx=14, pady=(0, 10))

        sections = [
            ("TRAINS", [
                ("between", "Between Stations"),
                ("live", "Live Train Status"),
                ("schedule", "Train Schedule"),
                ("coaches", "Coaches & Delay"),
            ]),
            ("STATIONS & TRIPS", [
                ("station", "Station Board"),
                ("disruptions", "Disruptions"),
                ("planner", "Journey Planner"),
                ("pnr", "PNR Status"),
            ]),
            ("LOCAL DATA", [
                ("directory", "Train / Station Index"),
                ("saved", "Saved & Cache"),
            ]),
        ]

        for sec_title, items in sections:
            ctk.CTkLabel(
                sidebar, text=sec_title, font=("Segoe UI", 9, "bold"), text_color=PALETTE["text_muted"]
            ).pack(anchor="w", padx=16, pady=(10, 3))

            for key, label in items:
                row_frame = ctk.CTkFrame(sidebar, fg_color="transparent", corner_radius=6)
                row_frame.pack(fill="x", padx=10, pady=1)

                indicator = ctk.CTkFrame(row_frame, width=3, height=22, corner_radius=2, fg_color="transparent")
                indicator.pack(side="left", padx=(2, 6), pady=6)

                btn = ctk.CTkButton(
                    row_frame,
                    text=label,
                    anchor="w",
                    height=32,
                    corner_radius=6,
                    font=("Segoe UI", 12),
                    fg_color="transparent",
                    hover_color=PALETTE["bg_card"],
                    text_color=PALETTE["text_secondary"],
                    command=lambda k=key: self.select_page(k),
                )
                btn.pack(side="left", fill="x", expand=True)
                self.nav_rows[key] = (row_frame, indicator, btn)

        # Bottom of sidebar: Compact API Budget & Cache Savings Box
        budget = ctk.CTkFrame(
            sidebar,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=8,
        )
        budget.pack(side="bottom", fill="x", padx=12, pady=14)

        self.status_badge = ctk.CTkLabel(
            budget, text="READY", font=("Consolas", 10, "bold"),
            fg_color=PALETTE["bg_card"], text_color=PALETTE["text_secondary"],
            corner_radius=4, padx=7, pady=2,
        )
        self.status_badge.pack(anchor="w", padx=10, pady=(9, 4))

        self.quota_lbl = ctk.CTkLabel(
            budget, text="Quota: --", font=("Consolas", 11, "bold"), text_color=PALETTE["text_primary"]
        )
        self.quota_lbl.pack(anchor="w", padx=10)

        self.saved_lbl = ctk.CTkLabel(
            budget, text="Saved by cache: 0", font=("Segoe UI", 10), text_color=PALETTE["green_text"]
        )
        self.saved_lbl.pack(anchor="w", padx=10, pady=(0, 5))

        self.quota_bar = ctk.CTkProgressBar(budget, height=5, progress_color=PALETTE["amber"], fg_color=PALETTE["bg_input"])
        self.quota_bar.set(1.0)
        self.quota_bar.pack(fill="x", padx=10, pady=(0, 10))

        # ---- MAIN VIEWPORT ----
        self.viewport = ctk.CTkFrame(self, fg_color=PALETTE["bg_root"], corner_radius=0)
        self.viewport.grid(row=0, column=1, sticky="nsew")
        self.viewport.grid_rowconfigure(0, weight=1)
        self.viewport.grid_columnconfigure(0, weight=1)

        self.pages = {
            "between": BetweenStationsPanel(self.viewport, self),
            "live": LiveStatusPanel(self.viewport, self),
            "schedule": SchedulePanel(self.viewport, self),
            "coaches": CoachesDelayPanel(self.viewport, self),
            "station": StationBoardPanel(self.viewport, self),
            "disruptions": DisruptionsPanel(self.viewport, self),
            "planner": JourneyPlannerPanel(self.viewport, self),
            "pnr": PnrPanel(self.viewport, self),
            "directory": DirectoryPanel(self.viewport, self),
            "saved": SavedPanel(self.viewport, self),
        }

    def select_page(self, page_key):
        for key, frame in self.pages.items():
            if key == page_key:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_forget()

        for key, (row_frame, indicator, btn) in self.nav_rows.items():
            if key == page_key:
                row_frame.configure(fg_color=PALETTE["bg_card"])
                indicator.configure(fg_color=PALETTE["amber"])
                btn.configure(text_color=PALETTE["text_primary"], font=("Segoe UI", 12, "bold"))
            else:
                row_frame.configure(fg_color="transparent")
                indicator.configure(fg_color="transparent")
                btn.configure(text_color=PALETTE["text_secondary"], font=("Segoe UI", 12))

        if page_key == "saved":
            self.pages["saved"].refresh()
        elif page_key == "directory":
            self.pages["directory"].refresh_directory_status()

    def update_sidebar_status(self, badge_text=None, bg=None, fg=None):
        if badge_text:
            self.status_badge.configure(
                text=badge_text,
                fg_color=bg or PALETTE["bg_card"],
                text_color=fg or PALETTE["text_secondary"],
            )
        quota = railradar_client.get_last_quota()
        rem = quota.get("month_remaining")
        lim = quota.get("month_limit")
        if rem is not None:
            self.quota_lbl.configure(text=f"Quota: {rem} / {lim or 500}")
            try:
                ratio = max(0.0, min(1.0, float(rem) / float(lim or 500)))
                self.quota_bar.set(ratio)
                bar_col = PALETTE["red"] if ratio < 0.15 else (PALETTE["amber"] if ratio < 0.4 else PALETTE["green"])
                self.quota_bar.configure(progress_color=bar_col)
            except ValueError:
                pass
        stats = db_manager.get_usage_stats()
        self.saved_lbl.configure(text=f"Saved by cache: {stats['cache_hits']}")

    def run_task(self, task_fn, on_done, button=None):
        if button is not None:
            button.configure(state="disabled")
        self.update_sidebar_status("LOADING...", PALETTE["amber_bg"], PALETTE["amber_text"])

        def worker():
            try:
                res = task_fn()
            except Exception as exc:
                res = {"error": f"Unexpected error: {exc}"}

            def finish():
                if not self.winfo_exists():
                    return
                if button is not None:
                    button.configure(state="normal")
                on_done(res)

            self.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    # ---- Cross-panel navigation helpers ----

    def jump_to_live(self, train_no):
        if not train_no:
            return
        self.select_page("live")
        self.pages["live"].load_train(train_no)

    def jump_to_schedule(self, train_no):
        if not train_no:
            return
        self.select_page("schedule")
        self.pages["schedule"].load_train(train_no)

    def jump_to_coaches(self, train_no, station_code=""):
        if not train_no:
            return
        self.select_page("coaches")
        self.pages["coaches"].load_for_train(train_no, station_code)

    def jump_to_station(self, station_code):
        if not station_code:
            return
        self.select_page("station")
        self.pages["station"].load_station(station_code)

    def jump_to_pnr(self, pnr_number):
        if not pnr_number:
            return
        self.select_page("pnr")
        self.pages["pnr"].load_pnr(pnr_number)

    def toggle_favourite(self, train_no, train_name):
        if db_manager.is_favourite(train_no):
            db_manager.remove_favourite(train_no)
            return False
        db_manager.add_favourite(train_no, train_name)
        return True

    def open_raw_json(self, title, raw_data):
        if not raw_data:
            messagebox.showinfo("No Data", "Run a query first to view the API JSON response.")
            return
        show_raw_json_popup(self, title, raw_data)
