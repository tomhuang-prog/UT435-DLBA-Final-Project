import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

"""
01c_join.py: combine every source into one list of development sites

Pipeline:  01a city data -> 01b DLBA data -> [01c join] -> 02 analysis -> 03 maps

Links permits, sales, parcels and DLBA files by parcel ID, then gives each site
a type, unit count, status, location, and developer. Saves the result to
data/final/developments.gpkg (plus a DLBA-only copy).

Status:     
Permitted = has a new building permit
Completed = in DLBA's completed-homes file
Pipeline  = DLBA sold the lot, no permit yet
Developer:  
DLBA buyer, else the buyer before the permit, else the current owner.
Only organizations are named; people show as "Individual owner".

Sections:
    1. Paths and settings
    2. Load cleaned sources
    3. Development type and units (permits)
    4. Developer assignment (AI-assisted, disclosed in the report)
    5. Combine sources: Permitted / Completed / Pipeline
    6. Location, scale, public names
    7. Save
"""

# --------------------------------------------------------------------------
# 1. Paths and settings
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
FINAL = ROOT / "data" / "final"

# A sale counts as "the developer buying the site" if it happened within
# this many years before the permit was submitted
SALE_WINDOW_YEARS = 3

# Units per project -> scale label
SCALE_BINS = [0, 1, 4, 19, np.inf]
SCALE_LABELS = ["1 unit", "2–4 units", "5–19 units", "20+ units"]

# --------------------------------------------------------------------------
# 2. Load cleaned sources
# --------------------------------------------------------------------------

def load_sources():
    ids = {"parcel_id": str, "parcel_id_clean": str}
    permits = pd.read_csv(CLEAN / "permits_new.csv", dtype=ids, parse_dates=["submitted_date"])
    sales = pd.read_csv(CLEAN / "sales.csv", dtype=ids, parse_dates=["sale_date"])
    parcels = gpd.read_file(CLEAN / "parcels_points.gpkg")
    infill = pd.read_csv(CLEAN / "dlba_infill_sold.csv", dtype=ids, parse_dates=["closing_date"])
    completed = pd.read_csv(CLEAN / "dlba_completed.csv", dtype=ids)
    return permits, sales, parcels, infill, completed

# --------------------------------------------------------------------------
# 3. Development type and units (permits)
# --------------------------------------------------------------------------

# proposed_use_type has 404 different spellings. Each one is searched for these
# keywords in order; the first match wins ("MIXED USE" before "APARTMENT").
TYPE_KEYWORDS = [
    ("Mixed-use", r"MIXED"),
    ("Townhouse", r"TOWN ?H|ROW ?HOUSE"),
    ("Two-family", r"TWO.FAMILY|2.FAMILY|DUPLEX"),
    ("Multifamily", r"MULTI|APARTMENT|CONDO|LOFT"),
    ("Single-family", r"ONE.FAMILY|1.FAMILY|SINGLE|SFR|CARRIAGE|TINY HOME|DWELLING|RESIDEN"),
]

# Permits that are add-ons to another building, not a new building
NOT_A_BUILDING = r"FIRE ALAR|SPRINKLER|SUPPRESSION|REVISION"

def classify(text):
    """Return the first development type whose keywords appear in the text (else NaN)."""
    text = text.fillna("").str.upper()
    conditions = [text.str.contains(pattern) for _, pattern in TYPE_KEYWORDS]
    labels = [label for label, _ in TYPE_KEYWORDS]
    return pd.Series(np.select(conditions, labels, default=None), index=text.index)

def add_type_and_units(permits):
    p = permits.copy()

    # 1) proposed use, 2) the work description, 3) building-code use group
    #    (R-3 = one/two family, R-2 = apartments), 4) otherwise non-residential
    from_group = p["use_group"].str[:3].map({"R-3": "Single-family", "R-2": "Multifamily"})
    p["dev_type"] = (classify(p["proposed_use_type"])
                     .fillna(classify(p["work_description"]))
                     .fillna(from_group)
                     .fillna("Non-residential"))
    p.loc[p["work_description"].str.upper().str.contains(NOT_A_BUILDING, na=False), "dev_type"] = "Non-residential"

    # Units: 1) the permit's num_units, 2) a number in the text ("12 UNIT"),
    #        3) the house type (single-family/townhouse = 1, two-family = 2)
    text = p["proposed_use_type"].fillna("") + " " + p["work_description"].fillna("")
    from_text = pd.to_numeric(text.str.upper().str.extract(r"(\d+)\s*-?\s*(?:UNIT|DWELLING UNIT)")[0],
                              errors="coerce")
    from_type = p["dev_type"].map({"Single-family": 1, "Townhouse": 1, "Two-family": 2})
    num_units = pd.to_numeric(p["num_units"], errors="coerce").where(lambda u: u > 0)

    p["units"] = num_units.fillna(from_text).fillna(from_type)
    p["units_source"] = np.select([num_units.notna(), from_text.notna(), from_type.notna()],
                                  ["permit num_units", "permit description", "assumed from type"],
                                  default="unknown")
    return p[p["dev_type"] != "Non-residential"]

# --------------------------------------------------------------------------
# 4. Developer assignment (AI-assisted, disclosed in the report)
# --------------------------------------------------------------------------

# Legal-form words are standardized so "ABC Homes, L.L.C." and "ABC HOMES LLC"
# become the same developer name
LEGAL_FORMS = {"L L C": "LLC", "INCORPORATED": "INC", "CORPORATION": "CORP",
               "COMPANY": "CO", "LIMITED": "LTD"}

def clean_name(name):
    """Uppercase, remove punctuation, standardize LLC/INC; blank -> NaN."""
    if pd.isna(name) or not str(name).strip():
        return np.nan
    s = re.sub(r"[^A-Z0-9& ]", " ", str(name).upper())
    s = " ".join(s.split())
    for long, short in LEGAL_FORMS.items():
        s = re.sub(rf"\b{long}\b", short, s)
    return s

def buyer_before_permit(permits, sales):
    """For each permit, the grantee of the latest sale before it (within the window)."""
    # Every permit paired with every sale on the same parcel
    pairs = permits[["record_id", "parcel_id_clean", "submitted_date"]].merge(
        sales[["parcel_id_clean", "sale_date", "grantee", "grantee_is_org"]], on="parcel_id_clean")

    # Keep sales before the permit and no older than the window
    gap_days = (pairs["submitted_date"] - pairs["sale_date"]).dt.days
    pairs = pairs[(gap_days >= 0) & (gap_days <= SALE_WINDOW_YEARS * 365)]

    # The most recent qualifying sale per permit
    pairs = pairs.sort_values("sale_date").groupby("record_id").tail(1)
    return pairs.rename(columns={"grantee": "sale_grantee"})[["record_id", "sale_grantee", "grantee_is_org"]]

def assign_developer(permits, sales, parcels, infill):
    """Pick one developer per permit, recording where the name came from."""
    out = permits[["record_id", "parcel_id_clean"]].copy()

    # Candidate 1: DLBA organizational buyer of the lot
    buyers = infill.drop_duplicates("parcel_id_clean")[["parcel_id_clean", "buyer_org"]]
    out = out.merge(buyers, on="parcel_id_clean", how="left")

    # Candidate 2: buyer in the most recent sale before the permit
    out = out.merge(buyer_before_permit(permits, sales), on="record_id", how="left")

    # Candidate 3: current owner on the assessor roll
    owners = parcels[["parcel_id_clean", "taxpayer_1", "owner_is_org"]].drop_duplicates("parcel_id_clean")
    out = out.merge(owners, on="parcel_id_clean", how="left")

    # The DLBA itself selling the lot is not the developer
    for col in ["sale_grantee", "taxpayer_1"]:
        out.loc[out[col].fillna("").str.upper().str.contains("DETROIT LAND BANK"), col] = np.nan

    has_dlba = out["buyer_org"].notna() & (out["buyer_org"] != "Individual buyer")
    has_sale = out["sale_grantee"].notna()
    has_owner = out["taxpayer_1"].notna()
    found = [has_dlba, has_sale, has_owner]

    out["developer_raw"] = np.select(found, [out["buyer_org"], out["sale_grantee"], out["taxpayer_1"]], default=None)
    out["developer_source"] = np.select(found, ["DLBA buyer", "Sale grantee", "Current owner"], default="Unknown")
    out["confidence"] = np.select(found, ["high", "medium", "low"], default="none")
    out["developer_is_org"] = np.select(found, [True, out["grantee_is_org"].eq(True),
                                                out["owner_is_org"].eq(True)], default=False)
    return out[["record_id", "developer_raw", "developer_is_org", "developer_source", "confidence"]]

# --------------------------------------------------------------------------
# 5. Combine sources: Permitted / Completed / Pipeline
# --------------------------------------------------------------------------

def combine_sources(permits, sales, parcels, infill, completed):
    # One row per parcel in the DLBA completed file (a parcel can list several homes)
    done = completed.dropna(subset=["parcel_id_clean"]).groupby("parcel_id_clean").agg(
        project_name=("project_name", "first"), address=("address", "first"), done_units=("units", "sum"),
        dlba_type=("dlba_type", "first"), year_built=("year_built", "max"),
        former_dlba=("former_dlba", "first")).reset_index()
    dlba_parcels = set(infill["parcel_id_clean"])

    # A) Permits. Status is Completed when DLBA lists the parcel as built.
    p = add_type_and_units(permits).merge(assign_developer(permits, sales, parcels, infill), on="record_id")
    p = p.merge(done[["parcel_id_clean", "project_name", "done_units"]], on="parcel_id_clean", how="left")
    p["status"] = np.where(p["done_units"].notna(), "Completed", "Permitted")
    p["sources"] = np.where(p["done_units"].notna(), "permit + DLBA completed", "permit")
    p["units"] = p["units"].fillna(p["done_units"])
    p["year"] = p["submitted_date"].dt.year
    p["is_dlba"] = p["is_purchased_from_dlba"].eq(True) | p["parcel_id_clean"].isin(dlba_parcels)
    p["dev_id"] = p["record_id"]

    # B) DLBA completed homes with no permit in our data
    c = done[~done["parcel_id_clean"].isin(p["parcel_id_clean"])].copy()
    c["status"] = "Completed"
    c["sources"] = "DLBA completed"
    c["units"] = c["done_units"]
    c["units_source"] = "DLBA completed file"
    c["dev_type"] = c["dlba_type"].map({"Townhome": "Townhouse", "Single Family": "Single-family",
                                        "Apartments": "Multifamily", "Condos": "Multifamily"})
    c["year"] = c["year_built"]
    c["is_dlba"] = c["former_dlba"].notna() | c["parcel_id_clean"].isin(dlba_parcels)
    c["dev_id"] = "C-" + c["parcel_id_clean"]

    # C) DLBA lots sold for construction with no permit and not yet built
    seen = set(p["parcel_id_clean"]) | set(c["parcel_id_clean"])
    q = infill[~infill["parcel_id_clean"].isin(seen)].copy()
    q["status"] = "Pipeline"
    q["sources"] = "DLBA infill sold"
    q["units_source"] = "not known yet"
    q["dev_type"] = "Not known yet"
    q["year"] = q["closing_date"].dt.year
    q["is_dlba"] = True
    q["dev_id"] = "P-" + q["parcel_id_clean"]

    # The developer of B and C rows is the DLBA buyer when there is one
    # (completed homes' current owners are mostly the homebuyers, not developers)
    buyer_of = infill.drop_duplicates("parcel_id_clean").set_index("parcel_id_clean")["buyer_org"]
    c["buyer_org"] = c["parcel_id_clean"].map(buyer_of)
    for df in [c, q]:
        is_org = df["buyer_org"].notna() & (df["buyer_org"] != "Individual buyer")
        df["developer_raw"] = df["buyer_org"].where(is_org)
        df["developer_is_org"] = is_org
        df["developer_source"] = np.where(is_org, "DLBA buyer", "Unknown")
        df["confidence"] = np.where(is_org, "high", "none")

    columns = ["dev_id", "status", "sources", "is_dlba", "parcel_id_clean", "address", "dev_type", "units",
               "units_source", "year", "project_name", "developer_raw", "developer_is_org",
               "developer_source", "confidence", "latitude", "longitude"]
    return pd.concat([df.reindex(columns=columns) for df in [p, c, q]], ignore_index=True)

# --------------------------------------------------------------------------
# 6. Location, scale, public names
# --------------------------------------------------------------------------

def finish(df, parcels):
    # Location: the source's own coordinates, otherwise the parcel's center point
    info = parcels.drop_duplicates("parcel_id_clean").set_index("parcel_id_clean")
    df["longitude"] = df["longitude"].fillna(df["parcel_id_clean"].map(info.geometry.x))
    df["latitude"] = df["latitude"].fillna(df["parcel_id_clean"].map(info.geometry.y))
    df = df.dropna(subset=["latitude", "longitude"])
    gdf = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["longitude"], df["latitude"]), crs=4326)

    # Neighborhood and council district from the nearest parcel
    # (parcel IDs can change when a lot is split or renumbered)
    areas = parcels[["neighborhood", "council_district", "geometry"]].to_crs(2253)
    gdf = gpd.sjoin_nearest(gdf.to_crs(2253), areas, how="left").drop(columns="index_right")
    df = gdf.drop_duplicates("dev_id").to_crs(4326)

    df["project_scale"] = pd.cut(df["units"], SCALE_BINS, labels=SCALE_LABELS).astype("string")

    # Privacy: organizations keep their (cleaned) name, private people do not
    names = df["developer_raw"].map(clean_name)

    # Family trusts ("SMITH FAMILY TRUST") are private people, not companies
    personal_trust = (names.str.contains(r"\bTRUST\b", na=False)
                      & ~names.str.contains(r"\b(?:LLC|INC|CORP|CO|BANK|LTD)\b", na=False))
    df["developer"] = np.where(df["developer_is_org"] & ~personal_trust, names, "Individual owner")
    df.loc[names.isna(), "developer"] = "Unknown"
    return df.drop(columns=["developer_raw", "developer_is_org"])

# --------------------------------------------------------------------------
# 7. Save
# --------------------------------------------------------------------------

if __name__ == "__main__":
    FINAL.mkdir(parents=True, exist_ok=True)
    permits, sales, parcels, infill, completed = load_sources()

    dev = finish(combine_sources(permits, sales, parcels, infill, completed), parcels)
    dev.to_file(FINAL / "developments.gpkg", driver="GPKG")
    dev[dev["is_dlba"]].to_file(FINAL / "dlba_developments.gpkg", driver="GPKG")

    print(f"developments: {len(dev):,} sites, {dev['units'].sum():,.0f} units "
          f"({dev['is_dlba'].sum():,} DLBA-sourced)")
    print(dev["status"].value_counts().to_string())
    print(dev["developer_source"].value_counts().to_string())
