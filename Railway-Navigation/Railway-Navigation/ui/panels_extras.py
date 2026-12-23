from tkinter import messagebox
import customtkinter as ctk

from database import db_manager
from services import live_service, train_service
from ui.components import (
    DataTable,
    ExceptionCard,
    JourneyCard,
    StatStripItem,
    StationBoardCard,
    pill_colors_for_tag,
)
from ui.panels_trains import _empty_placeholder
from ui.pickers import (
    DatePickerField,
    PnrInputField,
    StationPickerField,
    TimePickerField,
)
from ui.theme import PALETTE

DISRUPTION_TYPES = {
    "All Disruptions": "all",
    "Cancelled": "cancelled",
    "Rescheduled": "rescheduled",
    "Diverted": "diverted",
    "Partially Cancelled": "partially_cancelled",
}


class StationBoardPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.cards_data = []
        self.table_rows = []
        self.raw_data = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Station Display Board", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Station Board JSON", self.raw_data),
        ).pack(side="right")

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.station_field = StationPickerField(
            ctr,
            placeholder="Station or City (e.g. Pune)",
            width=235,
            height=35,
            title="Choose Station for Display Board",
            on_enter=lambda: self.load_board(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.station_field.pack(side="left")

        self.mode_seg = ctk.CTkSegmentedButton(
            ctr, values=["Live Board", "Full Timetable"], height=35,
            selected_color=PALETTE["amber"], selected_hover_color=PALETTE["amber_hover"],
            unselected_color=PALETTE["bg_card"], text_color=PALETTE["text_primary"],
        )
        self.mode_seg.set("Live Board")
        self.mode_seg.pack(side="left", padx=8)

        self.hours_menu = ctk.CTkOptionMenu(
            ctr, values=["2h", "4h", "6h", "8h"], width=66, height=35,
            fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"],
        )
        self.hours_menu.set("4h")
        self.hours_menu.pack(side="left", padx=4)

        self.pass_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            ctr, text="Pass-through", variable=self.pass_var,
            font=("Segoe UI", 11), checkbox_width=16, checkbox_height=16,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
        ).pack(side="left", padx=8)

        self.load_btn = ctk.CTkButton(
            ctr, text="Load", width=80, height=35, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.load_board(False),
        )
        self.load_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            ctr, text="Refresh", width=70, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.load_board(True),
        ).pack(side="left", padx=3)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=18, pady=(0, 6))
        self.info_lbl = ctk.CTkLabel(bar, text="Pick or type a station/city above.", font=("Segoe UI", 12, "bold"), text_color=PALETTE["text_secondary"])
        self.info_lbl.pack(side="left")

        self.view_seg = ctk.CTkSegmentedButton(
            bar, values=["Board Cards", "Grid"], height=28,
            selected_color=PALETTE["amber"], selected_hover_color=PALETTE["amber_hover"],
            unselected_color=PALETTE["bg_surface"], text_color=PALETTE["text_primary"],
            command=lambda _v: self._render(),
        )
        self.view_seg.set("Board Cards")
        self.view_seg.pack(side="right", padx=(6, 0))

        self.filter_entry = ctk.CTkEntry(
            bar, placeholder_text="Filter train / PF...", width=180, height=28,
            fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.filter_entry.pack(side="right", padx=4)
        self.filter_entry.bind("<KeyRelease>", lambda _e: self._render())

        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        self.cards_scroll = ctk.CTkScrollableFrame(self.holder, fg_color="transparent")
        cols = [
            ("num", "Train No", 85, "center"),
            ("name", "Train Name", 230, "w"),
            ("type", "Type", 100, "center"),
            ("arr", "Sch Arr", 72, "center"),
            ("dep", "Sch Dep", 72, "center"),
            ("exp", "Expected", 78, "center"),
            ("delay", "Delay", 80, "center"),
            ("pf", "PF", 48, "center"),
            ("status", "Status", 115, "center"),
        ]
        self.table = DataTable(self.holder, cols, on_double_click=lambda r: self.app.jump_to_live(r["values"][0]))
        self.cards_scroll.pack(fill="both", expand=True)
        _empty_placeholder(self.cards_scroll, "Use 'Live Board' for real-time arrivals/departures, or 'Full Timetable' (cached 7 days) for all trains calling at a station.")

    def load_station(self, code):
        self.station_field.set_station(code)
        self.load_board(False)

    def load_board(self, force_refresh=False):
        code = self.station_field.resolve_or_pick(required=True)
        if not code:
            return
        mode = "timetable" if self.mode_seg.get() == "Full Timetable" else "live"
        hrs = int(self.hours_menu.get().replace("h", ""))
        pass_through = self.pass_var.get()

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                messagebox.showerror("Station Board Error", res["error"])
                return
            self.cards_data = res["cards"]
            self.table_rows = res["rows"]
            self.raw_data = res["raw"]
            s = res["summary"]
            self.info_lbl.configure(text=f"{s['station_name']} ({s['station_code']})   |   {s['window']}   |   {s['count']} trains")
            self.app.update_sidebar_status(
                res["source_badge"],
                PALETTE["green_bg"] if "LIVE" in res["source_badge"] else PALETTE["amber_bg"],
                PALETTE["green_text"] if "LIVE" in res["source_badge"] else PALETTE["amber_text"],
            )
            self._render()

        self.app.run_task(
            lambda: live_service.get_station_board(code, mode=mode, hours=hrs, include_intermediate=pass_through, force_refresh=force_refresh),
            done,
            button=self.load_btn,
        )

    def _render(self):
        q = self.filter_entry.get().strip().lower()
        if self.view_seg.get() == "Grid":
            self.cards_scroll.pack_forget()
            self.table.pack(fill="both", expand=True)
            self.table.load_rows(self.table_rows)
            if q:
                self.table.filter_rows(q)
            return

        self.table.pack_forget()
        self.cards_scroll.pack(fill="both", expand=True)
        for child in self.cards_scroll.winfo_children():
            child.destroy()

        items = [
            c for c in self.cards_data
            if not q or q in c["train_number"].lower() or q in c["train_name"].lower() or q in c["platform"].lower()
        ]
        if not items:
            _empty_placeholder(self.cards_scroll, "No trains found on this station board.")
            return

        for item in items[:120]:
            card = StationBoardCard(
                self.cards_scroll,
                item,
                on_track_live=self.app.jump_to_live,
                on_schedule=self.app.jump_to_schedule,
            )
            card.pack(fill="x", padx=4, pady=4)


class DisruptionsPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.cards_data = []
        self.raw_data = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Cancellations, Reschedules & Diversions", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Disruptions JSON", self.raw_data),
        ).pack(side="right")

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.type_menu = ctk.CTkOptionMenu(
            ctr,
            values=list(DISRUPTION_TYPES.keys()),
            width=170, height=34, fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"],
        )
        self.type_menu.set("All Disruptions")
        self.type_menu.pack(side="left")

        self.load_btn = ctk.CTkButton(
            ctr, text="Load Disruptions", width=130, height=34, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.load(False),
        )
        self.load_btn.pack(side="left", padx=8)

        ctk.CTkButton(
            ctr, text="Force Refresh", width=102, height=34, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.load(True),
        ).pack(side="left", padx=3)

        self.filter_entry = ctk.CTkEntry(
            ctr, placeholder_text="Search train no, name, or station...", width=240, height=34,
            fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.filter_entry.pack(side="right")
        self.filter_entry.bind("<KeyRelease>", lambda _e: self._render())

        strips = ctk.CTkFrame(self, fg_color="transparent")
        strips.pack(fill="x", padx=14, pady=(0, 6))
        for i in range(4):
            strips.grid_columnconfigure(i, weight=1)
        self.st_can = StatStripItem(strips, "Cancelled")
        self.st_can.grid(row=0, column=0, padx=4, sticky="nsew")
        self.st_res = StatStripItem(strips, "Rescheduled")
        self.st_res.grid(row=0, column=1, padx=4, sticky="nsew")
        self.st_div = StatStripItem(strips, "Diverted")
        self.st_div.grid(row=0, column=2, padx=4, sticky="nsew")
        self.st_par = StatStripItem(strips, "Partially Cancelled")
        self.st_par.grid(row=0, column=3, padx=4, sticky="nsew")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        _empty_placeholder(self.scroll, "Click 'Load Disruptions' to fetch active cancelled, rescheduled, and diverted trains across Indian Railways (cached 10 minutes).")

    def load(self, force_refresh=False):
        exc_type = DISRUPTION_TYPES.get(self.type_menu.get(), "all")
        _empty_placeholder(self.scroll, "Fetching active railway exceptions...")

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                _empty_placeholder(self.scroll, res["error"])
                return
            d = res["data"]
            self.cards_data = d["cards"]
            self.raw_data = res["raw"]
            c = d["counts"]
            self.st_can.set(str(c["cancelled"]), color=PALETTE["red_text"])
            self.st_res.set(str(c["rescheduled"]), color=PALETTE["amber_text"])
            self.st_div.set(str(c["diverted"]), color=PALETTE["amber_text"])
            self.st_par.set(str(c["partial"]), color=PALETTE["text_primary"])
            self.app.update_sidebar_status(res["source_badge"], PALETTE["amber_bg"], PALETTE["amber_text"])
            self._render()

        self.app.run_task(
            lambda: live_service.get_disruptions(exc_type, force_refresh=force_refresh),
            done,
            button=self.load_btn,
        )

    def _render(self):
        for child in self.scroll.winfo_children():
            child.destroy()
        q = self.filter_entry.get().strip().lower()
        items = [
            c for c in self.cards_data
            if not q or q in c["train_number"].lower() or q in c["train_name"].lower() or q in c["route"].lower()
        ]
        if not items:
            _empty_placeholder(self.scroll, "No disruptions found matching your filter.")
            return
        for exc in items[:100]:
            ExceptionCard(self.scroll, exc, on_track_live=self.app.jump_to_live).pack(fill="x", padx=6, pady=4)


class JourneyPlannerPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.raw_data = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Multi-Stop & Connecting Route Planner", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Journey Plan JSON", self.raw_data),
        ).pack(side="right")

        r1 = ctk.CTkFrame(top, fg_color="transparent")
        r1.pack(fill="x", padx=14, pady=(0, 8))

        self.from_field = StationPickerField(
            r1, placeholder="Origin (City/Code)", width=205, height=35,
            title="Choose Origin Station", on_enter=self.plan,
            on_quota_update=self.app.update_sidebar_status,
        )
        self.from_field.pack(side="left")

        self.via_field = StationPickerField(
            r1, placeholder="Via stop (optional)", width=190, height=35,
            title="Choose Via Station", allow_clear=True, on_enter=self.plan,
            on_quota_update=self.app.update_sidebar_status,
        )
        self.via_field.pack(side="left", padx=6)

        self.to_field = StationPickerField(
            r1, placeholder="Destination (City/Code)", width=205, height=35,
            title="Choose Destination Station", on_enter=self.plan,
            on_quota_update=self.app.update_sidebar_status,
        )
        self.to_field.pack(side="left")

        self.date_field = DatePickerField(
            r1, placeholder="Travel date", width=148, height=35, allow_clear=True, on_enter=self.plan
        )
        self.date_field.pack(side="left", padx=6)

        self.plan_btn = ctk.CTkButton(
            r1, text="Plan Route", width=102, height=35, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=self.plan,
        )
        self.plan_btn.pack(side="left", padx=4)

        r2 = ctk.CTkFrame(top, fg_color="transparent")
        r2.pack(fill="x", padx=14, pady=(0, 12))

        ctk.CTkLabel(r2, text="Max Transfers:", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(side="left", padx=(0, 4))
        self.transfers_menu = ctk.CTkOptionMenu(
            r2, values=["0 (Direct)", "1 Transfer", "2 Transfers"], width=120, height=28,
            fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"], font=("Segoe UI", 11),
        )
        self.transfers_menu.set("1 Transfer")
        self.transfers_menu.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(r2, text="Depart After:", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(side="left", padx=(0, 4))
        self.time_field = TimePickerField(r2, placeholder="Any time", width=130, height=28)
        self.time_field.pack(side="left", padx=(0, 14))

        self.city_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            r2, text="Allow city-area stations", variable=self.city_var,
            font=("Segoe UI", 11), checkbox_width=16, checkbox_height=16,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
        ).pack(side="left")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        _empty_placeholder(self.scroll, "Plan connecting journeys when no direct train exists, or chain a 3-stop trip with a Via station.")

    def plan(self):
        src = self.from_field.resolve_or_pick(required=True)
        if not src:
            return
        via = self.via_field.resolve_or_pick(required=False)
        if via is None:
            return
        dst = self.to_field.resolve_or_pick(required=True)
        if not dst:
            return

        date_v = self.date_field.get()
        max_tr = int(self.transfers_menu.get()[0])
        by_city = self.city_var.get()
        dep_after = self.time_field.get()

        _empty_placeholder(self.scroll, "Planning itineraries...")

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                _empty_placeholder(self.scroll, res["error"])
                return
            self.raw_data = res["raw"]
            for child in self.scroll.winfo_children():
                child.destroy()

            itins = res["itineraries"]
            self.app.update_sidebar_status(res["source_badge"], PALETTE["amber_bg"], PALETTE["amber_text"])
            if not itins:
                _empty_placeholder(self.scroll, f"No itineraries found for {' -> '.join(res['stops'])}. Try enabling 'Allow city-area stations' or allowing more transfers.")
                return

            for it in itins:
                JourneyCard(
                    self.scroll,
                    it,
                    on_track_live=self.app.jump_to_live,
                    on_schedule=self.app.jump_to_schedule,
                ).pack(fill="x", padx=6, pady=5)

        self.app.run_task(
            lambda: train_service.plan_multi_stop_journey(src, via, dst, date_v, max_tr, by_city, dep_after),
            done,
            button=self.plan_btn,
        )


class PnrPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.raw_data = None
        self.last_train_no = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="PNR Status Enquiry", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("PNR JSON", self.raw_data),
        ).pack(side="right")

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.pnr_field = PnrInputField(ctr, width=285, height=36, on_enter=lambda: self.check(False))
        self.pnr_field.pack(side="left")

        self.check_btn = ctk.CTkButton(
            ctr, text="Check PNR", width=110, height=36, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.check(False),
        )
        self.check_btn.pack(side="left", padx=8)

        ctk.CTkButton(
            ctr, text="Refresh", width=80, height=36, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.check(True),
        ).pack(side="left", padx=3)

        self.track_train_btn = ctk.CTkButton(
            ctr, text="Track Train Live", width=120, height=36, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.app.jump_to_live(self.last_train_no) if self.last_train_no else None,
        )
        self.track_train_btn.pack(side="left", padx=6)

        strips = ctk.CTkFrame(self, fg_color="transparent")
        strips.pack(fill="x", padx=14, pady=(0, 8))
        for i in range(4):
            strips.grid_columnconfigure(i, weight=1)
        self.p_train = StatStripItem(strips, "Train")
        self.p_train.grid(row=0, column=0, padx=4, sticky="nsew")
        self.p_route = StatStripItem(strips, "Journey")
        self.p_route.grid(row=0, column=1, padx=4, sticky="nsew")
        self.p_class = StatStripItem(strips, "Date / Class / Quota")
        self.p_class.grid(row=0, column=2, padx=4, sticky="nsew")
        self.p_chart = StatStripItem(strips, "Chart Status")
        self.p_chart.grid(row=0, column=3, padx=4, sticky="nsew")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        _empty_placeholder(self.scroll, "Enter a 10-digit Indian Railways PNR number above. Note: PNR data is aggregated from external sources—always confirm critical details on IRCTC.")

    def load_pnr(self, pnr_str):
        self.pnr_field.set(pnr_str)
        self.check(False)

    def check(self, force_refresh=False):
        pnr = self.pnr_field.get()
        _empty_placeholder(self.scroll, f"Checking PNR {pnr}...")

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                _empty_placeholder(self.scroll, res["error"])
                return
            d = res["data"]
            self.raw_data = res["raw"]
            self.last_train_no = d["train_number"] if d["train_number"] != "--" else None

            self.p_train.set(f"{d['train_number']} - {d['train_name']}")
            self.p_route.set(f"{d['from']} -> {d['to']}")
            self.p_class.set(d["doj"], subtext=f"Class: {d['travel_class']}  |  Quota: {d['quota']}")
            is_prep = "prepared" in d["chart_status"].lower() and "not" not in d["chart_status"].lower()
            self.p_chart.set(d["chart_status"], color=PALETTE["green_text"] if is_prep else PALETTE["amber_text"])

            for child in self.scroll.winfo_children():
                child.destroy()

            if not d["passengers"]:
                _empty_placeholder(self.scroll, "No passenger berth details returned.")
            else:
                for pax in d["passengers"]:
                    card = ctk.CTkFrame(self.scroll, fg_color=PALETTE["bg_card"], border_color=PALETTE["border"], border_width=1, corner_radius=8)
                    card.pack(fill="x", padx=4, pady=4)
                    ctk.CTkLabel(card, text=pax["num"], font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_primary"], width=120, anchor="w").pack(side="left", padx=14, pady=12)
                    ctk.CTkLabel(card, text=f"Booked: {pax['booking']}", font=("Consolas", 12), text_color=PALETTE["text_secondary"]).pack(side="left", padx=12)
                    c_bg, c_fg = pill_colors_for_tag(pax["tag"])
                    ctk.CTkLabel(card, text=f"Current: {pax['current']}", font=("Consolas", 12, "bold"), fg_color=c_bg, text_color=c_fg, corner_radius=5, padx=10, pady=3).pack(side="left", padx=12)
                    if pax["coach"] != "--" or pax["berth"] != "--":
                        ctk.CTkLabel(card, text=f"Coach: {pax['coach']}  |  Berth: {pax['berth']}", font=("Consolas", 11, "bold"), text_color=PALETTE["amber_text"]).pack(side="right", padx=14)

            self.app.update_sidebar_status(res["source_badge"], PALETTE["green_bg"], PALETTE["green_text"])

        self.app.run_task(lambda: live_service.check_pnr(pnr, force_refresh=force_refresh), done, button=self.check_btn)


class DirectoryPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Train & Station Directory", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")

        self.sync_btn = ctk.CTkButton(
            hdr, text="Sync Offline Directory (2 API calls)", width=230, height=28, corner_radius=6,
            fg_color=PALETTE["green_bg"], hover_color="#173A26", text_color=PALETTE["green_text"],
            font=("Segoe UI", 11, "bold"), command=self.sync_directory,
        )
        self.sync_btn.pack(side="right")

        self.dir_status_lbl = ctk.CTkLabel(top, text="", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"], anchor="w")
        self.dir_status_lbl.pack(fill="x", padx=14, pady=(0, 6))

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.kind_seg = ctk.CTkSegmentedButton(
            ctr, values=["Trains", "Stations"], height=35,
            selected_color=PALETTE["amber"], selected_hover_color=PALETTE["amber_hover"],
            unselected_color=PALETTE["bg_card"], text_color=PALETTE["text_primary"],
        )
        self.kind_seg.set("Trains")
        self.kind_seg.pack(side="left", padx=(0, 8))

        self.query_entry = ctk.CTkEntry(
            ctr, placeholder_text="Search by train name/no (Rajdhani) or city/station (Mumbai)...",
            width=360, height=35, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.query_entry.pack(side="left", padx=(0, 8))
        self.query_entry.bind("<Return>", lambda _e: self.search())

        self.search_btn = ctk.CTkButton(
            ctr, text="Search", width=96, height=35, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=self.search,
        )
        self.search_btn.pack(side="left")

        act = ctk.CTkFrame(self, fg_color="transparent")
        act.pack(fill="x", padx=18, pady=(0, 6))
        for txt, key in [
            ("Track Live", "live"), ("Schedule", "schedule"), ("Coaches", "coaches"),
            ("Station Board", "station"), ("Set From", "from"), ("Set To", "to"),
        ]:
            ctk.CTkButton(
                act, text=txt, width=96, height=28, corner_radius=6,
                fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
                command=lambda k=key: self._action(k),
            ).pack(side="left", padx=(0, 6))

        cols = [
            ("code", "Number / Code", 130, "center"),
            ("name", "Full Name", 450, "w"),
            ("source", "City / Source", 230, "w"),
        ]
        self.table = DataTable(self, cols, on_double_click=self._on_dbl)
        self.table.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        self.refresh_directory_status()

    def refresh_directory_status(self):
        t_cnt, s_cnt = db_manager.get_directory_counts()
        if t_cnt > 0 or s_cnt > 0:
            self.dir_status_lbl.configure(
                text=f"Offline database ready: {t_cnt:,} trains and {s_cnt:,} stations stored locally (0 API calls per search).",
                text_color=PALETTE["green_text"],
            )
        else:
            self.dir_status_lbl.configure(
                text="Offline directory not synced yet. Click 'Sync Offline Directory' once (2 API calls) to make all train & station pickers completely free.",
                text_color=PALETTE["text_secondary"],
            )

    def sync_directory(self):
        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                messagebox.showerror("Sync Failed", res["error"])
                return
            self.refresh_directory_status()
            self.app.update_sidebar_status("DIRECTORY SYNCED", PALETTE["green_bg"], PALETTE["green_text"])
            messagebox.showinfo(
                "Offline Directory Synced",
                f"Saved {res['trains']:,} trains and {res['stations']:,} stations locally!\nAll future pickers & searches now use 0 API calls.",
            )

        self.app.run_task(train_service.sync_offline_directory, done, button=self.sync_btn)

    def search(self):
        kind = self.kind_seg.get().lower()
        q = self.query_entry.get().strip()

        def done(res):
            if "error" in res:
                messagebox.showerror("Search Error", res["error"])
                return
            self.table.load_rows(res["rows"])
            is_off = "OFFLINE" in res["source_badge"]
            self.app.update_sidebar_status(
                res["source_badge"],
                PALETTE["green_bg"] if is_off else PALETTE["amber_bg"],
                PALETTE["green_text"] if is_off else PALETTE["amber_text"],
            )

        if kind == "stations":
            local_city_hits = db_manager.search_stations_with_city(q, limit=100)
            if local_city_hits:
                db_manager.increment_stat("cache_hits")
                rows = [{"values": (c, n, city), "tag": "normal"} for c, n, city in local_city_hits]
                self.table.load_rows(rows)
                self.app.update_sidebar_status("OFFLINE (0 API CALLS)", PALETTE["green_bg"], PALETTE["green_text"])
                return

        self.app.run_task(lambda: train_service.lookup_trains_or_stations(kind, q), done, button=self.search_btn)

    def _on_dbl(self, row):
        code = row["values"][0]
        if code == "--":
            return
        if self.kind_seg.get() == "Trains":
            self.app.jump_to_live(code)
        else:
            self.app.jump_to_station(code)

    def _action(self, key):
        sel = self.table.get_selected_rows()
        if not sel:
            messagebox.showinfo("Select a Row", "Click a train or station in the list first.")
            return
        code, name, _ = sel[0]["values"]
        if key == "live":
            self.app.jump_to_live(code)
        elif key == "schedule":
            self.app.jump_to_schedule(code)
        elif key == "coaches":
            self.app.jump_to_coaches(code)
        elif key == "station":
            self.app.jump_to_station(code)
        elif key == "from":
            self.app.select_page("between")
            self.app.pages["between"].from_field.set_station(code, name)
        elif key == "to":
            self.app.select_page("between")
            self.app.pages["between"].to_field.set_station(code, name)


class SavedPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)
        ctk.CTkLabel(row, text="Saved Trains, History & API Cache", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")

        ctk.CTkButton(
            row, text="Clear API Cache", width=115, height=30, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=self._clear_cache,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            row, text="Clear History", width=102, height=30, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=self._clear_history,
        ).pack(side="right", padx=4)

        strips = ctk.CTkFrame(self, fg_color="transparent")
        strips.pack(fill="x", padx=14, pady=(0, 8))
        for i in range(3):
            strips.grid_columnconfigure(i, weight=1)
        self.st_saved_calls = StatStripItem(strips, "API Requests Saved by Cache")
        self.st_saved_calls.grid(row=0, column=0, padx=4, sticky="nsew")
        self.st_made = StatStripItem(strips, "API Requests Sent")
        self.st_made.grid(row=0, column=1, padx=4, sticky="nsew")
        self.st_cached_items = StatStripItem(strips, "Cached Responses Stored")
        self.st_cached_items.grid(row=0, column=2, padx=4, sticky="nsew")

        split = ctk.CTkFrame(self, fg_color="transparent")
        split.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        split.grid_columnconfigure(0, weight=1)
        split.grid_columnconfigure(1, weight=1)
        split.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(split, text="Favourite Trains", font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_primary"]).grid(row=0, column=0, sticky="w", pady=(0, 6))
        ctk.CTkLabel(split, text="Recent Searches (Double-click to re-open)", font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_primary"]).grid(row=0, column=1, sticky="w", padx=(10, 0), pady=(0, 6))

        self.fav_scroll = ctk.CTkScrollableFrame(split, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        self.fav_scroll.grid(row=1, column=0, sticky="nsew", padx=(0, 8))

        rec_cols = [
            ("type", "Type", 105, "center"),
            ("query", "Query", 205, "w"),
            ("when", "When", 115, "center"),
        ]
        self.recent_table = DataTable(split, rec_cols, on_double_click=self._on_recent_dbl)
        self.recent_table.grid(row=1, column=1, sticky="nsew", padx=(8, 0))

    def refresh(self):
        stats = db_manager.get_usage_stats()
        self.st_saved_calls.set(str(stats["cache_hits"]), subtext="Served locally from SQLite", color=PALETTE["green_text"])
        self.st_made.set(str(stats["api_calls_made"]), subtext="Total network calls sent")
        self.st_cached_items.set(str(db_manager.get_cache_entry_count()), subtext="Active cache entries")

        for child in self.fav_scroll.winfo_children():
            child.destroy()

        favs = db_manager.get_favourites()
        if not favs:
            _empty_placeholder(self.fav_scroll, "No favourite trains saved yet.")
        else:
            for t_no, t_name, added in favs:
                card = ctk.CTkFrame(self.fav_scroll, fg_color=PALETTE["bg_card"], border_color=PALETTE["border"], border_width=1, corner_radius=8)
                card.pack(fill="x", padx=6, pady=4)

                info = ctk.CTkFrame(card, fg_color="transparent")
                info.pack(side="left", padx=10, pady=8, fill="x", expand=True)
                ctk.CTkLabel(info, text=f"{t_no}  -  {t_name}", font=("Segoe UI", 12, "bold"), text_color=PALETTE["text_primary"]).pack(anchor="w")
                ctk.CTkLabel(info, text=f"Saved {added}", font=("Segoe UI", 10), text_color=PALETTE["text_muted"]).pack(anchor="w")

                btns = ctk.CTkFrame(card, fg_color="transparent")
                btns.pack(side="right", padx=8)
                ctk.CTkButton(
                    btns, text="Live", width=48, height=26, corner_radius=5,
                    fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"], text_color="#101214", font=("Segoe UI", 10, "bold"),
                    command=lambda n=t_no: self.app.jump_to_live(n),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    btns, text="Route", width=52, height=26, corner_radius=5,
                    fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                    command=lambda n=t_no: self.app.jump_to_schedule(n),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    btns, text="X", width=28, height=26, corner_radius=5,
                    fg_color=PALETTE["red_bg"], hover_color="#4B1D22", text_color=PALETTE["red_text"], font=("Segoe UI", 10, "bold"),
                    command=lambda n=t_no: self._remove_fav(n),
                ).pack(side="left", padx=(4, 0))

        recents = [{"values": r, "tag": "normal"} for r in db_manager.get_recent_searches()]
        self.recent_table.load_rows(recents)

    def _remove_fav(self, train_no):
        db_manager.remove_favourite(train_no)
        self.refresh()

    def _clear_history(self):
        db_manager.clear_recent_searches()
        self.refresh()

    def _clear_cache(self):
        db_manager.clear_cache()
        self.refresh()
        self.app.update_sidebar_status("CACHE CLEARED", PALETTE["bg_card"], PALETTE["text_secondary"])

    def _on_recent_dbl(self, row):
        s_type, query, _ = row["values"]
        if s_type == "Live Status":
            self.app.jump_to_live(query)
        elif s_type == "Schedule":
            self.app.jump_to_schedule(query)
        elif s_type == "Station Board":
            self.app.jump_to_station(query)
        elif s_type == "PNR":
            self.app.jump_to_pnr(query)
        elif s_type == "Route" and "->" in query:
            parts = [p.strip() for p in query.split("->")]
            if len(parts) == 2:
                self.app.select_page("between")
                self.app.pages["between"].set_route_and_search(parts[0], parts[1])
