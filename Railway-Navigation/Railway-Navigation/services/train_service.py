import csv
import os
import re
from api import railradar_client
from config import (
    BETWEEN_CACHE_HOURS,
    EXPORTS_DIR,
    LOOKUP_CACHE_HOURS,
    SCHEDULE_CACHE_HOURS,
)
from database import db_manager
from utils import formatters, validators

TRAIN_TYPE_OPTIONS = {
    "All Types": None,
    "Vande Bharat": "vande-bharat",
    "Rajdhani": "rajdhani",
    "Shatabdi": "shatabdi",
    "Duronto": "duronto",
    "Garib Rath": "garib-rath",
    "Superfast": "superfast",
    "Express": "express",
    "Passenger": "passenger",
    "Special": "special",
}


def resolve_station_input(raw_input, label="station"):
    """
    Accepts either a station code (e.g. 'PUNE') OR a city/station name (e.g. 'Pune' or 'Mumbai Central').
    If user types a station name, automatically resolves it via cached station search!
    """
    text = (raw_input or "").strip()
    if not text:
        return None, f"Please enter a {label} code or name (e.g. PUNE or Pune)."

    # If user picked from autocomplete like "Pune Jn (PUNE)", extract code in brackets
    paren = re.search(r"\(([A-Za-z0-9]{1,10})\)\s*$", text)
    if paren:
        return paren.group(1).upper(), None

    # Short uppercase-looking code (1-5 alphanumeric chars with no spaces) -> use directly
    if re.match(r"^[A-Za-z0-9]{1,5}$", text):
        return text.upper(), None

    # Otherwise, resolve station name via lookup API (cached!)
    lookup_res = lookup_trains_or_stations("stations", text)
    if "error" in lookup_res:
        return None, lookup_res["error"]

    rows = lookup_res.get("rows", [])
    if not rows:
        return None, f"Could not find any station matching '{text}'. Try a station code like PUNE or CSMT."

    # Pick exact code/name match if available, else top result
    low = text.lower()
    for row in rows:
        code, name, _ = row["values"]
        if code.lower() == low or name.lower() == low:
            return code.upper(), None
    return rows[0]["values"][0].upper(), None


def get_train_schedule(raw_train_number, halts_only=True, force_refresh=False):
    train_no, err = validators.validate_train_number(raw_train_number)
    if err:
        return {"error": err}

    cache_key = f"schedule_{train_no}_halts_{int(halts_only)}"
    if not force_refresh:
        cached_data, cached_time = db_manager.get_cache(cache_key, max_age_hours=SCHEDULE_CACHE_HOURS)
        if cached_data:
            summary, rows, export_rows = formatters.parse_train_schedule(train_no, cached_data)
            db_manager.add_recent_search("Schedule", train_no)
            return {
                "summary": summary,
                "rows": rows,
                "export_rows": export_rows,
                "raw": cached_data,
                "source_badge": f"CACHED • {cached_time}",
            }

    response = railradar_client.fetch_train_schedule(train_no, halts_only=halts_only)
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    db_manager.add_recent_search("Schedule", train_no)
    summary, rows, export_rows = formatters.parse_train_schedule(train_no, response)
    return {
        "summary": summary,
        "rows": rows,
        "export_rows": export_rows,
        "raw": response,
        "source_badge": "LIVE FROM API",
    }


def search_trains_between(
    raw_from,
    raw_to,
    raw_date="",
    train_type_label="All Types",
    by_city=False,
    include_live=False,
    force_refresh=False,
):
    src, err = resolve_station_input(raw_from, "source station")
    if err:
        return {"error": err}
    dst, err = resolve_station_input(raw_to, "destination station")
    if err:
        return {"error": err}
    if src == dst:
        return {"error": "Source and destination stations cannot be the same."}

    date_str, err = validators.validate_optional_date(raw_date)
    if err:
        return {"error": err}

    api_type = TRAIN_TYPE_OPTIONS.get(train_type_label)
    cache_key = f"between_{src}_{dst}_{date_str or 'any'}_{api_type or 'all'}_city{int(by_city)}"

    # Cache static timetable searches (never cache live=true searches)
    if not include_live and not force_refresh:
        cached_data, cached_time = db_manager.get_cache(cache_key, max_age_hours=BETWEEN_CACHE_HOURS)
        if cached_data:
            meta_info, cards = formatters.parse_trains_between(cached_data, src, dst)
            db_manager.add_recent_search("Route", f"{src} -> {dst}")
            return {
                "from": src,
                "to": dst,
                "date": date_str or "All Days",
                "meta": meta_info,
                "cards": cards,
                "raw": cached_data,
                "source_badge": f"CACHED • {cached_time}",
            }

    response = railradar_client.fetch_trains_between(
        src,
        dst,
        date=date_str,
        train_type=api_type,
        by_city=by_city,
        include_live=include_live,
    )
    if "error" in response:
        return response

    if not include_live:
        db_manager.save_cache(cache_key, response)

    db_manager.add_recent_search("Route", f"{src} -> {dst}")
    meta_info, cards = formatters.parse_trains_between(response, src, dst)
    return {
        "from": src,
        "to": dst,
        "date": date_str or "All Days",
        "meta": meta_info,
        "cards": cards,
        "raw": response,
        "source_badge": "LIVE ENRICHED" if include_live else "TIMETABLE",
    }


def lookup_trains_or_stations(kind, raw_query):
    query, err = validators.validate_search_query(raw_query)
    if err:
        return {"error": err}

    cache_key = f"lookup_{kind}_{query.lower()}"
    cached_data, cached_time = db_manager.get_cache(cache_key, max_age_hours=LOOKUP_CACHE_HOURS)
    if cached_data:
        rows = formatters.parse_lookup_results(kind, cached_data)
        return {"rows": rows, "raw": cached_data, "source_badge": f"CACHED • {cached_time}"}

    if kind == "trains":
        response = railradar_client.search_trains_lookup(query)
    else:
        response = railradar_client.search_stations_lookup(query)

    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    rows = formatters.parse_lookup_results(kind, response)
    return {"rows": rows, "raw": response, "source_badge": "LIVE FROM API"}


def build_comparison_text(selected_cards):
    if len(selected_cards) < 2:
        return "Check 'Compare' on at least 2 train cards to compare them side by side."

    lines = [
        "TRAIN COMPARISON SUMMARY",
        "=" * 92,
        f"{'Train':<8} {'Name':<28} {'Dep':<7} {'Arr':<7} {'Duration':<10} {'Dist':<9} {'Runs On'}",
        "-" * 92,
    ]
    fastest = None
    earliest = None

    for card in selected_cards:
        t_no = card["train_number"]
        name = card["train_name"]
        short_name = (name[:25] + "...") if len(name) > 28 else name
        lines.append(
            f"{t_no:<8} {short_name:<28} {card['dep_time']:<7} {card['arr_time']:<7} "
            f"{card['duration_text']:<10} {card['distance_text']:<9} {card['runs_on']}"
        )
        if card["duration_mins"] is not None:
            if fastest is None or card["duration_mins"] < fastest["duration_mins"]:
                fastest = card
        if card["dep_sort"] < 9999:
            if earliest is None or card["dep_sort"] < earliest["dep_sort"]:
                earliest = card

    lines.append("=" * 92)
    if fastest:
        lines.append(f"Fastest Train     : {fastest['train_number']} - {fastest['train_name']} ({fastest['duration_text']})")
    if earliest:
        lines.append(f"Earliest Departure: {earliest['train_number']} - {earliest['train_name']} (Departs {earliest['dep_time']})")
    return "\n".join(lines)


def export_schedule_csv(train_number, export_rows):
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    filepath = os.path.join(EXPORTS_DIR, f"schedule_{train_number}.csv")

    if not export_rows:
        return None, "No route stops available to export."

    fieldnames = list(export_rows[0].keys())
    with open(filepath, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(export_rows)

    return filepath, None
