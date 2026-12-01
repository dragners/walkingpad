import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

DATA_DIR = Path.home() / "Library/Application Support/WalkingPad"
PERIODS = {"7d": (7, "7 días"), "30d": (30, "1 mes"), "365d": (365, "1 año"), "all": (None, "Todo")}


def database():
    DATA_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DATA_DIR / "sessions.sqlite3")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS sessions
               (started REAL PRIMARY KEY, seconds INTEGER, steps INTEGER, metres INTEGER)""")
    return db


def record(started, status):
    with closing(database()) as db, db:
        db.execute("INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?)",
                   (started, status["time"], status["steps"], round(status["dist"] * 1000)))


def history(period):
    days, _ = PERIODS[period]
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    cutoff = (today - timedelta(days=days - 1)).timestamp() if days else 0
    with closing(database()) as db:
        return db.execute("SELECT * FROM sessions WHERE started >= ? ORDER BY started DESC", (cutoff,)).fetchall()


def duration(seconds):
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"
