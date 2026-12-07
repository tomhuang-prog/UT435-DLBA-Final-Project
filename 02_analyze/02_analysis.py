import re
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap

"""
02_analysis.py: answer the research question with tables and charts

Pipeline:  01a city data -> 01b DLBA data -> 01c join -> [02 analysis] -> 03 maps

Groups the sites by developer to size each firm:
    A1  What types of housing are being built?
    A2  Where? (neighborhoods and council districts)
    A3  How fast? (sites per year)
    A4  Who builds, and at what scale? (project size x firm size)
    A5  Do they match DLBA's own developer list?
Tables go to outputs/tables/, charts to outputs/figures/.

Sections:
    1. Paths, settings, chart style
    2. Developer table and firm scale (AI-assisted, disclosed in the report)
    3. A1 Development types
    4. A2 Where: neighborhoods and council districts (citywide vs DLBA)
    5. A3 Velocity: development per year
    6. A4 Who and at what scale: project scale x firm scale
    7. A5 Benchmark against DLBA's developer list
    8. Run
"""

# --------------------------------------------------------------------------
# 1. Paths, settings, chart style
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
FINAL = ROOT / "data" / "final"
TABLES = ROOT / "outputs" / "tables"
FIGURES = ROOT / "outputs" / "figures"

# Projects per developer -> firm scale label
FIRM_BINS = [0, 1, 4, 9, np.inf]
FIRM_LABELS = ["Micro (1 project)", "Small (2–4)", "Mid (5–9)", "Large (10+)"]
NO_NAME = ["Individual owner", "Unknown"]

SCALE_LABELS = ["1 unit", "2–4 units", "5–19 units", "20+ units"]

# DLBA's Pre-Development Areas sit in these council districts
PREDEV_DISTRICTS = ["2", "3", "5", "6"]

# Colors from the DLBA logo (blue, green) and the City of Detroit brand (teals, charcoal)
DLBA_BLUE, DLBA_GREEN = "#1e9bd7", "#7ab833"
DETROIT_TEAL, DETROIT_MINT, CHARCOAL = "#0b5d52", "#a8dcc6", "#2e3134"
TYPE_COLORS = {"Single-family": DLBA_BLUE, "Townhouse": DLBA_GREEN, "Two-family": "#9b4fb0",
               "Multifamily": DETROIT_TEAL, "Mixed-use": DETROIT_MINT, "Not known yet": "#b5b8ba"}

# Project scale is ordered, so it goes from mint to dark teal
SCALE_COLORS = ["#a8dcc6", "#3fb39b", "#13806f", "#0b4a42"]
TEAL_RAMP = LinearSegmentedColormap.from_list(
    "detroit_teal", ["#eef8f4", "#a8dcc6", "#3fb39b", "#13806f", "#0b5d52", "#062b26"])

# Noto Sans JP from assets/fonts (same design as Noto Sans CJK JP); default font if missing
for path in (ROOT / "assets" / "fonts").glob("*.otf"):
    font_manager.fontManager.addfont(str(path))

plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e5e5e5", "axes.axisbelow": True,
                     "font.family": ["Noto Sans JP", "DejaVu Sans"], "font.size": 10, "axes.titleweight": "bold",
                     "text.color": CHARCOAL, "axes.labelcolor": CHARCOAL, "axes.edgecolor": CHARCOAL,
                     "xtick.color": CHARCOAL, "ytick.color": CHARCOAL})

def save_chart(fig, name):
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=300, bbox_inches="tight")
    plt.close(fig)

# --------------------------------------------------------------------------
# 2. Developer table and firm scale (AI-assisted, disclosed in the report)
# --------------------------------------------------------------------------

def apply_parent_names(dev):
    """Use developer_notes.csv to merge one-project LLCs into their parent developer.

    developer_notes.csv columns: developer, parent_developer, org_type, note, source_url
    (filled for the top developers from company websites and news; AI-assisted, then checked).
    """
    path = FINAL / "developer_notes.csv"
    if not path.exists():
        return dev, None
    notes = pd.read_csv(path)
    parent = notes.dropna(subset=["parent_developer"]).set_index("developer")["parent_developer"]
    dev["developer"] = dev["developer"].replace(parent.to_dict())
    return dev, notes

def build_developer_table(dev, notes=None):
    """One row per named organization: projects, units, years, places, DLBA share."""
    named = dev[~dev["developer"].isin(NO_NAME)]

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
    table["firm_scale"] = pd.cut(table["n_projects"], FIRM_BINS, labels=FIRM_LABELS).astype(str)

    # Organization type from the research notes (keyed by the parent name)
    if notes is not None:
        types = notes.assign(developer=notes["parent_developer"].fillna(notes["developer"]))
        types = types.drop_duplicates("developer")[["developer", "org_type", "source_url"]]
        table = table.merge(types, on="developer", how="left")
    return table.sort_values(["n_projects", "total_units"], ascending=False)

# --------------------------------------------------------------------------
# 3. A1 Development types
# --------------------------------------------------------------------------

def a1_types(dev):
    table = (dev.groupby("dev_type")
             .agg(sites=("dev_id", "size"), units=("units", "sum"))
             .sort_values("sites", ascending=False).reset_index())
    table.to_csv(TABLES / "a1_types.csv", index=False)

    # Same size as the A1 map (6 x 8 in): sites on top, units below
    fig, axes = plt.subplots(2, 1, figsize=(6, 8))
    colors = table["dev_type"].map(TYPE_COLORS)
    for ax, column, label in zip(axes, ["sites", "units"], ["Number of sites", "Number of housing units"]):
        ax.barh(table["dev_type"], table[column], color=colors)
        ax.set_title(f"{label} by development type")
        ax.set_xlabel(label)
        ax.invert_yaxis()
    save_chart(fig, "a1_types.png")
    return table

# --------------------------------------------------------------------------
# 4. A2 Where: neighborhoods and council districts (citywide vs DLBA)
# --------------------------------------------------------------------------

def a2_where(dev):
    # Top 15 neighborhoods by number of sites, with the DLBA share
    hoods = (dev.groupby("neighborhood")
             .agg(sites=("dev_id", "size"), units=("units", "sum"), dlba_sites=("is_dlba", "sum"))
             .sort_values("sites", ascending=False).head(15).reset_index())
    hoods.to_csv(TABLES / "a2_neighborhoods.csv", index=False)

    # Council districts, flagging the four that hold DLBA Pre-Development Areas
    districts = (dev.groupby("council_district")
                 .agg(sites=("dev_id", "size"), units=("units", "sum"), dlba_sites=("is_dlba", "sum"))
                 .reset_index())
    districts["predev_area"] = districts["council_district"].astype(str).isin(PREDEV_DISTRICTS)
    districts.to_csv(TABLES / "a2_districts.csv", index=False)

    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(hoods["neighborhood"], hoods["sites"], color=DLBA_BLUE, label="All sites")
    ax.barh(hoods["neighborhood"], hoods["dlba_sites"], color=DETROIT_TEAL, label="DLBA-sourced")
    ax.invert_yaxis()
    ax.set_title("Top 15 neighborhoods by new-construction sites")
    ax.set_xlabel("Sites")
    ax.legend(frameon=False)
    save_chart(fig, "a2_neighborhoods.png")
    return hoods, districts

# --------------------------------------------------------------------------
# 5. A3 Velocity: development per year
# --------------------------------------------------------------------------

def a3_velocity(dev, infill):
    # Permits per year by project scale (2018 has only December, so it starts in 2019)
    permits = dev[dev["sources"].str.contains("permit") & dev["year"].between(2019, 2026)]
    per_year = pd.crosstab(permits["year"].astype(int), permits["project_scale"].fillna("Unknown"))
    per_year = per_year.reindex(columns=SCALE_LABELS + ["Unknown"], fill_value=0)

    # DLBA lots sold for construction per year, for comparison
    dlba_sales = infill["closing_date"].dt.year.value_counts().rename("dlba_lots_sold")
    table = per_year.join(dlba_sales, how="left").fillna(0).astype(int)
    table.to_csv(TABLES / "a3_per_year.csv")

    # Two panels: permits on top, DLBA sales below
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9, 7), sharex=True,
                                      gridspec_kw={"height_ratios": [2, 1]})
    bar_base = np.zeros(len(per_year))
    for label, color in zip(SCALE_LABELS + ["Unknown"], SCALE_COLORS + ["#c4c4c4"]):
        top.bar(per_year.index, per_year[label], bottom=bar_base, color=color,
                label=label, edgecolor="white", linewidth=1)
        bar_base += per_year[label].to_numpy()
    top.set_title("New-construction residential permits per year, by project size", pad=30)
    top.set_ylabel("Permits")
    # Legend in one row between the title and the bars
    top.legend(frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 1.0))

    bottom.bar(table.index, table["dlba_lots_sold"], color=DETROIT_TEAL)
    bottom.set_title("DLBA lots sold for new construction per year")
    bottom.set_ylabel("Lots")
    bottom.set_xticks(table.index, [f"{y}\n(to date)" if y == 2026 else str(y) for y in table.index])
    save_chart(fig, "a3_per_year.png")
    return table

# --------------------------------------------------------------------------
# 6. A4 Who and at what scale: project scale x firm scale
# --------------------------------------------------------------------------

def a4_who(dev, developers):
    # Each site gets its developer's firm scale; people and unknowns form their own group
    firm_of = developers.set_index("developer")["firm_scale"]
    dev["firm_scale"] = dev["developer"].map(firm_of).fillna(dev["developer"])
    # Columns from smallest to largest developer, with unnamed groups on the left
    firm_order = ["Unknown", "Individual owner"] + FIRM_LABELS

    known = dev.dropna(subset=["project_scale"])
    sites = pd.crosstab(known["project_scale"], known["firm_scale"]).reindex(
        index=SCALE_LABELS, columns=firm_order, fill_value=0)
    units = pd.crosstab(known["project_scale"], known["firm_scale"], values=known["units"],
                        aggfunc="sum").reindex(index=SCALE_LABELS, columns=firm_order).fillna(0)
    sites.to_csv(TABLES / "a4_crosstab_sites.csv")
    units.to_csv(TABLES / "a4_crosstab_units.csv")

    # Summary numbers
    small = known["units"] <= 4
    top10 = developers.nlargest(10, "total_units")["total_units"].sum()
    summary = pd.Series({
        "sites with known units": len(known),
        "share of sites with 1-4 units (%)": round(100 * small.mean(), 1),
        "share of units in 1-4 unit projects (%)": round(100 * known.loc[small, "units"].sum() / known["units"].sum(), 1),
        "named developers": len(developers),
        "share of named-developer units built by top 10 (%)": round(100 * top10 / developers["total_units"].sum(), 1),
    })
    summary.to_csv(TABLES / "a4_summary.csv", header=["value"])
    developers.head(25).to_csv(TABLES / "a4_top_developers.csv", index=False)

    # Cross-tab heat map: rows = project size (1 unit at the bottom), columns = developer size
    fig, ax = plt.subplots(figsize=(10, 4.5))
    image = ax.imshow(sites.to_numpy(), cmap=TEAL_RAMP, origin="lower")
    ax.set_xticks(range(len(firm_order)), [c.replace(" ", "\n", 1) for c in firm_order], fontsize=9)
    ax.set_yticks(range(len(SCALE_LABELS)), SCALE_LABELS)
    ax.grid(False)
    for (i, j), value in np.ndenumerate(sites.to_numpy()):
        ax.text(j, i, value, ha="center", va="center",
                color="white" if value > sites.to_numpy().max() / 2 else CHARCOAL)
    ax.set_title("Sites by project size (rows) and developer size (columns)")
    ax.set_xlabel("Developer size (number of projects)")
    ax.set_ylabel("Project size")
    fig.colorbar(image, ax=ax, label="Sites", shrink=0.8)
    save_chart(fig, "a4_crosstab.png")
    return summary

# --------------------------------------------------------------------------
# 7. A5 Benchmark against DLBA's developer list
# --------------------------------------------------------------------------

def a5_benchmark(developers):
    """Which developers on DLBA's list also appear in our data."""
    dlba_list = pd.read_csv(CLEAN / "dlba_developer_list.csv").drop_duplicates("name_key")
    ours = developers["developer"]

    rows = []
    for _, d in dlba_list.iterrows():
        # "CHN Housing Partners / Detroit Blight Busters" and "X (Getting It Done, LLC)"
        # are checked name by name, without LLC-type words
        names = re.split(r"[/()+]", re.sub(r"[^A-Z0-9/()+ ]", " ", d["developer"].upper()))
        parts = [" ".join(re.sub(r"\b(?:LLC|INC|CORP)\b", "", n).split()) for n in names]
        parts = [p for p in parts if len(p) >= 4]

        match = developers[ours.apply(lambda name: any(p in name for p in parts))]
        rows.append({"dlba_developer": d["developer"], "dlba_scale": d["dlba_scale"],
                     "found": len(match) > 0,
                     "our_names": "; ".join(match["developer"]),
                     "our_projects": match["n_projects"].sum(),
                     "our_firm_scale": "; ".join(match["firm_scale"].unique())})
    table = pd.DataFrame(rows)
    table.to_csv(TABLES / "a5_benchmark.csv", index=False)
    print(f"A5: found {table['found'].sum()} of {len(table)} DLBA-listed developers")
    return table

# --------------------------------------------------------------------------
# 8. Run
# --------------------------------------------------------------------------

if __name__ == "__main__":
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    dev = gpd.read_file(FINAL / "developments.gpkg")
    infill = pd.read_csv(CLEAN / "dlba_infill_sold.csv", parse_dates=["closing_date"])

    dev, notes = apply_parent_names(dev)
    developers = build_developer_table(dev, notes)
    developers.to_csv(FINAL / "developers.csv", index=False)

    a1_types(dev)
    a2_where(dev)
    a3_velocity(dev, infill)
    print(a4_who(dev, developers).to_string())
    a5_benchmark(developers)

    # Site -> developer and firm scale, for the maps
    dev[["dev_id", "developer", "firm_scale"]].to_csv(FINAL / "site_firms.csv", index=False)
    print(developers.head(15)[["developer", "n_projects", "total_units", "firm_scale"]].to_string())
