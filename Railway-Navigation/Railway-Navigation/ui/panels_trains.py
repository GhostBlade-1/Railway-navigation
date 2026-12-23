from datetime import datetime, timedelta
from tkinter import messagebox
import customtkinter as ctk

from database import db_manager
from services import live_service, train_service
from ui.components import (
    CoachRakeWidget,
    DataTable,
    LiveStopCard,
    RunningDaysStrip,
    ScheduleStopCard,
    StatStripItem,
    TrainResultCard,
    pill_colors_for_tag,
    show_text_popup,
)
from ui.pickers import DatePickerField, StationPickerField, TrainPickerField
from ui.theme import PALETTE


def _empty_placeholder(container, message):
    for child in container.winfo_children():
        child.destroy()
    box = ctk.CTkFrame(
        container,
        fg_color=PALETTE["bg_surface"],
        border_color=PALETTE["border"],
        border_width=1,
        corner_radius=10,
    )
    box.pack(fill="x", padx=6, pady=20)
    ctk.CTkLabel(
        box,
        text=message,
        font=("Segoe UI", 12),
        text_color=PALETTE["text_secondary"],
        wraplength=680,
    ).pack(padx=20, pady=30)


class BetweenStationsPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.cards_data = []
        self.card_widgets = []
        self.raw_data = None
        self._build()

    def _build(self):
        box = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        box.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(box, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Trains Between Stations", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Between Stations JSON", self.raw_data),
        ).pack(side="right")

        r1 = ctk.CTkFrame(box, fg_color="transparent")
        r1.pack(fill="x", padx=14, pady=(0, 8))

        self.from_field = StationPickerField(
            r1,
            placeholder="From (City or Code)",
            width=235,
            height=36,
            title="Choose Origin Station",
            on_enter=lambda: self.search(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.from_field.pack(side="left")

        ctk.CTkButton(
            r1, text="Swap", width=48, height=36, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=self._swap,
        ).pack(side="left", padx=6)

        self.to_field = StationPickerField(
            r1,
            placeholder="To (City or Code)",
            width=235,
            height=36,
            title="Choose Destination Station",
            on_enter=lambda: self.search(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.to_field.pack(side="left")

        self.date_field = DatePickerField(
            r1,
            placeholder="Any day",
            width=155,
            height=36,
            allow_clear=True,
            on_enter=lambda: self.search(False),
        )
        self.date_field.pack(side="left", padx=(8, 6))

        self.search_btn = ctk.CTkButton(
            r1, text="Search", width=95, height=36, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.search(False),
        )
        self.search_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            r1, text="Refresh", width=70, height=36, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.search(True),
        ).pack(side="left", padx=3)

        r2 = ctk.CTkFrame(box, fg_color="transparent")
        r2.pack(fill="x", padx=14, pady=(0, 12))

        for lbl, off in [("Today", 0), ("Tomorrow", 1), ("All Days", None)]:
            ctk.CTkButton(
                r2, text=lbl, width=68, height=25, corner_radius=5,
                fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                command=lambda o=off: self._set_date(o),
            ).pack(side="left", padx=(0, 4))

        ctk.CTkLabel(r2, text="Type:", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(side="left", padx=(10, 4))
        self.type_menu = ctk.CTkOptionMenu(
            r2, values=list(train_service.TRAIN_TYPE_OPTIONS.keys()), width=128, height=26,
            fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"], font=("Segoe UI", 11),
        )
        self.type_menu.set("All Types")
        self.type_menu.pack(side="left", padx=(0, 12))

        self.city_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            r2, text="All city stations", variable=self.city_var,
            font=("Segoe UI", 11), checkbox_width=16, checkbox_height=16,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
        ).pack(side="left", padx=6)

        self.live_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            r2, text="Include live delay", variable=self.live_var,
            font=("Segoe UI", 11), checkbox_width=16, checkbox_height=16,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
        ).pack(side="left", padx=8)

        tb = ctk.CTkFrame(self, fg_color="transparent")
        tb.pack(fill="x", padx=18, pady=(2, 4))
        self.summary_lbl = ctk.CTkLabel(tb, text="Pick or enter origin & destination stations to find direct trains.", font=("Segoe UI", 12, "bold"), text_color=PALETTE["text_secondary"])
        self.summary_lbl.pack(side="left")

        self.compare_btn = ctk.CTkButton(
            tb, text="Compare (0)", width=110, height=28, corner_radius=6,
            fg_color=PALETTE["green_bg"], hover_color="#173A26", text_color=PALETTE["green_text"],
            font=("Segoe UI", 11, "bold"), command=self._compare,
        )
        self.compare_btn.pack(side="right", padx=(6, 0))

        self.sort_menu = ctk.CTkOptionMenu(
            tb, values=["Departure Time", "Fastest Duration", "Arrival Time", "Train Name"],
            width=140, height=28, fg_color=PALETTE["bg_surface"], button_color=PALETTE["border_strong"],
            font=("Segoe UI", 11), command=lambda _v: self._render(),
        )
        self.sort_menu.set("Departure Time")
        self.sort_menu.pack(side="right", padx=6)

        self.filter_entry = ctk.CTkEntry(
            tb, placeholder_text="Filter by train name/no...", width=180, height=28,
            fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.filter_entry.pack(side="right", padx=4)
        self.filter_entry.bind("<KeyRelease>", lambda _e: self._render())

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        _empty_placeholder(
            self.scroll,
            "Type a full city name (e.g. Mumbai, Delhi, Pune) to open the station selector window, or click Pick / Cal to choose directly.",
        )

    def _set_date(self, days_offset):
        if days_offset is None:
            self.date_field.clear()
        else:
            self.date_field.set((datetime.now() + timedelta(days=days_offset)).strftime("%Y-%m-%d"))

    def _swap(self):
        a, b = self.from_field.get(), self.to_field.get()
        self.from_field.set_raw(b)
        self.to_field.set_raw(a)

    def set_route_and_search(self, src, dst):
        self.from_field.set_station(src)
        self.to_field.set_station(dst)
        self.search(False)

    def search(self, force_refresh=False):
        src = self.from_field.resolve_or_pick(required=True)
        if not src:
            return
        dst = self.to_field.resolve_or_pick(required=True)
        if not dst:
            return

        date_v = self.date_field.get()
        t_type = self.type_menu.get()
        by_city = self.city_var.get()
        inc_live = self.live_var.get()

        _empty_placeholder(self.scroll, f"Searching trains from {src} to {dst}...")

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                _empty_placeholder(self.scroll, res["error"])
                return
            self.cards_data = res["cards"]
            self.raw_data = res["raw"]
            m = res["meta"]
            self.summary_lbl.configure(text=f"{m['from_label']}  ->  {m['to_label']}   |   {m['count']} trains ({res['date']})")
            self.app.update_sidebar_status(
                res["source_badge"],
                PALETTE["green_bg"] if "LIVE" in res["source_badge"] else PALETTE["amber_bg"],
                PALETTE["green_text"] if "LIVE" in res["source_badge"] else PALETTE["amber_text"],
            )
            self._render()

        self.app.run_task(
            lambda: train_service.search_trains_between(src, dst, date_v, t_type, by_city, inc_live, force_refresh),
            done,
            button=self.search_btn,
        )

    def _render(self):
        for child in self.scroll.winfo_children():
            child.destroy()
        self.card_widgets = []

        items = list(self.cards_data)
        q = self.filter_entry.get().strip().lower()
        if q:
            items = [c for c in items if q in c["train_number"].lower() or q in c["train_name"].lower() or q in c["train_type"].lower()]

        mode = self.sort_menu.get()
        if mode == "Departure Time":
            items.sort(key=lambda c: c["dep_sort"])
        elif mode == "Arrival Time":
            items.sort(key=lambda c: c["arr_sort"])
        elif mode == "Fastest Duration":
            items.sort(key=lambda c: c["duration_mins"] if c["duration_mins"] is not None else 99999)
        else:
            items.sort(key=lambda c: c["train_name"].lower())

        if not items:
            _empty_placeholder(self.scroll, "No trains match this route or filter.")
            self._update_compare()
            return

        for card_d in items:
            w = TrainResultCard(
                self.scroll,
                card_d,
                is_fav=db_manager.is_favourite(card_d["train_number"]),
                on_track_live=self.app.jump_to_live,
                on_view_schedule=self.app.jump_to_schedule,
                on_view_coaches=self.app.jump_to_coaches,
                on_toggle_fav=self.app.toggle_favourite,
                on_compare_change=self._update_compare,
            )
            w.pack(fill="x", padx=6, pady=5)
            self.card_widgets.append(w)
        self._update_compare()

    def _update_compare(self):
        cnt = sum(1 for w in self.card_widgets if w.compare_var.get())
        self.compare_btn.configure(text=f"Compare ({cnt})")

    def _compare(self):
        sel = [w.card_data for w in self.card_widgets if w.compare_var.get()]
        txt = train_service.build_comparison_text(sel)
        if len(sel) < 2:
            messagebox.showinfo("Compare Trains", txt)
            return
        show_text_popup(self.app, "Train Comparison", txt)


class LiveStatusPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.current_train_no = None
        self.current_train_name = None
        self.stops_data = []
        self.table_rows = []
        self.raw_data = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Live Train Running Status", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Live Train JSON", self.raw_data),
        ).pack(side="right")

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.train_field = TrainPickerField(
            ctr,
            placeholder="Train No or Name",
            width=230,
            height=35,
            on_enter=lambda: self.track(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.train_field.pack(side="left")

        self.date_field = DatePickerField(
            ctr,
            placeholder="Start date",
            width=150,
            height=35,
            allow_clear=True,
            on_enter=lambda: self.track(False),
        )
        self.date_field.pack(side="left", padx=6)

        self.track_btn = ctk.CTkButton(
            ctr, text="Track Live", width=98, height=35, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.track(False),
        )
        self.track_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            ctr, text="Force Refresh", width=98, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.track(True),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            ctr, text="Save", width=58, height=35, corner_radius=7,
            fg_color=PALETTE["green_bg"], hover_color="#173A26", text_color=PALETTE["green_text"],
            font=("Segoe UI", 11, "bold"), command=self._save_fav,
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            ctr, text="Schedule", width=76, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.app.jump_to_schedule(self.train_field.get_number()),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            ctr, text="Coaches / Delay", width=108, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.app.jump_to_coaches(self.train_field.get_number()),
        ).pack(side="left", padx=3)

        banner = ctk.CTkFrame(self, fg_color=PALETTE["bg_card"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        banner.pack(fill="x", padx=18, pady=(0, 6))

        b_top = ctk.CTkFrame(banner, fg_color="transparent")
        b_top.pack(fill="x", padx=14, pady=(10, 2))
        self.title_lbl = ctk.CTkLabel(b_top, text="Enter a train number or name to check live position", font=("Segoe UI", 16, "bold"), text_color=PALETTE["text_primary"])
        self.title_lbl.pack(side="left")
        self.delay_pill = ctk.CTkLabel(b_top, text="--", font=("Segoe UI", 11, "bold"), fg_color=PALETTE["bg_surface"], text_color=PALETTE["text_secondary"], corner_radius=5, padx=10, pady=3)
        self.delay_pill.pack(side="right")

        self.sub_lbl = ctk.CTkLabel(banner, text="--", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"], anchor="w")
        self.sub_lbl.pack(fill="x", padx=14, pady=(0, 6))

        p_row = ctk.CTkFrame(banner, fg_color="transparent")
        p_row.pack(fill="x", padx=14, pady=(0, 10))
        self.prog_bar = ctk.CTkProgressBar(p_row, height=6, progress_color=PALETTE["amber"], fg_color=PALETTE["bg_input"])
        self.prog_bar.set(0)
        self.prog_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.prog_lbl = ctk.CTkLabel(p_row, text="0 / 0 stops", font=("Consolas", 10), text_color=PALETTE["text_secondary"])
        self.prog_lbl.pack(side="right")

        self.alert_frame = ctk.CTkFrame(self, fg_color=PALETTE["red_bg"], border_color=PALETTE["red"], border_width=1, corner_radius=8)
        self.alert_lbl = ctk.CTkLabel(self.alert_frame, text="", font=("Segoe UI", 11, "bold"), text_color=PALETTE["red_text"], anchor="w", wraplength=880)
        self.alert_lbl.pack(fill="x", padx=12, pady=6)

        strips = ctk.CTkFrame(self, fg_color="transparent")
        strips.pack(fill="x", padx=14, pady=(0, 6))
        for i in range(4):
            strips.grid_columnconfigure(i, weight=1)
        self.st_loc = StatStripItem(strips, "Current Location")
        self.st_loc.grid(row=0, column=0, padx=4, sticky="nsew")
        self.st_next = StatStripItem(strips, "Next Halt & ETA")
        self.st_next.grid(row=0, column=1, padx=4, sticky="nsew")
        self.st_pf = StatStripItem(strips, "Platform & Status")
        self.st_pf.grid(row=0, column=2, padx=4, sticky="nsew")
        self.st_upd = StatStripItem(strips, "Last Updated")
        self.st_upd.grid(row=0, column=3, padx=4, sticky="nsew")

        vbar = ctk.CTkFrame(self, fg_color="transparent")
        vbar.pack(fill="x", padx=18, pady=(0, 4))
        self.view_mode = ctk.CTkSegmentedButton(
            vbar, values=["Track Timeline", "Compact Table"], height=28,
            selected_color=PALETTE["amber"], selected_hover_color=PALETTE["amber_hover"],
            unselected_color=PALETTE["bg_surface"], text_color=PALETTE["text_primary"],
            command=lambda _v: self._render_stops(),
        )
        self.view_mode.set("Track Timeline")
        self.view_mode.pack(side="left")

        self.filter_entry = ctk.CTkEntry(
            vbar, placeholder_text="Filter stops...", width=200, height=28,
            fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.filter_entry.pack(side="right")
        self.filter_entry.bind("<KeyRelease>", lambda _e: self._render_stops())

        self.content_holder = ctk.CTkFrame(self, fg_color="transparent")
        self.content_holder.pack(fill="both", expand=True, padx=18, pady=(0, 14))

        self.timeline_scroll = ctk.CTkScrollableFrame(self.content_holder, fg_color="transparent")
        live_cols = [
            ("seq", "#", 42, "center"),
            ("station", "Station", 185, "w"),
            ("code", "Code", 62, "center"),
            ("sch_arr", "Sch Arr", 68, "center"),
            ("act_arr", "Act/Est Arr", 78, "center"),
            ("sch_dep", "Sch Dep", 68, "center"),
            ("act_dep", "Act/Est Dep", 78, "center"),
            ("delay", "Delay", 76, "center"),
            ("pf", "PF", 45, "center"),
            ("dist", "Dist", 70, "center"),
            ("status", "Status", 118, "center"),
        ]
        self.table = DataTable(self.content_holder, live_cols)
        self.timeline_scroll.pack(fill="both", expand=True)
        _empty_placeholder(self.timeline_scroll, "Enter a train number (e.g. 12951) or type a train name like 'Rajdhani' to pick from the chooser.")

    def load_train(self, train_no):
        self.train_field.set_train(train_no)
        self.track(False)

    def track(self, force_refresh=False):
        t_no = self.train_field.resolve_or_pick()
        if not t_no:
            return
        d_val = self.date_field.get()

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                messagebox.showerror("Live Status Error", res["error"])
                return
            s = res["summary"]
            self.current_train_no = s["train_number"]
            self.current_train_name = s["train_name"]
            self.stops_data = res["stops"]
            self.table_rows = res["rows"]
            self.raw_data = res["raw"]

            if s["train_name"] and s["train_name"] != "Not available":
                self.train_field.set_train(s["train_number"], s["train_name"])

            title = f"{s['train_number']}  -  {s['train_name']}"
            if s["train_type"]:
                title += f"  ({s['train_type']})"
            self.title_lbl.configure(text=title)

            sub_bits = [p for p in [s["route_span"], f"Start: {s['start_date']}" if s["start_date"] else ""] if p]
            self.sub_lbl.configure(text="   |   ".join(sub_bits) or s["status"])

            d_bg, d_fg = pill_colors_for_tag(s["delay_tag"])
            self.delay_pill.configure(text=s["delay_text"], fg_color=d_bg, text_color=d_fg)
            self.prog_bar.set(s["progress_ratio"])
            self.prog_lbl.configure(text=f"{s['passed_stops']} / {s['total_stops']} stops")

            if s["alerts"]:
                self.alert_lbl.configure(text="ALERT:  " + "   |   ".join(s["alerts"]))
                self.alert_frame.pack(fill="x", padx=18, pady=(0, 6), before=self.content_holder)
            else:
                self.alert_frame.pack_forget()

            spd_sub = "  |  ".join(p for p in [f"Speed: {s['speed']}" if s["speed"] else "", f"Heading: {s['bearing']}" if s["bearing"] else ""] if p)
            self.st_loc.set(s["location"], subtext=spd_sub)
            self.st_next.set(s["next_halt"])
            self.st_pf.set(f"PF {s['platform']}" if s["platform"] != "Not available" else "Not available", subtext=s["status"])
            self.st_upd.set(s["updated_at"], subtext=f"Source: {s['tracking_mode']}" if s["tracking_mode"] else "")

            self.app.update_sidebar_status(
                res["source_badge"],
                PALETTE["green_bg"] if "LIVE" in res["source_badge"] else PALETTE["amber_bg"],
                PALETTE["green_text"] if "LIVE" in res["source_badge"] else PALETTE["amber_text"],
            )
            self._render_stops()

        self.app.run_task(
            lambda: live_service.locate_train_live(t_no, d_val, authoritative=force_refresh, force_refresh=force_refresh),
            done,
            button=self.track_btn,
        )

    def _render_stops(self):
        q = self.filter_entry.get().strip().lower()
        if self.view_mode.get() == "Compact Table":
            self.timeline_scroll.pack_forget()
            self.table.pack(fill="both", expand=True)
            self.table.load_rows(self.table_rows)
            if q:
                self.table.filter_rows(q)
            return

        self.table.pack_forget()
        self.timeline_scroll.pack(fill="both", expand=True)
        for child in self.timeline_scroll.winfo_children():
            child.destroy()

        stops = [
            s for s in self.stops_data
            if not q or q in s["station_name"].lower() or q in s["station_code"].lower()
        ]
        if not stops:
            _empty_placeholder(self.timeline_scroll, "No route stops returned for this train.")
            return

        for st in stops:
            card = LiveStopCard(self.timeline_scroll, st, on_station_click=self.app.jump_to_station)
            card.pack(fill="x", padx=4, pady=3)

    def _save_fav(self):
        t_no = self.train_field.get_number()
        if not t_no:
            return
        name = self.current_train_name if self.current_train_no == t_no else f"Train {t_no}"
        db_manager.add_favourite(t_no, name)
        messagebox.showinfo("Saved", f"{t_no} ({name}) added to Favourites.")


class SchedulePanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.train_no = None
        self.stops_data = []
        self.table_rows = []
        self.export_rows = []
        self.raw_data = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Train Schedule & Route", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="Raw JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Schedule JSON", self.raw_data),
        ).pack(side="right")

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.train_field = TrainPickerField(
            ctr,
            placeholder="Train No or Name",
            width=230,
            height=35,
            on_enter=lambda: self.fetch(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.train_field.pack(side="left")

        self.halts_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            ctr, text="Halts only", variable=self.halts_var,
            font=("Segoe UI", 11), checkbox_width=16, checkbox_height=16,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
        ).pack(side="left", padx=10)

        self.fetch_btn = ctk.CTkButton(
            ctr, text="Get Schedule", width=110, height=35, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.fetch(False),
        )
        self.fetch_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            ctr, text="Refresh", width=76, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.fetch(True),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            ctr, text="Export CSV", width=92, height=35, corner_radius=7,
            fg_color=PALETTE["green_bg"], hover_color="#173A26", text_color=PALETTE["green_text"],
            font=("Segoe UI", 11, "bold"), command=self._export_csv,
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            ctr, text="Track Live", width=85, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.app.jump_to_live(self.train_field.get_number() or self.train_no or ""),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            ctr, text="Coaches", width=76, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self.app.jump_to_coaches(self.train_field.get_number() or self.train_no or ""),
        ).pack(side="left", padx=3)

        hcard = ctk.CTkFrame(self, fg_color=PALETTE["bg_card"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        hcard.pack(fill="x", padx=18, pady=(0, 6))
        ht = ctk.CTkFrame(hcard, fg_color="transparent")
        ht.pack(fill="x", padx=14, pady=(10, 4))
        self.title_lbl = ctk.CTkLabel(ht, text="Enter a train number or name to view its timetable", font=("Segoe UI", 15, "bold"), text_color=PALETTE["text_primary"])
        self.title_lbl.pack(side="left")
        self.days_strip = RunningDaysStrip(ht)
        self.days_strip.pack(side="right")
        self.meta_lbl = ctk.CTkLabel(hcard, text="--", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"], anchor="w")
        self.meta_lbl.pack(fill="x", padx=14, pady=(0, 10))

        vbar = ctk.CTkFrame(self, fg_color="transparent")
        vbar.pack(fill="x", padx=18, pady=(0, 4))
        self.view_mode = ctk.CTkSegmentedButton(
            vbar, values=["Station Cards", "Timetable Grid"], height=28,
            selected_color=PALETTE["amber"], selected_hover_color=PALETTE["amber_hover"],
            unselected_color=PALETTE["bg_surface"], text_color=PALETTE["text_primary"],
            command=lambda _v: self._render(),
        )
        self.view_mode.set("Station Cards")
        self.view_mode.pack(side="left")

        self.filter_entry = ctk.CTkEntry(
            vbar, placeholder_text="Filter stops by station/code...", width=215, height=28,
            fg_color=PALETTE["bg_input"], border_color=PALETTE["border"],
        )
        self.filter_entry.pack(side="right")
        self.filter_entry.bind("<KeyRelease>", lambda _e: self._render())

        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        self.cards_scroll = ctk.CTkScrollableFrame(self.holder, fg_color="transparent")
        sched_cols = [
            ("seq", "#", 45, "center"),
            ("station", "Station Name", 230, "w"),
            ("code", "Code", 70, "center"),
            ("arr", "Arrival", 80, "center"),
            ("dep", "Departure", 80, "center"),
            ("halt", "Halt", 65, "center"),
            ("day", "Day", 50, "center"),
            ("dist", "Distance", 88, "center"),
            ("pf", "Platform", 70, "center"),
        ]
        self.table = DataTable(self.holder, sched_cols)
        self.cards_scroll.pack(fill="both", expand=True)
        _empty_placeholder(self.cards_scroll, "Schedules are cached locally for 7 days to save your API quota.")

    def load_train(self, train_no):
        self.train_field.set_train(train_no)
        self.fetch(False)

    def fetch(self, force_refresh=False):
        t_no = self.train_field.resolve_or_pick()
        if not t_no:
            return
        halts_only = self.halts_var.get()

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                messagebox.showerror("Schedule Error", res["error"])
                return
            s = res["summary"]
            self.train_no = s["train_number"]
            self.stops_data = res["stops"]
            self.table_rows = res["rows"]
            self.export_rows = res["export_rows"]
            self.raw_data = res["raw"]

            if s["train_name"] and s["train_name"] != "Not available":
                self.train_field.set_train(s["train_number"], s["train_name"])

            self.title_lbl.configure(text=f"{s['train_number']}  -  {s['train_name']}")
            self.days_strip.set_days(s["active_days"])
            bits = [s["route_text"], f"Type: {s['train_type']}", f"Duration: {s['duration']}", f"Distance: {s['distance']}", f"Stops: {s['total_stops']}"]
            if s["zone"]:
                bits.append(f"Zone: {s['zone']}")
            if s["avg_speed"]:
                bits.append(f"Avg: {s['avg_speed']}")
            if s["classes"]:
                bits.append("Classes: " + ", ".join(s["classes"]))
            self.meta_lbl.configure(text="   |   ".join(bits))

            self.app.update_sidebar_status(res["source_badge"], PALETTE["amber_bg"], PALETTE["amber_text"])
            self._render()

        self.app.run_task(
            lambda: train_service.get_train_schedule(t_no, halts_only=halts_only, force_refresh=force_refresh),
            done,
            button=self.fetch_btn,
        )

    def _render(self):
        q = self.filter_entry.get().strip().lower()
        if self.view_mode.get() == "Timetable Grid":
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

        stops = [s for s in self.stops_data if not q or q in s["station_name"].lower() or q in s["station_code"].lower()]
        if not stops:
            _empty_placeholder(self.cards_scroll, "No stops match your filter.")
            return

        last_day = None
        for st in stops:
            if st["day"] != "--" and st["day"] != last_day:
                last_day = st["day"]
                ctk.CTkLabel(
                    self.cards_scroll, text=f"DAY {last_day}", font=("Consolas", 10, "bold"),
                    text_color=PALETTE["amber_text"], anchor="w",
                ).pack(fill="x", padx=8, pady=(8, 2))
            card = ScheduleStopCard(
                self.cards_scroll,
                st,
                on_station_board=self.app.jump_to_station,
                on_coach_pos=lambda code: self.app.jump_to_coaches(self.train_no, code),
            )
            card.pack(fill="x", padx=4, pady=3)

    def _export_csv(self):
        if not self.train_no or not self.export_rows:
            messagebox.showwarning("No Schedule", "Load a schedule first.")
            return
        path, err = train_service.export_schedule_csv(self.train_no, self.export_rows)
        if err:
            messagebox.showerror("Export Failed", err)
        else:
            messagebox.showinfo("CSV Exported", f"Saved to:\n{path}")


class CoachesDelayPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.raw_coaches = None
        self.raw_delay = None
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        top.pack(fill="x", padx=18, pady=(16, 8))

        hdr = ctk.CTkFrame(top, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkLabel(hdr, text="Coach Layout, Platform Position & Punctuality Report", font=("Segoe UI", 17, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")

        ctk.CTkButton(
            hdr, text="Delay JSON", width=80, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Delay Report JSON", self.raw_delay),
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            hdr, text="Coach JSON", width=82, height=26, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], text_color=PALETTE["text_secondary"], font=("Segoe UI", 10),
            command=lambda: self.app.open_raw_json("Coach Layout JSON", self.raw_coaches),
        ).pack(side="right")

        ctr = ctk.CTkFrame(top, fg_color="transparent")
        ctr.pack(fill="x", padx=14, pady=(0, 12))

        self.train_field = TrainPickerField(
            ctr,
            placeholder="Train No or Name",
            width=220,
            height=35,
            on_enter=lambda: self.load_coaches(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.train_field.pack(side="left")

        self.station_field = StationPickerField(
            ctr,
            placeholder="Station (optional)",
            width=215,
            height=35,
            title="Choose Boarding Station",
            allow_clear=True,
            on_enter=lambda: self.load_coaches(False),
            on_quota_update=self.app.update_sidebar_status,
        )
        self.station_field.pack(side="left", padx=6)

        self.coach_btn = ctk.CTkButton(
            ctr, text="Load Coach Layout", width=136, height=35, corner_radius=7,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=lambda: self.load_coaches(False),
        )
        self.coach_btn.pack(side="left", padx=4)

        self.delay_btn = ctk.CTkButton(
            ctr, text="Load Delay Report", width=134, height=35, corner_radius=7,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            border_width=1, border_color=PALETTE["border_strong"], font=("Segoe UI", 12, "bold"),
            command=lambda: self.load_delay(False),
        )
        self.delay_btn.pack(side="left", padx=4)

        c_box = ctk.CTkFrame(self, fg_color=PALETTE["bg_card"], border_color=PALETTE["border"], border_width=1, corner_radius=10)
        c_box.pack(fill="x", padx=18, pady=(0, 10))

        self.coach_title = ctk.CTkLabel(c_box, text="Coach Composition (Visual Rake Sequence)", font=("Segoe UI", 14, "bold"), text_color=PALETTE["text_primary"], anchor="w")
        self.coach_title.pack(fill="x", padx=14, pady=(10, 2))
        self.coach_meta = ctk.CTkLabel(c_box, text="Pick or enter a train above (and optionally a station for platform alignment & reversals).", font=("Segoe UI", 11), text_color=PALETTE["text_secondary"], anchor="w")
        self.coach_meta.pack(fill="x", padx=14, pady=(0, 8))

        self.rake_widget = CoachRakeWidget(c_box)
        self.rake_widget.pack(fill="x", padx=14, pady=(0, 12))

        d_hdr = ctk.CTkFrame(self, fg_color="transparent")
        d_hdr.pack(fill="x", padx=18, pady=(2, 4))
        self.delay_title = ctk.CTkLabel(d_hdr, text="Historical Delay & Punctuality Report", font=("Segoe UI", 14, "bold"), text_color=PALETTE["text_primary"])
        self.delay_title.pack(side="left")

        d_strips = ctk.CTkFrame(self, fg_color="transparent")
        d_strips.pack(fill="x", padx=14, pady=(0, 6))
        for i in range(4):
            d_strips.grid_columnconfigure(i, weight=1)
        self.d_avg = StatStripItem(d_strips, "Average Delay")
        self.d_avg.grid(row=0, column=0, padx=4, sticky="nsew")
        self.d_ot = StatStripItem(d_strips, "On-Time Rate")
        self.d_ot.grid(row=0, column=1, padx=4, sticky="nsew")
        self.d_runs = StatStripItem(d_strips, "Runs Analyzed")
        self.d_runs.grid(row=0, column=2, padx=4, sticky="nsew")
        self.d_grade = StatStripItem(d_strips, "Punctuality Rating")
        self.d_grade.grid(row=0, column=3, padx=4, sticky="nsew")

        delay_cols = [
            ("code", "Code", 75, "center"),
            ("station", "Station Name", 260, "w"),
            ("avg", "Avg Delay", 110, "center"),
            ("max", "Max / P90 Delay", 120, "center"),
            ("ot", "On-Time %", 100, "center"),
            ("runs", "Samples", 80, "center"),
        ]
        self.delay_table = DataTable(self, delay_cols)
        self.delay_table.pack(fill="both", expand=True, padx=18, pady=(0, 14))

    def load_for_train(self, train_no, station_code=""):
        self.train_field.set_train(train_no)
        if station_code:
            self.station_field.set_station(station_code)
        else:
            self.station_field.clear()
        self.load_coaches(False)

    def load_coaches(self, force_refresh=False):
        t_no = self.train_field.resolve_or_pick()
        if not t_no:
            return
        st = self.station_field.resolve_or_pick(required=False)
        if st is None:
            return

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                messagebox.showerror("Coach Layout Error", res["error"])
                return
            d = res["data"]
            self.raw_coaches = res["raw"]
            st_suffix = f"  at {d['station_code']}" if d["station_code"] else ""
            self.coach_title.configure(text=f"{d['train_number']} - {d['train_name']}{st_suffix}   ({d['total_coaches']} coaches)")

            meta_bits = [d["class_summary"]]
            if d["platform"] != "--":
                meta_bits.append(f"Platform: {d['platform']}")
            if d["rake_type"]:
                meta_bits.append(f"Rake: {d['rake_type']}")
            if d["orientation"]:
                meta_bits.append(f"Orientation: {d['orientation']}")
            if d["reversals"]:
                meta_bits.append("Reversals: " + ", ".join(d["reversals"]))
            self.coach_meta.configure(text="   |   ".join(b for b in meta_bits if b and b != "--"))

            self.rake_widget.load_coaches(d["coaches"])
            self.app.update_sidebar_status(res["source_badge"], PALETTE["amber_bg"], PALETTE["amber_text"])

        self.app.run_task(
            lambda: train_service.get_coach_composition(t_no, st, force_refresh=force_refresh),
            done,
            button=self.coach_btn,
        )

    def load_delay(self, force_refresh=False):
        t_no = self.train_field.resolve_or_pick()
        if not t_no:
            return

        def done(res):
            if "error" in res:
                self.app.update_sidebar_status("ERROR", PALETTE["red_bg"], PALETTE["red_text"])
                messagebox.showerror("Delay Report Error", res["error"])
                return
            d = res["data"]
            self.raw_delay = res["raw"]
            self.delay_title.configure(text=f"Punctuality Report: {d['train_number']} - {d['train_name']}")
            _, fg_col = pill_colors_for_tag(d["avg_delay_tag"])
            self.d_avg.set(d["avg_delay_text"], color=fg_col)
            self.d_ot.set(d["on_time_pct"], color=PALETTE["green_text"])
            self.d_runs.set(d["sample_runs"])
            self.d_grade.set(d["rating"])
            self.delay_table.load_rows(d["rows"])
            self.app.update_sidebar_status(res["source_badge"], PALETTE["amber_bg"], PALETTE["amber_text"])

        self.app.run_task(
            lambda: train_service.get_delay_report(t_no, force_refresh=force_refresh),
            done,
            button=self.delay_btn,
        )
