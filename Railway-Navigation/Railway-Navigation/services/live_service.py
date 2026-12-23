from datetime import datetime
from api import railradar_client
from database import db_manager
from services import train_service
from utils import formatters, validators


def locate_train_live(raw_train_number, raw_date="", authoritative=False):
    train_no, err = validators.validate_train_number(raw_train_number)
    if err:
        return {"error": err}

    date_str, err = validators.validate_optional_date(raw_date)
    if err:
        return {"error": err}

    response = railradar_client.fetch_live_status(
        train_no, date=date_str, halts_only=True, authoritative=authoritative
    )
    if "error" in response:
        return response

    # Use locally cached train name as fallback if /live omits train.name (0 extra API calls)
    cached_name = db_manager.get_cached_train_name(train_no)
    summary, rows = formatters.parse_live_status(train_no, response, fallback_train_name=cached_name)

    db_manager.add_recent_search("Live Status", train_no)
    checked_at = datetime.now().strftime("%H:%M:%S")
    badge = f"LIVE • {checked_at}" if summary["is_live"] is not False else f"TIMETABLE • {checked_at}"
    return {
        "summary": summary,
        "rows": rows,
        "raw": response,
        "source_badge": badge,
    }


def get_station_live_board(raw_station_input, hours=4, include_intermediate=False):
    code, err = train_service.resolve_station_input(raw_station_input, "station")
    if err:
        return {"error": err}

    response = railradar_client.fetch_station_board(
        code, hours=hours, include_intermediate=include_intermediate
    )
    if "error" in response:
        return response

    db_manager.add_recent_search("Station Board", code)
    summary, rows = formatters.parse_station_board(code, response)
    checked_at = datetime.now().strftime("%H:%M:%S")
    return {
        "summary": summary,
        "rows": rows,
        "raw": response,
        "source_badge": f"LIVE BOARD • {checked_at}",
    }
