"""
Interactive dark-mode input pickers for Railway Schedule & Journey Assistant:
  - DatePickerField & CalendarDialog  (visual month calendar popup)
  - StationPickerField & StationPickerDialog  (searchable Station Code + City popup)
  - TrainPickerField & TrainPickerDialog  (searchable Train Number + Name popup)
  - TimePickerField & TimePickerDialog  (visual 24-hour HH:MM time selector)
  - PnrInputField  (auto-sanitized 10-digit PNR input with live digit counter)
"""

import calendar
import re
import threading
from datetime import datetime, timedelta
import customtkinter as ctk

from database import db_manager
from services import train_service
from ui.components import DataTable
from ui.theme import PALETTE
from utils import validators


def _center_popup(win, parent, width, height):
    win.update_idletasks()
    try:
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = max(20, px + (pw - width) // 2)
        y = max(20, py + (ph - height) // 2)
        win.geometry(f"{width}x{height}+{x}+{y}")
    except Exception:
        win.geometry(f"{width}x{height}")


# =============================================================================
# 1. CALENDAR POPUP & DATE PICKER FIELD
# =============================================================================
class CalendarDialog(ctk.CTkToplevel):
    """Dark-charcoal interactive calendar window for selecting a YYYY-MM-DD date."""

    def __init__(self, parent, initial_date="", allow_clear=True, title="Select Date"):
        super().__init__(parent)
        self.title(title)
        self.configure(fg_color=PALETTE["bg_root"])
        self.resizable(False, False)

        self.result = None
        self.confirmed = False

        today = datetime.now().date()
        self.today = today
        self.selected_date = None

        norm_date, err = validators.validate_optional_date(initial_date)
        if norm_date and not err:
            try:
                self.selected_date = datetime.strptime(norm_date, "%Y-%m-%d").date()
            except ValueError:
                pass

        ref = self.selected_date or today
        self.view_year = ref.year
        self.view_month = ref.month
        self.allow_clear = allow_clear

        self._build_ui()
        self._render_calendar()
        _center_popup(self, parent.winfo_toplevel(), 336, 368)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.focus_force()

    def _build_ui(self):
        nav = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=8,
        )
        nav.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkButton(
            nav, text="<<", width=32, height=28, corner_radius=5,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            font=("Consolas", 11, "bold"), command=lambda: self._shift_year(-1),
        ).pack(side="left", padx=(8, 2), pady=6)

        ctk.CTkButton(
            nav, text="<", width=30, height=28, corner_radius=5,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            font=("Consolas", 12, "bold"), command=lambda: self._shift_month(-1),
        ).pack(side="left", padx=2, pady=6)

        self.month_lbl = ctk.CTkLabel(
            nav, text="", font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_primary"]
        )
        self.month_lbl.pack(side="left", expand=True)

        ctk.CTkButton(
            nav, text=">", width=30, height=28, corner_radius=5,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            font=("Consolas", 12, "bold"), command=lambda: self._shift_month(1),
        ).pack(side="right", padx=2, pady=6)

        ctk.CTkButton(
            nav, text=">>", width=32, height=28, corner_radius=5,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            font=("Consolas", 11, "bold"), command=lambda: self._shift_year(1),
        ).pack(side="right", padx=(2, 8), pady=6)

        wk = ctk.CTkFrame(self, fg_color="transparent")
        wk.pack(fill="x", padx=14, pady=(0, 4))
        for idx, day_name in enumerate(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]):
            wk.grid_columnconfigure(idx, weight=1)
            ctk.CTkLabel(
                wk,
                text=day_name,
                font=("Consolas", 10, "bold"),
                text_color=PALETTE["amber_text"] if idx >= 5 else PALETTE["text_muted"],
            ).grid(row=0, column=idx, sticky="ew")

        self.grid_frame = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=8,
        )
        self.grid_frame.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        for c in range(7):
            self.grid_frame.grid_columnconfigure(c, weight=1)
        for r in range(6):
            self.grid_frame.grid_rowconfigure(r, weight=1)

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkButton(
            foot, text="Today", width=66, height=28, corner_radius=6,
            fg_color=PALETTE["amber_bg"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["amber_text"], font=("Segoe UI", 11, "bold"),
            command=lambda: self._pick(self.today),
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            foot, text="Tomorrow", width=78, height=28, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            font=("Segoe UI", 11),
            command=lambda: self._pick(self.today + timedelta(days=1)),
        ).pack(side="left", padx=4)

        if self.allow_clear:
            ctk.CTkButton(
                foot, text="Clear", width=60, height=28, corner_radius=6,
                fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
                text_color=PALETTE["text_secondary"], font=("Segoe UI", 11),
                command=self._clear,
            ).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            foot, text="Cancel", width=64, height=28, corner_radius=6,
            fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 11),
            command=self.destroy,
        ).pack(side="right")

    def _shift_month(self, delta):
        m = self.view_month + delta
        if m < 1:
            self.view_month = 12
            self.view_year -= 1
        elif m > 12:
            self.view_month = 1
            self.view_year += 1
        else:
            self.view_month = m
        self._render_calendar()

    def _shift_year(self, delta):
        self.view_year += delta
        self._render_calendar()

    def _render_calendar(self):
        for child in self.grid_frame.winfo_children():
            child.destroy()

        month_name = calendar.month_name[self.view_month]
        self.month_lbl.configure(text=f"{month_name} {self.view_year}")

        weeks = calendar.monthcalendar(self.view_year, self.view_month)
        while len(weeks) < 6:
            weeks.append([0] * 7)

        for r, week in enumerate(weeks):
            for c, day in enumerate(week):
                if day == 0:
                    ctk.CTkLabel(self.grid_frame, text="", width=36, height=30).grid(row=r, column=c, padx=2, pady=2)
                    continue

                d_obj = datetime(self.view_year, self.view_month, day).date()
                is_selected = self.selected_date == d_obj
                is_today = self.today == d_obj

                if is_selected:
                    fg, txt_col, border_col, bw = PALETTE["amber"], "#101214", PALETTE["amber"], 1
                elif is_today:
                    fg, txt_col, border_col, bw = PALETTE["amber_bg"], PALETTE["amber_text"], PALETTE["amber"], 1
                else:
                    fg, txt_col, border_col, bw = PALETTE["bg_card"], PALETTE["text_primary"], PALETTE["bg_card"], 0

                btn = ctk.CTkButton(
                    self.grid_frame,
                    text=str(day),
                    width=36,
                    height=30,
                    corner_radius=6,
                    fg_color=fg,
                    hover_color=PALETTE["amber_hover"] if is_selected else PALETTE["bg_hover"],
                    text_color=txt_col,
                    border_color=border_col,
                    border_width=bw,
                    font=("Consolas", 11, "bold" if (is_selected or is_today) else "normal"),
                    command=lambda dt=d_obj: self._pick(dt),
                )
                btn.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")

    def _pick(self, date_obj):
        self.result = date_obj.strftime("%Y-%m-%d")
        self.confirmed = True
        self.destroy()

    def _clear(self):
        self.result = ""
        self.confirmed = True
        self.destroy()


class DatePickerField(ctk.CTkFrame):
    """Date entry paired with a Calendar popup button."""

    def __init__(self, master, placeholder="Date (Calendar)", width=155, height=35, allow_clear=True, on_enter=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.allow_clear = allow_clear
        entry_w = max(85, width - 44)

        self.entry = ctk.CTkEntry(
            self,
            placeholder_text=placeholder,
            width=entry_w,
            height=height,
            font=("Consolas", 11),
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.entry.pack(side="left")
        self.entry.bind("<Double-1>", lambda _e: self.open_calendar())
        if on_enter:
            self.entry.bind("<Return>", lambda _e: on_enter())

        self.cal_btn = ctk.CTkButton(
            self,
            text="Cal",
            width=40,
            height=height,
            corner_radius=6,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_hover"],
            border_color=PALETTE["border_strong"],
            border_width=1,
            text_color=PALETTE["amber_text"],
            font=("Segoe UI", 10, "bold"),
            command=self.open_calendar,
        )
        self.cal_btn.pack(side="left", padx=(3, 0))

    def open_calendar(self):
        dlg = CalendarDialog(self, initial_date=self.entry.get().strip(), allow_clear=self.allow_clear)
        self.wait_window(dlg)
        if dlg.confirmed:
            self.set(dlg.result)

    def get(self):
        raw = self.entry.get().strip()
        norm, err = validators.validate_optional_date(raw)
        if norm and not err and norm != raw:
            self.set(norm)
            return norm
        return raw

    def set(self, value):
        self.entry.delete(0, "end")
        if value:
            self.entry.insert(0, str(value))

    def clear(self):
        self.entry.delete(0, "end")


# =============================================================================
# 2. STATION CHOOSER POPUP & STATION PICKER FIELD
# =============================================================================
class StationPickerDialog(ctk.CTkToplevel):
    """
    Modal window showing Station Code, Station Name, and City so users who enter a city
    name (like 'Mumbai', 'Delhi', 'Pune', 'Goa') can pick the exact station cleanly.
    """

    def __init__(self, parent, initial_query="", title="Choose Station", allow_clear=False, on_quota_update=None):
        super().__init__(parent)
        self.title(title)
        self.configure(fg_color=PALETTE["bg_root"])
        self.minsize(540, 440)

        self.selected_code = None
        self.selected_name = None
        self.confirmed = False
        self.allow_clear = allow_clear
        self.on_quota_update = on_quota_update

        self._build_ui(initial_query)
        self._filter_offline()
        _center_popup(self, parent.winfo_toplevel(), 600, 480)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.search_entry.focus_set()

    def _build_ui(self, initial_query):
        top = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=8,
        )
        top.pack(fill="x", padx=14, pady=(14, 8))

        ctk.CTkLabel(
            top,
            text="Search by City Name, Station Name, or Station Code",
            font=("Segoe UI", 12, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack(anchor="w", padx=12, pady=(10, 4))

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 10))

        self.search_entry = ctk.CTkEntry(
            row,
            placeholder_text="Type e.g. Mumbai, Pune, Delhi, Goa, CSMT...",
            height=34,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        if initial_query:
            self.search_entry.insert(0, initial_query)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._filter_offline())
        self.search_entry.bind("<Return>", lambda _e: self._confirm_selected_or_first())

        self.online_btn = ctk.CTkButton(
            row,
            text="Search Online (1 API)",
            width=142,
            height=34,
            corner_radius=6,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_hover"],
            border_color=PALETTE["border_strong"],
            border_width=1,
            font=("Segoe UI", 11),
            command=self._search_online,
        )
        self.online_btn.pack(side="right")

        self.info_lbl = ctk.CTkLabel(
            self, text="", font=("Segoe UI", 10), text_color=PALETTE["text_secondary"], anchor="w"
        )
        self.info_lbl.pack(fill="x", padx=16, pady=(0, 4))

        cols = [
            ("code", "Code", 85, "center"),
            ("name", "Station Name", 275, "w"),
            ("city", "City / Region", 185, "w"),
        ]
        self.table = DataTable(self, cols, on_double_click=self._pick_row)
        self.table.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=14, pady=(0, 14))

        ctk.CTkButton(
            foot, text="Select Station", width=128, height=32, corner_radius=6,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=self._confirm_selected_or_first,
        ).pack(side="right", padx=(6, 0))

        if self.allow_clear:
            ctk.CTkButton(
                foot, text="Clear", width=72, height=32, corner_radius=6,
                fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
                font=("Segoe UI", 11), command=self._clear_selection,
            ).pack(side="right", padx=4)

        ctk.CTkButton(
            foot, text="Cancel", width=78, height=32, corner_radius=6,
            fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 11),
            command=self.destroy,
        ).pack(side="right", padx=4)

    def _filter_offline(self):
        q = self.search_entry.get().strip()
        hits = db_manager.search_stations_with_city(q, limit=100)
        rows = [{"values": (code, name, city), "tag": "normal"} for code, name, city in hits]
        self.table.load_rows(rows)

        if rows:
            first_iid = self.table.tree.get_children()[0]
            self.table.tree.selection_set(first_iid)
            self.info_lbl.configure(
                text=f"Showing {len(rows)} station(s) offline (0 API calls). Double-click a station or click Select.",
                text_color=PALETTE["green_text"],
            )
        else:
            self.info_lbl.configure(
                text=f"No offline match for '{q}'. Click 'Search Online (1 API)' or sync the offline directory.",
                text_color=PALETTE["amber_text"],
            )

    def _search_online(self):
        q = self.search_entry.get().strip()
        if len(q) < 2:
            self.info_lbl.configure(text="Type at least 2 characters before searching online.", text_color=PALETTE["red_text"])
            return

        self.online_btn.configure(state="disabled")
        self.info_lbl.configure(text=f"Searching RailRadar online for '{q}'...", text_color=PALETTE["amber_text"])

        def worker():
            res = train_service.lookup_trains_or_stations("stations", q, prefer_offline=False)

            def finish():
                if not self.winfo_exists():
                    return
                self.online_btn.configure(state="normal")
                if self.on_quota_update:
                    self.on_quota_update()
                if "error" in res:
                    self.info_lbl.configure(text=res["error"], text_color=PALETTE["red_text"])
                    return
                rows = res.get("rows", [])
                self.table.load_rows(rows)
                if rows:
                    first_iid = self.table.tree.get_children()[0]
                    self.table.tree.selection_set(first_iid)
                    self.info_lbl.configure(
                        text=f"Found {len(rows)} station(s) online ({res['source_badge']}). Select one below.",
                        text_color=PALETTE["green_text"],
                    )
                else:
                    self.info_lbl.configure(text=f"No stations found online for '{q}'.", text_color=PALETTE["red_text"])

            self.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def _pick_row(self, row):
        code, name, _ = row["values"]
        if code and code != "--":
            self.selected_code = str(code).upper()
            self.selected_name = str(name)
            self.confirmed = True
            self.destroy()

    def _confirm_selected_or_first(self):
        sel = self.table.get_selected_rows()
        if sel:
            self._pick_row(sel[0])
            return
        children = self.table.tree.get_children()
        if children:
            row = self.table.rows_meta.get(children[0])
            if row:
                self._pick_row(row)

    def _clear_selection(self):
        self.selected_code = ""
        self.selected_name = ""
        self.confirmed = True
        self.destroy()


class StationPickerField(ctk.CTkFrame):
    """
    Station input with a 'Pick' button + automatic city-chooser dialog when the user
    enters a city name (like 'Mumbai', 'Delhi', 'Pune') instead of picking a station code.
    """

    def __init__(
        self,
        master,
        placeholder="Station or City (e.g. Pune)",
        width=225,
        height=35,
        title="Choose Station",
        allow_clear=False,
        on_enter=None,
        on_quota_update=None,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.dialog_title = title
        self.allow_clear = allow_clear
        self.on_quota_update = on_quota_update
        entry_w = max(110, width - 48)

        self.entry = ctk.CTkEntry(
            self,
            placeholder_text=placeholder,
            width=entry_w,
            height=height,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.entry.pack(side="left")
        if on_enter:
            self.entry.bind("<Return>", lambda _e: on_enter())

        self.pick_btn = ctk.CTkButton(
            self,
            text="Pick",
            width=44,
            height=height,
            corner_radius=6,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_hover"],
            border_color=PALETTE["border_strong"],
            border_width=1,
            text_color=PALETTE["amber_text"],
            font=("Segoe UI", 10, "bold"),
            command=self.open_picker,
        )
        self.pick_btn.pack(side="left", padx=(3, 0))

    def open_picker(self, initial_query=None):
        q = self._clean_query_for_dialog(self.entry.get() if initial_query is None else initial_query)
        dlg = StationPickerDialog(
            self,
            initial_query=q,
            title=self.dialog_title,
            allow_clear=self.allow_clear,
            on_quota_update=self.on_quota_update,
        )
        self.wait_window(dlg)
        if dlg.confirmed:
            if dlg.selected_code:
                self.set_station(dlg.selected_code, dlg.selected_name)
                return dlg.selected_code
            self.clear()
            return ""
        return None

    def _clean_query_for_dialog(self, text):
        raw = (text or "").strip()
        m = re.match(r"^(.+?)\s*\([A-Za-z0-9]{1,10}\)\s*$", raw)
        return m.group(1).strip() if m else raw

    def resolve_or_pick(self, required=True):
        raw = self.entry.get().strip()
        if not raw:
            if not required:
                return ""
            return self.open_picker("")

        paren = re.search(r"\(([A-Za-z0-9]{1,10})\)\s*$", raw)
        if paren:
            return paren.group(1).upper()

        matches = db_manager.search_stations_with_city(raw, limit=25)
        exact_code_match = next((m for m in matches if m[0].upper() == raw.upper()), None)
        if exact_code_match:
            if raw.isupper() or len(matches) == 1:
                self.set_station(exact_code_match[0], exact_code_match[1])
                return exact_code_match[0]

        return self.open_picker(raw)

    def set_station(self, code, name=None):
        self.entry.delete(0, "end")
        c = str(code).strip().upper()
        if name and name != c:
            self.entry.insert(0, f"{name} ({c})")
        else:
            local_name = db_manager.get_local_station_name(c)
            if local_name:
                self.entry.insert(0, f"{local_name} ({c})")
            else:
                self.entry.insert(0, c)

    def set_raw(self, text):
        self.entry.delete(0, "end")
        if text:
            self.entry.insert(0, str(text))

    def get(self):
        return self.entry.get().strip()

    def clear(self):
        self.entry.delete(0, "end")


# =============================================================================
# 3. TRAIN CHOOSER POPUP & TRAIN PICKER FIELD
# =============================================================================
class TrainPickerDialog(ctk.CTkToplevel):
    """Modal window to pick a train by Number or Name (uses offline index first, 0 API calls)."""

    def __init__(self, parent, initial_query="", title="Choose Train", on_quota_update=None):
        super().__init__(parent)
        self.title(title)
        self.configure(fg_color=PALETTE["bg_root"])
        self.minsize(540, 440)

        self.selected_number = None
        self.selected_name = None
        self.confirmed = False
        self.on_quota_update = on_quota_update

        self._build_ui(initial_query)
        self._filter_offline()
        _center_popup(self, parent.winfo_toplevel(), 600, 470)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.search_entry.focus_set()

    def _build_ui(self, initial_query):
        top = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_surface"],
            border_color=PALETTE["border"],
            border_width=1,
            corner_radius=8,
        )
        top.pack(fill="x", padx=14, pady=(14, 8))

        ctk.CTkLabel(
            top, text="Search Train by Number or Name",
            font=("Segoe UI", 12, "bold"), text_color=PALETTE["text_primary"],
        ).pack(anchor="w", padx=12, pady=(10, 4))

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 10))

        self.search_entry = ctk.CTkEntry(
            row, placeholder_text="Type e.g. 12951, Rajdhani, Deccan Queen, Vande Bharat...",
            height=34, fg_color=PALETTE["bg_input"], border_color=PALETTE["border_strong"],
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        if initial_query:
            self.search_entry.insert(0, initial_query)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._filter_offline())
        self.search_entry.bind("<Return>", lambda _e: self._confirm_selected_or_first())

        self.online_btn = ctk.CTkButton(
            row, text="Search Online (1 API)", width=142, height=34, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"],
            border_color=PALETTE["border_strong"], border_width=1, font=("Segoe UI", 11),
            command=self._search_online,
        )
        self.online_btn.pack(side="right")

        self.info_lbl = ctk.CTkLabel(self, text="", font=("Segoe UI", 10), text_color=PALETTE["text_secondary"], anchor="w")
        self.info_lbl.pack(fill="x", padx=16, pady=(0, 4))

        cols = [
            ("num", "Train No", 95, "center"),
            ("name", "Train Name", 335, "w"),
            ("src", "Source", 115, "center"),
        ]
        self.table = DataTable(self, cols, on_double_click=self._pick_row)
        self.table.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=14, pady=(0, 14))

        ctk.CTkButton(
            foot, text="Select Train", width=118, height=32, corner_radius=6,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 12, "bold"),
            command=self._confirm_selected_or_first,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            foot, text="Cancel", width=78, height=32, corner_radius=6,
            fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 11),
            command=self.destroy,
        ).pack(side="right")

    def _filter_offline(self):
        q = self.search_entry.get().strip()
        hits = db_manager.search_trains_for_picker(q, limit=100)
        rows = [{"values": (num, name, src), "tag": "normal"} for num, name, src in hits]
        self.table.load_rows(rows)
        if rows:
            first_iid = self.table.tree.get_children()[0]
            self.table.tree.selection_set(first_iid)
            self.info_lbl.configure(
                text=f"Showing {len(rows)} train(s) locally (0 API calls). Double-click a train or click Select.",
                text_color=PALETTE["green_text"],
            )
        else:
            t_cnt, _ = db_manager.get_directory_counts()
            hint = (
                f"No offline match for '{q}'. Click 'Search Online (1 API)'."
                if t_cnt > 0
                else "Offline train index not synced yet. Click 'Search Online (1 API)' or sync in Train / Station Index."
            )
            self.info_lbl.configure(text=hint, text_color=PALETTE["amber_text"])

    def _search_online(self):
        q = self.search_entry.get().strip()
        if len(q) < 2:
            self.info_lbl.configure(text="Type at least 2 characters before searching online.", text_color=PALETTE["red_text"])
            return
        self.online_btn.configure(state="disabled")
        self.info_lbl.configure(text=f"Searching RailRadar online for '{q}'...", text_color=PALETTE["amber_text"])

        def worker():
            res = train_service.lookup_trains_or_stations("trains", q, prefer_offline=False)

            def finish():
                if not self.winfo_exists():
                    return
                self.online_btn.configure(state="normal")
                if self.on_quota_update:
                    self.on_quota_update()
                if "error" in res:
                    self.info_lbl.configure(text=res["error"], text_color=PALETTE["red_text"])
                    return
                rows = res.get("rows", [])
                self.table.load_rows(rows)
                if rows:
                    first_iid = self.table.tree.get_children()[0]
                    self.table.tree.selection_set(first_iid)
                    self.info_lbl.configure(
                        text=f"Found {len(rows)} train(s) online ({res['source_badge']}). Select one below.",
                        text_color=PALETTE["green_text"],
                    )
                else:
                    self.info_lbl.configure(text=f"No trains found online for '{q}'.", text_color=PALETTE["red_text"])

            self.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def _pick_row(self, row):
        num, name, _ = row["values"]
        if num and num != "--":
            self.selected_number = str(num).strip()
            self.selected_name = str(name).strip()
            self.confirmed = True
            self.destroy()

    def _confirm_selected_or_first(self):
        sel = self.table.get_selected_rows()
        if sel:
            self._pick_row(sel[0])
            return
        children = self.table.tree.get_children()
        if children:
            row = self.table.rows_meta.get(children[0])
            if row:
                self._pick_row(row)


class TrainPickerField(ctk.CTkFrame):
    """Train number/name input with a 'Pick' button + auto-chooser when user types a train name."""

    def __init__(self, master, placeholder="Train No or Name (e.g. 12951)", width=230, height=35, on_enter=None, on_quota_update=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.on_quota_update = on_quota_update
        entry_w = max(110, width - 48)

        self.entry = ctk.CTkEntry(
            self,
            placeholder_text=placeholder,
            width=entry_w,
            height=height,
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.entry.pack(side="left")
        if on_enter:
            self.entry.bind("<Return>", lambda _e: on_enter())

        self.pick_btn = ctk.CTkButton(
            self,
            text="Pick",
            width=44,
            height=height,
            corner_radius=6,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_hover"],
            border_color=PALETTE["border_strong"],
            border_width=1,
            text_color=PALETTE["amber_text"],
            font=("Segoe UI", 10, "bold"),
            command=self.open_picker,
        )
        self.pick_btn.pack(side="left", padx=(3, 0))

    def open_picker(self, initial_query=None):
        q = self.entry.get().strip() if initial_query is None else initial_query
        if " - " in q:
            q = q.split(" - ", 1)[0].strip()
        dlg = TrainPickerDialog(self, initial_query=q, on_quota_update=self.on_quota_update)
        self.wait_window(dlg)
        if dlg.confirmed and dlg.selected_number:
            self.set_train(dlg.selected_number, dlg.selected_name)
            return dlg.selected_number
        return None

    def resolve_or_pick(self):
        raw = self.entry.get().strip()
        if not raw:
            return self.open_picker("")

        if " - " in raw:
            lead = raw.split(" - ", 1)[0].strip()
            if re.match(r"^\d{3,6}$", lead):
                return lead

        if re.match(r"^\d{3,6}$", raw) or re.match(r"^\d+-[A-Za-z0-9]+$", raw):
            return raw.upper()

        return self.open_picker(raw)

    def set_train(self, train_no, train_name=None):
        self.entry.delete(0, "end")
        num = str(train_no).strip()
        name = train_name or db_manager.get_local_train_name(num)
        if name and name != f"Train {num}":
            self.entry.insert(0, f"{num} - {name}")
        else:
            self.entry.insert(0, num)

    def get_number(self):
        val, _ = validators.validate_train_number(self.entry.get())
        return val or self.entry.get().strip()

    def clear(self):
        self.entry.delete(0, "end")


# =============================================================================
# 4. TIME PICKER POPUP & FIELD
# =============================================================================
class TimePickerDialog(ctk.CTkToplevel):
    """Clean 24-hour time selector window (Hour + Minute + Quick Presets)."""

    def __init__(self, parent, initial_time="", title="Select Departure Time"):
        super().__init__(parent)
        self.title(title)
        self.configure(fg_color=PALETTE["bg_root"])
        self.resizable(False, False)

        self.result = ""
        self.confirmed = False

        norm, err = validators.validate_optional_time(initial_time)
        init_h, init_m = (norm.split(":") if (norm and not err) else ("08", "00"))

        self._build_ui(init_h, init_m)
        _center_popup(self, parent.winfo_toplevel(), 310, 235)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())

    def _build_ui(self, init_h, init_m):
        ctk.CTkLabel(
            self, text="Depart After (24-Hour Time)",
            font=("Segoe UI", 13, "bold"), text_color=PALETTE["text_primary"],
        ).pack(pady=(14, 10))

        pick_row = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"], border_width=1, corner_radius=8)
        pick_row.pack(fill="x", padx=16, pady=(0, 10))

        inner = ctk.CTkFrame(pick_row, fg_color="transparent")
        inner.pack(pady=12)

        self.hour_menu = ctk.CTkOptionMenu(
            inner, values=[f"{h:02d}" for h in range(24)], width=84, height=34,
            font=("Consolas", 14, "bold"), fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"],
        )
        self.hour_menu.set(init_h)
        self.hour_menu.pack(side="left")

        ctk.CTkLabel(inner, text=":", font=("Consolas", 18, "bold"), text_color=PALETTE["amber_text"]).pack(side="left", padx=8)

        mins = [f"{m:02d}" for m in range(0, 60, 5)]
        if init_m not in mins:
            mins.append(init_m)
            mins.sort()
        self.min_menu = ctk.CTkOptionMenu(
            inner, values=mins, width=84, height=34,
            font=("Consolas", 14, "bold"), fg_color=PALETTE["bg_card"], button_color=PALETTE["border_strong"],
        )
        self.min_menu.set(init_m)
        self.min_menu.pack(side="left")

        presets = ctk.CTkFrame(self, fg_color="transparent")
        presets.pack(fill="x", padx=16, pady=(0, 12))
        for lbl, val in [("06:00", "06:00"), ("12:00", "12:00"), ("18:00", "18:00"), ("21:00", "21:00")]:
            ctk.CTkButton(
                presets, text=lbl, width=60, height=26, corner_radius=5,
                fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Consolas", 10),
                command=lambda v=val: self._pick(v),
            ).pack(side="left", expand=True, padx=2)

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            foot, text="Set Time", width=95, height=30, corner_radius=6,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hover"],
            text_color="#101214", font=("Segoe UI", 11, "bold"),
            command=lambda: self._pick(f"{self.hour_menu.get()}:{self.min_menu.get()}"),
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            foot, text="Any Time", width=78, height=30, corner_radius=6,
            fg_color=PALETTE["bg_card"], hover_color=PALETTE["bg_hover"], font=("Segoe UI", 11),
            command=lambda: self._pick(""),
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            foot, text="Cancel", width=68, height=30, corner_radius=6,
            fg_color=PALETTE["bg_surface"], hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"], font=("Segoe UI", 11),
            command=self.destroy,
        ).pack(side="right")

    def _pick(self, val):
        self.result = val
        self.confirmed = True
        self.destroy()


class TimePickerField(ctk.CTkFrame):
    """Compact HH:MM time entry paired with a Time Picker popup button."""

    def __init__(self, master, placeholder="Any time", width=128, height=28, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.entry = ctk.CTkEntry(
            self,
            placeholder_text=placeholder,
            width=max(65, width - 48),
            height=height,
            font=("Consolas", 11),
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.entry.pack(side="left")
        self.entry.bind("<Double-1>", lambda _e: self.open_picker())

        ctk.CTkButton(
            self,
            text="Time",
            width=44,
            height=height,
            corner_radius=5,
            fg_color=PALETTE["bg_card"],
            hover_color=PALETTE["bg_hover"],
            border_color=PALETTE["border_strong"],
            border_width=1,
            text_color=PALETTE["amber_text"],
            font=("Segoe UI", 10, "bold"),
            command=self.open_picker,
        ).pack(side="left", padx=(3, 0))

    def open_picker(self):
        dlg = TimePickerDialog(self, initial_time=self.entry.get().strip())
        self.wait_window(dlg)
        if dlg.confirmed:
            self.set(dlg.result)

    def get(self):
        raw = self.entry.get().strip()
        norm, err = validators.validate_optional_time(raw)
        if norm and not err and norm != raw:
            self.set(norm)
            return norm
        return raw

    def set(self, val):
        self.entry.delete(0, "end")
        if val:
            self.entry.insert(0, str(val))


# =============================================================================
# 5. PNR INPUT FIELD (STRICT 10-DIGIT SANITIZATION + LIVE COUNTER)
# =============================================================================
class PnrInputField(ctk.CTkFrame):
    """10-digit PNR input that strips non-digits automatically and shows a live digit counter."""

    def __init__(self, master, width=260, height=36, on_enter=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.entry = ctk.CTkEntry(
            self,
            placeholder_text="10-digit PNR (e.g. 4123456789)",
            width=width - 54,
            height=height,
            font=("Consolas", 13),
            fg_color=PALETTE["bg_input"],
            border_color=PALETTE["border_strong"],
        )
        self.entry.pack(side="left")
        self.entry.bind("<KeyRelease>", self._sanitize)
        if on_enter:
            self.entry.bind("<Return>", lambda _e: on_enter())

        self.counter_lbl = ctk.CTkLabel(
            self,
            text="0/10",
            width=48,
            height=height,
            corner_radius=6,
            fg_color=PALETTE["bg_card"],
            text_color=PALETTE["text_muted"],
            font=("Consolas", 11, "bold"),
        )
        self.counter_lbl.pack(side="left", padx=(4, 0))

    def _sanitize(self, _event=None):
        raw = self.entry.get()
        digits = "".join(ch for ch in raw if ch.isdigit())[:10]
        if digits != raw:
            self.entry.delete(0, "end")
            self.entry.insert(0, digits)
        count = len(digits)
        if count == 10:
            self.counter_lbl.configure(text="10/10", fg_color=PALETTE["green_bg"], text_color=PALETTE["green_text"])
        else:
            self.counter_lbl.configure(text=f"{count}/10", fg_color=PALETTE["bg_card"], text_color=PALETTE["text_muted"])

    def get(self):
        self._sanitize()
        return self.entry.get().strip()

    def set(self, pnr_str):
        digits = "".join(ch for ch in str(pnr_str or "") if ch.isdigit())[:10]
        self.entry.delete(0, "end")
        self.entry.insert(0, digits)
        self._sanitize()
