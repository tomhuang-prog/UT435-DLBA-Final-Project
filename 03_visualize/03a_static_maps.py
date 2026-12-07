from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pygris
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.ticker import ScalarFormatter
from matplotlib_scalebar.scalebar import ScaleBar

"""
03a_static_maps.py: maps for the report

Pipeline:  01a city data -> 01b DLBA data -> 01c join -> 02 analysis -> [03 maps]

Draws three maps of the sites and saves them to outputs/figures/:
    map_heat_units.png   where new housing units cluster
    map_dev_types.png    sites by development type
    map_dlba.png         DLBA-sourced sites by status

Sections:
    1. Paths, colors, city boundary
    2. Map furniture: scale bar, north arrow, credit
    3. Heat map of new units
    4. Point maps (development type, DLBA status)
    5. Run
"""

# --------------------------------------------------------------------------
# 1. Paths, colors, city boundary
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "data" / "final"
FIGURES = ROOT / "outputs" / "figures"

# Michigan South State Plane (feet)
CRS = 2253

# Colors from the DLBA logo (blue, green) and the City of Detroit brand (teals, charcoal),
# same as the charts and the web map
DLBA_BLUE, DLBA_GREEN = "#1e9bd7", "#7ab833"
DETROIT_TEAL, DETROIT_MINT, CHARCOAL = "#0b5d52", "#a8dcc6", "#2e3134"
TYPE_COLORS = {"Single-family": DLBA_BLUE, "Townhouse": DLBA_GREEN, "Two-family": "#9b4fb0",
               "Multifamily": DETROIT_TEAL, "Mixed-use": DETROIT_MINT, "Not known yet": "#b5b8ba"}
STATUS_COLORS = {"Completed": DETROIT_TEAL, "Permitted": DLBA_BLUE, "Pipeline": DLBA_GREEN}
TEAL_RAMP = LinearSegmentedColormap.from_list(
    "detroit_teal", ["#eef8f4", "#a8dcc6", "#3fb39b", "#13806f", "#0b5d52", "#062b26"])

# Noto Sans JP from assets/fonts (same design as Noto Sans CJK JP); default font if missing
for path in (ROOT / "assets" / "fonts").glob("*.otf"):
    font_manager.fontManager.addfont(str(path))
plt.rcParams.update({"font.family": ["Noto Sans JP", "DejaVu Sans"], "text.color": CHARCOAL})

def detroit_boundary():
    """Detroit city outline from the Census (pygris)."""
    places = pygris.places(state="MI", cb=True, year=2023, cache=True)
    return places[places["NAME"] == "Detroit"].to_crs(CRS)

# --------------------------------------------------------------------------
# 2. Map furniture: scale bar, north arrow, credit
# --------------------------------------------------------------------------

def add_map_furniture(ax, title):
    ax.set_title(title, fontsize=14, weight="bold")
    ax.set_axis_off()

    # Scale bar: 1 map unit = 1 US survey foot in EPSG:2253, drawn as 2 miles
    ax.add_artist(ScaleBar(1, units="ft", dimension="imperial-length", location="lower left",
                           fixed_value=2, fixed_units="mi", frameon=False, color=CHARCOAL))

    # North arrow
    ax.annotate("N", xy=(0.95, 0.93), xytext=(0.95, 0.83), xycoords="axes fraction",
                ha="center", fontsize=12, weight="bold",
                arrowprops=dict(facecolor=CHARCOAL, width=4, headwidth=12))

    # Data credit
    ax.text(0.99, 0.01, "Data: City of Detroit Open Data (2026), DLBA, U.S. Census (2023)",
            transform=ax.transAxes, ha="right", fontsize=7, color="gray")

def save_map(fig, name):
    fig.savefig(FIGURES / name, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved -> outputs/figures/{name}")

# --------------------------------------------------------------------------
# 3. Heat map of new units
# --------------------------------------------------------------------------

def heat_map(dev, city):
    # Sites with a known unit count; each half-mile square sums the units inside it
    sites = dev.dropna(subset=["units"])
    fig, ax = plt.subplots(figsize=(10, 8))
    city.plot(ax=ax, color="#f4f4f4", edgecolor="none")

    # Square grid over the city: 2,640 ft = half a mile in EPSG:2253
    xmin, ymin, xmax, ymax = city.total_bounds
    xbins = np.arange(xmin, xmax + 2640, 2640)
    ybins = np.arange(ymin, ymax + 2640, 2640)
    *_, squares = ax.hist2d(sites.geometry.x, sites.geometry.y, bins=[xbins, ybins],
                            weights=sites["units"], cmin=1, cmap=TEAL_RAMP, norm=LogNorm(vmin=1))

    city.boundary.plot(ax=ax, color=CHARCOAL, linewidth=0.8)
    ax.set_aspect("equal")
    colorbar = fig.colorbar(squares, ax=ax, label="New housing units per half-mile square (log scale)",
                            shrink=0.6)
    colorbar.ax.yaxis.set_major_formatter(ScalarFormatter())
    add_map_furniture(ax, "Where new housing units are being built in Detroit")
    save_map(fig, "map_heat_units.png")

# --------------------------------------------------------------------------
# 4. Point maps (development type, DLBA status)
# --------------------------------------------------------------------------

def point_map(dev, city, column, colors, title, file_name):
    """Dots colored by a category; dot size grows with the number of units."""
    fig, ax = plt.subplots(figsize=(10, 8))
    city.plot(ax=ax, color="#f4f4f4", edgecolor=CHARCOAL, linewidth=0.8)

    # Plot bigger projects first so small ones stay visible on top
    dev = dev.sort_values("units", ascending=False, na_position="last")
    sizes = 12 + 6 * np.sqrt(dev["units"].fillna(1))
    # Categories listed first are drawn on top (zorder), so the many Pipeline / Not known dots stay below
    for i, (label, color) in enumerate(colors.items()):
        rows = dev[column] == label
        if rows.any():
            ax.scatter(dev.geometry.x[rows], dev.geometry.y[rows], s=sizes[rows], color=color,
                       edgecolor="white", linewidth=0.4, label=f"{label} ({rows.sum()})",
                       zorder=10 - i)
    legend = ax.legend(title=column.replace("_", " ").capitalize() + " (number of sites)",
                       loc="lower right", bbox_to_anchor=(1, 0.06), frameon=False)
    # Same dot size for every legend entry (map dots vary with units)
    for handle in legend.legend_handles:
        handle.set_sizes([60])
    ax.text(1, 0.03, "Dot size = number of housing units", transform=ax.transAxes,
            ha="right", fontsize=8, color="gray")
    add_map_furniture(ax, title)
    save_map(fig, file_name)

# --------------------------------------------------------------------------
# 5. Run
# --------------------------------------------------------------------------

if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    dev = gpd.read_file(FINAL / "developments.gpkg").to_crs(CRS)
    city = detroit_boundary()

    heat_map(dev, city)
    point_map(dev, city, "dev_type", TYPE_COLORS,
              "New residential construction by development type", "map_dev_types.png")
    point_map(dev[dev["is_dlba"]], city, "status", STATUS_COLORS,
              "DLBA-sourced construction sites by status", "map_dlba.png")
