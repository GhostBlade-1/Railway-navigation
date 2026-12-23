import json
import threading
import customtkinter as ctk
from tkinter import messagebox
from database import database
from api import api_helper

# App appearance settings
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class RailwayApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Railway Schedule & Journey Assistant")
        self.geometry("850x620")

        # Initialize SQLite database
        database.setup_database()
        self.last_live_train = None

        # App Header
        self.header = ctk.CTkLabel(
            self,
            text="🚆 Railway Schedule & Journey Assistant",
            font=("Arial", 22, "bold")
        )
        self.header.pack(pady=15)

        # Create Tabview for different features
        self.tabs = ctk.CTkTabview(self, width=800, height=520)
        self.tabs.pack(padx=20, pady=5, fill="both", expand=True)

        self.tab_live = self.tabs.add("Locate Train (Live)")
        self.tab_schedule = self.tabs.add("Train Schedule")
        self.tab_between = self.tabs.add("Trains Between Stations")
        self.tab_station = self.tabs.add("Station Board")
        self.tab_saved = self.tabs.add("Favourites & Recent")

        # Build each tab
        self.build_live_tab()
        self.build_schedule_tab()
        self.build_between_tab()
        self.build_station_tab()
        self.build_saved_tab()

    def run_in_background(self, task, on_done):
        """Runs a blocking task in a background thread and updates the UI safely."""
        def worker():
            result = task()
            self.after(0, lambda: on_done(result))

        threading.Thread(target=worker, daemon=True).start()

    # ==========================================
    # TAB 1: LOCATE TRAIN (LIVE RUNNING STATUS)
    # ==========================================
    def build_live_tab(self):
        top_frame = ctk.CTkFrame(self.tab_live)
        top_frame.pack(pady=10, padx=10, fill="x")

        ctk.CTkLabel(top_frame, text="Train Number:").pack(side="left", padx=10)
        self.live_entry = ctk.CTkEntry(top_frame, placeholder_text="e.g. 12951", width=150)
        self.live_entry.pack(side="left", padx=5)

        ctk.CTkButton(top_frame, text="Locate Train", command=self.search_live_train).pack(side="left", padx=10)
        ctk.CTkButton(top_frame, text="Save to Favourites", fg_color="green", command=self.save_current_favourite).pack(side="left", padx=5)

        self.live_output = ctk.CTkTextbox(self.tab_live, width=750, height=400, font=("Consolas", 13))
        self.live_output.pack(pady=10, padx=10, fill="both", expand=True)

    def search_live_train(self):
        train_no = self.live_entry.get().strip()
        if not train_no.isdigit():
            messagebox.showwarning("Invalid Input", "Please enter a valid numeric train number (e.g. 12951).")
            return

        self.live_output.delete("1.0", "end")
        self.live_output.insert("end", f"Locating Train {train_no}... Please wait.\n")

        def on_done(data):
            database.add_recent_search("Live Status", train_no)
            self.refresh_saved_tab()
            self.live_output.delete("1.0", "end")

            if "error" in data:
                self.live_output.insert("end", f"ERROR: {data['error']}\n")
                return

            # Extract common live status fields (defaults to 'Data Unavailable' if missing)
            train_data = data.get("data", data)
            name = train_data.get("train_name", train_data.get("name", "Data Unavailable"))
            current_station = train_data.get("current_station", train_data.get("currentStation", "Data Unavailable"))
            status_msg = train_data.get("status", train_data.get("message", "Data Unavailable"))
            delay = train_data.get("delay", train_data.get("delay_minutes", "Data Unavailable"))
            platform = train_data.get("platform", "Data Unavailable")
            updated = train_data.get("updated_at", train_data.get("last_updated", "Data Unavailable"))

            self.last_live_train = (train_no, name)

            result_text = (
                f"=== LIVE TRAIN LOCATION ===\n"
                f"Train Number    : {train_no}\n"
                f"Train Name      : {name}\n"
                f"Current Station : {current_station}\n"
                f"Running Status  : {status_msg}\n"
                f"Delay (mins)    : {delay}\n"
                f"Platform        : {platform}\n"
                f"Last Updated    : {updated}\n\n"
                f"--- Full API Details ---\n"
                f"{json.dumps(train_data, indent=2)}"
            )
            self.live_output.insert("end", result_text)

        self.run_in_background(lambda: api_helper.locate_train_live(train_no), on_done)

    def save_current_favourite(self):
        train_no = self.live_entry.get().strip()
        if not train_no.isdigit():
            messagebox.showwarning("Invalid Input", "Enter a train number first.")
            return
        train_name = f"Train {train_no}"
        if self.last_live_train and self.last_live_train[0] == train_no:
            if self.last_live_train[1] != "Data Unavailable":
                train_name = self.last_live_train[1]
        database.add_favourite(train_no, train_name)
        self.refresh_saved_tab()
        messagebox.showinfo("Saved", f"{train_name} added to Favourites!")

    # ==========================================
    # TAB 2: TRAIN SCHEDULE & ROUTE
    # ==========================================
    def build_schedule_tab(self):
        top_frame = ctk.CTkFrame(self.tab_schedule)
        top_frame.pack(pady=10, padx=10, fill="x")

        ctk.CTkLabel(top_frame, text="Train Number:").pack(side="left", padx=10)
        self.sched_entry = ctk.CTkEntry(top_frame, placeholder_text="e.g. 12951", width=150)
        self.sched_entry.pack(side="left", padx=5)

        ctk.CTkButton(top_frame, text="Get Schedule", command=self.search_schedule).pack(side="left", padx=10)

        self.sched_output = ctk.CTkTextbox(self.tab_schedule, width=750, height=400, font=("Consolas", 13))
        self.sched_output.pack(pady=10, padx=10, fill="both", expand=True)

    def search_schedule(self):
        train_no = self.sched_entry.get().strip()
        if not train_no.isdigit():
            messagebox.showwarning("Invalid Input", "Please enter a valid train number.")
            return

        self.sched_output.delete("1.0", "end")
        self.sched_output.insert("end", f"Fetching schedule for {train_no}...\n")

        def on_done(data):
            database.add_recent_search("Schedule", train_no)
            self.refresh_saved_tab()
            self.sched_output.delete("1.0", "end")
            if "error" in data:
                self.sched_output.insert("end", f"ERROR: {data['error']}\n")
                return
            self.sched_output.insert("end", json.dumps(data, indent=2))

        self.run_in_background(lambda: api_helper.get_train_schedule(train_no), on_done)

    # ==========================================
    # TAB 3: TRAINS BETWEEN STATIONS
    # ==========================================
    def build_between_tab(self):
        top_frame = ctk.CTkFrame(self.tab_between)
        top_frame.pack(pady=10, padx=10, fill="x")

        ctk.CTkLabel(top_frame, text="From (Code):").pack(side="left", padx=5)
        self.from_entry = ctk.CTkEntry(top_frame, placeholder_text="e.g. PUNE", width=100)
        self.from_entry.pack(side="left", padx=5)

        ctk.CTkLabel(top_frame, text="To (Code):").pack(side="left", padx=5)
        self.to_entry = ctk.CTkEntry(top_frame, placeholder_text="e.g. CSMT", width=100)
        self.to_entry.pack(side="left", padx=5)

        ctk.CTkButton(top_frame, text="Search Trains", command=self.search_between).pack(side="left", padx=10)

        self.between_output = ctk.CTkTextbox(self.tab_between, width=750, height=400, font=("Consolas", 13))
        self.between_output.pack(pady=10, padx=10, fill="both", expand=True)

    def search_between(self):
        src = self.from_entry.get().strip().upper()
        dst = self.to_entry.get().strip().upper()
        if not src or not dst:
            messagebox.showwarning("Invalid Input", "Please enter both source and destination station codes.")
            return

        self.between_output.delete("1.0", "end")
        self.between_output.insert("end", f"Searching trains from {src} to {dst}...\n")

        def on_done(data):
            database.add_recent_search("Route", f"{src} -> {dst}")
            self.refresh_saved_tab()
            self.between_output.delete("1.0", "end")
            if "error" in data:
                self.between_output.insert("end", f"ERROR: {data['error']}\n")
                return
            self.between_output.insert("end", json.dumps(data, indent=2))

        self.run_in_background(lambda: api_helper.get_trains_between(src, dst), on_done)

    # ==========================================
    # TAB 4: STATION BOARD (LIVE ARRIVALS/DEPARTURES)
    # ==========================================
    def build_station_tab(self):
        top_frame = ctk.CTkFrame(self.tab_station)
        top_frame.pack(pady=10, padx=10, fill="x")

        ctk.CTkLabel(top_frame, text="Station Code:").pack(side="left", padx=10)
        self.station_entry = ctk.CTkEntry(top_frame, placeholder_text="e.g. PUNE", width=120)
        self.station_entry.pack(side="left", padx=5)

        ctk.CTkButton(top_frame, text="Get Live Board", command=self.search_station).pack(side="left", padx=10)

        self.station_output = ctk.CTkTextbox(self.tab_station, width=750, height=400, font=("Consolas", 13))
        self.station_output.pack(pady=10, padx=10, fill="both", expand=True)

    def search_station(self):
        code = self.station_entry.get().strip().upper()
        if not code:
            messagebox.showwarning("Invalid Input", "Please enter a station code (e.g. PUNE).")
            return

        self.station_output.delete("1.0", "end")
        self.station_output.insert("end", f"Fetching live station board for {code}...\n")

        def on_done(data):
            database.add_recent_search("Station", code)
            self.refresh_saved_tab()
            self.station_output.delete("1.0", "end")
            if "error" in data:
                self.station_output.insert("end", f"ERROR: {data['error']}\n")
                return
            self.station_output.insert("end", json.dumps(data, indent=2))

        self.run_in_background(lambda: api_helper.get_station_board(code), on_done)

    # ==========================================
    # TAB 5: FAVOURITES & RECENT SEARCHES
    # ==========================================
    def build_saved_tab(self):
        ctk.CTkButton(self.tab_saved, text="Refresh Lists", command=self.refresh_saved_tab).pack(pady=5)

        self.saved_output = ctk.CTkTextbox(self.tab_saved, width=750, height=420, font=("Consolas", 13))
        self.saved_output.pack(pady=10, padx=10, fill="both", expand=True)

        self.refresh_saved_tab()

    def refresh_saved_tab(self):
        self.saved_output.delete("1.0", "end")

        favs = database.get_favourites()
        recents = database.get_recent_searches()

        self.saved_output.insert("end", "=== FAVOURITE TRAINS ===\n")
        if not favs:
            self.saved_output.insert("end", "No favourite trains saved yet.\n")
        else:
            for train_no, name, date_added in favs:
                self.saved_output.insert("end", f"• {train_no} ({name}) - Added on {date_added}\n")

        self.saved_output.insert("end", "\n=== RECENT SEARCHES ===\n")
        if not recents:
            self.saved_output.insert("end", "No recent searches yet.\n")
        else:
            for s_type, query, s_date in recents:
                self.saved_output.insert("end", f"• [{s_type}] {query} ({s_date})\n")


if __name__ == "__main__":
    app = RailwayApp()
    app.mainloop()