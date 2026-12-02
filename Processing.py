
# Data Processing

import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

# Mapping

import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
from shapely.geometry import LineString
import plotly.express as px

# Detroit basemap

import pygris

# Connecting with prev. file

import importlib.util
spec = importlib.util.spec_from_file_location("api", "[Cleaning]BuildingPermits_Parcels_API")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

parcels_DBLA_BuildingPermit = api.get("clean_permits")

# City boundary for Detroit
detroit_boundary = pygris.places(state="MI", cb=True, year=2023)
detroit_boundary = detroit_boundary[detroit_boundary["NAME"] == "Detroit"].to_crs(4326)

# Census tracts in Wayne County, kept only where Detroit parcels are (2020 tract IDs)
detroit_tracts = pygris.tracts(state="MI", county="Wayne", cb=True, year=2023).to_crs(4326)
detroit_tracts = detroit_tracts[detroit_tracts["GEOID"].isin(detroit_parcels["census_tract_geoid_2020"])]