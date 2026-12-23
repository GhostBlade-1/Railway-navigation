"""
Complete RailRadar v1 API response parsers.

Covers every RailRadar endpoint used by the app:
  1. Live Train Status (/v1/trains/{number}/live)
  2. Train Schedule & Route (/v1/trains/{number})
  3. Trains Between Stations (/v1/trains/between/{from}/{to})
  4. Coach Layout & Platform Position (/v1/trains/{number}/coaches[/{station}])
  5. Historical Delay & Punctuality Report (/v1/trains/{number}/delay)
  6. Live Station Board & Full Station Timetable (/v1/stations/{code}/live & /trains)
  7. Cancellations & Diversions (/v1/trains/exceptions)
  8. Multi-Stop Journey Planner (POST /v1/journeys/plan)
  9. PNR Status (/v1/pnr/{pnr})
 10. Search / Lookup (/v1/lookup/search/...)

Never invents missing railway facts: missing values display as '--' or 'Not available'.
"""

import re
from datetime import datetime

UNAVAILABLE = "Not available"
ALL_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def pick(obj, *keys, default=None):
    """Returns the first non-empty value across dot-paths or plain keys."""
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
    if not isinstance(response, dict):
        return response, {}
    meta = response.get("meta") if isinstance(response.get("meta"), dict) else {}
    data = response.get("data", response)
    return data, meta


def format_time(value):
    """Formats ISO timestamps, HH:MM:SS, or minutes-since-midnight into clean 'HH:MM'."""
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

    iso = re.search(r"T(\d{2}:\d{2})", text)
    if iso:
        return iso.group(1)

    hhmm = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", text)
    if hhmm:
        return f"{int(hhmm.group(1)):02d}:{hhmm.group(2)}"
    return text


def format_timestamp(value):
    if value in (None, "", "--", UNAVAILABLE):
        return UNAVAILABLE
    text = str(value).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M")
    except ValueError:
        return text


def format_delay(delay_val):
    if delay_val in (None, "", UNAVAILABLE):
        return UNAVAILABLE, "neutral"
    minutes = None
    if isinstance(delay_val, (int, float)):
        minutes = int(round(delay_val))
    elif isinstance(delay_val, str):
        cleaned = delay_val.strip().lower()
        if cleaned in ("on time", "right time", "rt", "0", "0m", "0 min", "ontime"):
            return "On Time", "ontime"
        m = re.search(r"-?\d+", cleaned)
        if m:
            minutes = int(m.group(0))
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
    hhmm = re.match(r"^(\d{1,2}):(\d{2})$", text)
    if hhmm:
        return f"{int(hhmm.group(1))}h {hhmm.group(2)}m"
    return text


def parse_duration_to_minutes(val):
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
    dep_c = format_time(dep_str)
    arr_c = format_time(arr_str)
    m1 = re.match(r"^(\d{2}):(\d{2})$", dep_c)
    m2 = re.match(r"^(\d{2}):(\d{2})$", arr_c)
    if not (m1 and m2):
        return None
    d_m = int(m1.group(1)) * 60 + int(m1.group(2))
    a_m = int(m2.group(1)) * 60 + int(m2.group(2))
    day_diff = 0
    if isinstance(from_day, int) and isinstance(to_day, int) and to_day >= from_day:
        day_diff = to_day - from_day
    elif a_m < d_m:
        day_diff = 1
    total = day_diff * 1440 + (a_m - d_m)
    return total if total > 0 else None


def parse_running_days_list(days_val, bitmap=None):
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
            active = [day_lookup[str(k).strip().lower()] for k, v in days_val.items() if v and str(k).strip().lower() in day_lookup]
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
    if isinstance(bitmap, int) and bitmap > 0:
        if bitmap >= 127:
            return list(ALL_DAYS)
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
# 1. LIVE TRAIN STATUS (/v1/trains/{number}/live)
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
    tracking_mode = pick(data, "trackingMode", "tracking_mode", "source") or pick(meta, "source")
    start_date = pick(data, "startDate", "journeyDate", "date")
    bearing = pick(cur_loc, "bearingDegrees", "bearing")

    raw_stops = _find_first_list(data, ["route", "stops", "stations", "schedule", "liveRoute"])
    stops = []
    table_rows = []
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
        delay_text, delay_tag = format_delay(stop_delay_raw)
        if delay_text == UNAVAILABLE:
            delay_text = "--"

        pf = format_platform(pick(stop, "platform", "platformNumber", "platform_number", "live.platform"))
        dist = format_distance(pick(stop, "distance", "distanceKm", "distance_km", "distanceFromSourceKm"))
        day_val = pick(stop, "day", "arrivalDay", "departureDay")
        raw_status = str(pick(stop, "status", "stopStatus", "live.status", default="--"))
        provenance = str(pick(stop, "provenance", default=""))
        status_clean = raw_status.replace("-", " ").title() if raw_status != "--" else "--"

        st_low = raw_status.lower()
        state = "upcoming"
        row_tag = "normal"

        snapshot = {
            "name": st_name,
            "code": st_code,
            "eta": act_arr if act_arr != "--" else sch_arr,
            "pf": pf,
            "delay_raw": stop_delay_raw,
            "status": status_clean,
        }

        if any(k in st_low for k in ("current", "at-station", "at station", "arrived", "running")):
            state = "current"
            row_tag = "current"
            passed_count += 1
            current_stop_info = snapshot
        elif any(k in st_low for k in ("departed", "crossed", "passed", "completed")):
            state = "passed"
            row_tag = "passed"
            passed_count += 1
            last_departed_info = snapshot
        elif "cancel" in st_low or "skip" in st_low:
            state = "cancelled"
            row_tag = "delayed"
        else:
            if first_upcoming_info is None:
                first_upcoming_info = snapshot
            if delay_tag == "delayed":
                row_tag = "delayed"
            elif delay_tag == "ontime":
                row_tag = "ontime"

        stop_dict = {
            "seq": str(pick(stop, "sequence", "stopNumber", "seq", default=idx)),
            "station_name": st_name,
            "station_code": st_code,
            "sch_arr": sch_arr,
            "act_arr": act_arr,
            "sch_dep": sch_dep,
            "act_dep": act_dep,
            "delay_text": delay_text,
            "delay_tag": delay_tag,
            "platform": pf,
            "distance": dist,
            "day": str(day_val) if day_val is not None else "",
            "status": status_clean,
            "provenance": provenance,
            "state": state,
        }
        stops.append(stop_dict)

        prov_mark = " (GPS)" if provenance == "observed" else ""
        table_rows.append({
            "values": (
                stop_dict["seq"], st_name, st_code, sch_arr, act_arr,
                sch_dep, act_dep, delay_text, pf, dist, f"{status_clean}{prov_mark}",
            ),
            "tag": row_tag,
        })

    # Current location
    loc_name, loc_code = _extract_station_pair(cur_loc)
    if not loc_name and not loc_code:
        loc_name = pick(data, "currentStationName", "current_station_name", "currentStation", "current_station")
        loc_code = pick(data, "currentStationCode", "current_station_code")
        if isinstance(loc_name, dict):
            loc_code = loc_code or loc_name.get("code")
            loc_name = loc_name.get("name")
    if not loc_name and not loc_code:
        fb = current_stop_info or last_departed_info
        if fb:
            loc_name, loc_code = fb["name"], fb["code"]
    location_text = _format_station_label(loc_name, loc_code)

    # Next halt
    next_name, next_code = _extract_station_pair(next_halt)
    next_eta = format_time(pick(next_halt, "expectedArrival", "eta", "estimatedArrival", "scheduledArrival", "arrival"))
    if not next_name and not next_code and first_upcoming_info:
        next_name, next_code, next_eta = first_upcoming_info["name"], first_upcoming_info["code"], first_upcoming_info["eta"]
    if next_name or next_code:
        next_label = _format_station_label(next_name, next_code)
        if next_eta and next_eta != "--":
            next_label = f"{next_label}  (ETA {next_eta})"
    else:
        next_label = UNAVAILABLE

    # Delay
    raw_delay = pick(
        data,
        "delayMinutes", "delay_minutes", "overallDelayMinutes", "delay",
        "currentLocation.delayMinutes", "currentLocation.delay",
        "live.delayMinutes", "live.delay",
    )
    if raw_delay is None:
        ref = current_stop_info or last_departed_info or first_upcoming_info
        if ref and ref["delay_raw"] is not None:
            raw_delay = ref["delay_raw"]
    delay_text, delay_tag = format_delay(raw_delay)

    # Platform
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
    speed_text = f"{int(round(speed))} km/h" if isinstance(speed, (int, float)) else ""

    updated_at = format_timestamp(
        pick(data, "lastUpdatedAt", "lastUpdated", "last_updated", "updatedAt", "updated_at")
        or pick(meta, "timestamp")
    )

    seg_prog = pick(cur_loc, "segmentProgress", "progress")
    if stops:
        progress_ratio = min(1.0, max(0.0, passed_count / len(stops)))
        if isinstance(seg_prog, (int, float)) and 0.0 <= seg_prog <= 1.0 and passed_count < len(stops):
            progress_ratio = min(1.0, (passed_count + seg_prog) / len(stops))
    else:
        progress_ratio = float(seg_prog) if isinstance(seg_prog, (int, float)) else 0.0

    route_span = ""
    if len(stops) >= 2:
        route_span = f"{stops[0]['station_name']} ({stops[0]['station_code']})  to  {stops[-1]['station_name']} ({stops[-1]['station_code']})"

    # Exceptions
    alerts = []
    for exc in (data.get("exceptions") or []):
        if isinstance(exc, dict):
            et = str(pick(exc, "type", default="Alert")).replace("_", " ").upper()
            em = pick(exc, "message", "description", "reason")
            resch = exc.get("rescheduled")
            if isinstance(resch, dict):
                em = em or f"Rescheduled {resch.get('originalTime', '')} -> {resch.get('newTime', '')} {resch.get('newDate', '')}".strip()
            alerts.append(f"{et}: {em}" if em else et)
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
        "bearing": f"{int(round(bearing))} deg" if isinstance(bearing, (int, float)) else "",
        "updated_at": updated_at,
        "progress_ratio": progress_ratio,
        "passed_stops": passed_count,
        "total_stops": len(stops),
        "alerts": alerts,
    }
    return summary, stops, table_rows


# =============================================================================
# 2. TRAIN SCHEDULE (/v1/trains/{number})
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
    zone = str(pick(train_obj, "zone", "railwayZone") or pick(data, "zone") or "")
    avg_speed = pick(train_obj, "avgSpeedKmh", "averageSpeed", "speed") or pick(data, "avgSpeedKmh")
    classes_raw = pick(train_obj, "classes", "availableClasses") or pick(data, "classes")
    classes_list = [str(c) for c in classes_raw] if isinstance(classes_raw, list) else (
        [str(classes_raw)] if classes_raw else []
    )

    active_days = parse_running_days_list(
        pick(train_obj, "runningDays", "running_days", "runsOn", "days") or pick(data, "runningDays"),
        bitmap=pick(train_obj, "runningDaysBitmap") or pick(data, "runningDaysBitmap"),
    )

    raw_stops = _find_first_list(data, ["route", "stops", "schedule", "stations", "halts"])
    stops = []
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

        stops.append({
            "seq": seq,
            "station_name": st_name,
            "station_code": st_code,
            "arr": arr,
            "dep": dep,
            "halt": halt,
            "day": day_str,
            "distance": dist,
            "platform": pf,
            "is_origin": idx == 1,
            "is_dest": idx == len(raw_stops),
        })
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

    src_obj = pick(train_obj, "source", "fromStation", "origin") or pick(data, "source")
    dst_obj = pick(train_obj, "destination", "toStation") or pick(data, "destination")
    src_name = src_obj.get("name") if isinstance(src_obj, dict) else pick(train_obj, "sourceStationName", "sourceName", "sourceStationCode")
    src_code = src_obj.get("code") if isinstance(src_obj, dict) else pick(train_obj, "sourceStationCode", "sourceCode")
    dst_name = dst_obj.get("name") if isinstance(dst_obj, dict) else pick(train_obj, "destinationStationName", "destinationName", "destinationStationCode")
    dst_code = dst_obj.get("code") if isinstance(dst_obj, dict) else pick(train_obj, "destinationStationCode", "destinationCode")

    if not src_name and stops:
        src_name, src_code = stops[0]["station_name"], stops[0]["station_code"]
    if not dst_name and stops:
        dst_name, dst_code = stops[-1]["station_name"], stops[-1]["station_code"]

    route_text = f"{_format_station_label(src_name, src_code)}  to  {_format_station_label(dst_name, dst_code)}"

    dur_raw = pick(train_obj, "travelTimeMinutes", "durationMinutes", "duration", "travelTime") or pick(data, "travelTimeMinutes", "durationMinutes", "duration")
    if dur_raw is None and first_dep and last_arr:
        dur_raw = compute_duration_minutes(first_dep, last_arr, first_day, last_day)

    total_dist_raw = (
        pick(train_obj, "distanceKm", "totalDistanceKm", "distance", "totalDistance")
        or pick(data, "distanceKm", "totalDistance", "distance")
        or last_distance
    )

    summary = {
        "train_number": train_no,
        "train_name": train_name,
        "train_type": train_type,
        "zone": zone,
        "avg_speed": f"{int(round(avg_speed))} km/h" if isinstance(avg_speed, (int, float)) else "",
        "classes": classes_list,
        "route_text": route_text,
        "active_days": active_days,
        "runs_on": format_running_days_text(active_days),
        "duration": format_duration(dur_raw),
        "distance": format_distance(total_dist_raw),
        "total_stops": len(stops),
    }
    return summary, stops, rows, export_dicts


# =============================================================================
# 3. TRAINS BETWEEN STATIONS (/v1/trains/between/{from}/{to})
# =============================================================================
def parse_trains_between(response, fallback_from="", fallback_to=""):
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
        from_obj = item.get("from") if isinstance(item.get("from"), dict) else (
            item.get("fromStation") if isinstance(item.get("fromStation"), dict) else {}
        )
        to_obj = item.get("to") if isinstance(item.get("to"), dict) else (
            item.get("toStation") if isinstance(item.get("toStation"), dict) else {}
        )
        live_obj = item.get("live") if isinstance(item.get("live"), dict) else {}

        t_no = str(pick(train_obj, "number", "trainNumber", "train_number", "trainNo") or pick(item, "trainNumber", "number", default="--"))
        t_name = str(pick(train_obj, "name", "trainName", "train_name", "fullName") or pick(item, "trainName", "name", default=UNAVAILABLE))
        t_type = str(pick(train_obj, "type", "trainType", "category", "train_type") or pick(item, "type", "trainType", "category", default="Express"))

        from_code = str(pick(from_obj, "code", "stationCode", "station_code") or pick(header_from, "code", default=fallback_from) or "--").upper()
        from_name = str(pick(from_obj, "name", "stationName", "station_name") or pick(header_from, "name", default=from_code))
        dep_time = format_time(
            pick(from_obj, "departure", "scheduledDeparture", "departureTime", "time", "departureMinutes")
            or pick(item, "departureTime", "departure", "scheduledDeparture", "fromDeparture")
        )
        from_pf = format_platform(pick(from_obj, "platform", "platformNumber"))
        from_day = pick(from_obj, "day", "departureDay", "dayNumber")

        to_code = str(pick(to_obj, "code", "stationCode", "station_code") or pick(header_to, "code", default=fallback_to) or "--").upper()
        to_name = str(pick(to_obj, "name", "stationName", "station_name") or pick(header_to, "name", default=to_code))
        arr_time = format_time(
            pick(to_obj, "arrival", "scheduledArrival", "arrivalTime", "time", "arrivalMinutes")
            or pick(item, "arrivalTime", "arrival", "scheduledArrival", "toArrival")
        )
        to_pf = format_platform(pick(to_obj, "platform", "platformNumber"))
        to_day = pick(to_obj, "day", "arrivalDay", "dayNumber")

        dur_raw = (
            pick(item, "durationMinutes", "travelTimeMinutes", "duration", "journeyDuration", "journeyTime")
            or pick(train_obj, "durationMinutes", "travelTimeMinutes", "duration")
        )
        dur_mins = parse_duration_to_minutes(dur_raw)
        if dur_mins is None:
            dur_mins = compute_duration_minutes(
                dep_time, arr_time,
                from_day if isinstance(from_day, int) else None,
                to_day if isinstance(to_day, int) else None,
            )
        dur_text = format_duration(dur_mins if dur_mins is not None else dur_raw)

        dist_raw = pick(item, "distanceKm", "distance", "distance_km")
        if dist_raw is None:
            f_d = pick(from_obj, "distance", "distanceKm")
            t_d = pick(to_obj, "distance", "distanceKm")
            if isinstance(f_d, (int, float)) and isinstance(t_d, (int, float)) and t_d > f_d:
                dist_raw = round(t_d - f_d, 1)
        dist_text = format_distance(dist_raw)

        halts_raw = pick(item, "halts", "stopsCount", "intermediateStops", "stops")
        halts_count = len(halts_raw) if isinstance(halts_raw, list) else (halts_raw if isinstance(halts_raw, int) else None)

        active_days = parse_running_days_list(
            pick(train_obj, "runningDays", "running_days", "runsOn", "days") or pick(item, "runningDays", "runsOn", "days"),
            bitmap=pick(train_obj, "runningDaysBitmap") or pick(item, "runningDaysBitmap"),
        )

        day_offset = 0
        if isinstance(from_day, int) and isinstance(to_day, int) and to_day > from_day:
            day_offset = to_day - from_day
        elif dur_mins is not None and re.match(r"^\d{2}:\d{2}$", dep_time):
            dh, dm = map(int, dep_time.split(":"))
            day_offset = (dh * 60 + dm + dur_mins) // 1440

        classes_raw = pick(train_obj, "classes", "availableClasses") or pick(item, "classes")
        classes = [str(c) for c in classes_raw] if isinstance(classes_raw, list) else []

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

    return {"from_label": route_from_label, "to_label": route_to_label, "count": len(cards)}, cards


# =============================================================================
# 4. COACH LAYOUT & PLATFORM POSITION (/v1/trains/{number}/coaches[/{station}])
# =============================================================================
def parse_coach_layout(train_number, response, station_code=None, fallback_name=None):
    data, _ = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    train_obj = data.get("train") if isinstance(data.get("train"), dict) else {}
    t_name = pick(train_obj, "name", "trainName") or pick(data, "trainName", "name") or fallback_name or UNAVAILABLE
    rake_type = pick(data, "rakeType", "rake_type", "coachType", "rake") or ""
    platform = format_platform(pick(data, "platform", "platformNumber", "station.platform"))
    orientation = pick(data, "orientation", "direction", "rakeOrientation", "reversalNote") or ""
    reversals = data.get("reversalStations") or data.get("reversals") or []
    reversal_names = []
    if isinstance(reversals, list):
        for r in reversals:
            if isinstance(r, dict):
                reversal_names.append(_format_station_label(pick(r, "name", "stationName"), pick(r, "code", "stationCode")))
            elif r:
                reversal_names.append(str(r))

    raw_coaches = _find_first_list(data, ["coaches", "composition", "rakeSequence", "sequence", "positions"])
    coaches = []
    class_counts = {}

    for idx, ch in enumerate(raw_coaches, start=1):
        if isinstance(ch, str):
            code = ch.strip().upper()
            ctype = _classify_coach(code)
            coaches.append({"pos": idx, "code": code, "type": ctype, "class": ctype, "seats": "--"})
        elif isinstance(ch, dict):
            code = str(pick(ch, "code", "coachCode", "label", "name", "number", default=f"C{idx}")).upper()
            cls = str(pick(ch, "classCode", "class", "type", "coachType", "category", default=_classify_coach(code)))
            seats = pick(ch, "totalSeats", "seats", "capacity", "berths")
            pos = pick(ch, "position", "sequence", "index", default=idx)
            coaches.append({
                "pos": pos,
                "code": code,
                "type": _classify_coach(code, cls),
                "class": cls,
                "seats": str(seats) if seats is not None else "--",
            })
        else:
            continue
        c_key = coaches[-1]["class"]
        class_counts[c_key] = class_counts.get(c_key, 0) + 1

    # Also read classSummary from API if provided
    api_summary = data.get("classSummary") or data.get("summary")
    summary_parts = []
    if isinstance(api_summary, dict):
        for k, v in api_summary.items():
            if isinstance(v, (int, float, str)):
                summary_parts.append(f"{k}: {v}")
    if not summary_parts:
        summary_parts = [f"{k} x{v}" for k, v in class_counts.items()]

    return {
        "train_number": str(train_number),
        "train_name": str(t_name),
        "station_code": station_code.upper() if station_code else None,
        "platform": platform,
        "rake_type": str(rake_type),
        "orientation": str(orientation),
        "reversals": reversal_names,
        "coaches": coaches,
        "class_summary": "  |  ".join(summary_parts) if summary_parts else "--",
        "total_coaches": len(coaches),
    }


def _classify_coach(code, hint=""):
    c = (code or "").upper()
    h = (hint or "").upper()
    if any(k in c for k in ("ENG", "LOCO", "WAP", "WDP", "WAG")) or "LOCO" in h:
        return "LOCO"
    if any(c.startswith(p) for p in ("SLR", "EOG", "GEN", "DL", "LSLR")):
        return "SLR"
    if c in ("PC", "PANTRY") or "PANTRY" in h:
        return "PC"
    if c.startswith("H") or "1A" in h or "FIRST" in h:
        return "1A"
    if c.startswith("A") or "2A" in h:
        return "2A"
    if c.startswith(("B", "M", "G")) and not c.startswith(("GS", "GEN")):
        return "3A"
    if "3A" in h or "3E" in h:
        return "3A"
    if c.startswith("EC") or "EXEC" in h:
        return "EC"
    if c.startswith("C") or "CC" in h:
        return "CC"
    if c.startswith("S") or "SL" in h:
        return "SL"
    if c.startswith(("GS", "GN", "UR", "D")) or "GEN" in h or "2S" in h:
        return "GS"
    return "OTHER"


# =============================================================================
# 5. HISTORICAL DELAY REPORT (/v1/trains/{number}/delay)
# =============================================================================
def parse_delay_report(train_number, response, fallback_name=None):
    data, _ = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    train_obj = data.get("train") if isinstance(data.get("train"), dict) else {}
    t_name = pick(train_obj, "name", "trainName") or pick(data, "trainName", "name") or fallback_name or UNAVAILABLE

    avg_delay = pick(
        data,
        "averageDelayMinutes", "avgDelayMinutes", "averageDelay", "meanDelayMinutes",
        "summary.averageDelayMinutes", "overall.averageDelayMinutes",
    )
    on_time_pct = pick(
        data,
        "onTimePercentage", "punctualityPercentage", "rightTimePercentage", "onTimeRate",
        "summary.onTimePercentage", "overall.onTimePercentage",
    )
    sample_runs = pick(data, "sampleSize", "totalRuns", "runsAnalyzed", "daysAnalyzed", "summary.totalRuns")
    rating = pick(data, "punctualityRating", "reliability", "grade", "rating")

    avg_text, avg_tag = format_delay(avg_delay)
    pct_text = f"{round(float(on_time_pct), 1)}%" if isinstance(on_time_pct, (int, float)) else (str(on_time_pct) if on_time_pct else UNAVAILABLE)

    raw_stations = _find_first_list(data, ["stations", "stationDelays", "stops", "route", "breakdown"])
    rows = []
    for st in raw_stations:
        if not isinstance(st, dict):
            continue
        st_name, st_code = _extract_station_pair(st)
        st_avg_raw = pick(st, "averageDelayMinutes", "avgDelayMinutes", "averageDelay", "avgDelay", "delayMinutes")
        st_avg, st_tag = format_delay(st_avg_raw)
        st_max_raw = pick(st, "maxDelayMinutes", "maxDelay", "p90DelayMinutes")
        st_max, _ = format_delay(st_max_raw)
        st_ot = pick(st, "onTimePercentage", "onTimeRate", "rightTimePercentage")
        st_ot_txt = f"{round(float(st_ot), 1)}%" if isinstance(st_ot, (int, float)) else (str(st_ot) if st_ot else "--")
        st_runs = pick(st, "sampleSize", "runs", "count", default="--")
        rows.append({
            "values": (
                st_code or "--",
                st_name or "--",
                st_avg if st_avg != UNAVAILABLE else "--",
                st_max if st_max != UNAVAILABLE else "--",
                st_ot_txt,
                str(st_runs),
            ),
            "tag": st_tag if st_tag in ("ontime", "minor_delay", "delayed") else "normal",
        })

    return {
        "train_number": str(train_number),
        "train_name": str(t_name),
        "avg_delay_text": avg_text,
        "avg_delay_tag": avg_tag,
        "on_time_pct": pct_text,
        "sample_runs": str(sample_runs) if sample_runs is not None else "--",
        "rating": str(rating) if rating else "--",
        "rows": rows,
    }


# =============================================================================
# 6. STATION LIVE BOARD & FULL STATION TIMETABLE
# =============================================================================
def parse_station_board(station_code, response, mode="live"):
    data, meta = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    st_obj = data.get("station") if isinstance(data.get("station"), dict) else {}
    st_name = pick(st_obj, "name", "stationName") or pick(data, "stationName", "station_name", default=station_code)

    window = data.get("window") if isinstance(data.get("window"), dict) else {}
    win_text = f"{window.get('from', '--')} - {window.get('to', '--')}" if window else ("Full Timetable" if mode == "timetable" else "--")

    trains = _find_first_list(data, ["trains", "arrivals", "departures", "board", "items", "schedule"])
    cards = []
    rows = []

    for item in trains:
        if not isinstance(item, dict):
            continue
        train_obj = item.get("train") if isinstance(item.get("train"), dict) else item
        stop_obj = item.get("stop") if isinstance(item.get("stop"), dict) else item
        live_obj = item.get("live") if isinstance(item.get("live"), dict) else {}

        t_no = str(pick(train_obj, "number", "trainNumber", "train_number", default="--"))
        t_name = str(pick(train_obj, "name", "trainName", "train_name", default=UNAVAILABLE))
        t_type = str(pick(train_obj, "type", "trainType", "category", default="--"))

        sch_arr = format_time(pick(stop_obj, "scheduledArrival", "arrival", "arrivalTime", "schArr"))
        sch_dep = format_time(pick(stop_obj, "scheduledDeparture", "departure", "departureTime", "schDep"))
        expected = format_time(
            pick(
                live_obj,
                "expectedArrivalTime", "expectedDepartureTime",
                "expectedArrival", "expectedDeparture",
                "departedAt", "actualArrival", "eta", "etd",
            )
        )
        delay_raw = pick(live_obj, "delayMinutes", "delay_minutes", "delay")
        delay_text, delay_tag = format_delay(delay_raw)
        if delay_text == UNAVAILABLE:
            delay_text = "Scheduled" if mode == "timetable" else "--"

        pf = format_platform(
            pick(live_obj, "platform", "platformNumber")
            or pick(stop_obj, "platform", "platformNumber")
        )

        raw_status = str(pick(live_obj, "status", "type", "state", "message", default="Scheduled" if mode == "timetable" else "--"))
        status_label = raw_status.replace("-", " ").title() if raw_status != "--" else "--"

        src_st = pick(train_obj, "sourceStationName", "source.name", "sourceStationCode", "origin")
        dst_st = pick(train_obj, "destinationStationName", "destination.name", "destinationStationCode", "destination")
        route_note = f"{src_st} -> {dst_st}" if (src_st and dst_st) else ""

        active_days = parse_running_days_list(
            pick(train_obj, "runningDays", "days") or pick(item, "runningDays"),
            bitmap=pick(train_obj, "runningDaysBitmap") or pick(item, "runningDaysBitmap"),
        )

        st_low = raw_status.lower()
        row_tag = "normal"
        if "cancel" in st_low:
            row_tag = "delayed"
            delay_tag = "delayed"
        elif "at-station" in st_low or "arrived" in st_low:
            row_tag = "current"
        elif delay_tag == "delayed":
            row_tag = "delayed"
        elif delay_tag == "minor_delay":
            row_tag = "minor_delay"
        elif delay_tag == "ontime":
            row_tag = "ontime"

        sort_t = sch_dep if sch_dep != "--" else sch_arr
        sort_mins = 9999
        if re.match(r"^\d{2}:\d{2}$", sort_t):
            h, m = map(int, sort_t.split(":"))
            sort_mins = h * 60 + m

        cards.append({
            "train_number": t_no,
            "train_name": t_name,
            "train_type": t_type,
            "sch_arr": sch_arr,
            "sch_dep": sch_dep,
            "expected": expected,
            "delay_text": delay_text,
            "delay_tag": delay_tag,
            "platform": pf,
            "status": status_label,
            "route_note": route_note,
            "active_days": active_days,
            "sort_mins": sort_mins,
            "tag": row_tag,
        })
        rows.append({
            "values": (t_no, t_name, t_type, sch_arr, sch_dep, expected, delay_text, pf, status_label),
            "tag": row_tag,
        })

    summary = {
        "station_code": station_code.upper(),
        "station_name": str(st_name),
        "window": win_text,
        "mode": mode,
        "count": len(cards),
        "updated_at": format_timestamp(pick(meta, "timestamp")),
    }
    return summary, cards, rows


# =============================================================================
# 7. CANCELLATIONS & DIVERSIONS (/v1/trains/exceptions)
# =============================================================================
def parse_exceptions(response):
    data, meta = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    summary_obj = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    items = _find_first_list(data, ["exceptions", "trains", "items", "data"])
    cards = []
    counts = {"cancelled": 0, "rescheduled": 0, "diverted": 0, "partial": 0}

    for item in items:
        if not isinstance(item, dict):
            continue
        train_obj = item.get("train") if isinstance(item.get("train"), dict) else item
        t_no = str(pick(train_obj, "number", "trainNumber", "train_number", default="--"))
        t_name = str(pick(train_obj, "name", "trainName", "train_name", default=UNAVAILABLE))
        exc_type = str(pick(item, "type", "exceptionType", "status", default="exception")).lower()

        src_name = pick(item, "sourceStationName", "sourceStation.name", "source.name", "sourceStation")
        dst_name = pick(item, "destinationStationName", "destinationStation.name", "destination.name", "destinationStation")
        if isinstance(src_name, dict):
            src_name = pick(src_name, "name", "code")
        if isinstance(dst_name, dict):
            dst_name = pick(dst_name, "name", "code")
        route = f"{src_name}  to  {dst_name}" if (src_name and dst_name) else "--"

        start_date = str(pick(item, "startDate", "date", "journeyDate", default="--"))
        reason = pick(item, "message", "reason", "description")

        resch = item.get("rescheduled")
        if isinstance(resch, dict):
            orig = resch.get("originalTime", "--")
            new_t = resch.get("newTime", "--")
            new_d = resch.get("newDate", "")
            detail = f"Rescheduled: {orig} -> {new_t} {new_d}".strip()
        elif reason:
            detail = str(reason)
        else:
            div_stops = item.get("divertedStops") or item.get("divertedRoute")
            if isinstance(div_stops, list) and div_stops:
                detail = f"Diverted via {len(div_stops)} alternate stop(s)"
            else:
                detail = exc_type.replace("_", " ").title()

        if "partial" in exc_type:
            counts["partial"] += 1
            severity = "warning"
        elif "cancel" in exc_type:
            counts["cancelled"] += 1
            severity = "danger"
        elif "divert" in exc_type:
            counts["diverted"] += 1
            severity = "warning"
        else:
            counts["rescheduled"] += 1
            severity = "warning"

        cards.append({
            "train_number": t_no,
            "train_name": t_name,
            "type_label": exc_type.replace("_", " ").upper(),
            "type_raw": exc_type,
            "route": route,
            "start_date": start_date,
            "detail": detail,
            "severity": severity,
        })

    return {
        "total": len(cards),
        "counts": {
            "cancelled": summary_obj.get("cancelled", counts["cancelled"]),
            "rescheduled": summary_obj.get("rescheduled", counts["rescheduled"]),
            "diverted": summary_obj.get("diverted", counts["diverted"]),
            "partial": summary_obj.get("partially_cancelled", counts["partial"]),
        },
        "updated_at": format_timestamp(pick(meta, "timestamp")),
        "cards": cards,
    }


# =============================================================================
# 8. MULTI-STOP JOURNEY PLANNER (POST /v1/journeys/plan)
# =============================================================================
def parse_journey_plan(response):
    data, _ = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    segments = _find_first_list(data, ["segments", "plans", "legs"])
    if not segments and (data.get("direct") or data.get("connecting") or data.get("itineraries")):
        segments = [data]

    itineraries = []
    for seg_idx, seg in enumerate(segments, start=1):
        if not isinstance(seg, dict):
            continue
        direct_list = _find_first_list(seg, ["direct", "directTrains"])
        for d in direct_list:
            if not isinstance(d, dict):
                continue
            leg = _parse_single_leg(d)
            itineraries.append({
                "segment": seg_idx,
                "kind": "DIRECT",
                "transfers": 0,
                "total_duration": leg["duration"],
                "total_mins": leg["duration_mins"],
                "legs": [leg],
                "layovers": [],
            })

        conn_list = _find_first_list(seg, ["connecting", "itineraries", "options"])
        for c in conn_list:
            if not isinstance(c, dict):
                continue
            raw_legs = _find_first_list(c, ["legs", "trains", "segments"])
            parsed_legs = [_parse_single_leg(lg) for lg in raw_legs if isinstance(lg, dict)]
            if not parsed_legs:
                continue
            tot_raw = pick(c, "totalDurationMinutes", "totalDuration", "durationMinutes", "duration")
            tot_mins = parse_duration_to_minutes(tot_raw)
            layovers = []
            raw_transfers = c.get("transfers") or c.get("layovers") or []
            if isinstance(raw_transfers, list):
                for tr in raw_transfers:
                    if isinstance(tr, dict):
                        st = pick(tr, "stationName", "stationCode", "station", default="Transfer")
                        wm = pick(tr, "waitMinutes", "layoverMinutes", "durationMinutes")
                        layovers.append(f"Change at {st} ({format_duration(wm)})" if wm else f"Change at {st}")
            itineraries.append({
                "segment": seg_idx,
                "kind": f"{max(1, len(parsed_legs) - 1)} TRANSFER",
                "transfers": max(1, len(parsed_legs) - 1),
                "total_duration": format_duration(tot_mins if tot_mins is not None else tot_raw),
                "total_mins": tot_mins,
                "legs": parsed_legs,
                "layovers": layovers,
            })

    return itineraries


def _parse_single_leg(leg):
    train_obj = leg.get("train") if isinstance(leg.get("train"), dict) else leg
    from_obj = leg.get("from") if isinstance(leg.get("from"), dict) else {}
    to_obj = leg.get("to") if isinstance(leg.get("to"), dict) else {}

    t_no = str(pick(train_obj, "number", "trainNumber", default="--"))
    t_name = str(pick(train_obj, "name", "trainName", default=UNAVAILABLE))
    t_type = str(pick(train_obj, "type", "trainType", "category", default=""))

    f_code = str(pick(from_obj, "code", "stationCode") or pick(leg, "fromCode", "fromStation", default="--")).upper()
    f_name = str(pick(from_obj, "name", "stationName") or f_code)
    t_code = str(pick(to_obj, "code", "stationCode") or pick(leg, "toCode", "toStation", default="--")).upper()
    t_name_st = str(pick(to_obj, "name", "stationName") or t_code)

    dep = format_time(pick(from_obj, "departure", "departureTime", "time") or pick(leg, "departure", "departureTime"))
    arr = format_time(pick(to_obj, "arrival", "arrivalTime", "time") or pick(leg, "arrival", "arrivalTime"))

    dur_raw = pick(leg, "durationMinutes", "travelTimeMinutes", "duration")
    dur_mins = parse_duration_to_minutes(dur_raw)
    if dur_mins is None:
        dur_mins = compute_duration_minutes(dep, arr)

    return {
        "train_number": t_no,
        "train_name": t_name,
        "train_type": t_type,
        "from_label": _format_station_label(f_name, f_code),
        "to_label": _format_station_label(t_name_st, t_code),
        "dep": dep,
        "arr": arr,
        "duration": format_duration(dur_mins if dur_mins is not None else dur_raw),
        "duration_mins": dur_mins,
    }


# =============================================================================
# 9. PNR STATUS (/v1/pnr/{pnr})
# =============================================================================
def parse_pnr_status(pnr_number, response):
    data, _ = unwrap_data(response)
    if not isinstance(data, dict):
        data = {}

    train_obj = data.get("train") if isinstance(data.get("train"), dict) else {}
    t_no = str(pick(train_obj, "number", "trainNumber") or pick(data, "trainNumber", "trainNo", default="--"))
    t_name = str(pick(train_obj, "name", "trainName") or pick(data, "trainName", default=UNAVAILABLE))

    src = _format_station_label(
        pick(data, "boardingStation.name", "fromStation.name", "sourceStationName", "boardingPointName"),
        pick(data, "boardingStation.code", "fromStation.code", "sourceStationCode", "boardingPoint", "from"),
    )
    dst = _format_station_label(
        pick(data, "destinationStation.name", "toStation.name", "destinationStationName", "reservationUptoName"),
        pick(data, "destinationStation.code", "toStation.code", "destinationStationCode", "reservationUpto", "to"),
    )

    doj = str(pick(data, "dateOfJourney", "journeyDate", "doj", "departureDate", default="--"))
    travel_class = str(pick(data, "journeyClass", "class", "travelClass", default="--"))
    quota = str(pick(data, "quota", "bookingQuota", default="--"))
    chart_raw = pick(data, "chartStatus", "chartPrepared")
    if isinstance(chart_raw, bool):
        chart_status = "Chart Prepared" if chart_raw else "Chart Not Prepared"
    else:
        chart_status = str(chart_raw) if chart_raw else UNAVAILABLE

    raw_pax = _find_first_list(data, ["passengers", "passengerList", "passengerStatus"])
    passengers = []
    for idx, p in enumerate(raw_pax, start=1):
        if not isinstance(p, dict):
            continue
        booking = str(pick(p, "bookingStatus", "bookingBerth", "bookingStatusDetails", default="--"))
        current = str(pick(p, "currentStatus", "currentBerth", "currentStatusDetails", default="--"))
        coach = str(pick(p, "coach", "coachPosition", "currentCoach", default="--"))
        berth = str(pick(p, "berth", "berthNumber", "seatNumber", default="--"))
        cur_low = current.lower()
        if any(k in cur_low for k in ("cnf", "confirmed")):
            tag = "ontime"
        elif "rac" in cur_low:
            tag = "minor_delay"
        elif any(k in cur_low for k in ("wl", "wait", "can")):
            tag = "delayed"
        else:
            tag = "neutral"
        passengers.append({
            "num": f"Passenger {pick(p, 'number', 'passengerNumber', 'serialNumber', default=idx)}",
            "booking": booking,
            "current": current,
            "coach": coach,
            "berth": berth,
            "tag": tag,
        })

    return {
        "pnr": pnr_number,
        "train_number": t_no,
        "train_name": t_name,
        "from": src,
        "to": dst,
        "doj": doj,
        "travel_class": travel_class,
        "quota": quota,
        "chart_status": chart_status,
        "passengers": passengers,
    }


# =============================================================================
# 10. LOOKUP RESULTS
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
            parts = [str(p) for p in (pick(item, "city", "district"), pick(item, "state", "zone")) if p]
            extra = ", ".join(parts) if parts else "--"
        rows.append({"values": (code, name, extra), "tag": "normal"})
    return rows
