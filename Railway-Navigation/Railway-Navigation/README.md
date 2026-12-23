# RailRadar — Railway Schedule & Journey Assistant

A dark-mode Python desktop application for Indian Railways passengers, built with **CustomTkinter**, **SQLite**, and the **RailRadar Live API**.

## Key Features
- **Trains Between Stations (Card View):** Modern travel-website style train cards showing Train Number, full Train Name, Train Type, Running Days (`M T W T F S S`), Departure/Arrival times, Station Names, Platform numbers, Duration, Distance, Live Delay badges, City-wide search (`byCity`), Type filters, Sorting, Instant Filter, Station Picker, and Side-by-Side Comparison.
- **Live Train Status:** Hero live dashboard with Train Name, Current Location, Speed, Delay pill, Next Halt & ETA, Platform, Visual Route Progress bar, Cancellation/Diversion alerts, and full Route Progress table.
- **Train Schedule & Timetable:** Complete train metadata, running-days pills, full station timetable with instant stop search, SQLite caching, and **CSV Export**.
- **Live Station Board:** Digital station display board showing upcoming arrivals/departures (2h / 4h / 6h / 8h window), expected times, delays, and platforms.
- **Search Directory:** Find any train number by name (e.g., `Rajdhani`) or station code by city (e.g., `Pune`) with one-click jump actions.
- **Saved & History:** SQLite-backed Favourite Trains and Recent Searches.

## Project Architecture (4-Member Division)
```text
Railway-Navigation/
├── main.py                      # App entry point
├── config.py                    # Central paths & environment settings
├── requirements.txt             # Python dependencies
├── .env.example                 # API key template
├── .gitignore                   # Keeps .env & local DB out of Git
├── api/
│   └── railradar_client.py      # Member 1: RailRadar REST client & quota tracking
├── database/
│   └── db_manager.py            # Member 1: SQLite storage (favourites, history, cache)
├── services/
│   ├── train_service.py         # Member 2: Between stations, schedules, compare, lookup, CSV
│   └── live_service.py          # Member 3: Live train tracking & station boards
├── utils/
│   ├── validators.py            # Input validation
│   └── formatters.py            # RailRadar v1 JSON parsers (nested & flat schemas)
├── ui/
│   ├── theme.py                 # Dark-only palette & Treeview styling
│   ├── components.py            # TrainCard, MetricTile, RunningDaysBar, DataTable, Popups
│   └── main_window.py           # Member 4: Sidebar-driven dark desktop application
└── tests/
    └── test_app.py              # Automated unit tests
```

## Setup & Run (VS Code)
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy your `.env` file into this folder (or copy `.env.example` to `.env` and add your `RAILRADAR_API_KEY`).
3. Run the application:
   ```bash
   python main.py
   ```
4. *(Optional)* Run unit tests:
   ```bash
   python -m unittest discover -s tests -v
   ```
