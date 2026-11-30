import os
import time

import geopandas as gpd
import pandas as pd
import requests

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

"""
==============================================================================
  Detroit parcels (and building permits) from the City's ArcGIS FeatureServer

# GeoDF containing shapes
parcels = get("parcels")     

# GeoDF containing attributes only
table   = get("parcels", geometry=False)    

parcels = get("parcels", refresh=True)
dlba    = get("parcels", where="taxpayer_1 LIKE '%DETROIT LAND BANK%'")

 # Points
permits = get("building_permits")          

==============================================================================
"""


# Base layer URLs. Query endpoints are built from these:
#   GeoService for attributes: {url}/query?where=1=1&outFields=...&f=json    
#   GeoJSON for shapes: {url}/query?where=1=1&outFields=...&f=geojson 

ARCGIS = "https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/"
PARCELS_URL = ARCGIS + "parcel_file_current/FeatureServer/0"
PERMITS_URL = ARCGIS + "bseed_building_permits/FeatureServer/0"

# import importlib.util
# spec = importlib.util.spec_from_file_location("api", "[Cleaning]Building_Permits_API.py")
# api = importlib.util.module_from_spec(spec); spec.loader.exec_module(api)
# parcels = api.get("parcels")

# Following paging section is written AI assisted to minimize load time and complexity during API calls

PAGE_SIZE = 1000    # both layers cap requests at maxRecordCount = 1000

def download(url, fields=None, geometry=True, where="1=1"):
    """Download every row of an ArcGIS FeatureServer layer, page by page."""
    query = url.rstrip("/") + "/query"
    count = requests.get(query, params={"where": where, "returnCountOnly": "true",
                                        "f": "json"}, timeout=60).json()["count"]
    print(f"Downloading {count:,} rows...")

    features = []
    while len(features) < count:
        params = {
            "where": where,
            "outFields": ",".join(fields) if fields else "*",
            "returnGeometry": "true" if geometry else "false",
            "f": "geojson" if geometry else "json",   # GeoJSON vs GeoService
            "outSR": 4326,
            "geometryPrecision": 6,
            "orderByFields": "ObjectId",              # stable paging
            "resultOffset": len(features),
            "resultRecordCount": PAGE_SIZE,
        }
        for attempt in range(3):            # retry a page up to 3 times
            try:
                page = requests.get(query, params=params, timeout=180).json()["features"]
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(5)
        if not page:
            break
        features += page
        print(f"  {len(features):,} / {count:,}")

    if geometry:
        return gpd.GeoDataFrame.from_features(features, crs=4326)
    return pd.DataFrame([f["attributes"] for f in features])

def get(name, geometry=True, where="1=1", refresh=False):
    """Return a cleaned dataset, using the saved copy when there is one."""
    ds = DATASETS[name]
    path = os.path.join(DATA_DIR, name + (".gpkg" if geometry else ".csv"))
    saved = os.path.exists(path) and where == "1=1"

    if saved and not refresh:
        if geometry:
            df = gpd.read_file(path)
        else:
            df = pd.read_csv(path, dtype={c: str for c in ds.get("text", [])})
    else:
        df = download(ds["url"], ds.get("fields"), geometry, where)
        if where == "1=1":                    # only save full downloads
            os.makedirs(DATA_DIR, exist_ok=True)
            if geometry:
                df.to_file(path, driver="GPKG")
            else:
                df.to_csv(path, index=False)
            print(f"Saved -> {path}")

    # Cleaning runs on every load, so the saved file stays the raw download.
    for c in df.columns:
        if c != "geometry" and pd.api.types.is_string_dtype(df[c]):
            df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
    if geometry:
        df = df[df.geometry.notna() & ~df.geometry.is_empty]
        df["geometry"] = df.geometry.make_valid()
    if "clean" in ds:
        df = ds["clean"](df)
    if "key" in ds:
        dupes = df[ds["key"]].duplicated().sum()
        if dupes:
            print(f"Warning: {dupes:,} rows in {name} repeat {ds['key']}; kept the first of each")
        df = df.drop_duplicates(ds["key"]).set_index(ds["key"])
    return df

# Cleaning the data to make more readable with functions

def to_dates(s):
    """ArcGIS dates come as epoch milliseconds or as 'YYYY-MM-DD' text."""
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_datetime(s, unit="ms", errors="coerce")
    return pd.to_datetime(s, errors="coerce")

def clean_parcels(df):
    df["parcel_id_clean"] = df["parcel_id"].str.rstrip(".")
    df["sale_date"] = to_dates(df["sale_date"])
    df["is_improved"] = df["is_improved"] == 1
    df["year_built"] = df["year_built"].where(df["year_built"] > 1700)
    df["is_market_sale"] = df["amt_sale_price"] > 1000   # $0-$1 = transfers
    # Flag Land Bank parcels, then drop the owner name so individuals'
    # names never leave this function.
    owner = df["taxpayer_1"].fillna("").str.upper()
    df["is_dlba"] = owner.str.contains("DETROIT LAND BANK")
    df = df.drop(columns="taxpayer_1")
    if "geometry" in df:
        df["area_m2"] = df.to_crs(26917).area.round(1)   # UTM 17N, metres
    return df

def clean_permits(df):
    df["parcel_id_clean"] = df["parcel_id"].str.rstrip(".")
    for c in ["submitted_date", "issued_date"]:
        df[c] = to_dates(df[c])
    for c in ["is_purchased_from_dlba", "is_in_dlba_compliance", "is_vacant"]:
        df[c] = df[c].str.upper().map({"YES": True, "Y": True, "TRUE": True,
                                       "NO": False, "N": False, "FALSE": False})
    return df

DATASETS = {
    "parcels": {
        "url": PARCELS_URL,
        "key": "parcel_id",
        "text": ["parcel_id", "zip_code", "census_tract_geoid_2020",
                 "property_class", "use_code", "council_district", "ward"],
        "clean": clean_parcels,
        "fields": [
            "parcel_id", "address", "zip_code", "property_class",
            "property_class_description", "use_code", "use_code_description",
            "zoning_district", "num_buildings", "is_improved", "year_built",
            "building_style", "total_floor_area", "tax_status",
            "amt_assessed_value", "amt_taxable_value", "amt_land_value",
            "sale_date", "amt_sale_price", "total_acreage", "frontage", "depth",
            "neighborhood", "council_district", "ward",
            "census_tract_geoid_2020", "local_historic_district",
            "fema_flood_zone", "taxpayer_1", "ObjectId",
        ],
    },

    # BSEED building permits (points). Joins to parcels on parcel_id_clean.
    "building_permits": {
        "url": PERMITS_URL,
        "key": "record_id",
        "text": ["record_id", "parcel_id", "zip_code", "council_district"],
        "clean": clean_permits,
        "fields": [
            "record_id", "parcel_id", "address", "submitted_date", "issued_date",
            "permit_type", "work_description", "current_use_type",
            "proposed_use_type", "amt_permit_cost", "is_purchased_from_dlba",
            "is_in_dlba_compliance", "is_vacant", "neighborhood",
            "council_district", "zip_code", "ObjectId",
        ],
    },
}

if __name__ == "__main__":
    parcels = get("parcels")
    print(parcels.shape, f"{parcels['is_dlba'].sum():,} DLBA parcels")