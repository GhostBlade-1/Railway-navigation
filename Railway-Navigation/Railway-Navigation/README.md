# Railway Schedule & Journey Assistant

A dark-mode Python desktop application for Indian Railways passengers powered by **CustomTkinter**, **SQLite**, and the **RailRadar v1 API**.

## Features Included (Full API Coverage)
- **Between Stations:** Card view with full train name, number, type, running days (`M T W T F S S`), visual departure-to-arrival timeline, platforms, duration, distance, live delay toggle, city-wide toggle (`byCity`), type filters, sorting, instant search, and side-by-side comparison.
- **Live Train Status:** Visual vertical track timeline (passed, current, and upcoming stations), speed, segment progress, delay pill, next halt & ETA, platform numbers, cancellation/diversion alerts, and switchable full table view.
- **Train Schedule & Timetable:** Complete route metadata, running days strip, station-by-station timetable cards & table view, instant stop filter, and **CSV Export**.
- **Coach Layout & Delay Report:** Visual horizontal train rake diagram (`LOCO | SLR | GS | B1 | A1 | ...`), station-specific platform coach alignment with reversal info, and historical punctuality/delay report.
- **Station Board:** Digital railway departure board (`Live 2h/4h/6h/8h`) plus switchable **Full Station Timetable** (cached 7 days).
- **Disruptions:** Live cancelled, rescheduled, diverted, and partially cancelled trains across Indian Railways with instant filters.
- **Journey Planner:** Multi-stop & connecting route planner (`POST /v1/journeys/plan`) with direct and transfer itineraries.
- **PNR Status:** 10-digit PNR enquiry with train profile, chart status, and passenger berth allocation cards.
- **Offline Directory & Smart Caching (Saves Paid API Requests):**
  - Sync all Indian Railways trains & stations once (2 API calls total, cached 30 days) for **0-cost offline search** and automatic station-name resolution.
  - Tiered SQLite caching (7 days for schedules/coaches, 12 hours for static routes/reports, 3-minute cooldown for live endpoints) plus a live **Cache Saved** counter and persistent **API Quota** tracker.

## Project Structure (4-Member Division)
```text
Railway-Navigation/
├── main.py                  # Entry point
├── config.py                # Paths, .env loader, cache TTLs & built-in major stations
├── requirements.txt         # Dependencies
├── .env.example             # API key template
├── .gitignore               # Protects .env and ignores local DB/cache
├── api/
│   └── railradar_client.py  # Member 1: RailRadar v1 GET/POST client & quota headers
├── database/
│   └── db_manager.py        # Member 1: SQLite favourites, history, tiered cache & offline directory
├── services/
│   ├── train_service.py     # Member 2: Between stations, schedules, coaches, delay, planner, directory
│   └── live_service.py      # Member 3: Live status, station board, disruptions & PNR
├── utils/
│   ├── validators.py        # Input validation
│   └── formatters.py        # RailRadar v1 parsers (nested/flat schemas, ISO times, bitmaps)
├── ui/
│   ├── theme.py             # Grounded dark charcoal & railway-amber palette
│   ├── components.py        # Cards, track timeline, coach rake diagram, tables & dialogs
│   ├── pickers.py           # Calendar, Station Chooser, Train Chooser, Time Picker & PNR Input
│   ├── panels_trains.py     # Between Stations, Live Status, Schedule, Coaches & Delay panels
│   ├── panels_extras.py     # Station Board, Disruptions, Journey Planner, PNR, Directory & Saved
│   └── main_window.py       # Member 4: Sidebar-driven app shell, background worker & quota box
└── tests/
    └── test_app.py          # Automated unit tests
```

## Setup & Run (VS Code Terminal)
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy your `.env` file into this folder (or copy `.env.example` to `.env` and set `RAILRADAR_API_KEY`).
3. Run the application:
   ```bash
   python main.py
   ```
4. *(Optional)* Run unit tests:
   ```bash
   python -m unittest discover -s tests -v
   ```
