import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd


"""
01c_join.py: combine every source into one development dataset

Run:     python 01_cleaning/01c_join.py
Needs:   outputs of 01a_city_api.py and 01b_dlba.py in data/clean/
Output:  data/final/developments.gpkg        one point per development site, all sources
         data/final/dlba_developments.gpkg   DLBA-sourced subset
         data/final/developers.csv           one row per developer (built in 02 from developments)

Sections:
    1. Paths and settings
    2. Load cleaned sources
    3. Development type and units (permits)
    4. Developer assignment (AI-assisted, disclosed in the report)
    5. Combine sources, status and scale
    6. Locations (points)
    7. Privacy: organization names only
    8. Save

Rules decided in plan.md:
    Status:     Pipeline (DLBA sold, no permit) / Permitted (New permit) / Completed (DLBA completed file)
    Scale:      1 / 2–4 / 5–19 / 20+ units
    Developer:  DLBA buyer (high) -> sale grantee before permit (medium) -> current owner (low)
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
    permits = pd.read_csv(CLEAN / "permits_new.csv", dtype={"parcel_id": str, "parcel_id_clean": str},
                          parse_dates=["submitted_date", "issued_date"])
    sales = pd.read_csv(CLEAN / "sales.csv", dtype={"parcel_id": str, "parcel_id_clean": str},
                        parse_dates=["sale_date"])
    parcels = gpd.read_file(CLEAN / "parcels_points.gpkg")
    # TODO: load dlba_infill_sold.csv and dlba_completed.csv from 01b
    return permits, sales, parcels


# --------------------------------------------------------------------------
# 3. Development type and units (permits)
# --------------------------------------------------------------------------

def dev_type_from_use(use):
    # TODO: map the ~40 spellings of proposed_use_type to:
    #   Single-family / Two-family / Townhouse / Multifamily / Mixed-use / Non-residential
    #   e.g. "One Family", "ONE FAMILY DWELLING", "SFR" -> Single-family
    pass


def units_for_permit(row):
    # TODO: 1) num_units if > 0
    #       2) else from dev_type (Single-family = 1, Two-family = 2)
    #       3) else a number found in work_description ("12 unit" -> 12)
    # Return (units, units_source)
    pass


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
    """For each permit, the grantee of the latest sale before it (within the window).

    Returns a table: record_id, sale_grantee, grantee_is_org, sale_date.
    """
    # Every permit paired with every sale on the same parcel
    pairs = permits[["record_id", "parcel_id_clean", "submitted_date"]].merge(
        sales[["parcel_id_clean", "sale_date", "grantee", "grantee_is_org", "amt_sale_price"]],
        on="parcel_id_clean")

    # Keep sales before the permit and no older than the window
    gap_days = (pairs["submitted_date"] - pairs["sale_date"]).dt.days
    pairs = pairs[(gap_days >= 0) & (gap_days <= SALE_WINDOW_YEARS * 365)]

    # The most recent qualifying sale per permit
    pairs = pairs.sort_values("sale_date").groupby("record_id").tail(1)
    return pairs.rename(columns={"grantee": "sale_grantee"})[
        ["record_id", "sale_grantee", "grantee_is_org", "sale_date"]]


def assign_developer(permits, sales, parcels, dlba_buyers=None):
    """Pick one developer per permit, recording where the name came from.

    Order: DLBA buyer (high) -> sale grantee before permit (medium) -> current owner (low).
    dlba_buyers: optional table of parcel_id_clean, buyer_org from 01b.
    """
    out = permits[["record_id", "parcel_id_clean"]].copy()

    # Candidate 1: DLBA organizational buyer of the lot
    if dlba_buyers is not None:
        out = out.merge(dlba_buyers[["parcel_id_clean", "buyer_org"]].drop_duplicates("parcel_id_clean"),
                        on="parcel_id_clean", how="left")
    else:
        out["buyer_org"] = np.nan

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

    out["developer_raw"] = np.select([has_dlba, has_sale, has_owner],
                                     [out["buyer_org"], out["sale_grantee"], out["taxpayer_1"]],
                                     default=None)
    out["developer_source"] = np.select([has_dlba, has_sale, has_owner],
                                        ["DLBA buyer", "Sale grantee", "Current owner"],
                                        default="Unknown")
    out["confidence"] = np.select([has_dlba, has_sale, has_owner],
                                  ["high", "medium", "low"], default="none")
    out["developer_is_org"] = np.select([has_dlba, has_sale, has_owner],
                                        [True, out["grantee_is_org"].fillna(False), out["owner_is_org"].fillna(False)],
                                        default=False).astype(bool)
    out["developer_name_key"] = out["developer_raw"].map(clean_name)
    return out[["record_id", "developer_raw", "developer_name_key", "developer_is_org",
                "developer_source", "confidence"]]


# --------------------------------------------------------------------------
# 5. Combine sources, status and scale
# --------------------------------------------------------------------------

def combine_sources():
    # TODO: permits -> status "Permitted", sources "permit"
    # TODO: DLBA completed rows matched by address_norm -> status "Completed"
    #       (if the same site has a permit, keep one row and list both sources)
    # TODO: DLBA infill lots with no permit -> status "Pipeline"
    # TODO: is_dlba = in infill sold OR is_purchased_from_dlba
    # TODO: project_scale = pd.cut(units, SCALE_BINS, labels=SCALE_LABELS)
    pass


# --------------------------------------------------------------------------
# 6. Locations (points)
# --------------------------------------------------------------------------

def to_points(df, parcels):
    # TODO: use latitude/longitude when present
    # TODO: otherwise the parcel centroid (join on parcel_id_clean)
    # TODO: otherwise the parcel centroid matched by address_norm
    pass


# --------------------------------------------------------------------------
# 7. Privacy: organization names only
# --------------------------------------------------------------------------

def public_developer_name(df):
    """Organizations keep their name; private individuals become 'Individual owner'."""
    df["developer"] = np.where(df["developer_is_org"], df["developer_name_key"], "Individual owner")
    df.loc[df["developer_name_key"].isna(), "developer"] = "Unknown"
    # Raw names never leave this script
    return df.drop(columns=["developer_raw"])


# --------------------------------------------------------------------------
# 8. Save
# --------------------------------------------------------------------------

if __name__ == "__main__":
    FINAL.mkdir(parents=True, exist_ok=True)
    permits, sales, parcels = load_sources()

    developers = assign_developer(permits, sales, parcels)
    print(developers["developer_source"].value_counts().to_string())

    # TODO: combine_sources -> to_points -> public_developer_name
    # TODO: save developments.gpkg and dlba_developments.gpkg (is_dlba == True)
