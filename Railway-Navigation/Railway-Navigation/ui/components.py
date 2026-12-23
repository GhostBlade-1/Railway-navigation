import json
from tkinter import ttk
import customtkinter as ctk
from ui.theme import COACH_COLORS, PALETTE


def pill_colors_for_tag(tag):
    mapping = {
        "ontime": (PALETTE["green_bg"], PALETTE["green_text"]),
        "minor_delay": (PALETTE["amber_bg"], PALETTE["amber_text"]),
        "delayed": (PALETTE["red_bg"], PALETTE["red_text"]),
        "danger": (PALETTE["red_bg"], PALETTE["red_text"]),
        "warning": (PALETTE["amber_bg"], PALETTE["amber_text"]),
        "current": (PALETTE["amber_bg"], PALETTE["amber_text"]),
        "neutral": (PALETTE["bg_card_alt"], PALETTE["text_secondary"]),
    }
    return mapping.get(tag, mapping["neutral"])


class StatStripItem(ctk.CTkFrame):
    """Compact inline key-value block (not a bloated SaaS KPI card)."""

    def __init__(self, master, label, value="--", subtext="", **kwargs):
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=8,
            **kwargs,
        )
        ctk.CTkLabel(
            self, text=label, font=("Segoe UI", 10), text_color=PALETTE["text_muted"]
        ).pack(anchor="w", padx=12, pady=(7, 0))

        self.val_lbl = ctk.CTkLabel(
            self,
            text=value,
            font=("Segoe UI", 13, "bold"),
            text_color=PALETTE["text_primary"],
            wraplength=230,
            justify="left",
        )
        self.val_lbl.pack(anchor="w", padx=12, pady=(1, 1))

        self.sub_lbl = ctk.CTkLabel(
            self,
            text=subtext,
            font=("Segoe UI", 10),
            text_color=PALETTE["text_secondary"],
            wraplength=230,
            justify="left",
        )
        self.sub_lbl.pack(anchor="w", padx=12, pady=(0, 7))

    def set(self, value, subtext="", color=None):
        self.val_lbl.configure(text=value, text_color=color or PALETTE["text_primary"])
        self.sub_lbl.configure(text=subtext)


class RunningDaysStrip(ctk.CTkFrame):
    """Compact M T W T F S S day strip."""

    def __init__(self, master, active_days=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.cells = {}
        days = [("Mon", "M"), ("Tue", "T"), ("Wed", "W"), ("Thu", "T"), ("Fri", "F"), ("Sat", "S"), ("Sun", "S")]
        for day, letter in days:
            lbl = ctk.CTkLabel(
                self,
                text=letter,
                width=21,
                height=21,
                corner_radius=4,
                font=("Consolas", 10, "bold"),
                fg_color=PALETTE["bg_input"],
                text_color="#4B5563",
            )
            lbl.pack(side="left", padx=1)
            self.cells[day] = lbl
        self.set_days(active_days or [])

    def set_days(self, active_days):
        active = set(active_days or [])
        for day, lbl in self.cells.items():
            if day in active:
                lbl.configure(fg_color=PALETTE["amber_bg"], text_color=PALETTE["amber_text"])
            else:
                lbl.configure(fg_color=PALETTE["bg_input"], text_color="#4B5563")


class TrainResultCard(ctk.CTkFrame):
    """Clean railway timetable card for Between Stations results."""

    def __init__(
        self,
        master,
        card_data,
        is_fav=False,
        on_track_live=None,
        on_view_schedule=None,
        on_view_coaches=None,
        on_toggle_fav=None,
        on_compare_change=None,
        **kwargs,
    ):
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=10,
            **kwargs,
        )
        self.card_data = card_data
        self.compare_var = ctk.BooleanVar(value=False)
        self._on_toggle_fav = on_toggle_fav
        self._is_fav = is_fav

        # Top bar: Train Number + Name + Type | Running Days + Live Status
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            top,
            text=card_data["train_number"],
            font=("Consolas", 13, "bold"),
            fg_color=PALETTE["amber_bg"],
            text_color=PALETTE["amber_text"],
            corner_radius=5,
            padx=8,
            pady=2,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            top,
            text=card_data["train_name"],
            font=("Segoe UI", 15, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left", padx=(0, 8))

        if card_data["train_type"] and card_data["train_type"] != "--":
            ctk.CTkLabel(
                top,
                text=card_data["train_type"],
                font=("Segoe UI", 10),
                fg_color=PALETTE["bg_surface"],
                text_color=PALETTE["text_secondary"],
                corner_radius=4,
                padx=7,
                pady=2,
            ).pack(side="left")

        l_bg, l_fg = pill_colors_for_tag(card_data["live_tag"])
        ctk.CTkLabel(
            top,
            text=card_data["live_text"],
            font=("Segoe UI", 10, "bold"),
            fg_color=l_bg,
            text_color=l_fg,
            corner_radius=5,
            padx=8,
            pady=2,
        ).pack(side="right", padx=(8, 0))

        RunningDaysStrip(top, active_days=card_data["active_days"]).pack(side="right", padx=4)

        # Middle timeline strip
        mid = ctk.CTkFrame(self, fg_color=PALETTE["bg_card_alt"], corner_radius=8)
        mid.pack(fill="x", padx=14, pady=2)
        mid.grid_columnconfigure(0, weight=2)
        mid.grid_columnconfigure(1, weight=3)
        mid.grid_columnconfigure(2, weight=2)

        # Departure
        dep_f = ctk.CTkFrame(mid, fg_color="transparent")
        dep_f.grid(row=0, column=0, sticky="w", padx=12, pady=8)
        ctk.CTkLabel(dep_f, text=card_data["dep_time"], font=("Consolas", 20, "bold"), text_color=PALETTE["text_primary"]).pack(anchor="w")
        dep_sub = f"{card_data['from_name']} ({card_data['from_code']})"
        if card_data["from_platform"] != "--":
            dep_sub += f"  |  PF {card_data['from_platform']}"
        ctk.CTkLabel(dep_f, text=dep_sub, font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(anchor="w")

        # Middle span
        span_f = ctk.CTkFrame(mid, fg_color="transparent")
        span_f.grid(row=0, column=1, sticky="ew", padx=8, pady=8)
        parts = [card_data["duration_text"]]
        if card_data["distance_text"] != "--":
            parts.append(card_data["distance_text"])
        if card_data["halts_count"] is not None:
            parts.append(f"{card_data['halts_count']} halts")
        ctk.CTkLabel(span_f, text="  |  ".join(parts), font=("Segoe UI", 11, "bold"), text_color=PALETTE["amber_text"]).pack()
        ctk.CTkFrame(span_f, height=2, fg_color=PALETTE["border_strong"]).pack(fill="x", padx=24, pady=4)
        if card_data["classes"]:
            ctk.CTkLabel(
                span_f, text="  ".join(card_data["classes"]), font=("Consolas", 10), text_color=PALETTE["text_muted"]
            ).pack()

        # Arrival
        arr_f = ctk.CTkFrame(mid, fg_color="transparent")
        arr_f.grid(row=0, column=2, sticky="e", padx=12, pady=8)
        arr_txt = card_data["arr_time"] + (f" (+{card_data['day_offset']}d)" if card_data["day_offset"] > 0 else "")
        ctk.CTkLabel(arr_f, text=arr_txt, font=("Consolas", 20, "bold"), text_color=PALETTE["text_primary"]).pack(anchor="e")
        arr_sub = f"{card_data['to_name']} ({card_data['to_code']})"
        if card_data["to_platform"] != "--":
            arr_sub += f"  |  PF {card_data['to_platform']}"
        ctk.CTkLabel(arr_f, text=arr_sub, font=("Segoe UI", 11), text_color=PALETTE["text_secondary"]).pack(anchor="e")

        # Bottom actions
        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.pack(fill="x", padx=14, pady=(6, 10))

        ctk.CTkCheckBox(
            bot, text="Compare", variable=self.compare_var,
            font=("Segoe UI", 11), checkbox_width=16, checkbox_height=16,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            command=lambda: on_compare_change() if on_compare_change else None,
        ).pack(side="left")

        ctk.CTkButton(
            bot, text="Track Live", width=96, height=28, corner_radius=6,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 11, "bold"),
            command=lambda: on_track_live(card_data["train_number"]) if on_track_live else None,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            bot, text="Schedule", width=86, height=28, corner_radius=6,
            fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"],
            border_width=1, border_color=PALETTE["border_strong"], font=("Segoe UI", 11),
            command=lambda: on_view_schedule(card_data["train_number"]) if on_view_schedule else None,
        ).pack(side="right", padx=4)

        if on_view_coaches:
            ctk.CTkButton(
                bot, text="Coaches", width=80, height=28, corner_radius=6,
                fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"],
                border_width=1, border_color=PALETTE["border"], font=("Segoe UI", 11),
                command=lambda: on_view_coaches(card_data["train_number"], card_data["from_code"]),
            ).pack(side="right", padx=4)

        self.fav_btn = ctk.CTkButton(
            bot,
            text="Saved" if is_fav else "Save",
            width=66,
            height=28,
            corner_radius=6,
            fg_color=PALETTE["green_bg"] if is_fav else PALETTE["bg_surface"],
            hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["green_text"] if is_fav else PALETTE["text_secondary"],
            font=("Segoe UI", 11, "bold" if is_fav else "normal"),
            command=self._clicked_fav,
        )
        self.fav_btn.pack(side="right", padx=4)

    def _clicked_fav(self):
        if not self._on_toggle_fav:
            return
        self._is_fav = self._on_toggle_fav(self.card_data["train_number"], self.card_data["train_name"])
        self.fav_btn.configure(
            text="Saved" if self._is_fav else "Save",
            fg_color=PALETTE["green_bg"] if self._is_fav else PALETTE["bg_surface"],
            text_color=PALETTE["green_text"] if self._is_fav else PALETTE["text_secondary"],
        )


class LiveStopCard(ctk.CTkFrame):
    """Single station row on the Vertical Railway Track Timeline for Live Train Status."""

    def __init__(self, master, stop, on_station_click=None, **kwargs):
        is_current = stop["state"] == "current"
        is_passed = stop["state"] == "passed"
        super().__init__(
            master,
            fg_color=PALETTE["amber_bg"] if is_current else PALETTE["bg_card"],
            border_color=PALETTE["amber"] if is_current else PALETTE["border"],
            border_width=1,
            corner_radius=8,
            **kwargs,
        )
        self.grid_columnconfigure(1, weight=3)
        self.grid_columnconfigure(2, weight=2)
        self.grid_columnconfigure(3, weight=2)
        self.grid_columnconfigure(4, weight=1)

        # Left track dot + sequence
        dot_color = (
            PALETTE["amber"] if is_current
            else (PALETTE["green"] if is_passed else (PALETTE["red"] if stop["state"] == "cancelled" else PALETTE["text_muted"]))
        )
        left = ctk.CTkFrame(self, fg_color="transparent", width=48)
        left.grid(row=0, column=0, padx=(10, 4), pady=8, sticky="ns")
        ctk.CTkLabel(
            left, text="●", font=("Segoe UI", 16), text_color=dot_color
        ).pack()
        ctk.CTkLabel(
            left, text=f"#{stop['seq']}", font=("Consolas", 9), text_color=PALETTE["text_muted"]
        ).pack()

        # Station name & code
        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.grid(row=0, column=1, sticky="w", padx=6, pady=8)
        name_color = PALETTE["text_secondary"] if is_passed else PALETTE["text_primary"]
        ctk.CTkLabel(
            mid,
            text=f"{stop['station_name']}  ({stop['station_code']})",
            font=("Segoe UI", 13, "bold"),
            text_color=PALETTE["amber_text"] if is_current else name_color,
        ).pack(anchor="w")
        sub_parts = [p for p in [stop["distance"] if stop["distance"] != "--" else "", f"Day {stop['day']}" if stop["day"] else "", stop["status"]] if p]
        if stop["provenance"] == "observed":
            sub_parts.append("GPS observed")
        ctk.CTkLabel(mid, text="  |  ".join(sub_parts), font=("Segoe UI", 10), text_color=PALETTE["text_secondary"]).pack(anchor="w")

        # Arrival column
        arr_f = ctk.CTkFrame(self, fg_color="transparent")
        arr_f.grid(row=0, column=2, sticky="w", padx=6, pady=8)
        ctk.CTkLabel(arr_f, text=f"Arr: {stop['act_arr'] if stop['act_arr'] != '--' else stop['sch_arr']}", font=("Consolas", 12, "bold"), text_color=name_color).pack(anchor="w")
        if stop["act_arr"] != "--" and stop["sch_arr"] != "--" and stop["act_arr"] != stop["sch_arr"]:
            ctk.CTkLabel(arr_f, text=f"Sch: {stop['sch_arr']}", font=("Consolas", 10), text_color=PALETTE["text_muted"]).pack(anchor="w")

        # Departure column
        dep_f = ctk.CTkFrame(self, fg_color="transparent")
        dep_f.grid(row=0, column=3, sticky="w", padx=6, pady=8)
        ctk.CTkLabel(dep_f, text=f"Dep: {stop['act_dep'] if stop['act_dep'] != '--' else stop['sch_dep']}", font=("Consolas", 12, "bold"), text_color=name_color).pack(anchor="w")
        if stop["act_dep"] != "--" and stop["sch_dep"] != "--" and stop["act_dep"] != stop["sch_dep"]:
            ctk.CTkLabel(dep_f, text=f"Sch: {stop['sch_dep']}", font=("Consolas", 10), text_color=PALETTE["text_muted"]).pack(anchor="w")

        # Right badges: Delay + Platform
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=4, sticky="e", padx=12, pady=8)
        if stop["platform"] != "--":
            ctk.CTkLabel(
                right, text=f"PF {stop['platform']}", font=("Consolas", 11, "bold"),
                fg_color=PALETTE["bg_surface"], text_color=PALETTE["amber_text"],
                corner_radius=4, padx=7, pady=2,
            ).pack(side="right", padx=(6, 0))
        if stop["delay_text"] != "--":
            d_bg, d_fg = pill_colors_for_tag(stop["delay_tag"])
            ctk.CTkLabel(
                right, text=stop["delay_text"], font=("Segoe UI", 10, "bold"),
                fg_color=d_bg, text_color=d_fg, corner_radius=4, padx=7, pady=2,
            ).pack(side="right")

        if on_station_click and stop["station_code"] != "--":
            self.bind("<Double-1>", lambda _e: on_station_click(stop["station_code"]))


class ScheduleStopCard(ctk.CTkFrame):
    """Clean station row card for Train Schedule view."""

    def __init__(self, master, stop, on_station_board=None, on_coach_pos=None, **kwargs):
        highlight = stop["is_origin"] or stop["is_dest"]
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border_strong"] if highlight else PALETTE["border"],
            border_width=1,
            corner_radius=8,
            **kwargs,
        )
        self.grid_columnconfigure(1, weight=3)
        self.grid_columnconfigure(2, weight=2)
        self.grid_columnconfigure(3, weight=2)
        self.grid_columnconfigure(4, weight=1)

        ctk.CTkLabel(
            self, text=stop["seq"], width=36, font=("Consolas", 11, "bold"),
            text_color=PALETTE["amber_text"] if highlight else PALETTE["text_muted"],
        ).grid(row=0, column=0, padx=(10, 4), pady=8)

        st_box = ctk.CTkFrame(self, fg_color="transparent")
        st_box.grid(row=0, column=1, sticky="w", padx=4, pady=8)
        ctk.CTkLabel(
            st_box, text=f"{stop['station_name']}  ({stop['station_code']})",
            font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_primary"],
        ).pack(anchor="w")
        meta = [p for p in [f"Day {stop['day']}" if stop["day"] != "--" else "", stop["distance"] if stop["distance"] != "--" else "", f"Halt {stop['halt']}" if stop["halt"] != "--" else ""] if p]
        ctk.CTkLabel(st_box, text="  |  ".join(meta) or "Origin / Destination", font=("Segoe UI", 10), text_color=PALETTE["text_secondary"]).pack(anchor="w")

        ctk.CTkLabel(self, text=f"Arr  {stop['arr']}", font=("Consolas", 12, "bold"), text_color=PALETTE["text_primary"]).grid(row=0, column=2, sticky="w", padx=8)
        ctk.CTkLabel(self, text=f"Dep  {stop['dep']}", font=("Consolas", 12, "bold"), text_color=PALETTE["text_primary"]).grid(row=0, column=3, sticky="w", padx=8)

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=4, sticky="e", padx=10, pady=6)
        if stop["platform"] != "--":
            ctk.CTkLabel(
                right, text=f"PF {stop['platform']}", font=("Consolas", 11, "bold"),
                fg_color=PALETTE["amber_bg"], text_color=PALETTE["amber_text"],
                corner_radius=4, padx=7, pady=2,
            ).pack(side="right", padx=(6, 0))
        if on_station_board and stop["station_code"] != "--":
            ctk.CTkButton(
                right, text="Board", width=56, height=24, corner_radius=5,
                fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                command=lambda: on_station_board(stop["station_code"]),
            ).pack(side="right", padx=3)
        if on_coach_pos and stop["station_code"] != "--":
            ctk.CTkButton(
                right, text="Coaches", width=66, height=24, corner_radius=5,
                fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                command=lambda: on_coach_pos(stop["station_code"]),
            ).pack(side="right", padx=3)


class StationBoardCard(ctk.CTkFrame):
    """Authentic digital railway station departure-board card."""

    def __init__(self, master, item, on_track_live=None, on_schedule=None, **kwargs):
        is_here = item["tag"] == "current"
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["amber"] if is_here else PALETTE["border"],
            border_width=1,
            corner_radius=9,
            **kwargs,
        )
        self.grid_columnconfigure(1, weight=3)
        self.grid_columnconfigure(2, weight=2)
        self.grid_columnconfigure(3, weight=2)

        # Left: Train No + PF Block
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=0, column=0, padx=(12, 8), pady=10, sticky="w")
        ctk.CTkLabel(
            left, text=item["train_number"], font=("Consolas", 14, "bold"),
            fg_color=PALETTE["amber_bg"], text_color=PALETTE["amber_text"],
            corner_radius=5, padx=9, pady=4,
        ).pack()

        # Train Name + Route + Type
        info = ctk.CTkFrame(self, fg_color="transparent")
        info.grid(row=0, column=1, sticky="w", padx=6, pady=8)
        ctk.CTkLabel(info, text=item["train_name"], font=("Segoe UI", 14, "bold"), text_color=PALETTE["text_primary"]).pack(anchor="w")
        sub = [p for p in [item["train_type"] if item["train_type"] != "--" else "", item["route_note"]] if p]
        if sub:
            ctk.CTkLabel(info, text="  |  ".join(sub), font=("Segoe UI", 10), text_color=PALETTE["text_secondary"]).pack(anchor="w")

        # Timings block
        times = ctk.CTkFrame(self, fg_color=PALETTE["bg_card_alt"], corner_radius=6)
        times.grid(row=0, column=2, sticky="ew", padx=8, pady=8)
        ctk.CTkLabel(
            times,
            text=f"Arr {item['sch_arr']}   |   Dep {item['sch_dep']}",
            font=("Consolas", 12, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(padx=10, pady=(5, 1))
        exp_txt = f"Expected: {item['expected']}" if item["expected"] != "--" else item["status"]
        ctk.CTkLabel(times, text=exp_txt, font=("Consolas", 10), text_color=PALETTE["text_secondary"]).pack(padx=10, pady=(0, 5))

        # Right: PF badge + Delay/Status + Buttons
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=3, sticky="e", padx=12, pady=8)

        pf_lbl = f"PF {item['platform']}" if item["platform"] != "--" else "PF --"
        ctk.CTkLabel(
            right, text=pf_lbl, font=("Consolas", 12, "bold"),
            fg_color=PALETTE["bg_surface"], text_color=PALETTE["amber_text"],
            corner_radius=5, padx=8, pady=3,
        ).pack(side="left", padx=4)

        d_bg, d_fg = pill_colors_for_tag(item["delay_tag"])
        ctk.CTkLabel(
            right, text=item["delay_text"] if item["delay_text"] != "--" else item["status"],
            font=("Segoe UI", 10, "bold"), fg_color=d_bg, text_color=d_fg,
            corner_radius=5, padx=8, pady=3,
        ).pack(side="left", padx=4)

        if on_track_live and item["train_number"] != "--":
            ctk.CTkButton(
                right, text="Live", width=52, height=26, corner_radius=5,
                fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
                text_color="#101214", font=("Segoe UI", 10, "bold"),
                command=lambda: on_track_live(item["train_number"]),
            ).pack(side="left", padx=(6, 2))
        if on_schedule and item["train_number"] != "--":
            ctk.CTkButton(
                right, text="Route", width=56, height=26, corner_radius=5,
                fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                command=lambda: on_schedule(item["train_number"]),
            ).pack(side="left", padx=2)


class CoachRakeWidget(ctk.CTkScrollableFrame):
    """Horizontal visual Indian Railways coach rake diagram (LOCO -> SLR -> GS -> B1 -> A1...)."""

    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            orientation="horizontal",
            height=120,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=10,
            **kwargs,
        )

    def load_coaches(self, coaches):
        for child in self.winfo_children():
            child.destroy()
        if not coaches:
            ctk.CTkLabel(
                self, text="No coach composition data returned for this train.",
                font=("Segoe UI", 12), text_color=PALETTE["text_secondary"],
            ).pack(padx=20, pady=36)
            return

        for idx, ch in enumerate(coaches):
            bg, fg = COACH_COLORS.get(ch["type"], COACH_COLORS["OTHER"])
            car = ctk.CTkFrame(
                self,
                width=74,
                height=86,
                fg_color=bg,
                border_color=fg if ch["type"] == "LOCO" else PALETTE["border_strong"],
                border_width=1,
                corner_radius=7,
            )
            car.pack(side="left", padx=3, pady=12)
            car.pack_propagate(False)

            ctk.CTkLabel(car, text=f"#{ch['pos']}", font=("Consolas", 9), text_color=PALETTE["text_muted"]).pack(pady=(5, 0))
            ctk.CTkLabel(car, text=ch["code"], font=("Consolas", 13, "bold"), text_color=fg).pack(pady=1)
            sub = ch["class"] if ch["class"] != ch["code"] else ch["type"]
            if ch["seats"] != "--":
                sub = f"{sub} ({ch['seats']})"
            ctk.CTkLabel(car, text=sub, font=("Segoe UI", 9), text_color=PALETTE["text_secondary"]).pack(pady=(0, 5))

            if idx < len(coaches) - 1:
                ctk.CTkLabel(self, text="-", font=("Consolas", 12, "bold"), text_color=PALETTE["text_muted"]).pack(side="left")


class ExceptionCard(ctk.CTkFrame):
    """Card for cancelled, rescheduled, or diverted train alert."""

    def __init__(self, master, exc, on_track_live=None, **kwargs):
        bg_badge, fg_badge = pill_colors_for_tag(exc["severity"])
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["red"] if exc["severity"] == "danger" else PALETTE["border"],
            border_width=1,
            corner_radius=9,
            **kwargs,
        )
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            top, text=exc["train_number"], font=("Consolas", 13, "bold"),
            fg_color=PALETTE["amber_bg"], text_color=PALETTE["amber_text"],
            corner_radius=5, padx=8, pady=2,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkLabel(top, text=exc["train_name"], font=("Segoe UI", 14, "bold"), text_color=PALETTE["text_primary"]).pack(side="left")

        ctk.CTkLabel(
            top, text=exc["type_label"], font=("Segoe UI", 10, "bold"),
            fg_color=bg_badge, text_color=fg_badge, corner_radius=5, padx=8, pady=2,
        ).pack(side="right")

        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.pack(fill="x", padx=14, pady=(0, 10))
        ctk.CTkLabel(
            mid,
            text=f"Route: {exc['route']}   |   Date: {exc['start_date']}   |   {exc['detail']}",
            font=("Segoe UI", 11),
            text_color=PALETTE["text_secondary"],
            wraplength=760,
            justify="left",
        ).pack(side="left")

        if on_track_live and exc["train_number"] != "--":
            ctk.CTkButton(
                mid, text="Check Live", width=88, height=26, corner_radius=5,
                fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                command=lambda: on_track_live(exc["train_number"]),
            ).pack(side="right")


class JourneyCard(ctk.CTkFrame):
    """Multi-leg itinerary card for Journey Planner results."""

    def __init__(self, master, itin, on_track_live=None, on_schedule=None, **kwargs):
        super().__init__(
            master,
            fg_color=PALETTE["bg_card"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=10,
            **kwargs,
        )
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 6))

        is_direct = itin["transfers"] == 0
        ctk.CTkLabel(
            hdr,
            text=itin["kind"],
            font=("Segoe UI", 10, "bold"),
            fg_color=PALETTE["green_bg"] if is_direct else PALETTE["steel_bg"],
            text_color=PALETTE["green_text"] if is_direct else PALETTE["steel_text"],
            corner_radius=5,
            padx=8,
            pady=2,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            hdr,
            text=f"Total Journey: {itin['total_duration']}",
            font=("Segoe UI", 13, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        for idx, leg in enumerate(itin["legs"]):
            leg_box = ctk.CTkFrame(self, fg_color=PALETTE["bg_card_alt"], corner_radius=7)
            leg_box.pack(fill="x", padx=14, pady=3)

            ctk.CTkLabel(
                leg_box, text=leg["train_number"], font=("Consolas", 12, "bold"),
                fg_color=PALETTE["amber_bg"], text_color=PALETTE["amber_text"],
                corner_radius=4, padx=7, pady=2,
            ).pack(side="left", padx=(10, 8), pady=8)

            info_txt = f"{leg['train_name']}   |   {leg['from_label']} ({leg['dep']})  ->  {leg['to_label']} ({leg['arr']})   [{leg['duration']}]"
            ctk.CTkLabel(
                leg_box, text=info_txt, font=("Segoe UI", 11, "bold"),
                text_color=PALETTE["text_primary"], wraplength=660, justify="left",
            ).pack(side="left", padx=4, pady=8)

            if on_schedule and leg["train_number"] != "--":
                ctk.CTkButton(
                    leg_box, text="Schedule", width=72, height=24, corner_radius=5,
                    fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 10),
                    command=lambda n=leg["train_number"]: on_schedule(n),
                ).pack(side="right", padx=(4, 10))
            if on_track_live and leg["train_number"] != "--":
                ctk.CTkButton(
                    leg_box, text="Live", width=54, height=24, corner_radius=5,
                    fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
                    text_color="#101214", font=("Segoe UI", 10, "bold"),
                    command=lambda n=leg["train_number"]: on_track_live(n),
                ).pack(side="right", padx=2)

            if idx < len(itin["layovers"]):
                ctk.CTkLabel(
                    self,
                    text=f"Transfer: {itin['layovers'][idx]}",
                    font=("Segoe UI", 10, "bold"),
                    text_color=PALETTE["amber_text"],
                ).pack(anchor="w", padx=22, pady=2)

        ctk.CTkFrame(self, height=6, fg_color="transparent").pack()


class DataTable(ctk.CTkFrame):
    """Dark-charcoal sortable ttk.Treeview table."""

    def __init__(self, master, columns, on_double_click=None, selectmode="browse", **kwargs):
        super().__init__(
            master,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=10,
            **kwargs,
        )
        self.rows_meta = {}
        self._all_rows = []

        col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(
            self,
            columns=col_ids,
            show="headings",
            style="RailBoard.Treeview",
            selectmode=selectmode,
        )
        for col_id, heading, width, anchor in columns:
            self.tree.heading(col_id, text=heading, command=lambda c=col_id: self.sort_by_column(c, False))
            self.tree.column(col_id, width=width, minwidth=45, anchor=anchor)

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew", padx=(3, 0), pady=(3, 0))
        y_scroll.grid(row=0, column=1, sticky="ns", pady=(3, 0))
        x_scroll.grid(row=1, column=0, sticky="ew", padx=(3, 0))
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.tag_configure("alt", background="#1E232A")
        self.tree.tag_configure("current", background="#2B210B", foreground=PALETTE["amber_text"])
        self.tree.tag_configure("passed", foreground=PALETTE["text_muted"])
        self.tree.tag_configure("ontime", foreground=PALETTE["green_text"])
        self.tree.tag_configure("minor_delay", foreground=PALETTE["amber_text"])
        self.tree.tag_configure("delayed", foreground=PALETTE["red_text"])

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
        self.load_rows([r for r in self._all_rows if any(q in str(v).lower() for v in r["values"])], store_master=False)

    def get_selected_rows(self):
        return [self.rows_meta[iid] for iid in self.tree.selection() if iid in self.rows_meta]

    def _on_dbl(self, callback):
        sel = self.get_selected_rows()
        if sel:
            callback(sel[0])

    def sort_by_column(self, col_id, descending):
        items = [(self.tree.set(iid, col_id), iid) for iid in self.tree.get_children("")]

        def key_fn(pair):
            cleaned = pair[0].replace(" km", "").replace("+", "").replace(" min", "").replace("%", "").strip()
            try:
                return (0, float(cleaned))
            except ValueError:
                return (1, cleaned.lower())

        items.sort(key=key_fn, reverse=descending)
        for index, (_, iid) in enumerate(items):
            self.tree.move(iid, "", index)
        self.tree.heading(col_id, command=lambda: self.sort_by_column(col_id, not descending))


def show_raw_json_popup(parent, title, raw_data):
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.geometry("760x560")
    win.configure(fg_color=PALETTE["bg_root"])
    win.grab_set()
    box = ctk.CTkTextbox(win, font=("Consolas", 11), fg_color=PALETTE["bg_surface"], text_color=PALETTE["text_primary"])
    box.pack(fill="both", expand=True, padx=14, pady=14)
    box.insert("1.0", json.dumps(raw_data, indent=2, ensure_ascii=False))
    box.configure(state="disabled")
    ctk.CTkButton(win, text="Close", width=100, fg_color=PALETTE["amber"], text_color="#101214", command=win.destroy).pack(pady=(0, 12))


def show_text_popup(parent, title, text_content):
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.geometry("780x400")
    win.configure(fg_color=PALETTE["bg_root"])
    win.grab_set()
    box = ctk.CTkTextbox(win, font=("Consolas", 11), fg_color=PALETTE["bg_surface"], text_color=PALETTE["text_primary"])
    box.pack(fill="both", expand=True, padx=14, pady=14)
    box.insert("1.0", text_content)
    box.configure(state="disabled")
    ctk.CTkButton(win, text="Close", width=100, fg_color=PALETTE["amber"], text_color="#101214", command=win.destroy).pack(pady=(0, 12))
