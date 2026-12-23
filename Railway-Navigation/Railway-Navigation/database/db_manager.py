import json
import sqlite3
from datetime import datetime, timedelta
from config import DB_PATH


def _connect(db_path=None):
    return sqlite3.connect(db_path or DB_PATH)


def setup_database(db_path=None):
    """Creates SQLite tables for favourites, recent searches, and local API caching."""
    with _connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS favourites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                train_number TEXT UNIQUE NOT NULL,
                train_name TEXT NOT NULL,
                date_added TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recent_searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                search_type TEXT NOT NULL,
                query TEXT NOT NULL,
                search_date TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS api_cache (
                cache_key TEXT PRIMARY KEY,
                response_json TEXT NOT NULL,
                last_updated TEXT NOT NULL
            )
        """)
        conn.commit()


# --- Favourites ---

def add_favourite(train_number, train_name, db_path=None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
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
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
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


def get_recent_searches(limit=20, db_path=None):
    with _connect(db_path) as conn:
        return conn.execute(
            "SELECT search_type, query, search_date FROM recent_searches ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()


def clear_recent_searches(db_path=None):
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM recent_searches")
        conn.commit()


# --- Local API Cache ---

def save_cache(cache_key, data_dict, db_path=None):
    now = datetime.now().isoformat(timespec="seconds")
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO api_cache (cache_key, response_json, last_updated) VALUES (?, ?, ?)",
            (cache_key, json.dumps(data_dict), now),
        )
        conn.commit()


def get_cache(cache_key, max_age_hours=24, db_path=None):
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
        if datetime.now() - saved_dt > timedelta(hours=max_age_hours):
            return None, None
        return json.loads(raw_json), saved_dt.strftime("%Y-%m-%d %H:%M")
    except (ValueError, json.JSONDecodeError):
        return None, None


def get_cached_train_name(train_number, db_path=None):
    """Looks up a train's name from local SQLite cache or favourites without calling the API."""
    with _connect(db_path) as conn:
        fav = conn.execute(
            "SELECT train_name FROM favourites WHERE train_number = ?", (str(train_number),)
        ).fetchone()
        if fav and fav[0] and fav[0] != f"Train {train_number}":
            return fav[0]

        rows = conn.execute(
            "SELECT response_json FROM api_cache WHERE cache_key LIKE ?",
            (f"schedule_{train_number}%",),
        ).fetchall()

    for (raw_json,) in rows:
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


def clear_cache(db_path=None):
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM api_cache")
        conn.commit()
