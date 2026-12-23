from __future__ import annotations

import html
import re
import sqlite3
from pathlib import Path
from typing import Any
from bs4 import BeautifulSoup

from hardware.cpu import cpu_score
from hardware.ram import parse_ram, ram_score

DB_PATH = Path(__file__).resolve().parent.parent / "database" / "database.db"

REQ_COLUMNS = (
    "win_min",
    "win_rec",
    # "mac_min",
    # "mac_rec",
    # "linux_min",
    # "linux_rec",
)


CREATE_SCORES = """
    CREATE TABLE IF NOT EXISTS app_scores (
        appid        INTEGER PRIMARY KEY REFERENCES apps(appid) ON DELETE CASCADE,
        app_name     TEXT,
        publish_year INTEGER,
        min_ram      INTEGER,
        min_cpu      INTEGER,
        min_gpu      INTEGER,
        min_disk     INTEGER,
        rec_ram      INTEGER,
        rec_cpu      INTEGER,
        rec_gpu      INTEGER,
        rec_disk     INTEGER
    )
"""

UPDATE_SCORES = """
    INSERT INTO app_scores
        (appid, app_name, publish_year, min_ram, min_cpu, rec_ram, rec_cpu)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(appid) DO UPDATE SET
        app_name     = excluded.app_name,
        publish_year = excluded.publish_year,
        min_ram      = excluded.min_ram,
        min_cpu      = excluded.min_cpu,
        rec_ram      = excluded.rec_ram,
        rec_cpu      = excluded.rec_cpu
"""

_HTML_TAG_RE = re.compile(r"<[a-zA-Z/][^>]*>")
_HTML_ENTITY_RE = re.compile(r"&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);")


def looks_like_html(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    return bool(_HTML_TAG_RE.search(value) or _HTML_ENTITY_RE.search(value))


def parse_requirements_field(value: Any) -> dict[str, str]:

    if not isinstance(value, str) or not value.strip():
        return {}

    parsed: dict[str, str] = {}

    if looks_like_html(value):
        soup = BeautifulSoup(value, "html.parser")
        items = soup.find_all("li")

        if items:
            for li in items:
                strong = li.find("strong")
                if strong:
                    key = strong.get_text(" ", strip=True).rstrip(":")
                    strong.extract()
                    val = html.unescape(li.get_text(" ", strip=True))
                    if key:
                        parsed[key] = val
                else:
                    text = html.unescape(li.get_text(" ", strip=True))
                    if ":" in text:
                        k, v = text.split(":", 1)
                        parsed[k.strip()] = v.strip()
            return parsed

        # HTML without <li> (<br> separated lines)
        plain = html.unescape(soup.get_text("\n"))
    else:
        plain = html.unescape(value)

    for line in plain.splitlines():
        line = line.strip().lstrip("-•* ").strip()
        if not line or line.lower() in {"minimum:", "recommended:"}:
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            parsed[k.strip()] = v.strip()

    return parsed


def handle_requirement_record(row: sqlite3.Row) -> dict[str, dict[str, str]]:

    appid = row["appid"]
    tokenized: dict[str, dict[str, str]] = {}

    for col in REQ_COLUMNS:
        raw_val = row[col]
        fields = parse_requirements_field(raw_val)
        if fields:
            tokenized[col] = fields

    return tokenized


def score_requirements(fields: dict[str, str]) -> tuple[int | None, int | None]:
    # Return (ram, cpu) scores for one parsed requirements column
    ram = parse_ram(fields.get("Memory"))
    
    return (
        ram_score(*ram) if ram else None,
        cpu_score(fields.get("Processor")),
    )


def publish_year(release_date: str | None, coming_soon: int | None) -> int | None:
    if coming_soon or not release_date: return None

    match = re.search(r"\b(?:19|20)\d{2}\b", release_date)
    return int(match.group()) if match else None


def process_records(db_path: str | Path = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        conn.execute(CREATE_SCORES)

        cols = ", ".join(f"r.{col}" for col in REQ_COLUMNS)
        rows = conn.execute(f"""
            SELECT r.appid, a.name, a.release_date, a.coming_soon, {cols}
            FROM app_requirements r
            JOIN apps a ON a.appid = r.appid
        """)

        scores = []
        for i, row in enumerate(rows, 1):
            reqs = handle_requirement_record(row)

            scores.append((
                row["appid"],
                row["name"],
                publish_year(row["release_date"], row["coming_soon"]),
                *score_requirements(reqs.get("win_min", {})),
                *score_requirements(reqs.get("win_rec", {})),
            ))

            if i % 10000 == 0:
                print(f"parsed: {i}")

        with conn:
            conn.executemany(UPDATE_SCORES, scores)

        print(f"saved {len(scores)} rows to app_scores")

    finally:
        conn.close()


if __name__ == "__main__":
    process_records()
