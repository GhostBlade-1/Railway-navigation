import re
from datetime import datetime


def validate_train_number(raw_value):
    """Validates a train number (e.g. 12951 or 7-SPL)."""
    value = (raw_value or "").strip().upper()
    if not value:
        return None, "Please enter a train number (e.g. 12951)."
    if len(value) > 20 or not re.match(r"^[0-9A-Z _/-]+$", value):
        return None, "Invalid train number. Example: 12951 or 12124."
    return value, None


def validate_station_code(raw_value, label="station code"):
    """Validates an Indian Railways station code (1-10 alphanumeric characters)."""
    value = (raw_value or "").strip().upper()
    if not value:
        return None, f"Please enter a {label} (e.g. PUNE or CSMT)."
    if not (1 <= len(value) <= 10) or not re.match(r"^[A-Z0-9]+$", value):
        return None, f"Invalid {label}: '{value}'. Use a station code like PUNE, CSMT, or NDLS."
    return value, None


def validate_optional_date(raw_value):
    """Validates an optional YYYY-MM-DD date string."""
    value = (raw_value or "").strip()
    if not value:
        return None, None
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value, None
    except ValueError:
        return None, "Date must be YYYY-MM-DD (e.g. 2026-12-25) or left blank."


def validate_search_query(raw_value):
    value = (raw_value or "").strip()
    if len(value) < 2:
        return None, "Please enter at least 2 characters (e.g. Rajdhani or Pune)."
    if len(value) > 100:
        return None, "Search query is too long."
    return value, None
