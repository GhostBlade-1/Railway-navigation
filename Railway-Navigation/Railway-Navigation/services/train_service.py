import csv
import os
import re
from api import railradar_client
from config import CACHE_TTL_MINUTES, EXPORTS_DIR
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


def sync_offline_directory():
    """
    Downloads ALL active trains & ALL stations in just 2 API calls once,
    storing them in SQLite so future searches & station lookups use 0 API calls.
    """
    trains_resp = railradar_client.fetch_all_trains_directory()
    if "error" in trains_resp:
        return trains_resp

    stations_resp = railradar_client.fetch_all_stations_directory()
    if "error" in stations_resp:
        return stations_resp

    trains_data, _ = formatters.unwrap_data(trains_resp)
    stations_data, _ = formatters.unwrap_data(stations_resp)

    t_count = db_manager.save_trains_directory(trains_data if isinstance(trains_data, dict) else {})
    s_count = db_manager.save_stations_directory(stations_data if isinstance(stations_data, dict) else {})
    return {"trains": t_count, "stations": s_count}


def resolve_station_input(raw_input, label="station"):
    """
    Resolves a station code ('PUNE'), picker format ('Pune Jn (PUNE)'),
    or city/station name ('Pune') using LOCAL SQLite/built-in directory FIRST (0 API calls!).
    Only touches the online search API if no local match exists.
    """
    text = (raw_input or "").strip()
    if not text:
        return None, f"Please enter a {label} code or name (e.g. PUNE or Pune)."

    # Picker format: "Pune Jn (PUNE)"
    paren = re.search(r"\(([A-Za-z0-9]{1,10})\)\s*$", text)
    if paren:
        return paren.group(1).upper(), None

    # Exact short station code (1-5 alphanumeric characters, no spaces)
    if re.match(r"^[A-Za-z0-9]{1,5}$", text):
        # Check if it's a city name like "Pune" or "Kota" vs code
        local_hits = db_manager.search_local_stations(text, limit=5)
        for code, _ in local_hits:
            if code.upper() == text.upper():
                return code.upper(), None
        return text.upper(), None

    # Search local offline directory & city-tagged built-in stations FIRST (0 API calls!)
    local_hits = db_manager.search_stations_with_city(text, limit=15)
    if local_hits:
        low = text.lower()
        for code, name, _ in local_hits:
            if code.lower() == low or name.lower() == low:
                return code.upper(), None
        return local_hits[0][0].upper(), None

    # Fallback: online search (cached for 7 days)
    res = lookup_trains_or_stations("stations", text, prefer_offline=False)
    if "error" in res:
        return None, res["error"]
    rows = res.get("rows", [])
    if not rows:
        return None, f"No station found matching '{text}'. Try a station code like PUNE or CSMT."
    return rows[0]["values"][0].upper(), None


def lookup_trains_or_stations(kind, raw_query, prefer_offline=True):
    """
    Searches trains or stations. Uses offline SQLite directory FIRST (0 API calls!).
    Falls back to cached online lookup only if offline directory isn't synced yet.
    """
    query, err = validators.validate_search_query(raw_query)
    if err:
        return {"error": err}

    t_cnt, s_cnt = db_manager.get_directory_counts()
    if prefer_offline:
        if kind == "trains" and t_cnt > 0:
            hits = db_manager.search_local_trains(query)
            db_manager.increment_stat("cache_hits")
            rows = [{"values": (num, name, "Offline Directory"), "tag": "normal"} for num, name in hits]
            return {"rows": rows, "raw": None, "source_badge": f"OFFLINE (0 API CALLS)"}
        if kind == "stations" and (s_cnt > 0 or db_manager.search_local_stations(query)):
            hits = db_manager.search_local_stations(query)
            if s_cnt > 0 or hits:
                db_manager.increment_stat("cache_hits")
                label = "Offline Directory" if s_cnt > 0 else "Built-in Station"
                rows = [{"values": (code, name, label), "tag": "normal"} for code, name in hits]
                return {"rows": rows, "raw": None, "source_badge": "OFFLINE (0 API CALLS)"}

    cache_key = f"lookup_{kind}_{query.lower()}"
    cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["lookup"])
    if cached:
        return {"rows": formatters.parse_lookup_results(kind, cached), "raw": cached, "source_badge": f"CACHED ({age})"}

    response = (
        railradar_client.search_trains_lookup(query)
        if kind == "trains"
        else railradar_client.search_stations_lookup(query)
    )
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    return {
        "rows": formatters.parse_lookup_results(kind, response),
        "raw": response,
        "source_badge": "ONLINE SEARCH",
    }


def get_train_schedule(raw_train_number, halts_only=True, force_refresh=False):
    train_no, err = validators.validate_train_number(raw_train_number)
    if err:
        return {"error": err}

    cache_key = f"schedule_{train_no}_halts_{int(halts_only)}"
    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["schedule"])
        if cached:
            summary, stops, rows, export_rows = formatters.parse_train_schedule(train_no, cached)
            db_manager.add_recent_search("Schedule", train_no)
            return {
                "summary": summary,
                "stops": stops,
                "rows": rows,
                "export_rows": export_rows,
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = railradar_client.fetch_train_schedule(train_no, halts_only=halts_only)
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    db_manager.add_recent_search("Schedule", train_no)
    summary, stops, rows, export_rows = formatters.parse_train_schedule(train_no, response)
    return {
        "summary": summary,
        "stops": stops,
        "rows": rows,
        "export_rows": export_rows,
        "raw": response,
        "source_badge": "API FRESH",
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
    cache_key = f"between_{src}_{dst}_{date_str or 'any'}_{api_type or 'all'}_city{int(by_city)}_live{int(include_live)}"
    ttl = CACHE_TTL_MINUTES["live_train"] if include_live else CACHE_TTL_MINUTES["between"]

    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=ttl)
        if cached:
            meta, cards = formatters.parse_trains_between(cached, src, dst)
            db_manager.add_recent_search("Route", f"{src} -> {dst}")
            return {
                "from": src,
                "to": dst,
                "date": date_str or "All Days",
                "meta": meta,
                "cards": cards,
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = railradar_client.fetch_trains_between(
        src, dst, date=date_str, train_type=api_type, by_city=by_city, include_live=include_live
    )
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    db_manager.add_recent_search("Route", f"{src} -> {dst}")
    meta, cards = formatters.parse_trains_between(response, src, dst)
    return {
        "from": src,
        "to": dst,
        "date": date_str or "All Days",
        "meta": meta,
        "cards": cards,
        "raw": response,
        "source_badge": "LIVE ENRICHED" if include_live else "API FRESH",
    }


def get_coach_composition(raw_train_number, raw_station="", force_refresh=False):
    train_no, err = validators.validate_train_number(raw_train_number)
    if err:
        return {"error": err}

    station_code = None
    if (raw_station or "").strip():
        station_code, err = resolve_station_input(raw_station, "station")
        if err:
            return {"error": err}

    cache_key = f"coaches_{train_no}_{station_code or 'all'}"
    fallback_name = db_manager.get_local_train_name(train_no)

    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["coaches"])
        if cached:
            parsed = formatters.parse_coach_layout(train_no, cached, station_code, fallback_name)
            return {"data": parsed, "raw": cached, "source_badge": f"CACHED ({age})"}

    response = (
        railradar_client.fetch_station_coach_position(train_no, station_code)
        if station_code
        else railradar_client.fetch_coach_layout(train_no)
    )
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    parsed = formatters.parse_coach_layout(train_no, response, station_code, fallback_name)
    return {"data": parsed, "raw": response, "source_badge": "API FRESH"}


def get_delay_report(raw_train_number, force_refresh=False):
    train_no, err = validators.validate_train_number(raw_train_number)
    if err:
        return {"error": err}

    cache_key = f"delay_report_{train_no}"
    fallback_name = db_manager.get_local_train_name(train_no)

    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["delay_report"])
        if cached:
            return {
                "data": formatters.parse_delay_report(train_no, cached, fallback_name),
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = railradar_client.fetch_delay_report(train_no)
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    return {
        "data": formatters.parse_delay_report(train_no, response, fallback_name),
        "raw": response,
        "source_badge": "API FRESH",
    }


def plan_multi_stop_journey(raw_from, raw_via, raw_to, raw_date="", max_transfers=1, by_city=False, raw_depart_after=""):
    src, err = resolve_station_input(raw_from, "origin station")
    if err:
        return {"error": err}
    dst, err = resolve_station_input(raw_to, "destination station")
    if err:
        return {"error": err}

    stops = [src]
    if (raw_via or "").strip():
        via, err = resolve_station_input(raw_via, "via station")
        if err:
            return {"error": err}
        if via in (src, dst):
            return {"error": "Via station must be different from origin and destination."}
        stops.append(via)
    stops.append(dst)

    if len(stops) == 2 and src == dst:
        return {"error": "Origin and destination stations cannot be the same."}

    date_str, err = validators.validate_optional_date(raw_date)
    if err:
        return {"error": err}
    dep_after, err = validators.validate_optional_time(raw_depart_after)
    if err:
        return {"error": err}

    cache_key = f"journey_{'_'.join(stops)}_{date_str or 'today'}_t{max_transfers}_c{int(by_city)}_{dep_after or 'any'}"
    cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["journey_plan"])
    if cached:
        return {
            "stops": stops,
            "itineraries": formatters.parse_journey_plan(cached),
            "raw": cached,
            "source_badge": f"CACHED ({age})",
        }

    response = railradar_client.plan_journey(
        stops=stops, date=date_str, max_transfers=max_transfers, by_city=by_city, depart_after=dep_after
    )
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    return {
        "stops": stops,
        "itineraries": formatters.parse_journey_plan(response),
        "raw": response,
        "source_badge": "API FRESH",
    }


def build_comparison_text(selected_cards):
    if len(selected_cards) < 2:
        return "Check 'Compare' on at least 2 train cards to compare them side by side."

    lines = [
        "TRAIN COMPARISON",
        "=" * 94,
        f"{'Train':<8} {'Name':<30} {'Dep':<7} {'Arr':<7} {'Duration':<10} {'Dist':<9} {'Runs On'}",
        "-" * 94,
    ]
    fastest = None
    earliest = None
    for card in selected_cards:
        t_no = card["train_number"]
        name = card["train_name"]
        short = (name[:27] + "...") if len(name) > 30 else name
        lines.append(
            f"{t_no:<8} {short:<30} {card['dep_time']:<7} {card['arr_time']:<7} "
            f"{card['duration_text']:<10} {card['distance_text']:<9} {card['runs_on']}"
        )
        if card["duration_mins"] is not None and (fastest is None or card["duration_mins"] < fastest["duration_mins"]):
            fastest = card
        if card["dep_sort"] < 9999 and (earliest is None or card["dep_sort"] < earliest["dep_sort"]):
            earliest = card

    lines.append("=" * 94)
    if fastest:
        lines.append(f"Fastest Option    : {fastest['train_number']} - {fastest['train_name']} ({fastest['duration_text']})")
    if earliest:
        lines.append(f"Earliest Departure: {earliest['train_number']} - {earliest['train_name']} (Departs {earliest['dep_time']})")
    return "\n".join(lines)


def export_schedule_csv(train_number, export_rows):
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    filepath = os.path.join(EXPORTS_DIR, f"schedule_{train_number}.csv")
    if not export_rows:
        return None, "No route stops available to export."
    with open(filepath, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(export_rows[0].keys()))
        writer.writeheader()
        writer.writerows(export_rows)
    return filepath, None
