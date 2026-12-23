import sqlite3
from datetime import datetime

DB_NAME = "railway.db"


def setup_database():
    """Creates the tables if they do not exist yet."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Table 1: Favourite Trains
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS favourites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            train_number TEXT UNIQUE,
            train_name TEXT,
            date_added TEXT
        )
    """)

    # Table 2: Recent Searches
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recent_searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            search_type TEXT,
            query TEXT,
            search_date TEXT
        )
    """)

    conn.commit()
    conn.close()


def add_favourite(train_number, train_name):
    """Saves a train to favourites."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    try:
        cursor.execute(
            "INSERT OR IGNORE INTO favourites (train_number, train_name, date_added) VALUES (?, ?, ?)",
            (train_number, train_name, now)
        )
        conn.commit()
        return True
    except Exception as e:
        print("Database Error:", e)
        return False
    finally:
        conn.close()


def get_favourites():
    """Returns all saved favourite trains."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT train_number, train_name, date_added FROM favourites ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def remove_favourite(train_number):
    """Removes a train from favourites."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM favourites WHERE train_number = ?", (train_number,))
    conn.commit()
    conn.close()


def add_recent_search(search_type, query):
    """Logs a recent search."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    cursor.execute(
        "INSERT INTO recent_searches (search_type, query, search_date) VALUES (?, ?, ?)",
        (search_type, query, now)
    )
    conn.commit()
    conn.close()


def get_recent_searches():
    """Returns the last 10 searches."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT search_type, query, search_date FROM recent_searches ORDER BY id DESC LIMIT 10")
    rows = cursor.fetchall()
    conn.close()
    return rows