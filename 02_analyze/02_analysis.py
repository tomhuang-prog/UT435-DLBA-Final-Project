from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


"""
02_analysis.py: answer the research question with tables and charts

Run:     python 02_analyze/02_analysis.py
Needs:   data/final/developments.gpkg (from 01c), data/clean/dlba_developer_list.csv (from 01b)
         data/final/developer_notes.csv (hand/AI-checked developer types; optional)
Output:  data/final/developers.csv
         outputs/tables/*.csv
         outputs/figures/*.png (non-spatial charts)

Sections:
    1. Paths and loading
    2. Developer table and firm scale (AI-assisted, disclosed in the report)
    3. A1 Development types
    4. A2 Where: neighborhoods and council districts (citywide vs DLBA)
    5. A3 Velocity: development per year
    6. A4 Who and at what scale: project scale x firm scale
    7. A5 Benchmark against DLBA's developer list
"""


# --------------------------------------------------------------------------
# 1. Paths and loading
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
FINAL = ROOT / "data" / "final"
TABLES = ROOT / "outputs" / "tables"
FIGURES = ROOT / "outputs" / "figures"

# Projects since 2019 per developer -> firm scale label
FIRM_BINS = [0, 1, 4, 9, np.inf]
FIRM_LABELS = ["Micro (1 project)", "Small (2–4)", "Mid (5–9)", "Large (10+)"]


# --------------------------------------------------------------------------
# 2. Developer table and firm scale (AI-assisted, disclosed in the report)
# --------------------------------------------------------------------------

def build_developer_table(dev):
    """One row per named organization: projects, units, years, places, DLBA share."""
    named = dev[~dev["developer"].isin(["Individual owner", "Unknown"])]

    table = named.groupby("developer").agg(
        n_projects=("dev_id", "count"),
        total_units=("units", "sum"),
        first_year=("year", "min"),
        last_year=("year", "max"),
        n_neighborhoods=("neighborhood", "nunique"),
        neighborhoods=("neighborhood", lambda s: "; ".join(sorted(s.dropna().unique())[:5])),
        pct_dlba=("is_dlba", "mean"),
    ).reset_index()

    table["pct_dlba"] = (table["pct_dlba"] * 100).round(0)
    table["firm_scale"] = pd.cut(table["n_projects"], FIRM_BINS, labels=FIRM_LABELS)
    return table.sort_values(["n_projects", "total_units"], ascending=False)


def add_developer_notes(table):
    """Join developer_notes.csv: org_type, parent developer and a source URL.

    developer_notes.csv is filled in for the top ~30 developers by looking up
    company websites and news (AI-assisted, then checked by hand). Columns:
    developer, parent_developer, org_type, note, source_url
    """
    path = FINAL / "developer_notes.csv"
    if not path.exists():
        return table
    notes = pd.read_csv(path)
    return table.merge(notes, on="developer", how="left")


# --------------------------------------------------------------------------
# 3. A1 Development types
# --------------------------------------------------------------------------

# TODO: sites and units by dev_type -> outputs/tables/a1_types.csv + bar chart


# --------------------------------------------------------------------------
# 4. A2 Where: neighborhoods and council districts (citywide vs DLBA)
# --------------------------------------------------------------------------

# TODO: top 15 neighborhoods by sites and units, all vs is_dlba
# TODO: council districts 2, 3, 5, 6 hold DLBA's Pre-Development Areas -> compare to the rest


# --------------------------------------------------------------------------
# 5. A3 Velocity: development per year
# --------------------------------------------------------------------------

# TODO: permits per year 2019–2026 (2026 = year to date), stacked by project_scale
# TODO: DLBA construction sales per year on the same chart


# --------------------------------------------------------------------------
# 6. A4 Who and at what scale: project scale x firm scale
# --------------------------------------------------------------------------

# TODO: pd.crosstab(project_scale, firm_scale) for sites and for units
# TODO: share of sites vs share of units in 1–4 unit projects
# TODO: concentration: share of units built by the top 10 developers


# --------------------------------------------------------------------------
# 7. A5 Benchmark against DLBA's developer list
# --------------------------------------------------------------------------

# TODO: match DLBA's 24 developers to ours by name_key and parent_developer
# TODO: report found / not found, and compare DLBA's Small/Medium/Large with firm_scale


if __name__ == "__main__":
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    dev = gpd.read_file(FINAL / "developments.gpkg")
    developers = add_developer_notes(build_developer_table(dev))
    developers.to_csv(FINAL / "developers.csv", index=False)
    print(developers.head(20).to_string())
