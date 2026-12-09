import json
import os
import sqlite3
import time

import requests

DB_PATH = "../database/database.db"
LIST_URL = "https://api.steampowered.com/IStoreService/GetAppList/v1/"
DETAILS_URL = "https://store.steampowered.com/api/appdetails"
DELAY = 1.5


def init_db(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS appids (
            appid   INTEGER PRIMARY KEY,
            name    TEXT,
            checked BOOLEAN NOT NULL DEFAULT FALSE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS app_details (
            appid      INTEGER PRIMARY KEY,
            success    INTEGER NOT NULL,
            raw_json   TEXT NOT NULL,
            fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()


def scrape_appids(conn, session, api_key):
    row = conn.execute("SELECT MAX(appid) FROM appids").fetchone()
    last_appid = row[0] or 0

    while True:
        r = session.get(
            LIST_URL,
            params={
                "key": api_key,
                "last_appid": last_appid,
                "max_results": 50000,
                "include_games": "true",
                "include_dlc": "true",
                "include_software": "true",
                "include_videos": "true",
                "include_hardware": "true",
            },
            timeout=30,
        )
        r.raise_for_status()

        resp = r.json().get("response") or {}
        apps = resp.get("apps") or []
        if not apps:
            break

        rows = [(a["appid"], a.get("name")) for a in apps if a.get("appid") is not None]
        with conn:
            conn.executemany(
                "INSERT OR IGNORE INTO appids (appid, name, checked) VALUES (?, ?, FALSE)",
                rows,
            )

        last_appid = apps[-1]["appid"]
        print(f"last_appid={last_appid}")

        if not resp.get("have_more_results"):
            break

    print("koniec scrapowania id")


def fetch_details(session, appid, retries=5):
    for attempt in range(retries):
        try:
            r = session.get(
                DETAILS_URL,
                params={"appids": appid, "cc": "us", "l": "english"},
                timeout=15,
            )
            if r.status_code == 429:
                time.sleep(60 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except (requests.ConnectionError, requests.Timeout, ValueError):
            time.sleep(5 * (attempt + 1))
    return None


def scrape_details(conn, session):
    rows = conn.execute("SELECT appid FROM appids WHERE checked = FALSE").fetchall()
    total = len(rows)

    for i, (appid,) in enumerate(rows, 1):
        data = fetch_details(session, appid)
        if data is None:
            continue    # puste zostaną sprawdzone przy kolejnym uruchomieniu

        entry = data.get(str(appid)) or {}
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_details (appid, success, raw_json) VALUES (?, ?, ?)",
                (appid, int(bool(entry.get("success"))), json.dumps(data)),
            )
            conn.execute("UPDATE appids SET checked = TRUE WHERE appid = ?", (appid,))

        if i % 100 == 0:
            print(f"{i}/{total}")
        time.sleep(DELAY)


def start(api_key):
    print("scraper")
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        init_db(conn)
        with requests.Session() as session:
            scrape_appids(conn, session, api_key)
            scrape_details(conn, session)
    finally:
        conn.close()


if __name__ == "__main__":
    start(os.getenv("STEAM_API_KEY"))