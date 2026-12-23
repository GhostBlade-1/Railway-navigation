import json
import sqlite3
from datetime import datetime, timedelta
from config import BUILTIN_STATIONS, DB_PATH


def _connect(db_path=None):
    return sqlite3.connect(db_path or DB_PATH)


def setup_database(db_path=None):
    """Creates SQLite tables for favourites, history, tiered cache, offline directory & quota stats."""
    with _connect(db_path) as conn:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS favourites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                train_number TEXT UNIQUE NOT NULL,
                train_name TEXT NOT NULL,
                date_added TEXT NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS recent_searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                search_type TEXT NOT NULL,
                query TEXT NOT NULL,
                search_date TEXT NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS api_cache (
                cache_key TEXT PRIMARY KEY,
                response_json TEXT NOT NULL,
                last_updated TEXT NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS local_trains (
                train_number TEXT PRIMARY KEY,
                train_name TEXT NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS local_stations (
                station_code TEXT PRIMARY KEY,
                station_name TEXT NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS app_meta (
                meta_key TEXT PRIMARY KEY,
                meta_value TEXT NOT NULL
            )
        """)
        conn.commit()


# --- App Meta & Quota / Savings Tracking ---

def set_meta(key, value, db_path=None):
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_meta (meta_key, meta_value) VALUES (?, ?)",
            (key, str(value)),
        )
        conn.commit()


def get_meta(key, default=None, db_path=None):
    with _connect(db_path) as conn:
        row = conn.execute("SELECT meta_value FROM app_meta WHERE meta_key = ?", (key,)).fetchone()
    return row[0] if row else default


def increment_stat(stat_key, amount=1, db_path=None):
    with _connect(db_path) as conn:
        row = conn.execute("SELECT meta_value FROM app_meta WHERE meta_key = ?", (stat_key,)).fetchone()
        current = int(row[0]) if (row and row[0].isdigit()) else 0
        conn.execute(
            "INSERT OR REPLACE INTO app_meta (meta_key, meta_value) VALUES (?, ?)",
            (stat_key, str(current + amount)),
        )
        conn.commit()
    return current + amount


def get_usage_stats(db_path=None):
    return {
        "api_calls_made": int(get_meta("api_calls_made", "0", db_path=db_path) or 0),
        "cache_hits": int(get_meta("cache_hits", "0", db_path=db_path) or 0),
        "directory_synced_at": get_meta("directory_synced_at", None, db_path=db_path),
    }


def save_quota(quota_dict, db_path=None):
    set_meta("last_quota_json", json.dumps(quota_dict), db_path=db_path)


def get_saved_quota(db_path=None):
    raw = get_meta("last_quota_json", None, db_path=db_path)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


# --- Offline Directory (Saves hundreds of paid search calls!) ---

def save_trains_directory(trains_map, db_path=None):
    if not isinstance(trains_map, dict):
        return 0
    rows = [(str(num).strip(), str(name).strip()) for num, name in trains_map.items() if num and name]
    with _connect(db_path) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO local_trains (train_number, train_name) VALUES (?, ?)",
            rows,
        )
        conn.commit()
    set_meta("directory_synced_at", datetime.now().strftime("%d %b %Y, %H:%M"), db_path=db_path)
    return len(rows)


def save_stations_directory(stations_map, db_path=None):
    if not isinstance(stations_map, dict):
        return 0
    rows = [(str(code).strip().upper(), str(name).strip()) for code, name in stations_map.items() if code and name]
    with _connect(db_path) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO local_stations (station_code, station_name) VALUES (?, ?)",
            rows,
        )
        conn.commit()
    set_meta("directory_synced_at", datetime.now().strftime("%d %b %Y, %H:%M"), db_path=db_path)
    return len(rows)


def get_directory_counts(db_path=None):
    with _connect(db_path) as conn:
        trains_count = conn.execute("SELECT COUNT(*) FROM local_trains").fetchone()[0]
        stations_count = conn.execute("SELECT COUNT(*) FROM local_stations").fetchone()[0]
    return trains_count, stations_count


def search_local_trains(query, limit=60, db_path=None):
    q = f"%{(query or '').strip()}%"
    with _connect(db_path) as conn:
        return conn.execute(
            """
            SELECT train_number, train_name FROM local_trains
            WHERE train_number LIKE ? OR train_name LIKE ?
            ORDER BY CASE WHEN train_number LIKE ? THEN 0 ELSE 1 END, train_number
            LIMIT ?
            """,
            (q, q, f"{(query or '').strip()}%", limit),
        ).fetchall()


def search_local_stations(query, limit=60, db_path=None):
    clean = (query or "").strip()
    q = f"%{clean}%"
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT station_code, station_name FROM local_stations
            WHERE station_code LIKE ? OR station_name LIKE ?
            ORDER BY CASE WHEN UPPER(station_code) = UPPER(?) THEN 0
                          WHEN station_code LIKE ? THEN 1 ELSE 2 END, station_code
            LIMIT ?
            """,
            (q, q, clean, f"{clean}%", limit),
        ).fetchall()

    if rows:
        return rows

    # Fallback to built-in major Indian junction codes (0 API calls)
    low = clean.lower()
    matches = [
        (code, name)
        for code, name in BUILTIN_STATIONS.items()
        if low in code.lower() or low in name.lower()
    ]
    matches.sort(key=lambda item: (0 if item[0].lower() == low else 1, item[0]))
    return matches[:limit]


def get_local_train_name(train_number, db_path=None):
    """Resolves a train's name from local directory, favourites, or cached schedules (0 API calls)."""
    t_no = str(train_number).strip()
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT train_name FROM local_trains WHERE train_number = ?", (t_no,)
        ).fetchone()
        if row and row[0]:
            return row[0]

        fav = conn.execute(
            "SELECT train_name FROM favourites WHERE train_number = ?", (t_no,)
        ).fetchone()
        if fav and fav[0] and fav[0] != f"Train {t_no}":
            return fav[0]

        cached = conn.execute(
            "SELECT response_json FROM api_cache WHERE cache_key LIKE ?",
            (f"schedule_{t_no}%",),
        ).fetchall()

    for (raw_json,) in cached:
        try:
            payload = json.loads(raw_json)
            data = payload.get("data", payload) if isinstance(payload, dict) else {}
            if isinstance(data, dict):
                train_obj = data.get("train") if isinstance(data.get("train"), dict) else data
                name = (
                    train_obj.get("name")
                    or train_obj.get("trainName")
                    or train_obj.get("train_name")
                    or data.get("name")
                    or data.get("trainName")
                )
                if name:
                    return str(name)
        except (ValueError, AttributeError):
            continue
    return None


def get_local_station_name(station_code, db_path=None):
    code = str(station_code).strip().upper()
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT station_name FROM local_stations WHERE station_code = ?", (code,)
        ).fetchone()
    if row and row[0]:
        return row[0]
    return BUILTIN_STATIONS.get(code)


# --- Favourites ---

def add_favourite(train_number, train_name, db_path=None):
    now = datetime.now().strftime("%d %b %Y, %H:%M")
    clean_name = (
        train_name
        if (train_name and train_name not in ("Data Unavailable", "--"))
        else f"Train {train_number}"
    )
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO favourites (train_number, train_name, date_added)
            VALUES (?, ?, ?)
            ON CONFLICT(train_number) DO UPDATE SET
                train_name = CASE
                    WHEN excluded.train_name != ('Train ' || excluded.train_number)
                    THEN excluded.train_name
                    ELSE favourites.train_name
                END,
                date_added = excluded.date_added
            """,
            (str(train_number), clean_name, now),
        )
        conn.commit()
    return True


def get_favourites(db_path=None):
    with _connect(db_path) as conn:
        return conn.execute(
            "SELECT train_number, train_name, date_added FROM favourites ORDER BY id DESC"
        ).fetchall()


def remove_favourite(train_number, db_path=None):
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM favourites WHERE train_number = ?", (str(train_number),))
        conn.commit()


def is_favourite(train_number, db_path=None):
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM favourites WHERE train_number = ?", (str(train_number),)
        ).fetchone()
    return row is not None


# --- Recent Searches ---

def add_recent_search(search_type, query, db_path=None):
    now = datetime.now().strftime("%d %b, %H:%M")
    with _connect(db_path) as conn:
        conn.execute(
            "DELETE FROM recent_searches WHERE search_type = ? AND query = ?",
            (search_type, query),
        )
        conn.execute(
            "INSERT INTO recent_searches (search_type, query, search_date) VALUES (?, ?, ?)",
            (search_type, query, now),
        )
        conn.commit()


def get_recent_searches(limit=25, db_path=None):
    with _connect(db_path) as conn:
        return conn.execute(
            "SELECT search_type, query, search_date FROM recent_searches ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()


def clear_recent_searches(db_path=None):
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM recent_searches")
        conn.commit()


# --- Tiered Local API Cache ---

def save_cache(cache_key, data_dict, db_path=None):
    now = datetime.now().isoformat(timespec="seconds")
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO api_cache (cache_key, response_json, last_updated) VALUES (?, ?, ?)",
            (cache_key, json.dumps(data_dict), now),
        )
        conn.commit()


def get_cache(cache_key, max_age_minutes=60, count_hit=True, db_path=None):
    """Returns (cached_dict, age_label) if cached entry is fresher than max_age_minutes."""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT response_json, last_updated FROM api_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()

    if not row:
        return None, None

    raw_json, saved_iso = row
    try:
        saved_dt = datetime.fromisoformat(saved_iso)
        age = datetime.now() - saved_dt
        if age > timedelta(minutes=max_age_minutes):
            return None, None

        secs = int(age.total_seconds())
        if secs < 60:
            age_label = "just now"
        elif secs < 3600:
            age_label = f"{secs // 60}m ago"
        elif secs < 86400:
            age_label = f"{secs // 3600}h ago"
        else:
            age_label = f"{secs // 86400}d ago"

        if count_hit:
            increment_stat("cache_hits", db_path=db_path)
        return json.loads(raw_json), age_label
    except (ValueError, json.JSONDecodeError):
        return None, None


def get_cache_entry_count(db_path=None):
    with _connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM api_cache").fetchone()[0]


def clear_cache(db_path=None):
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM api_cache")
        conn.commit()


def search_stations_with_city(query, limit=80, db_path=None):
    """
    Searches built-in city-tagged stations AND the synced SQLite offline station directory.
    Returns list of (code, station_name, city_or_source) deduplicated by code,
    so typing 'Mumbai' shows CSMT, MMCT, LTT, BDTS, DR, KYN, etc. with 0 API calls.
    """
    from config import BUILTIN_STATION_CATALOG

    clean = (query or "").strip()
    low = clean.lower()

    results = []
    seen = set()

    for code, name, city_tags in BUILTIN_STATION_CATALOG:
        if not low or low in code.lower() or low in name.lower() or low in city_tags.lower():
            parts = [p.strip() for p in city_tags.split(",")]
            display_city = f"{parts[0]}, {parts[-1]}" if len(parts) > 1 and parts[0] != parts[-1] else parts[0]
            score = 0 if code.lower() == low else (1 if code.lower().startswith(low) or name.lower().startswith(low) else 2)
            results.append((score, code, name, display_city))
            seen.add(code)

    with _connect(db_path) as conn:
        if clean:
            q = f"%{clean}%"
            rows = conn.execute(
                """
                SELECT station_code, station_name FROM local_stations
                WHERE station_code LIKE ? OR station_name LIKE ?
                ORDER BY CASE WHEN UPPER(station_code) = UPPER(?) THEN 0
                              WHEN station_code LIKE ? THEN 1 ELSE 2 END, station_code
                LIMIT ?
                """,
                (q, q, clean, f"{clean}%", limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT station_code, station_name FROM local_stations ORDER BY station_code LIMIT ?",
                (limit,),
            ).fetchall()

    for code, name in rows:
        cu = code.upper()
        if cu not in seen:
            score = 0 if cu.lower() == low else (1 if cu.lower().startswith(low) or name.lower().startswith(low) else 3)
            results.append((score, cu, name, "Offline Index"))
            seen.add(cu)

    results.sort(key=lambda item: (item[0], item[1]))
    return [(code, name, city) for _, code, name, city in results[:limit]]


def search_trains_for_picker(query, limit=80, db_path=None):
    """Searches favourites + local SQLite train directory (0 API calls)."""
    clean = (query or "").strip()
    low = clean.lower()
    results = []
    seen = set()

    for t_no, t_name, _ in get_favourites(db_path=db_path):
        if not low or low in t_no.lower() or low in t_name.lower():
            results.append((t_no, t_name, "Favourite"))
            seen.add(t_no)

    with _connect(db_path) as conn:
        if clean:
            q = f"%{clean}%"
            rows = conn.execute(
                """
                SELECT train_number, train_name FROM local_trains
                WHERE train_number LIKE ? OR train_name LIKE ?
                ORDER BY CASE WHEN train_number LIKE ? THEN 0 ELSE 1 END, train_number
                LIMIT ?
                """,
                (q, q, f"{clean}%", limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT train_number, train_name FROM local_trains ORDER BY train_number LIMIT ?",
                (limit,),
            ).fetchall()

    for num, name in rows:
        if num not in seen:
            results.append((num, name, "Offline Index"))
            seen.add(num)

    return results[:limit]
