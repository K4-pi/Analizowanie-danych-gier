from __future__ import annotations

import html
import re
import sqlite3
from typing import Any
from bs4 import BeautifulSoup

from hardware.cpu import get_cpu
from hardware.ram import get_ram

REQ_COLUMNS = (
    "win_min",
    # "win_rec",
    # "mac_min",
    # "mac_rec",
    # "linux_min",
    # "linux_rec",
)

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


def process_records(db_path: str = "../database/database.db") -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        cols = ", ".join(REQ_COLUMNS)
        cursor = conn.execute(f"SELECT appid, {cols} FROM app_requirements")

        i = 0

        for row in cursor:
            reqs = handle_requirement_record(row)

            cpu = reqs.get("win_min", {}).get("Processor")
            memory = reqs.get("win_min", {}).get("Memory")
            
            i += 1

            print(f"appid: {row["appid"]}")
            get_cpu(cpu)
            get_ram(memory)
            print()

            if i >= 250:
                break

    finally:
        conn.close()


if __name__ == "__main__":
    process_records("../database/database.db")