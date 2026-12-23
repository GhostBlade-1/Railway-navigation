import requests
from config import API_KEY, BASE_URL, REQUEST_TIMEOUT
from database import db_manager

# In-memory snapshot of latest RailRadar rate-limit headers
_last_quota = {
    "month_remaining": None,
    "month_limit": None,
    "min_remaining": None,
    "min_limit": None,
}


def get_last_quota():
    """Returns latest quota headers (falls back to persisted SQLite values on startup)."""
    if _last_quota["month_remaining"] is None:
        saved = db_manager.get_saved_quota()
        if saved:
            _last_quota.update(saved)
    return dict(_last_quota)


def _update_quota(headers):
    if not headers:
        return
    mapping = {
        "X-RateLimit-Remaining-Month": "month_remaining",
        "X-RateLimit-Limit-Month": "month_limit",
        "X-RateLimit-Remaining-Min": "min_remaining",
        "X-RateLimit-Limit-Min": "min_limit",
    }
    changed = False
    for header_name, key in mapping.items():
        if header_name in headers:
            _last_quota[key] = headers.get(header_name)
            changed = True
    if changed:
        db_manager.save_quota(_last_quota)


def _extract_error_message(response):
    try:
        body = response.json()
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict):
                return err.get("message") or err.get("code")
            if isinstance(err, str):
                return err
            return body.get("message")
    except ValueError:
        pass
    return None


def _send_request(method, endpoint, params=None, json_body=None):
    """Sends an authenticated GET or POST request to RailRadar API."""
    if not API_KEY or API_KEY == "paste_your_api_key_here":
        return {
            "error": (
                "RailRadar API key is missing. Place your .env file in the project root "
                "with RAILRADAR_API_KEY=your_key."
            )
        }

    url = f"{BASE_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Accept": "application/json",
    }
    if json_body is not None:
        headers["Content-Type"] = "application/json"

    clean_params = {k: v for k, v in (params or {}).items() if v not in (None, "")}

    try:
        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            params=clean_params,
            json=json_body,
            timeout=REQUEST_TIMEOUT,
        )
        _update_quota(response.headers)
        db_manager.increment_stat("api_calls_made")
        api_msg = _extract_error_message(response)

        if response.status_code == 400:
            return {"error": api_msg or "Invalid input (400). Check train number, station code, or date."}
        if response.status_code == 401:
            return {"error": "Invalid API Key (401). Check RAILRADAR_API_KEY in .env."}
        if response.status_code == 403:
            return {"error": api_msg or "Access denied (403). Key may be inactive or date out of range."}
        if response.status_code == 404:
            return {"error": api_msg or "Not found (404). Verify the train number, station code, or PNR."}
        if response.status_code == 422:
            return {"error": api_msg or "This train does not run on the selected date (422)."}
        if response.status_code == 429:
            return {"error": "API rate limit reached (429). Wait a moment or rely on cached data."}
        if response.status_code >= 500:
            return {"error": f"RailRadar server error ({response.status_code}). Please retry shortly."}

        response.raise_for_status()
        return response.json()

    except requests.exceptions.Timeout:
        return {"error": "Request timed out. Check your internet connection and try again."}
    except requests.exceptions.ConnectionError:
        return {"error": "Cannot reach api.railradar.in. Check your internet connection."}
    except ValueError:
        return {"error": "Invalid JSON returned by RailRadar API."}
    except requests.exceptions.RequestException as exc:
        return {"error": f"Network error: {exc}"}


def make_request(endpoint, params=None):
    return _send_request("GET", endpoint, params=params)


def make_post_request(endpoint, json_body):
    return _send_request("POST", endpoint, json_body=json_body)


# --- Trains ---

def fetch_live_status(train_number, date=None, halts_only=True, authoritative=False):
    params = {
        "date": date or None,
        "haltsOnly": "true" if halts_only else "false",
        "authoritative": "true" if authoritative else None,
    }
    return make_request(f"/v1/trains/{train_number}/live", params=params)


def fetch_train_schedule(train_number, halts_only=True):
    return make_request(
        f"/v1/trains/{train_number}",
        params={"haltsOnly": "true" if halts_only else "false"},
    )


def fetch_trains_between(
    from_station,
    to_station,
    date=None,
    train_type=None,
    by_city=False,
    include_live=False,
):
    params = {
        "date": date or None,
        "type": train_type or None,
        "byCity": "true" if by_city else None,
        "live": "true" if include_live else None,
    }
    return make_request(f"/v1/trains/between/{from_station}/{to_station}", params=params)


def fetch_coach_layout(train_number):
    return make_request(f"/v1/trains/{train_number}/coaches")


def fetch_station_coach_position(train_number, station_code):
    return make_request(f"/v1/trains/{train_number}/coaches/{station_code}")


def fetch_delay_report(train_number):
    return make_request(f"/v1/trains/{train_number}/delay")


def fetch_train_exceptions(exception_type="all"):
    return make_request("/v1/trains/exceptions", params={"type": exception_type})


# --- Stations ---

def fetch_station_board(station_code, hours=4, include_intermediate=False):
    params = {
        "hours": str(hours),
        "includeIntermediate": "true" if include_intermediate else None,
    }
    return make_request(f"/v1/stations/{station_code}/live", params=params)


def fetch_station_timetable(station_code):
    return make_request(f"/v1/stations/{station_code}/trains")


# --- Journey Planner & Reservation ---

def plan_journey(stops, date=None, max_transfers=1, by_city=False, depart_after=None):
    body = {
        "stops": stops,
        "maxTransfers": max_transfers,
        "byCity": bool(by_city),
        "maxItineraries": 15,
    }
    if date:
        body["date"] = date
    if depart_after:
        body["departAfter"] = depart_after
    return make_post_request("/v1/journeys/plan", body)


def fetch_pnr_status(pnr_number):
    return make_request(f"/v1/pnr/{pnr_number}")


# --- Bulk Directory & Search ---

def fetch_all_trains_directory():
    return make_request("/v1/lookup/trains")


def fetch_all_stations_directory():
    return make_request("/v1/lookup/stations")


def search_trains_lookup(query, limit=25):
    return make_request("/v1/lookup/search/trains", params={"q": query, "limit": limit})


def search_stations_lookup(query, limit=25):
    return make_request("/v1/lookup/search/stations", params={"q": query, "limit": limit})
