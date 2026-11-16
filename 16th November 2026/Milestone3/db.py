import os
import sqlite3
from pathlib import Path

DB_PATH = os.getenv("SQLITE_DB_PATH", "travel.db")

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS trips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            destination TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            purpose TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_trips_employee ON trips(employee_id)")

def create_trip(data):
    with connect() as conn:
        cur = conn.execute("""
            INSERT INTO trips(employee_id, destination, start_date, end_date, purpose)
            VALUES (?, ?, ?, ?, ?)
        """, (data["employee_id"], data["destination"], str(data["start_date"]),
              str(data["end_date"]), data["purpose"]))
        return cur.lastrowid

def get_trip(trip_id):
    with connect() as conn:
        row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        return dict(row) if row else None

def get_latest_trip(employee_id):
    with connect() as conn:
        row = conn.execute("""
            SELECT * FROM trips WHERE employee_id = ?
            ORDER BY created_at DESC, id DESC LIMIT 1
        """, (employee_id,)).fetchone()
        return dict(row) if row else None
