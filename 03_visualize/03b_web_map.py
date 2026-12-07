from html import escape
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import pygris
from folium.plugins import HeatMap

"""
03b_web_map.py: the interactive web map

Pipeline:  01a city data -> 01b DLBA data -> 01c join -> 02 analysis -> [03 maps]

Puts every site on a clickable map (colored by status, with popups and an
optional heat layer) and saves it as docs/index.html for GitHub Pages.

Sections:
    1. Paths and styling
    2. Popups
    3. Build the map: title, layers, legend, layer control
    4. Run
"""

# --------------------------------------------------------------------------
# 1. Paths and styling
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "data" / "final"
DOCS = ROOT / "docs"

# Colors from the DLBA logo (blue, green) and the City of Detroit brand (teal, charcoal),
# same as the static maps
DLBA_BLUE, DLBA_GREEN = "#1e9bd7", "#7ab833"
DETROIT_TEAL, CHARCOAL = "#0b5d52", "#2e3134"
STATUS_COLORS = {"Completed": DETROIT_TEAL, "Permitted": DLBA_BLUE, "Pipeline": DLBA_GREEN}
STATUS_TEXT = {"Completed": "Completed (built)",
               "Permitted": "Permitted (new-construction permit)",
               "Pipeline": "Pipeline (DLBA lot sold, no permit yet)"}

# Noto Sans JP from Google Fonts (same design as Noto Sans CJK JP) for all map text
FONT = "'Noto Sans CJK JP', 'Noto Sans JP', sans-serif"
FONT_HTML = f"""
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;700&display=swap" rel="stylesheet">
<style>.leaflet-container, .leaflet-control-layers, .leaflet-tooltip {{ font-family: {FONT}; color: {CHARCOAL}; }}</style>
"""

TITLE_HTML = f"""
<div style="position: fixed; top: 12px; left: 60px; z-index: 9999; background: white;
            padding: 10px 14px; border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.3);
            border-top: 4px solid {DLBA_BLUE}; font-family: {FONT}; color: {CHARCOAL}; max-width: 380px;">
  <div style="font-size: 16px; font-weight: bold;">Who is building new housing in Detroit?</div>
  <div style="font-size: 12px; color: #555;">New residential construction, 2019–2026: city building
  permits, DLBA land sales and DLBA's completed homes. Click a dot for its developer.</div>
</div>
"""

def legend_html(counts):
    rows = "".join(
        f'<div><span style="display:inline-block; width:12px; height:12px; border-radius:50%;'
        f' background:{color}; margin-right:6px;"></span>{STATUS_TEXT[status]} ({counts.get(status, 0)})</div>'
        for status, color in STATUS_COLORS.items())
    return f"""
<div style="position: fixed; bottom: 24px; left: 12px; z-index: 9999; background: white;
            padding: 8px 12px; border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.3);
            font-family: {FONT}; color: {CHARCOAL}; font-size: 12px; line-height: 1.7;">
  <b>Status</b>{rows}
  <div style="color:#555;">Larger dot = more housing units</div>
  <div style="color:#555;">Private owners shown as "Individual owner"</div>
  <div style="color:#999; font-size: 10px;">Data: City of Detroit Open Data, DLBA, U.S. Census</div>
</div>
"""

# --------------------------------------------------------------------------
# 2. Popups
# --------------------------------------------------------------------------

def popup_html(row):
    units = "not known yet" if pd.isna(row["units"]) else f"{row['units']:.0f}"
    year = "" if pd.isna(row["year"]) else f"{row['year']:.0f}"
    fields = {
        "Developer": row["developer"],
        "Developer size": row["firm_scale"],
        "Name source": f"{row['developer_source']} ({row['confidence']} confidence)",
        "Housing units": units,
        "Type": row["dev_type"],
        "Status": row["status"],
        "Year": year,
        "Address": row["address"],
        "Neighborhood": row["neighborhood"],
        "DLBA-sourced": "Yes" if row["is_dlba"] else "No",
        "Data source": row["sources"],
    }
    if pd.notna(row["project_name"]):
        fields = {"Project": row["project_name"], **fields}
    lines = "".join(f"<b>{key}:</b> {escape(str(value))}<br>" for key, value in fields.items())
    return folium.Popup(f'<div style="font-family:{FONT}; font-size:12px;">{lines}</div>', max_width=320)

# --------------------------------------------------------------------------
# 3. Build the map: title, layers, legend, layer control
# --------------------------------------------------------------------------

def build_map(dev, city):
    # Esri light-gray basemap (no API key)
    m = folium.Map(location=[42.36, -83.08], zoom_start=12, tiles=None)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Basemap: Esri, HERE, Garmin, OpenStreetMap contributors", name="Light gray basemap",
        max_zoom=16, control=False).add_to(m)
    m.get_root().header.add_child(folium.Element(FONT_HTML))
    m.get_root().html.add_child(folium.Element(TITLE_HTML))

    # City boundary, outline only
    folium.GeoJson(city, name="Detroit city boundary",
                   style_function=lambda _: {"color": CHARCOAL, "weight": 1.5, "fill": False}).add_to(m)

    # Heat map weighted by housing units (unknown units count as 1)
    heat = folium.FeatureGroup(name="Heat map: where new units cluster", show=False)
    HeatMap(list(zip(dev["latitude"], dev["longitude"], dev["units"].fillna(1))),
            radius=14, blur=18).add_to(heat)
    heat.add_to(m)

    # One layer per status (bigger projects drawn first so small dots stay clickable)
    dev = dev.sort_values("units", ascending=False, na_position="last")
    for status, color in STATUS_COLORS.items():
        layer = folium.FeatureGroup(name=f"{status} sites")
        for _, row in dev[dev["status"] == status].iterrows():
            folium.CircleMarker(
                location=[row["latitude"], row["longitude"]],
                radius=3 + np.sqrt(row["units"] if pd.notna(row["units"]) else 1),
                color="white", weight=0.8, fill=True, fill_color=color, fill_opacity=0.85,
                tooltip=f"{row['developer']} · {row['dev_type']}",
                popup=popup_html(row),
            ).add_to(layer)
        layer.add_to(m)

    # DLBA-sourced sites as rings, off by default
    dlba = folium.FeatureGroup(name="Highlight DLBA-sourced sites", show=False)
    for _, row in dev[dev["is_dlba"]].iterrows():
        folium.CircleMarker(location=[row["latitude"], row["longitude"]], radius=7,
                            color=CHARCOAL, weight=2, fill=False).add_to(dlba)
    dlba.add_to(m)

    m.get_root().html.add_child(folium.Element(legend_html(dev["status"].value_counts())))
    folium.LayerControl(collapsed=False).add_to(m)
    return m

# --------------------------------------------------------------------------
# 4. Run
# --------------------------------------------------------------------------

if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)

    # Developer names after parent-company grouping, plus firm scale (from 02)
    dev = gpd.read_file(FINAL / "developments.gpkg").drop(columns="developer")
    dev = dev.merge(pd.read_csv(FINAL / "site_firms.csv", dtype={"dev_id": str}), on="dev_id", how="left")

    places = pygris.places(state="MI", cb=True, year=2023, cache=True)
    city = places[places["NAME"] == "Detroit"][["NAME", "geometry"]].to_crs(4326)

    build_map(dev, city).save(DOCS / "index.html")
    print(f"Saved -> docs/index.html ({(DOCS / 'index.html').stat().st_size / 1e6:.1f} MB, {len(dev):,} sites)")
