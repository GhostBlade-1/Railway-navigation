import os
import requests
from dotenv import load_dotenv

# Load API key from .env file in the project root
ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
load_dotenv(dotenv_path=ENV_PATH)
API_KEY = os.getenv("RAILRADAR_API_KEY")
BASE_URL = "https://api.railradar.in"


def make_request(endpoint):
    """Helper function to send a GET request to RailRadar API."""
    if not API_KEY or API_KEY == "paste_your_api_key_here":
        return {"error": "API Key is missing! Please add your RailRadar API key in the .env file."}

    url = f"{BASE_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Accept": "application/json"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)

        if response.status_code == 401:
            return {"error": "Invalid API Key. Please check your .env file."}
        elif response.status_code == 404:
            return {"error": "Data not found. Please check the train number or station code."}
        elif response.status_code == 429:
            return {"error": "API rate limit reached. Please wait a minute and try again."}

        response.raise_for_status()
        return response.json()

    except requests.exceptions.Timeout:
        return {"error": "Request timed out. Please check your internet connection."}
    except requests.exceptions.ConnectionError:
        return {"error": "Could not connect to RailRadar. Check your internet."}
    except Exception as e:
        return {"error": f"Something went wrong: {e}"}


def locate_train_live(train_number):
    """Gets live running status and current location of a train."""
    return make_request(f"/v1/trains/{train_number.strip()}/live")


def get_train_schedule(train_number):
    """Gets the full route and schedule of a train."""
    return make_request(f"/v1/trains/{train_number.strip()}")


def get_trains_between(from_station, to_station):
    """Finds trains running between two station codes (e.g., PUNE to CSMT)."""
    src = from_station.strip().upper()
    dst = to_station.strip().upper()
    return make_request(f"/v1/trains/between/{src}/{dst}")


def get_station_board(station_code):
    """Gets upcoming arrivals and departures at a station."""
    code = station_code.strip().upper()
    return make_request(f"/v1/stations/{code}/live")