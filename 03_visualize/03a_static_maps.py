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

Draws three maps of the sites and saves them to outputs/figures/, numbered by the
analysis they support (A1-A5 in 02). Each map is written out in full in its own
section, so one can be changed without the others:
    a1_map_dev_types.png    A1: sites by development type
    a2_map_heat_units.png   A2: where new housing units cluster
    a2_map_dlba.png         A2: DLBA-sourced sites by status

Sections:
    1. Paths, colors, font
    2. A1 Development type map
    3. A2 Heat map of new units
    4. A2 DLBA status map
    5. Run
"""

# --------------------------------------------------------------------------
# 1. Paths, colors, font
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

# Noto Sans JP from assets/fonts (same design as Noto Sans CJK JP); default font if missing
for path in (ROOT / "assets" / "fonts").glob("*.otf"):
    font_manager.fontManager.addfont(str(path))
plt.rcParams.update({"font.family": ["Noto Sans JP", "DejaVu Sans"], "text.color": CHARCOAL})

# --------------------------------------------------------------------------
# 2. A1 Development type map
# --------------------------------------------------------------------------

def a1_map_dev_types(dev, city):
    fig, ax = plt.subplots(figsize=(6, 8))
    ax.set_title("New residential construction by development type", fontsize=14, weight="bold")
    ax.set_axis_off()

    # City background and outline
    city.plot(ax=ax, color="#f4f4f4", edgecolor=CHARCOAL, linewidth=0.8)

    # One dot per site; bigger projects drawn first so small dots stay visible on top
    colors = {"Single-family": DLBA_BLUE, "Townhouse": DLBA_GREEN, "Two-family": "#9b4fb0",
              "Multifamily": DETROIT_TEAL, "Mixed-use": DETROIT_MINT, "Not known yet": "#b5b8ba"}
    dev = dev.sort_values("units", ascending=False, na_position="last")
    sizes = 12 + 6 * np.sqrt(dev["units"].fillna(1))

    # Types listed first are drawn on top (zorder), so the many "Not known yet" dots stay below
    for i, (dev_type, color) in enumerate(colors.items()):
        rows = dev["dev_type"] == dev_type
        ax.scatter(dev.geometry.x[rows], dev.geometry.y[rows], s=sizes[rows], color=color,
                   edgecolor="white", linewidth=0.4, zorder=10 - i,
                   label=f"{dev_type} ({rows.sum()})")

    # Legend with one dot size for every entry
    legend = ax.legend(title="Development type (number of sites)", loc="lower right",
                       bbox_to_anchor=(1, 0.06), frameon=False)
    for handle in legend.legend_handles:
        handle.set_sizes([60])
    ax.text(1, 0.03, "Dot size = number of housing units", transform=ax.transAxes,
            ha="right", fontsize=8, color="gray")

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

    fig.savefig(FIGURES / "a1_map_dev_types.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved -> outputs/figures/a1_map_dev_types.png")

# --------------------------------------------------------------------------
# 3. A2 Heat map of new units
# --------------------------------------------------------------------------

def a2_map_heat_units(dev, city):
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.set_title("Where new housing units are being built in Detroit", fontsize=14, weight="bold")
    ax.set_axis_off()

    # City background
    city.plot(ax=ax, color="#f4f4f4", edgecolor="none")

    # Half-mile squares (2,640 ft) shaded by the units inside them, log scale
    sites = dev.dropna(subset=["units"])
    xmin, ymin, xmax, ymax = city.total_bounds
    xbins = np.arange(xmin, xmax + 2640, 2640)
    ybins = np.arange(ymin, ymax + 2640, 2640)
    ramp = LinearSegmentedColormap.from_list(
        "detroit_teal", ["#eef8f4", "#a8dcc6", "#3fb39b", "#13806f", "#0b5d52", "#062b26"])
    *_, squares = ax.hist2d(sites.geometry.x, sites.geometry.y, bins=[xbins, ybins],
                            weights=sites["units"], cmin=1, cmap=ramp, norm=LogNorm(vmin=1))

    # City outline on top
    city.boundary.plot(ax=ax, color=CHARCOAL, linewidth=0.8)
    ax.set_aspect("equal")

    # Colorbar with plain numbers (1, 10, 100) instead of powers of ten
    colorbar = fig.colorbar(squares, ax=ax, shrink=0.6,
                            label="New housing units per half-mile square (log scale)")
    colorbar.ax.yaxis.set_major_formatter(ScalarFormatter())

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

    fig.savefig(FIGURES / "a2_map_heat_units.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved -> outputs/figures/a2_map_heat_units.png")

# --------------------------------------------------------------------------
# 4. A2 DLBA status map
# --------------------------------------------------------------------------

def a2_map_dlba(dev, city):
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.set_title("DLBA-sourced construction sites by status", fontsize=14, weight="bold")
    ax.set_axis_off()

    # City background and outline
    city.plot(ax=ax, color="#f4f4f4", edgecolor=CHARCOAL, linewidth=0.8)

    # DLBA-sourced sites only; bigger projects drawn first so small dots stay visible on top
    colors = {"Completed": DETROIT_TEAL, "Permitted": DLBA_BLUE, "Pipeline": DLBA_GREEN}
    dlba = dev[dev["is_dlba"]].sort_values("units", ascending=False, na_position="last")
    sizes = 40 + 15 * np.sqrt(dlba["units"].fillna(1))

    # Statuses listed first are drawn on top (zorder), so the many Pipeline dots stay below
    for i, (status, color) in enumerate(colors.items()):
        rows = dlba["status"] == status
        ax.scatter(dlba.geometry.x[rows], dlba.geometry.y[rows], s=sizes[rows], color=color,
                   edgecolor="white", linewidth=0.6, zorder=10 - i,
                   label=f"{status} ({rows.sum()})")

    # Legend with one dot size for every entry
    legend = ax.legend(title="Status (number of sites)", loc="lower right",
                       bbox_to_anchor=(1, 0.06), frameon=False)
    for handle in legend.legend_handles:
        handle.set_sizes([100])
    ax.text(1, 0.03, "Dot size = number of housing units", transform=ax.transAxes,
            ha="right", fontsize=8, color="gray")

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

    fig.savefig(FIGURES / "a2_map_dlba.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved -> outputs/figures/a2_map_dlba.png")

# --------------------------------------------------------------------------
# 5. Run
# --------------------------------------------------------------------------

if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)

    # Development sites (from 01c) and the Detroit outline from the Census, both in feet
    dev = gpd.read_file(FINAL / "developments.gpkg").to_crs(CRS)
    places = pygris.places(state="MI", cb=True, year=2023, cache=True)
    city = places[places["NAME"] == "Detroit"].to_crs(CRS)

    a1_map_dev_types(dev, city)
    a2_map_heat_units(dev, city)
    a2_map_dlba(dev, city)
