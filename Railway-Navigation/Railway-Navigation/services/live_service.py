from datetime import datetime
from api import railradar_client
from config import CACHE_TTL_MINUTES
from database import db_manager
from services import train_service
from utils import formatters, validators


def locate_train_live(raw_train_number, raw_date="", authoritative=False, force_refresh=False):
    train_no, err = validators.validate_train_number(raw_train_number)
    if err:
        return {"error": err}
    date_str, err = validators.validate_optional_date(raw_date)
    if err:
        return {"error": err}

    cache_key = f"live_{train_no}_{date_str or 'active'}"
    fallback_name = db_manager.get_local_train_name(train_no)

    # 3-minute cooldown cache prevents wasting paid API calls on accidental re-clicks
    if not force_refresh and not authoritative:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["live_train"])
        if cached:
            summary, stops, table_rows = formatters.parse_live_status(train_no, cached, fallback_name)
            db_manager.add_recent_search("Live Status", train_no)
            return {
                "summary": summary,
                "stops": stops,
                "rows": table_rows,
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = railradar_client.fetch_live_status(
        train_no, date=date_str, halts_only=True, authoritative=authoritative
    )
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    db_manager.add_recent_search("Live Status", train_no)
    summary, stops, table_rows = formatters.parse_live_status(train_no, response, fallback_name)
    now_t = datetime.now().strftime("%H:%M")
    badge = f"LIVE ({now_t})" if summary["is_live"] is not False else f"TIMETABLE ({now_t})"
    return {
        "summary": summary,
        "stops": stops,
        "rows": table_rows,
        "raw": response,
        "source_badge": badge,
    }


def get_station_board(raw_station_input, mode="live", hours=4, include_intermediate=False, force_refresh=False):
    code, err = train_service.resolve_station_input(raw_station_input, "station")
    if err:
        return {"error": err}

    if mode == "timetable":
        cache_key = f"station_tt_{code}"
        ttl = CACHE_TTL_MINUTES["station_trains"]
    else:
        cache_key = f"station_live_{code}_{hours}h_pass{int(include_intermediate)}"
        ttl = CACHE_TTL_MINUTES["station_live"]

    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=ttl)
        if cached:
            summary, cards, rows = formatters.parse_station_board(code, cached, mode=mode)
            db_manager.add_recent_search("Station Board", code)
            return {
                "summary": summary,
                "cards": cards,
                "rows": rows,
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = (
        railradar_client.fetch_station_timetable(code)
        if mode == "timetable"
        else railradar_client.fetch_station_board(code, hours=hours, include_intermediate=include_intermediate)
    )
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    db_manager.add_recent_search("Station Board", code)
    summary, cards, rows = formatters.parse_station_board(code, response, mode=mode)
    return {
        "summary": summary,
        "cards": cards,
        "rows": rows,
        "raw": response,
        "source_badge": "TIMETABLE" if mode == "timetable" else f"LIVE ({datetime.now().strftime('%H:%M')})",
    }


def get_disruptions(exception_type="all", force_refresh=False):
    cache_key = f"exceptions_{exception_type}"
    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["exceptions"])
        if cached:
            return {
                "data": formatters.parse_exceptions(cached),
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = railradar_client.fetch_train_exceptions(exception_type=exception_type)
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    return {
        "data": formatters.parse_exceptions(response),
        "raw": response,
        "source_badge": f"LIVE ({datetime.now().strftime('%H:%M')})",
    }


def check_pnr(raw_pnr, force_refresh=False):
    pnr, err = validators.validate_pnr(raw_pnr)
    if err:
        return {"error": err}

    cache_key = f"pnr_{pnr}"
    if not force_refresh:
        cached, age = db_manager.get_cache(cache_key, max_age_minutes=CACHE_TTL_MINUTES["pnr"])
        if cached:
            db_manager.add_recent_search("PNR", pnr)
            return {
                "data": formatters.parse_pnr_status(pnr, cached),
                "raw": cached,
                "source_badge": f"CACHED ({age})",
            }

    response = railradar_client.fetch_pnr_status(pnr)
    if "error" in response:
        return response

    db_manager.save_cache(cache_key, response)
    db_manager.add_recent_search("PNR", pnr)
    return {
        "data": formatters.parse_pnr_status(pnr, response),
        "raw": response,
        "source_badge": f"LIVE ({datetime.now().strftime('%H:%M')})",
    }
