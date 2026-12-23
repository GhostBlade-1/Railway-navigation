import requests
from config import API_KEY, BASE_URL, REQUEST_TIMEOUT

# Tracks latest RailRadar rate-limit headers
_last_quota = {
    "month_remaining": None,
    "month_limit": None,
    "min_remaining": None,
    "min_limit": None,
}


def get_last_quota():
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
    for header_name, key in mapping.items():
        if header_name in headers:
            _last_quota[key] = headers.get(header_name)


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


def make_request(endpoint, params=None):
    """Sends an authenticated GET request to RailRadar API with clear error handling."""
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
    clean_params = {k: v for k, v in (params or {}).items() if v not in (None, "")}

    try:
        response = requests.get(
            url,
            headers=headers,
            params=clean_params,
            timeout=REQUEST_TIMEOUT,
        )
        _update_quota(response.headers)
        api_msg = _extract_error_message(response)

        if response.status_code == 400:
            return {"error": api_msg or "Invalid input (400). Check train number, station code, or date."}
        if response.status_code == 401:
            return {"error": "Invalid API Key (401). Please verify RAILRADAR_API_KEY in .env."}
        if response.status_code == 403:
            return {"error": api_msg or "Access denied (403). Key may be inactive or date outside range."}
        if response.status_code == 404:
            return {"error": api_msg or "Not found (404). Verify the train number or station code."}
        if response.status_code == 422:
            return {"error": api_msg or "This train does not run on the selected date (422)."}
        if response.status_code == 429:
            return {"error": "API rate limit reached (429). Please wait a moment and try again."}
        if response.status_code >= 500:
            return {"error": f"RailRadar server error ({response.status_code}). Please retry shortly."}

        response.raise_for_status()
        return response.json()

    except requests.exceptions.Timeout:
        return {"error": "Request timed out. Check your internet connection and try again."}
    except requests.exceptions.ConnectionError:
        return {"error": "Cannot reach api.railradar.in. Check your internet connection."}
    except ValueError:
        return {"error": "Invalid JSON received from RailRadar API."}
    except requests.exceptions.RequestException as exc:
        return {"error": f"Network error: {exc}"}


def fetch_live_status(train_number, date=None, halts_only=True, authoritative=False):
    params = {
        "date": date or None,
        "haltsOnly": "true" if halts_only else "false",
        "authoritative": "true" if authoritative else None,
    }
    return make_request(f"/v1/trains/{train_number}/live", params=params)


def fetch_train_schedule(train_number, halts_only=True):
    params = {"haltsOnly": "true" if halts_only else "false"}
    return make_request(f"/v1/trains/{train_number}", params=params)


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


def fetch_station_board(station_code, hours=4, include_intermediate=False):
    params = {
        "hours": str(hours),
        "includeIntermediate": "true" if include_intermediate else None,
    }
    return make_request(f"/v1/stations/{station_code}/live", params=params)


def search_trains_lookup(query, limit=20):
    return make_request("/v1/lookup/search/trains", params={"q": query, "limit": limit})


def search_stations_lookup(query, limit=20):
    return make_request("/v1/lookup/search/stations", params={"q": query, "limit": limit})
