import sqlite3
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "database" / "database.db"

# lata z mniejszą liczbą gier są pomijane, bo wynik byłby przypadkowy
MIN_GAMES = 30

REQUIREMENTS = {"Minimalne": "min", "Zalecane": "rec"}

# granice trochę poniżej pełnych GB, bo część gier podaje np. 4000 MB zamiast 4096
RAM_BINS = [0, 1000, 2000, 4000, 8000, 16000, float("inf")]
RAM_LABELS = ["< 1 GB", "1 GB", "2-3 GB", "4-6 GB", "8-12 GB", "16+ GB"]


@st.cache_data
def load_scores():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        return pd.read_sql(
            """
            SELECT s.publish_year, s.min_ram, s.rec_ram, s.min_cpu, s.rec_cpu
            FROM app_scores s
            JOIN apps a ON a.appid = s.appid
            WHERE a.type = 'game' AND s.publish_year IS NOT NULL
            """,
            conn,
        )
    finally:
        conn.close()


def ram_chart(scores, prefix):
    data = scores[["publish_year", f"{prefix}_ram"]].dropna()
    tiers = pd.cut(data[f"{prefix}_ram"], RAM_BINS, right=False, labels=RAM_LABELS)
    counts = pd.crosstab(data["publish_year"], tiers)
    counts = counts[counts.sum(axis=1) >= MIN_GAMES]

    long = counts.rename_axis(index="year", columns="tier").stack().rename("games").reset_index()
    long["year"] = long["year"].astype(int)
    long["tier"] = long["tier"].astype(str)
    long["order"] = long["tier"].map(RAM_LABELS.index)
    long["share"] = long["games"] / long.groupby("year")["games"].transform("sum")

    return alt.Chart(long).mark_bar().encode(
        x=alt.X("year:O", title="Rok wydania"),
        y=alt.Y("share:Q", title="Udział gier", axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("tier:N", title="RAM", sort=RAM_LABELS,
                        scale=alt.Scale(domain=RAM_LABELS, scheme="viridis")),
        order=alt.Order("order:Q"),
        tooltip=[
            alt.Tooltip("year:O", title="Rok"),
            alt.Tooltip("tier:N", title="RAM"),
            alt.Tooltip("share:Q", title="Udział", format=".1%"),
            alt.Tooltip("games:Q", title="Liczba gier"),
        ],
    )


def cpu_chart(scores):
    parts = []
    for label, prefix in REQUIREMENTS.items():
        stats = scores.groupby("publish_year")[f"{prefix}_cpu"].agg(["median", "count"])
        stats = stats[stats["count"] >= MIN_GAMES].reset_index()
        parts.append(stats.assign(requirement=label))

    data = pd.concat(parts)
    data["publish_year"] = data["publish_year"].astype(int)

    return alt.Chart(data).mark_line(point=True).encode(
        x=alt.X("publish_year:O", title="Rok wydania"),
        y=alt.Y("median:Q", title="Mediana wyniku CPU"),
        color=alt.Color("requirement:N", title="Wymagania", sort=list(REQUIREMENTS)),
        tooltip=[
            alt.Tooltip("publish_year:O", title="Rok"),
            alt.Tooltip("requirement:N", title="Wymagania"),
            alt.Tooltip("median:Q", title="Mediana", format=".0f"),
            alt.Tooltip("count:Q", title="Liczba gier"),
        ],
    )


def start():

    st.title("Analizowanie danych gier")
    st.markdown("Wymagania sprzętowe gier na Steam (Windows) według roku wydania.")

    try:
        scores = load_scores()
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("Brak tabeli app_scores. Uruchom najpierw: python src/parse_data.py")
        return

    st.subheader("Ile RAM-u wymagają gry?")
    choice = st.radio("Wymagania", list(REQUIREMENTS), horizontal=True)
    st.altair_chart(ram_chart(scores, REQUIREMENTS[choice]))

    st.subheader("Jak mocnego procesora wymagają gry?")
    st.altair_chart(cpu_chart(scores))

if __name__ == "__main__":
  start()
