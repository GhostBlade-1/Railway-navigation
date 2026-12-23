import re
from datetime import datetime, timedelta


def validate_train_number(raw_value):
    """
    Validates and extracts a train number.
    Accepts '12951', '12951 - Mumbai Rajdhani', '12951 (Mumbai Rajdhani)', or '7-SPL'.
    """
    text = (raw_value or "").strip()
    if not text:
        return None, "Please enter or pick a train number (e.g. 12951)."

    if " - " in text:
        text = text.split(" - ", 1)[0].strip()
    elif "(" in text and text.endswith(")"):
        text = text.split("(", 1)[0].strip()

    value = text.upper()
    if len(value) > 20 or not re.match(r"^[0-9A-Z _/-]+$", value):
        return None, "Invalid train number. Enter a 5-digit number (e.g. 12951) or click Pick."
    return value, None


def validate_station_code(raw_value, label="station code"):
    value = (raw_value or "").strip().upper()
    if not value:
        return None, f"Please enter or pick a {label} (e.g. PUNE or CSMT)."
    if not (1 <= len(value) <= 10) or not re.match(r"^[A-Z0-9]+$", value):
        return None, f"Invalid {label}: '{value}'. Use a station code like PUNE or click Pick."
    return value, None


def validate_optional_date(raw_value):
    """
    Accepts YYYY-MM-DD, DD-MM-YYYY, DD/MM/YYYY, YYYY/MM/DD, DD.MM.YYYY, 'today', 'tomorrow'.
    Normalizes everything to YYYY-MM-DD. Blank returns (None, None).
    """
    value = (raw_value or "").strip()
    if not value:
        return None, None

    low = value.lower()
    if low == "today":
        return datetime.now().strftime("%Y-%m-%d"), None
    if low == "tomorrow":
        return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"), None

    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%d %b %Y"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt.strftime("%Y-%m-%d"), None
        except ValueError:
            continue

    return None, "Invalid date. Use the Calendar button or enter YYYY-MM-DD (e.g. 2026-12-25)."


def validate_optional_time(raw_value):
    """
    Accepts '08:30', '8:30', '8:30 AM', '8:30 PM', '8.30', '20:15' and normalizes to 24h HH:MM.
    """
    value = (raw_value or "").strip()
    if not value:
        return None, None

    normalized = value.replace(".", ":").upper()

    m12 = re.match(r"^(\d{1,2}):(\d{2})\s*(AM|PM)$", normalized)
    if m12:
        hr, mn, mer = int(m12.group(1)), int(m12.group(2)), m12.group(3)
        if 1 <= hr <= 12 and 0 <= mn <= 59:
            if mer == "AM":
                hr = 0 if hr == 12 else hr
            else:
                hr = 12 if hr == 12 else hr + 12
            return f"{hr:02d}:{mn:02d}", None

    m24 = re.match(r"^(\d{1,2}):(\d{2})$", normalized)
    if m24:
        hr, mn = int(m24.group(1)), int(m24.group(2))
        if 0 <= hr <= 23 and 0 <= mn <= 59:
            return f"{hr:02d}:{mn:02d}", None

    return None, "Invalid time. Use the Time picker or enter HH:MM (e.g. 08:30 or 18:45)."


def validate_pnr(raw_value):
    digits = re.sub(r"[\s-]", "", (raw_value or "").strip())
    if not digits:
        return None, "Please enter a 10-digit PNR number."
    if not re.match(r"^\d{10}$", digits):
        return None, "PNR must be exactly 10 digits (e.g. 4123456789)."
    return digits, None


def validate_search_query(raw_value):
    value = (raw_value or "").strip()
    if len(value) < 2:
        return None, "Type at least 2 characters to search (e.g. Rajdhani or Pune)."
    if len(value) > 100:
        return None, "Search query is too long."
    return value, None
