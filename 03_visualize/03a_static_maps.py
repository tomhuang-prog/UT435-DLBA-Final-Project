from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pygris
from matplotlib_scalebar.scalebar import ScaleBar


"""
03a_static_maps.py: report-quality static maps

Run:     python 03_visualize/03a_static_maps.py
Needs:   data/final/developments.gpkg, data/final/dlba_developments.gpkg
Output:  outputs/figures/map_heat_units.png     where new housing clusters (hexbin)
         outputs/figures/map_dev_types.png      sites colored by development type
         outputs/figures/map_dlba.png           DLBA-sourced sites by status

Sections:
    1. Paths and base layers (city boundary)
    2. Map furniture: scale bar, north arrow, credit (rubric: GIS map standards)
    3. Heat map of new units
    4. Development type map
    5. DLBA map

Every map: title, legend with labels, scale bar, north arrow, data credit,
300 dpi, projected CRS (Michigan South State Plane, EPSG:2253, feet).
"""


# --------------------------------------------------------------------------
# 1. Paths and base layers (city boundary)
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "data" / "final"
FIGURES = ROOT / "outputs" / "figures"

# Michigan South State Plane (feet), a projected CRS so distances are true
CRS = 2253


def detroit_boundary():
    """Detroit city outline from the Census (pygris)."""
    places = pygris.places(state="MI", cb=True, year=2023)
    return places[places["NAME"] == "Detroit"].to_crs(CRS)


# --------------------------------------------------------------------------
# 2. Map furniture: scale bar, north arrow, credit
# --------------------------------------------------------------------------

def add_map_furniture(ax, title):
    ax.set_title(title, fontsize=14, weight="bold")
    ax.set_axis_off()

    # Scale bar: 1 map unit = 1 US survey foot in EPSG:2253
    ax.add_artist(ScaleBar(1, units="ft", dimension="imperial-length", location="lower left"))

    # North arrow
    ax.annotate("N", xy=(0.95, 0.93), xytext=(0.95, 0.83), xycoords="axes fraction",
                ha="center", fontsize=12, weight="bold",
                arrowprops=dict(facecolor="black", width=4, headwidth=12))

    # Data credit
    ax.text(0.99, 0.01, "Data: City of Detroit Open Data, DLBA, U.S. Census (2023)",
            transform=ax.transAxes, ha="right", fontsize=7, color="gray")


# --------------------------------------------------------------------------
# 3. Heat map of new units
# --------------------------------------------------------------------------

# TODO: ax.hexbin(x, y, C=units, reduce_C_function=sum, gridsize=40), boundary on top,
#       colorbar labelled "New housing units", add_map_furniture, save 300 dpi


# --------------------------------------------------------------------------
# 4. Development type map
# --------------------------------------------------------------------------

# TODO: dev.plot(column="dev_type", categorical=True, legend=True, markersize by units)


# --------------------------------------------------------------------------
# 5. DLBA map
# --------------------------------------------------------------------------

# TODO: dlba.plot(column="status", categorical=True, legend=True)


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    # TODO: load data, draw the three maps, save to outputs/figures/
