import json
import re
from pathlib import Path

import pandas as pd


"""
01b_dlba.py: DLBA-provided files

Run:     python 01_cleaning/01b_dlba.py
Needs:   data/raw/dlba/  (DLBA files, not in the repo; see README for where to get them)
Output:  data/clean/dlba_infill_sold.csv      DLBA lots sold for construction (buyer = organization only)
         data/clean/dlba_completed.csv        DLBA's completed new-construction records (2016–2026)
         data/clean/dlba_developer_list.csv   DLBA's list of 24 known infill developers

Sections:
    1. Paths
    2. Address and name helpers
    3. Infill sold lots
    4. Completed new construction
    5. Developer list
    6. Run

Notes:
    - "Contact: Full Name" (private individuals) is never written out.
    - 2026-10-05_PreDevelopment_Areas.json has no shapes, so it is not used for
      mapping; results are summarized by council district instead.
    - 2026-10-05_NewResidentialHeatMap.json is an exact copy of
      NewResidentialConstructionbyType.json, so it is skipped.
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


# --------------------------------------------------------------------------
# 3. Infill sold lots
# --------------------------------------------------------------------------

def load_infill_sold():
    # TODO: read 2026-10-06_dlba_sf_infillsold.csv with dtype=str
    # TODO: rename columns to snake_case (e.g. "Parcel ID" -> parcel_id)
    # TODO: parcel_id_clean = parcel_id with the trailing "." removed
    # TODO: buyer_org = "Organizational Buyer: Account Name"; blank -> "Individual buyer"
    # TODO: drop "Contact: Full Name"
    # TODO: closing_date = to datetime; sale_price = to number; lat/lon = to number
    # TODO: address_norm = norm_address(address)
    pass


# --------------------------------------------------------------------------
# 4. Completed new construction
# --------------------------------------------------------------------------

def load_completed():
    # TODO: json.load the NewResidentialConstructionbyType.json file
    # TODO: one row per feature["attributes"] -> DataFrame
    # TODO: SaleDate is epoch milliseconds -> datetime
    # TODO: address_norm = norm_address(Address); year_built = number
    # TODO: rename Name -> project_name, Units -> units, Type -> dev_type
    pass


# --------------------------------------------------------------------------
# 5. Developer list
# --------------------------------------------------------------------------

def load_developer_list():
    # TODO: pd.read_excel the developer list (needs openpyxl)
    # TODO: name_key = uppercase name with punctuation removed (for matching in 02)
    pass


# --------------------------------------------------------------------------
# 6. Run
# --------------------------------------------------------------------------

if __name__ == "__main__":
    CLEAN.mkdir(parents=True, exist_ok=True)
    # TODO: call the three loaders and save each to data/clean/ (see Output above)
