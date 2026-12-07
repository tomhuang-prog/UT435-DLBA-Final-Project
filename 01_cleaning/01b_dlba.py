import json
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd

"""
01b_dlba.py: clean the files DLBA gave us

Pipeline:  01a city data -> [01b DLBA data] -> 01c join -> 02 analysis -> 03 maps

Reads three DLBA files from data/raw/dlba/ (lots sold for new homes, completed
homes, and DLBA's list of developers), cleans them, and saves them to data/clean/.
Completed homes get their parcel ID by address from the 01a parcels.

Sections:
    1. Paths
    2. Address and name helpers
    3. Infill sold lots
    4. Completed new construction
    5. Developer list
    6. Run
"""

# --------------------------------------------------------------------------
# 1. Paths
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
DLBA = ROOT / "data" / "raw" / "dlba"
CLEAN = ROOT / "data" / "clean"

# --------------------------------------------------------------------------
# 2. Address and name helpers
# --------------------------------------------------------------------------

# Street types are dropped because permits write "1348 Bagley St" while DLBA
# writes "1348 BAGLEY". With this cleanup, exact matches go from 69 to 278.
STREET_TYPES = r"\b(?:ST|STREET|AVE|AVENUE|BLVD|RD|ROAD|DR|DRIVE|CT|PL|PLACE|LN|WAY|PKWY|TER|HWY|CIR)\b"
DIRECTIONS = {"EAST": "E", "WEST": "W", "NORTH": "N", "SOUTH": "S"}

def norm_address(s):
    """'1348 Bagley St.' -> '1348 BAGLEY'; 'West Grand Blvd' -> 'W GRAND'."""
    s = re.sub(r"[^A-Z0-9 ]", " ", str(s).upper())
    s = re.sub(STREET_TYPES, "", s)
    return " ".join(DIRECTIONS.get(word, word) for word in s.split())

def name_key(s):
    """'Greatwater Homes, LLC' -> 'GREATWATER HOMES LLC' (for matching names)."""
    return s.str.upper().str.replace(r"[^A-Z0-9 ]", " ", regex=True).str.split().str.join(" ")

# --------------------------------------------------------------------------
# 3. Infill sold lots
# --------------------------------------------------------------------------

def load_infill_sold():
    df = pd.read_csv(DLBA / "2026-10-06_dlba_sf_infillsold.csv", dtype=str)

    # Drop private contact names
    df = df.drop(columns="Contact: Full Name")

    # Short column names
    df = df.rename(columns={
        "Parcel ID": "parcel_id",
        "Address": "address",
        "Property: Neighborhood": "neighborhood",
        "Organizational Buyer: Account Name": "buyer_org",
        "Actual Closing Date": "closing_date",
        "Final Sale Price": "sale_price",
        "Property: Latitude": "latitude",
        "Property: Longitude": "longitude",
    })[["parcel_id", "address", "neighborhood", "buyer_org", "closing_date",
        "sale_price", "latitude", "longitude"]]

    # Same parcel ID format as the city data (no trailing ".")
    df["parcel_id_clean"] = df["parcel_id"].str.rstrip(".")
    df["address_norm"] = df["address"].map(norm_address)

    # A lot with no organizational buyer was sold to a private person
    df["buyer_org"] = df["buyer_org"].fillna("Individual buyer")

    df["closing_date"] = pd.to_datetime(df["closing_date"], format="%m/%d/%Y", errors="coerce")
    for c in ["sale_price", "latitude", "longitude"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df

# --------------------------------------------------------------------------
# 4. Completed new construction
# --------------------------------------------------------------------------

def load_completed():
    path = DLBA / "2026-10-05_PreDevelopment_gis_data" / "2026-10-05_NewResidentialConstructionbyType.json"
    features = json.load(open(path))["features"]

    # ArcGIS JSON: each feature's data sits under "attributes"
    df = pd.DataFrame([f["attributes"] for f in features])
    df = df.rename(columns={"Name": "project_name", "Units": "units", "Type": "dlba_type",
                            "Address": "address", "FormerDLBA": "former_dlba"})

    df["address_norm"] = df["address"].map(norm_address)
    df["sale_date"] = pd.to_datetime(df["SaleDate"], unit="ms")

    # One row says "202"; anything that isn't a 4-digit year becomes blank
    year = pd.to_numeric(df["YearBuilt"], errors="coerce")
    df["year_built"] = year.where(year > 1900)

    # No parcel ID in this file: look it up by address in the city parcels
    parcels = gpd.read_file(CLEAN / "parcels_points.gpkg", columns=["parcel_id_clean", "address"],
                            ignore_geometry=True)
    parcels["address_norm"] = parcels["address"].map(norm_address)
    lookup = parcels.drop_duplicates("address_norm")[["address_norm", "parcel_id_clean"]]
    df = df.merge(lookup, on="address_norm", how="left")
    print(f"Completed rows matched to a parcel: {df['parcel_id_clean'].notna().sum()} of {len(df)}")

    return df[["project_name", "address", "address_norm", "parcel_id_clean", "units",
               "dlba_type", "year_built", "sale_date", "former_dlba"]]

# --------------------------------------------------------------------------
# 5. Developer list
# --------------------------------------------------------------------------

def load_developer_list():
    df = pd.read_excel(DLBA / "2021-2026_detroit_infill-developers_list.xlsx")
    df = df.rename(columns={"Developer / Entity": "developer", "Scale": "dlba_scale_full"})
    df["name_key"] = name_key(df["developer"])

    # "Large (100+ units)" -> "Large"
    df["dlba_scale"] = df["dlba_scale_full"].str.split().str[0]
    return df

# --------------------------------------------------------------------------
# 6. Run
# --------------------------------------------------------------------------

if __name__ == "__main__":
    CLEAN.mkdir(parents=True, exist_ok=True)

    outputs = {
        "dlba_infill_sold.csv": load_infill_sold(),
        "dlba_completed.csv": load_completed(),
        "dlba_developer_list.csv": load_developer_list(),
    }
    for file_name, df in outputs.items():
        df.to_csv(CLEAN / file_name, index=False)
        print(f"{file_name}: {len(df):,} rows")
