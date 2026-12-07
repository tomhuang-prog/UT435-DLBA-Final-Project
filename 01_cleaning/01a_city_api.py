import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests


"""
01a_city_api.py: City of Detroit open data (ArcGIS FeatureServer API)

Run:     python 01_cleaning/01a_city_api.py      (from any folder)
Needs:   internet access; nothing else
Output:  data/raw/     raw API downloads, reused on later runs (delete one to re-download it)
         data/clean/   permits_new.csv        one row per "New" building permit
                       parcels_points.gpkg    one point per parcel (centroid) with owner + location fields
                       sales.csv              property sales on permit parcels (grantee = buyer)

Sections:
    1. Paths and API endpoints
    2. Download helpers (paging + saved copies)
    3. Cleaning helpers
    4. Dataset definitions
    5. Property sales for permit parcels
    6. Run: download, clean, save

Owner and buyer names stay in data/raw and data/clean, which are git-ignored.
Only organization names are published later (see 01c_join.py).
"""


# --------------------------------------------------------------------------
# 1. Paths and API endpoints
# --------------------------------------------------------------------------

# Project root is one folder above this file, so the script runs from anywhere
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"

# Base layer URLs. Query endpoints are built from these:
#   attributes only: {url}/query?where=...&outFields=...&f=json
#   with shapes:     {url}/query?where=...&outFields=...&f=geojson
ARCGIS = "https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/"
PARCELS_URL = ARCGIS + "parcel_file_current/FeatureServer/0"
PERMITS_URL = ARCGIS + "bseed_building_permits/FeatureServer/0"
SALES_URL = ARCGIS + "assessor_property_sales_view/FeatureServer/0"


# --------------------------------------------------------------------------
# 2. Download helpers (paging + saved copies)
# --------------------------------------------------------------------------

# The following paging section was written with AI assistance to reduce load
# time and complexity during API calls. All layers cap requests at 1000 rows.
PAGE_SIZE = 1000


def fetch_page(query, params):
    """One API request, retried up to 3 times.

    Sent as POST so long filters (100 parcel IDs) don't make the URL too long.
    """
    for attempt in range(3):
        try:
            return requests.post(query, data=params, timeout=180).json()["features"]
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5)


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
            # GeoJSON when shapes are needed, plain JSON otherwise
            "f": "geojson" if geometry else "json",
            "outSR": 4326,
            "geometryPrecision": 6,
            # Stable order so pages don't overlap or skip rows
            "orderByFields": "ObjectId",
            "resultOffset": len(features),
            "resultRecordCount": PAGE_SIZE,
        }
        page = fetch_page(query, params)
        if not page:
            break
        features += page
        print(f"  {len(features):,} / {count:,}")

    if geometry:
        return gpd.GeoDataFrame.from_features(features, crs=4326)
    return pd.DataFrame([f["attributes"] for f in features])


def get(name, refresh=False):
    """Return a cleaned dataset, using the saved raw copy when there is one."""
    ds = DATASETS[name]
    geometry = ds.get("geometry", True)
    path = RAW / (name + (".gpkg" if geometry else ".csv"))

    if path.exists() and not refresh:
        print(f"Loading saved {path.name}")
        if geometry:
            df = gpd.read_file(path)
        else:
            df = pd.read_csv(path, dtype={c: str for c in ds.get("text", [])})
    else:
        df = download(ds["url"], ds.get("fields"), geometry, ds.get("where", "1=1"))
        RAW.mkdir(parents=True, exist_ok=True)
        if geometry:
            df.to_file(path, driver="GPKG")
        else:
            df.to_csv(path, index=False)
        print(f"Saved -> {path}")

    # Cleaning runs on every load, so the saved raw file stays untouched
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
        df = df.drop_duplicates(ds["key"])

    return df


# --------------------------------------------------------------------------
# 3. Cleaning helpers
# --------------------------------------------------------------------------

# Words that mark an owner or buyer as an organization rather than a person
ORG_PATTERN = (r"\b(?:LLC|L L C|INC|CORP|CORPORATION|CO|COMPANY|LP|LLP|LTD|LIMITED|"
               r"PARTNERS|PARTNERSHIP|HOLDINGS|PROPERTIES|PROPERTY|HOMES|HOUSING|"
               r"DEVELOPMENT|DEVELOPERS|DEV|REALTY|INVESTMENTS?|GROUP|TRUST|"
               r"ASSOCIATION|ASSN|FOUNDATION|CHURCH|MINISTRIES|CDC|NONPROFIT|"
               r"FUND|CAPITAL|VENTURES|ENTERPRISES|MANAGEMENT|BANK|CITY OF|"
               r"STATE OF|COUNTY|AUTHORITY|LAND BANK|UNIVERSITY|HOSPITAL|"
               r"HEALTH|SERVICES|SOLUTIONS|NETWORK)\b")


def is_org(names):
    """True when a name looks like an organization (LLC, Inc., CDC, ...)."""
    cleaned = names.fillna("").str.upper().str.replace(r"[^A-Z0-9 ]", " ", regex=True)
    return cleaned.str.contains(ORG_PATTERN, regex=True)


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

    # Sales of $0-$1000 are usually transfers, not market sales
    df["is_market_sale"] = df["amt_sale_price"] > 1000

    # Owner type flags. The owner name itself is kept here (git-ignored folder)
    # and is only published for organizations in 01c_join.py
    owner = df["taxpayer_1"].fillna("").str.upper()
    df["owner_is_dlba"] = owner.str.contains("DETROIT LAND BANK")
    df["owner_is_org"] = is_org(df["taxpayer_1"])

    # Lot area in square metres (UTM zone 17N)
    df["area_m2"] = df.to_crs(26917).area.round(1)
    return df


def clean_permits(df):
    df["parcel_id_clean"] = df["parcel_id"].str.rstrip(".")
    for c in ["submitted_date", "issued_date"]:
        df[c] = to_dates(df[c])

    yes_no = {"YES": True, "Y": True, "TRUE": True, "NO": False, "N": False, "FALSE": False}
    for c in ["is_purchased_from_dlba", "is_in_dlba_compliance", "is_vacant", "has_change_in_units"]:
        df[c] = df[c].astype("string").str.upper().map(yes_no)
    return df


def clean_sales(df):
    df["parcel_id_clean"] = df["parcel_id"].str.rstrip(".")
    df["sale_date"] = to_dates(df["sale_date"])
    df["grantee_is_org"] = is_org(df["grantee"])
    return df


# --------------------------------------------------------------------------
# 4. Dataset definitions
# --------------------------------------------------------------------------

DATASETS = {
    # Assessor parcels (polygons), about 378k rows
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

    # BSEED building permits, new construction only (about 1,100 rows).
    # Kept as a table: points are built from latitude/longitude in 01c,
    # with the parcel centroid as a fallback when coordinates are missing.
    "permits_new": {
        "url": PERMITS_URL,
        "where": "permit_type = 'New'",
        "geometry": False,
        "key": "record_id",
        "text": ["record_id", "parcel_id", "zip_code", "council_district"],
        "clean": clean_permits,
        "fields": [
            "record_id", "parcel_id", "address", "submitted_date", "issued_date",
            "permit_type", "work_description", "construction_type",
            "current_use_type", "proposed_use_type", "use_group", "num_stories",
            "num_units", "has_change_in_units", "amt_permit_cost",
            "is_purchased_from_dlba", "is_in_dlba_compliance", "is_vacant",
            "neighborhood", "council_district", "zip_code", "latitude",
            "longitude", "ObjectId",
        ],
    },
}

SALES_FIELDS = ["sale_id", "parcel_id", "sale_date", "amt_sale_price", "grantor",
                "grantee", "term_of_sale", "sale_instrument", "is_multi_parcel_sale"]


# --------------------------------------------------------------------------
# 5. Property sales for permit parcels
# --------------------------------------------------------------------------

# The full sales table has 546k rows. Only sales on parcels that received a
# new-construction permit are needed to find each site's buyer (developer),
# so parcels are requested 100 at a time.
def get_sales(parcel_ids, refresh=False):
    path = RAW / "sales.csv"
    if path.exists() and not refresh:
        print(f"Loading saved {path.name}")
        df = pd.read_csv(path, dtype={"parcel_id": str, "sale_id": str})
    else:
        query = SALES_URL + "/query"
        ids = sorted(set(parcel_ids.dropna()))
        rows = []
        for i in range(0, len(ids), 100):
            batch = ", ".join("'" + p.replace("'", "''") + "'" for p in ids[i:i + 100])
            params = {"where": f"parcel_id IN ({batch})",
                      "outFields": ",".join(SALES_FIELDS),
                      "returnGeometry": "false", "f": "json",
                      "resultRecordCount": PAGE_SIZE}
            rows += [f["attributes"] for f in fetch_page(query, params)]
            print(f"  sales: {min(i + 100, len(ids)):,} / {len(ids):,} parcels")
        df = pd.DataFrame(rows)
        df.to_csv(path, index=False)
        print(f"Saved -> {path}")

    for c in ["grantor", "grantee"]:
        df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
    return clean_sales(df)


# --------------------------------------------------------------------------
# 6. Run: download, clean, save
# --------------------------------------------------------------------------

if __name__ == "__main__":
    CLEAN.mkdir(parents=True, exist_ok=True)

    # New-construction permits
    permits = get("permits_new")
    permits.to_csv(CLEAN / "permits_new.csv", index=False)
    print(f"permits_new: {len(permits):,} rows")

    # Parcels as centroid points (much smaller than the polygons)
    parcels = get("parcels")
    points = parcels.drop(columns="geometry").copy()
    points = gpd.GeoDataFrame(points, geometry=parcels.to_crs(26917).centroid.to_crs(4326), crs=4326)
    points.to_file(CLEAN / "parcels_points.gpkg", driver="GPKG")
    print(f"parcels: {len(points):,} rows, {points['owner_is_org'].sum():,} owned by organizations")

    # Sales on permit parcels
    sales = get_sales(permits["parcel_id"])
    sales.to_csv(CLEAN / "sales.csv", index=False)
    print(f"sales: {len(sales):,} rows on {sales['parcel_id'].nunique():,} parcels")
