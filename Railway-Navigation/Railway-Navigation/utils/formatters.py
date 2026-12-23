"""
Comprehensive RailRadar v1 API response parsers.

Handles RailRadar's nested v1 objects (train.*, station.*, from.*, to.*,
currentLocation.*, nextHalt.*, stop.*, live.*), ISO 8601 timestamps,
minutes-since-midnight integers, runningDaysBitmap, and flat fallback keys.
Never fabricates missing railway data—displays '--' or 'Data Unavailable'.
"""

import re
from datetime import datetime

UNAVAILABLE = "Data Unavailable"
ALL_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def pick(obj, *keys, default=None):
    """Returns the first non-empty value found across dot-paths or plain keys."""
    if not isinstance(obj, dict):
        return default
    for key in keys:
        if "." in key:
            cur = obj
            for part in key.split("."):
                if isinstance(cur, dict) and part in cur:
                    cur = cur[part]
                else:
                    cur = None
                    break
            if cur not in (None, "", [], {}):
                return cur
        else:
            val = obj.get(key)
            if val not in (None, "", [], {}):
                return val
    return default


def unwrap_data(response):
    """Unwraps RailRadar's {success, data, meta} envelope."""
    if not isinstance(response, dict):
        return response, {}
    meta = response.get("meta") if isinstance(response.get("meta"), dict) else {}
    data = response.get("data", response)
    return data, meta


def format_time(value):
    """
    Converts ISO timestamps ('2026-11-02T11:52:00+05:30'), HH:MM:SS,
    or minutes-from-midnight integers (712 -> '11:52') into clean 'HH:MM'.
    """
    if value in (None, "", "--", UNAVAILABLE):
        return "--"

    if isinstance(value, (int, float)):
        mins = int(round(value))
        if 0 <= mins < 10000:
            mins = mins % 1440
            return f"{mins // 60:02d}:{mins % 60:02d}"
        return str(value)

    text = str(value).strip()
    if not text:
        return "--"

    # Match ISO 8601 datetime: 2026-11-02T11:52:00+05:30
    iso_match = re.search(r"T(\d{2}:\d{2})", text)
    if iso_match:
        return iso_match.group(1)

    # Match HH:MM:SS or HH:MM
    hhmm = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", text)
    if hhmm:
        return f"{int(hhmm.group(1)):02d}:{hhmm.group(2)}"

    return text


def format_timestamp(value):
    """Formats an ISO timestamp like '2026-11-02T19:15:00+05:30' into '02 Nov, 19:15'."""
    if value in (None, "", "--", UNAVAILABLE):
        return UNAVAILABLE
    text = str(value).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M")
    except ValueError:
        return text


def format_delay(delay_val):
    """Returns (label, severity_tag) for a delay value."""
    if delay_val in (None, "", UNAVAILABLE):
        return UNAVAILABLE, "neutral"

    minutes = None
    if isinstance(delay_val, (int, float)):
        minutes = int(round(delay_val))
    elif isinstance(delay_val, str):
        cleaned = delay_val.strip().lower()
        if cleaned in ("on time", "right time", "rt", "0", "0m", "0 min", "ontime"):
            return "On Time", "ontime"
        match = re.search(r"-?\d+", cleaned)
        if match:
            minutes = int(match.group(0))
        else:
            return delay_val.strip(), "neutral"

    if minutes is None:
        return str(delay_val), "neutral"
    if minutes <= 0:
        return "On Time", "ontime"
    if minutes < 15:
        return f"+{minutes} min", "minor_delay"
    if minutes < 60:
        return f"+{minutes} min", "delayed"

    hrs, mins = divmod(minutes, 60)
    return (f"+{hrs}h {mins}m" if mins else f"+{hrs}h"), "delayed"


def format_duration(val):
    """Converts duration in minutes (e.g. 190 -> '3h 10m') or string into clean text."""
    if val in (None, "", "--", UNAVAILABLE):
        return "--"
    if isinstance(val, (int, float)):
        total = int(round(val))
        if total < 0:
            return "--"
        hrs, mins = divmod(total, 60)
        return f"{hrs}h {mins:02d}m"
    text = str(val).strip()
    if text.isdigit():
        hrs, mins = divmod(int(text), 60)
        return f"{hrs}h {mins:02d}m"
    # Handle "03:10" -> "3h 10m"
    hhmm = re.match(r"^(\d{1,2}):(\d{2})$", text)
    if hhmm:
        return f"{int(hhmm.group(1))}h {hhmm.group(2)}m"
    return text


def parse_duration_to_minutes(val):
    """Parses duration into integer minutes for sorting & comparison."""
    if isinstance(val, (int, float)):
        return int(round(val))
    if not isinstance(val, str):
        return None
    text = val.strip().lower()
    if text.isdigit():
        return int(text)
    h_m = re.match(r"^(\d+)\s*h(?:\s*(\d+)\s*m)?$", text)
    if h_m:
        return int(h_m.group(1)) * 60 + int(h_m.group(2) or 0)
    hhmm = re.match(r"^(\d{1,2}):(\d{2})$", text)
    if hhmm:
        return int(hhmm.group(1)) * 60 + int(hhmm.group(2))
    return None


def compute_duration_minutes(dep_str, arr_str, from_day=None, to_day=None):
    """Computes journey duration in minutes from HH:MM departure & arrival strings."""
    dep_clean = format_time(dep_str)
    arr_clean = format_time(arr_str)
    m1 = re.match(r"^(\d{2}):(\d{2})$", dep_clean)
    m2 = re.match(r"^(\d{2}):(\d{2})$", arr_clean)
    if not (m1 and m2):
        return None
    dep_mins = int(m1.group(1)) * 60 + int(m1.group(2))
    arr_mins = int(m2.group(1)) * 60 + int(m2.group(2))

    day_diff = 0
    if isinstance(from_day, int) and isinstance(to_day, int) and to_day >= from_day:
        day_diff = to_day - from_day
    elif arr_mins < dep_mins:
        day_diff = 1

    total = day_diff * 1440 + (arr_mins - dep_mins)
    return total if total > 0 else None


def parse_running_days_list(days_val, bitmap=None):
    """
    Normalizes RailRadar running days (list, dict, {days: [...]}, string, or 7-bit bitmap)
    into a standardized list of active 3-letter day names from ['Mon'..'Sun'].
    """
    day_lookup = {
        "mon": "Mon", "monday": "Mon",
        "tue": "Tue", "tuesday": "Tue",
        "wed": "Wed", "wednesday": "Wed",
        "thu": "Thu", "thursday": "Thu",
        "fri": "Fri", "friday": "Fri",
        "sat": "Sat", "saturday": "Sat",
        "sun": "Sun", "sunday": "Sun",
    }

    if isinstance(days_val, dict):
        if isinstance(days_val.get("days"), list):
            days_val = days_val["days"]
        else:
            active = []
            for k, v in days_val.items():
                norm = day_lookup.get(str(k).strip().lower())
                if norm and v:
                    active.append(norm)
            if active:
                return [d for d in ALL_DAYS if d in active]

    if isinstance(days_val, list):
        active = []
        for item in days_val:
            norm = day_lookup.get(str(item).strip().lower()[:3])
            if norm:
                active.append(norm)
        if active:
            return [d for d in ALL_DAYS if d in active]

    if isinstance(days_val, str):
        low = days_val.strip().lower()
        if "daily" in low or "all" in low:
            return list(ALL_DAYS)
        active = [d for d in ALL_DAYS if d.lower() in low]
        if active:
            return active

    # Decode runningDaysBitmap (127 = all 7 days; bit order Sun..Sat or Mon..Sun)
    if isinstance(bitmap, int) and bitmap > 0:
        if bitmap >= 127:
            return list(ALL_DAYS)
        # Standard Indian Railways bitmap: bit 0 = Sun, 1 = Mon, ..., 6 = Sat
        sun_first = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        active = [sun_first[i] for i in range(7) if (bitmap & (1 << i))]
        return [d for d in ALL_DAYS if d in active]

    return []


def format_running_days_text(active_days):
    if not active_days:
        return "--"
    if len(active_days) == 7:
        return "Daily"
    return ", ".join(active_days)


def format_distance(dist_val):
    if dist_val in (None, "", "--"):
        return "--"
    if isinstance(dist_val, (int, float)):
        val = int(dist_val) if float(dist_val).is_integer() else round(float(dist_val), 1)
        return f"{val} km"
    text = str(dist_val).strip()
    return text if "km" in text.lower() else f"{text} km"


def format_platform(pf_val):
    if pf_val in (None, "", "--", "?", "0", 0, UNAVAILABLE):
        return "--"
    text = str(pf_val).strip()
    return text if text else "--"


def _find_first_list(data, candidate_keys):
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    for key in candidate_keys:
        val = pick(data, key)
        if isinstance(val, list):
            return val
    return []


def _extract_station_pair(obj):
    """Extracts (name, code) from a station object or stop dictionary."""
    if not isinstance(obj, dict):
        return None, None
    st_obj = obj.get("station") if isinstance(obj.get("station"), dict) else {}
    name = pick(st_obj, "name", "stationName", "station_name") or pick(
        obj, "stationName", "station_name", "name", "fromStationName"
    )
    code = pick(st_obj, "code", "stationCode", "station_code") or pick(
        obj, "stationCode", "station_code", "code", "fromStationCode"
    )
    if isinstance(name, dict):
        code = code or name.get("code")
        name = name.get("name")
    return (str(name).strip() if name else None), (str(code).strip().upper() if code else None)


def _format_station_label(name, code):
    if name and code:
        if code.upper() in name.upper():
            return name
        return f"{name} ({code})"
    return name or code or UNAVAILABLE


# =============================================================================
# 1. PARSE LIVE TRAIN STATUS (/v1/trains/{number}/live)
# =============================================================================
def parse_live_status(train_number, response, fallback_train_name=None):
    data, meta = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    train_obj = data.get("train") if isinstance(data.get("train"), dict) else {}
    cur_loc = data.get("currentLocation") or data.get("current_location") or {}
    if not isinstance(cur_loc, dict):
        cur_loc = {}
    next_halt = data.get("nextHalt") or data.get("next_halt") or data.get("nextStop") or {}
    if not isinstance(next_halt, dict):
        next_halt = {}

    train_no = str(
        pick(train_obj, "number", "trainNumber", "train_number")
        or pick(data, "trainNumber", "train_number", "number", default=train_number)
    )
    train_name = (
        pick(train_obj, "name", "trainName", "train_name", "fullName")
        or pick(data, "trainName", "train_name", "name")
        or fallback_train_name
        or UNAVAILABLE
    )
    train_type = (
        pick(train_obj, "type", "trainType", "category")
        or pick(data, "type", "trainType", "category")
        or ""
    )

    is_live = data.get("isLive")
    tracking_mode = pick(data, "trackingMode", "tracking_mode", "source")
    start_date = pick(data, "startDate", "journeyDate", "date")

    # Parse route stops FIRST so we can infer missing summary fields accurately from real stops
    raw_stops = _find_first_list(data, ["route", "stops", "stations", "schedule", "liveRoute"])
    rows = []
    passed_count = 0
    current_stop_info = None
    first_upcoming_info = None
    last_departed_info = None

    for idx, stop in enumerate(raw_stops, start=1):
        if not isinstance(stop, dict):
            continue
        st_name, st_code = _extract_station_pair(stop)
        st_name = st_name or "--"
        st_code = st_code or "--"

        sch_arr = format_time(pick(stop, "scheduledArrival", "scheduled_arrival", "arrival", "schArr", "schedule.arrival"))
        act_arr = format_time(pick(stop, "actualArrival", "expectedArrival", "estimatedArrival", "actArr", "eta", "live.arrival"))
        sch_dep = format_time(pick(stop, "scheduledDeparture", "scheduled_departure", "departure", "schDep", "schedule.departure"))
        act_dep = format_time(pick(stop, "actualDeparture", "expectedDeparture", "estimatedDeparture", "actDep", "etd", "live.departure"))

        stop_delay_raw = pick(
            stop,
            "delayMinutes", "delay_minutes", "delay",
            "arrivalDelay", "departureDelay",
            "arrivalDelayMinutes", "departureDelayMinutes",
            "live.delayMinutes", "live.delay",
        )
        stop_delay_text, stop_tag = format_delay(stop_delay_raw)
        if stop_delay_text == UNAVAILABLE:
            stop_delay_text = "--"

        pf = format_platform(pick(stop, "platform", "platformNumber", "platform_number", "live.platform"))
        dist = format_distance(pick(stop, "distance", "distanceKm", "distance_km", "distanceFromSourceKm"))
        raw_status = str(pick(stop, "status", "stopStatus", "live.status", default="--"))
        provenance = pick(stop, "provenance")
        status_display = raw_status.replace("-", " ").title() if raw_status != "--" else "--"
        if provenance == "observed" and status_display != "--":
            status_display = f"{status_display} ✓"

        st_lower = raw_status.lower()
        row_tag = "normal"
        stop_snapshot = {
            "name": st_name,
            "code": st_code,
            "eta": act_arr if act_arr != "--" else sch_arr,
            "pf": pf,
            "delay_raw": stop_delay_raw,
            "status": status_display,
        }

        if any(k in st_lower for k in ("current", "at-station", "at station", "arrived", "running")):
            row_tag = "current"
            passed_count += 1
            current_stop_info = stop_snapshot
        elif any(k in st_lower for k in ("departed", "crossed", "passed", "completed")):
            row_tag = "passed"
            passed_count += 1
            last_departed_info = stop_snapshot
        else:
            if first_upcoming_info is None and st_lower not in ("cancelled", "skipped"):
                first_upcoming_info = stop_snapshot
            if stop_tag == "delayed":
                row_tag = "delayed"
            elif stop_tag == "ontime":
                row_tag = "ontime"

        rows.append({
            "values": (
                str(pick(stop, "sequence", "stopNumber", "seq", default=idx)),
                st_name,
                st_code,
                sch_arr,
                act_arr,
                sch_dep,
                act_dep,
                stop_delay_text,
                pf,
                dist,
                status_display,
            ),
            "tag": row_tag,
        })

    # Current location resolution
    loc_name, loc_code = _extract_station_pair(cur_loc)
    if not loc_name and not loc_code:
        loc_name = pick(data, "currentStationName", "current_station_name", "currentStation", "current_station")
        loc_code = pick(data, "currentStationCode", "current_station_code")
        if isinstance(loc_name, dict):
            loc_code = loc_code or loc_name.get("code")
            loc_name = loc_name.get("name")

    if not loc_name and not loc_code:
        fallback_stop = current_stop_info or last_departed_info
        if fallback_stop:
            loc_name, loc_code = fallback_stop["name"], fallback_stop["code"]

    location_text = _format_station_label(loc_name, loc_code)

    # Next halt resolution
    next_name, next_code = _extract_station_pair(next_halt)
    next_eta = format_time(
        pick(next_halt, "expectedArrival", "eta", "estimatedArrival", "scheduledArrival", "arrival")
    )
    if not next_name and not next_code and first_upcoming_info:
        next_name = first_upcoming_info["name"]
        next_code = first_upcoming_info["code"]
        next_eta = first_upcoming_info["eta"]

    if next_name or next_code:
        next_label = _format_station_label(next_name, next_code)
        if next_eta and next_eta != "--":
            next_label = f"{next_label}  •  ETA {next_eta}"
    else:
        next_label = UNAVAILABLE

    # Delay resolution
    raw_delay = pick(
        data,
        "delayMinutes", "delay_minutes", "overallDelayMinutes", "delay",
        "currentLocation.delayMinutes", "currentLocation.delay",
        "live.delayMinutes", "live.delay",
    )
    if raw_delay is None:
        ref_stop = current_stop_info or last_departed_info or first_upcoming_info
        if ref_stop and ref_stop["delay_raw"] is not None:
            raw_delay = ref_stop["delay_raw"]
    delay_text, delay_tag = format_delay(raw_delay)

    # Platform resolution
    pf_val = (
        pick(cur_loc, "platform", "platformNumber", "platform_number")
        or pick(next_halt, "platform", "platformNumber", "platform_number")
        or pick(data, "platform", "platformNumber", "platform_number")
    )
    if not pf_val:
        for st in (current_stop_info, first_upcoming_info, last_departed_info):
            if st and st["pf"] != "--":
                pf_val = st["pf"]
                break
    platform_text = format_platform(pf_val)
    if platform_text == "--":
        platform_text = UNAVAILABLE

    # Status message
    status_msg = pick(
        data,
        "statusMessage", "status_message", "runningStatus", "running_status",
        "message", "status", "currentStatus", "currentLocation.status",
        default=UNAVAILABLE,
    )
    if isinstance(status_msg, dict):
        status_msg = pick(status_msg, "message", "text", "label", "status", default=UNAVAILABLE)
    status_str = str(status_msg).replace("-", " ").strip()
    if status_str.islower() and status_str != UNAVAILABLE.lower():
        status_str = status_str.title()

    speed = pick(cur_loc, "speedKmh", "speed_kmh", "speed")
    speed_text = f"{int(round(speed))} km/h" if isinstance(speed, (int, float)) else None

    updated_raw = (
        pick(data, "lastUpdatedAt", "lastUpdated", "last_updated", "updatedAt", "updated_at")
        or pick(meta, "timestamp")
    )
    updated_at = format_timestamp(updated_raw)

    # Progress fraction 0.0 -> 1.0
    seg_prog = pick(cur_loc, "segmentProgress", "progress")
    if rows:
        progress_ratio = min(1.0, max(0.0, passed_count / len(rows)))
        if isinstance(seg_prog, (int, float)) and 0.0 <= seg_prog <= 1.0 and passed_count < len(rows):
            progress_ratio = min(1.0, (passed_count + seg_prog) / len(rows))
    else:
        progress_ratio = float(seg_prog) if isinstance(seg_prog, (int, float)) else 0.0

    # Source / Destination from first & last stops
    route_span = ""
    if len(rows) >= 2:
        route_span = f"{rows[0]['values'][1]} ({rows[0]['values'][2]})  →  {rows[-1]['values'][1]} ({rows[-1]['values'][2]})"

    # Exceptions (cancellations / diversions / reschedules)
    alerts = []
    exceptions = data.get("exceptions") or []
    if isinstance(exceptions, list):
        for exc in exceptions:
            if isinstance(exc, dict):
                exc_type = pick(exc, "type", default="Alert")
                exc_msg = pick(exc, "message", "description", "reason")
                resch = exc.get("rescheduled")
                if isinstance(resch, dict):
                    orig = resch.get("originalTime", "")
                    new_t = resch.get("newTime", "")
                    new_d = resch.get("newDate", "")
                    exc_msg = exc_msg or f"Rescheduled from {orig} to {new_t} {new_d}".strip()
                alerts.append(f"{str(exc_type).upper()}: {exc_msg}" if exc_msg else str(exc_type).upper())
            elif exc:
                alerts.append(str(exc))

    summary = {
        "train_number": train_no,
        "train_name": str(train_name),
        "train_type": str(train_type),
        "route_span": route_span,
        "location": location_text,
        "status": status_str,
        "is_live": is_live,
        "tracking_mode": str(tracking_mode) if tracking_mode else "",
        "start_date": str(start_date) if start_date else "",
        "delay_text": delay_text,
        "delay_tag": delay_tag,
        "platform": platform_text,
        "next_halt": next_label,
        "speed": speed_text,
        "updated_at": updated_at,
        "progress_ratio": progress_ratio,
        "passed_stops": passed_count,
        "total_stops": len(rows),
        "alerts": alerts,
    }
    return summary, rows


# =============================================================================
# 2. PARSE TRAIN SCHEDULE (/v1/trains/{number})
# =============================================================================
def parse_train_schedule(train_number, response):
    data, _ = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    train_obj = data.get("train") if isinstance(data.get("train"), dict) else data
    train_no = str(
        pick(train_obj, "number", "trainNumber", "train_number")
        or pick(data, "trainNumber", "train_number", "number", default=train_number)
    )
    train_name = str(
        pick(train_obj, "name", "trainName", "train_name", "fullName")
        or pick(data, "trainName", "train_name", "name", default=UNAVAILABLE)
    )
    train_type = str(
        pick(train_obj, "type", "trainType", "train_type", "category")
        or pick(data, "type", "trainType", "category", default=UNAVAILABLE)
    )
    zone = pick(train_obj, "zone", "railwayZone") or pick(data, "zone") or ""
    classes_raw = pick(train_obj, "classes", "availableClasses") or pick(data, "classes")
    if isinstance(classes_raw, list):
        classes_text = ", ".join(str(c) for c in classes_raw)
    elif classes_raw:
        classes_text = str(classes_raw)
    else:
        classes_text = ""

    active_days = parse_running_days_list(
        pick(train_obj, "runningDays", "running_days", "runsOn", "days") or pick(data, "runningDays"),
        bitmap=pick(train_obj, "runningDaysBitmap") or pick(data, "runningDaysBitmap"),
    )

    raw_stops = _find_first_list(data, ["route", "stops", "schedule", "stations", "halts"])
    rows = []
    export_dicts = []
    last_distance = None
    first_dep = None
    last_arr = None
    first_day = None
    last_day = None

    for idx, stop in enumerate(raw_stops, start=1):
        if not isinstance(stop, dict):
            continue
        seq = str(pick(stop, "sequence", "stopNumber", "seq", default=idx))
        st_name, st_code = _extract_station_pair(stop)
        st_name = st_name or "--"
        st_code = st_code or "--"

        arr = format_time(pick(stop, "scheduledArrival", "arrival", "arrivalTime", "schArr"))
        dep = format_time(pick(stop, "scheduledDeparture", "departure", "departureTime", "schDep"))

        halt_raw = pick(stop, "haltMinutes", "haltDurationMinutes", "halt_minutes", "halt", "haltTime")
        if isinstance(halt_raw, (int, float)):
            halt = f"{int(halt_raw)}m" if int(halt_raw) > 0 else "--"
        else:
            halt = str(halt_raw) if halt_raw not in (None, "", "0") else "--"

        day_raw = pick(stop, "day", "arrivalDay", "departureDay", "dayNumber", "dayCount")
        day_str = str(day_raw) if day_raw not in (None, "") else "--"

        dist_raw = pick(stop, "distance", "distanceKm", "distance_km", "distanceFromSourceKm")
        if isinstance(dist_raw, (int, float)):
            last_distance = dist_raw
        dist = format_distance(dist_raw)
        pf = format_platform(pick(stop, "platform", "platformNumber", "platform_number"))

        if idx == 1:
            first_dep = dep if dep != "--" else arr
            first_day = int(day_raw) if isinstance(day_raw, int) else 1
        last_arr = arr if arr != "--" else dep
        if isinstance(day_raw, int):
            last_day = day_raw

        rows.append({
            "values": (seq, st_name, st_code, arr, dep, halt, day_str, dist, pf),
            "tag": "normal",
        })
        export_dicts.append({
            "Stop": seq,
            "Station": st_name,
            "Code": st_code,
            "Arrival": arr,
            "Departure": dep,
            "Halt": halt,
            "Day": day_str,
            "Distance": dist,
            "Platform": pf,
        })

    # Route span
    src_obj = pick(train_obj, "source", "fromStation", "origin") or pick(data, "source")
    dst_obj = pick(train_obj, "destination", "toStation") or pick(data, "destination")
    src_name = (
        src_obj.get("name") if isinstance(src_obj, dict)
        else pick(train_obj, "sourceStationName", "sourceName", "sourceStationCode")
    )
    src_code = (
        src_obj.get("code") if isinstance(src_obj, dict)
        else pick(train_obj, "sourceStationCode", "sourceCode")
    )
    dst_name = (
        dst_obj.get("name") if isinstance(dst_obj, dict)
        else pick(train_obj, "destinationStationName", "destinationName", "destinationStationCode")
    )
    dst_code = (
        dst_obj.get("code") if isinstance(dst_obj, dict)
        else pick(train_obj, "destinationStationCode", "destinationCode")
    )

    if not src_name and rows:
        src_name, src_code = rows[0]["values"][1], rows[0]["values"][2]
    if not dst_name and rows:
        dst_name, dst_code = rows[-1]["values"][1], rows[-1]["values"][2]

    route_text = f"{_format_station_label(src_name, src_code)}  →  {_format_station_label(dst_name, dst_code)}"

    # Duration & Total Distance
    dur_raw = (
        pick(train_obj, "travelTimeMinutes", "durationMinutes", "duration", "travelTime")
        or pick(data, "travelTimeMinutes", "durationMinutes", "duration")
    )
    if dur_raw is None and first_dep and last_arr:
        dur_raw = compute_duration_minutes(first_dep, last_arr, first_day, last_day)
    duration_text = format_duration(dur_raw)

    total_dist_raw = (
        pick(train_obj, "distanceKm", "totalDistanceKm", "distance", "totalDistance")
        or pick(data, "distanceKm", "totalDistance", "distance")
        or last_distance
    )
    total_distance = format_distance(total_dist_raw)

    summary = {
        "train_number": train_no,
        "train_name": train_name,
        "train_type": train_type,
        "zone": str(zone),
        "classes": classes_text,
        "route_text": route_text,
        "active_days": active_days,
        "runs_on": format_running_days_text(active_days),
        "duration": duration_text,
        "distance": total_distance,
        "total_stops": len(rows),
    }
    return summary, rows, export_dicts


# =============================================================================
# 3. PARSE TRAINS BETWEEN STATIONS (/v1/trains/between/{from}/{to})
# =============================================================================
def parse_trains_between(response, fallback_from="", fallback_to=""):
    """
    Parses RailRadar's /v1/trains/between/{from}/{to} into rich Train Card dicts.
    Supports nested {train: {number, name, type, runningDays}, from: {code, name, departure},
    to: {code, name, arrival}, duration, distance, live} AND flat schemas.
    """
    data, _ = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    header_from = data.get("from") if isinstance(data.get("from"), dict) else {}
    header_to = data.get("to") if isinstance(data.get("to"), dict) else {}
    route_from_label = _format_station_label(
        pick(header_from, "name", "stationName"),
        pick(header_from, "code", "stationCode", default=fallback_from),
    )
    route_to_label = _format_station_label(
        pick(header_to, "name", "stationName"),
        pick(header_to, "code", "stationCode", default=fallback_to),
    )

    raw_trains = _find_first_list(data, ["trains", "results", "items", "data"])
    cards = []

    for item in raw_trains:
        if not isinstance(item, dict):
            continue

        train_obj = item.get("train") if isinstance(item.get("train"), dict) else item
        from_obj = (
            item.get("from") if isinstance(item.get("from"), dict)
            else (item.get("fromStation") if isinstance(item.get("fromStation"), dict) else {})
        )
        to_obj = (
            item.get("to") if isinstance(item.get("to"), dict)
            else (item.get("toStation") if isinstance(item.get("toStation"), dict) else {})
        )
        live_obj = item.get("live") if isinstance(item.get("live"), dict) else {}

        t_no = str(
            pick(train_obj, "number", "trainNumber", "train_number", "trainNo")
            or pick(item, "trainNumber", "number", default="--")
        )
        t_name = str(
            pick(train_obj, "name", "trainName", "train_name", "fullName")
            or pick(item, "trainName", "name", default=UNAVAILABLE)
        )
        t_type = str(
            pick(train_obj, "type", "trainType", "category", "train_type")
            or pick(item, "type", "trainType", "category", default="Express")
        )

        # Departure details
        from_code = str(
            pick(from_obj, "code", "stationCode", "station_code")
            or pick(header_from, "code", default=fallback_from)
            or "--"
        ).upper()
        from_name = str(
            pick(from_obj, "name", "stationName", "station_name")
            or pick(header_from, "name", default=from_code)
        )
        dep_time = format_time(
            pick(from_obj, "departure", "scheduledDeparture", "departureTime", "time", "departureMinutes")
            or pick(item, "departureTime", "departure", "scheduledDeparture", "fromDeparture")
        )
        from_pf = format_platform(pick(from_obj, "platform", "platformNumber"))
        from_day = pick(from_obj, "day", "departureDay", "dayNumber")

        # Arrival details
        to_code = str(
            pick(to_obj, "code", "stationCode", "station_code")
            or pick(header_to, "code", default=fallback_to)
            or "--"
        ).upper()
        to_name = str(
            pick(to_obj, "name", "stationName", "station_name")
            or pick(header_to, "name", default=to_code)
        )
        arr_time = format_time(
            pick(to_obj, "arrival", "scheduledArrival", "arrivalTime", "time", "arrivalMinutes")
            or pick(item, "arrivalTime", "arrival", "scheduledArrival", "toArrival")
        )
        to_pf = format_platform(pick(to_obj, "platform", "platformNumber"))
        to_day = pick(to_obj, "day", "arrivalDay", "dayNumber")

        # Journey duration (prefer API value, fallback to calculated from dep/arr!)
        dur_raw = (
            pick(item, "durationMinutes", "travelTimeMinutes", "duration", "journeyDuration", "journeyTime")
            or pick(train_obj, "durationMinutes", "travelTimeMinutes", "duration")
        )
        dur_mins = parse_duration_to_minutes(dur_raw)
        if dur_mins is None:
            dur_mins = compute_duration_minutes(
                dep_time,
                arr_time,
                from_day if isinstance(from_day, int) else None,
                to_day if isinstance(to_day, int) else None,
            )
        dur_text = format_duration(dur_mins if dur_mins is not None else dur_raw)

        # Distance & intermediate stops
        dist_raw = pick(item, "distanceKm", "distance", "distance_km")
        if dist_raw is None:
            f_dist = pick(from_obj, "distance", "distanceKm")
            t_dist = pick(to_obj, "distance", "distanceKm")
            if isinstance(f_dist, (int, float)) and isinstance(t_dist, (int, float)) and t_dist > f_dist:
                dist_raw = round(t_dist - f_dist, 1)
        dist_text = format_distance(dist_raw)

        halts_raw = pick(item, "halts", "stopsCount", "intermediateStops", "stops")
        if isinstance(halts_raw, list):
            halts_count = len(halts_raw)
        elif isinstance(halts_raw, int):
            halts_count = halts_raw
        else:
            halts_count = None

        # Running days
        active_days = parse_running_days_list(
            pick(train_obj, "runningDays", "running_days", "runsOn", "days")
            or pick(item, "runningDays", "runsOn", "days"),
            bitmap=pick(train_obj, "runningDaysBitmap") or pick(item, "runningDaysBitmap"),
        )

        # Day offset indicator (+1 day, +2 days)
        day_offset = 0
        if isinstance(from_day, int) and isinstance(to_day, int) and to_day > from_day:
            day_offset = to_day - from_day
        elif dur_mins is not None and dep_time != "--":
            dep_h, dep_m = map(int, dep_time.split(":"))
            day_offset = (dep_h * 60 + dep_m + dur_mins) // 1440

        # Travel classes if available
        classes_raw = pick(train_obj, "classes", "availableClasses") or pick(item, "classes")
        classes = [str(c) for c in classes_raw] if isinstance(classes_raw, list) else []

        # Live enrichment status (when live=true)
        live_delay = pick(live_obj, "delayMinutes", "delay_minutes", "delay")
        live_status_raw = pick(live_obj, "status", "message", "type")
        live_pf = format_platform(pick(live_obj, "platform", "platformNumber"))
        if from_pf == "--" and live_pf != "--":
            from_pf = live_pf

        if live_delay is not None:
            live_text, live_tag = format_delay(live_delay)
        elif live_status_raw:
            live_text = str(live_status_raw).replace("-", " ").title()
            live_tag = "delayed" if "cancel" in live_text.lower() else "neutral"
        else:
            live_text, live_tag = "Scheduled", "neutral"

        # Sortable departure/arrival minutes
        dep_sort = 9999
        if re.match(r"^\d{2}:\d{2}$", dep_time):
            h, m = map(int, dep_time.split(":"))
            dep_sort = h * 60 + m
        arr_sort = 9999
        if re.match(r"^\d{2}:\d{2}$", arr_time):
            h, m = map(int, arr_time.split(":"))
            arr_sort = h * 60 + m

        cards.append({
            "train_number": t_no,
            "train_name": t_name,
            "train_type": t_type,
            "from_code": from_code,
            "from_name": from_name,
            "from_platform": from_pf,
            "dep_time": dep_time,
            "dep_sort": dep_sort,
            "to_code": to_code,
            "to_name": to_name,
            "to_platform": to_pf,
            "arr_time": arr_time,
            "arr_sort": arr_sort,
            "day_offset": day_offset,
            "duration_text": dur_text,
            "duration_mins": dur_mins,
            "distance_text": dist_text,
            "halts_count": halts_count,
            "active_days": active_days,
            "runs_on": format_running_days_text(active_days),
            "classes": classes,
            "live_text": live_text,
            "live_tag": live_tag,
        })

    meta_info = {
        "from_label": route_from_label,
        "to_label": route_to_label,
        "count": len(cards),
    }
    return meta_info, cards


# =============================================================================
# 4. PARSE LIVE STATION BOARD (/v1/stations/{code}/live)
# =============================================================================
def parse_station_board(station_code, response):
    data, meta = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    st_obj = data.get("station") if isinstance(data.get("station"), dict) else {}
    st_name = pick(st_obj, "name", "stationName") or pick(data, "stationName", "station_name", default=station_code)

    window = data.get("window") if isinstance(data.get("window"), dict) else {}
    win_text = f"{window.get('from', '--')} – {window.get('to', '--')}" if window else "--"

    trains = _find_first_list(data, ["trains", "arrivals", "departures", "board", "items"])
    rows = []

    for item in trains:
        if not isinstance(item, dict):
            continue
        train_obj = item.get("train") if isinstance(item.get("train"), dict) else item
        stop_obj = item.get("stop") if isinstance(item.get("stop"), dict) else item
        live_obj = item.get("live") if isinstance(item.get("live"), dict) else item

        t_no = str(pick(train_obj, "number", "trainNumber", "train_number", default="--"))
        t_name = str(pick(train_obj, "name", "trainName", "train_name", default=UNAVAILABLE))
        t_type = str(pick(train_obj, "type", "trainType", "category", default="--"))

        sch_arr = format_time(pick(stop_obj, "scheduledArrival", "arrival", "schArr"))
        sch_dep = format_time(pick(stop_obj, "scheduledDeparture", "departure", "schDep"))
        expected = format_time(
            pick(
                live_obj,
                "expectedArrivalTime", "expectedDepartureTime",
                "expectedArrival", "expectedDeparture",
                "eta", "etd", "actualArrival", "departedAt",
            )
        )
        delay_raw = pick(live_obj, "delayMinutes", "delay_minutes", "delay")
        delay_text, delay_tag = format_delay(delay_raw)
        if delay_text == UNAVAILABLE:
            delay_text = "--"

        pf = format_platform(
            pick(live_obj, "platform", "platformNumber")
            or pick(stop_obj, "platform", "platformNumber")
        )
        raw_status = str(pick(live_obj, "status", "type", "state", "message", default="--"))
        status_label = raw_status.replace("-", " ").title() if raw_status != "--" else "--"

        row_tag = "normal"
        st_low = raw_status.lower()
        if "cancel" in st_low:
            row_tag = "delayed"
        elif "at-station" in st_low or "arrived" in st_low:
            row_tag = "current"
        elif delay_tag == "delayed":
            row_tag = "delayed"
        elif delay_tag == "minor_delay":
            row_tag = "minor_delay"
        elif delay_tag == "ontime":
            row_tag = "ontime"

        rows.append({
            "values": (t_no, t_name, t_type, sch_arr, sch_dep, expected, delay_text, pf, status_label),
            "tag": row_tag,
        })

    summary = {
        "station_code": station_code.upper(),
        "station_name": str(st_name),
        "window": win_text,
        "count": len(rows),
        "updated_at": format_timestamp(pick(meta, "timestamp")),
    }
    return summary, rows


# =============================================================================
# 5. PARSE LOOKUP RESULTS (/v1/lookup/search/trains & /stations)
# =============================================================================
def parse_lookup_results(kind, response):
    data, _ = unwrap_data(response)
    items = data if isinstance(data, list) else _find_first_list(data, ["results", "trains", "stations", "items"])
    rows = []

    for item in items:
        if not isinstance(item, dict):
            continue
        if kind == "trains":
            code = str(pick(item, "number", "trainNumber", "train_number", "code", default="--"))
            name = str(pick(item, "name", "trainName", "train_name", default="--"))
            extra = str(pick(item, "type", "trainType", "category", "route", default="--"))
        else:
            code = str(pick(item, "code", "stationCode", "station_code", default="--")).upper()
            name = str(pick(item, "name", "stationName", "station_name", default="--"))
            city = pick(item, "city", "district")
            state = pick(item, "state", "zone")
            parts = [str(p) for p in (city, state) if p]
            extra = ", ".join(parts) if parts else "--"
        rows.append({"values": (code, name, extra), "tag": "normal"})
    return rows
