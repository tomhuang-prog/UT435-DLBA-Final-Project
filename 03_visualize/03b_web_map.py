from pathlib import Path

import folium
import geopandas as gpd
import pygris
from folium.plugins import HeatMap


"""
03b_web_map.py: interactive web map (the data product)

Run:     python 03_visualize/03b_web_map.py
Needs:   data/final/developments.gpkg
Output:  docs/index.html   self-contained map; GitHub Pages serves it at
                           https://<user>.github.io/<repo>/

The data is written into the HTML file itself, so the published map works
without the raw DLBA files, Python, or the city API.

Sections:
    1. Paths and styling
    2. Base map and title
    3. Layers: heat map, development points by status, DLBA-only, city boundary
    4. Popups
    5. Legend and layer control
    6. Save
"""


# --------------------------------------------------------------------------
# 1. Paths and styling
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "data" / "final"
DOCS = ROOT / "docs"

STATUS_COLORS = {"Pipeline": "#9467bd", "Permitted": "#ff7f0e", "Completed": "#2ca02c"}


# --------------------------------------------------------------------------
# 2. Base map and title
# --------------------------------------------------------------------------

def base_map():
    # CartoDB Positron needs no API key (unlike the Lab 9 Carto key)
    m = folium.Map(location=[42.36, -83.10], zoom_start=11, tiles="CartoDB positron")
    # TODO: title box as an HTML <div> added with m.get_root().html.add_child(folium.Element(...))
    return m


# --------------------------------------------------------------------------
# 3. Layers: heat map, development points by status, DLBA-only, city boundary
# --------------------------------------------------------------------------

# TODO: HeatMap([[lat, lon, units], ...]) in a FeatureGroup "Where new housing clusters"
# TODO: CircleMarker per site, radius by units, color by STATUS_COLORS, FeatureGroup per status
# TODO: FeatureGroup "DLBA-sourced sites" (is_dlba), hidden by default
# TODO: city boundary GeoJson (pygris), no fill


# --------------------------------------------------------------------------
# 4. Popups
# --------------------------------------------------------------------------

def popup_html(row):
    # TODO: developer, firm scale, units, dev_type, date, status, data source(s), confidence
    pass


# --------------------------------------------------------------------------
# 5. Legend and layer control
# --------------------------------------------------------------------------

# TODO: legend as an HTML <div> (status colors + circle size = units)
# TODO: folium.LayerControl(collapsed=False).add_to(m)


# --------------------------------------------------------------------------
# 6. Save
# --------------------------------------------------------------------------

if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    # TODO: build the map and m.save(DOCS / "index.html")
