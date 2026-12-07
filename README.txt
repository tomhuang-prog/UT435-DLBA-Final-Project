# Mapping Detroit's Small-Scale Residential Development

URP 535 final project for the Detroit Land Bank Authority (DLBA), Project Prompt 1.


## Research question

Where is small-scale residential development occurring in Detroit, at what scale, and who is doing it?

DLBA is designing a Pre-Development Program for small developers who build infill housing, since much of its inventory is single vacant lots rather than large sites. Large projects are easy to find through development trackers and the news, but small ones are not. Building permits record construction but rarely name the developer, and developer directories name firms without saying what they built. This project combines city permits, parcel and sales records, and DLBA's own files into one list of new housing sites, each linked to a developer where possible.

The study covers ground-up new residential construction across the whole city, mostly 2019 to 2026. Sites that came from DLBA are flagged so they can be compared with the rest of the city.


## Web map

The interactive map is published at https://tomhuang-prog.github.io/UT435-DLBA-Final-Project/

Each dot is a development site, colored by status and sized by its number of housing units. Clicking a dot shows the developer, the developer's size, the unit count, the housing type, the year, and where the record came from. The layer menu in the top right corner turns on a heat map of new units and a ring around every DLBA-sourced site.


## Data

Three layers come from the City of Detroit open data portal through its ArcGIS API. The building permits layer (bseed_building_permits) is filtered to the 1,134 "New" permits issued since December 2018. The current parcel file (parcel_file_current) has about 378,000 parcels and their current owners. Property sales (assessor_property_sales_view) are downloaded only for parcels that received a new permit.

DLBA provided three files, accessed through class Canvas. They contain private names, so they are not included in this repository. The infill sold file "2026-10-06_dlba_sf_infillsold.csv" lists 381 lots sold for new construction and the organization that bought each one. The completed construction file (NewResidentialConstructionbyType.json) lists 724 completed new homes and buildings, with addresses but no coordinates. The developer list (2021-2026_detroit_infill-developers_list.xlsx) names 24 infill developers DLBA works with, each with a size label.

DLBA's Pre-Development Areas file has no shapes, so results are summarized by council district instead; the areas fall in districts 2, 3, 5 and 6. The NewResidentialHeatMap.json file is a copy of the completed construction file and is not used.

The Detroit city boundary comes from the U.S. Census Bureau through the pygris package.


## Definitions

Each site has one status. Permitted means the site has a "New" building permit. Completed means the site appears in DLBA's completed construction file. Pipeline means DLBA sold the lot for construction but no permit has been issued yet.

A site is DLBA-sourced when its parcel is in DLBA's infill sold file or its permit is marked as purchased from DLBA.

"Small" is measured two ways. Project scale is the number of housing units on a site: 1 unit, 2 to 4, 5 to 19, or 20 or more. Firm scale is the number of sites a developer has: Micro (1), Small (2 to 4), Mid (5 to 9), or Large (10 or more). The analysis compares the two.

The developer of each site is taken from the best source available. The first choice is the organization that bought the lot from DLBA. If there is none, it is the buyer in the most recent sale within three years before the permit. If there is still none, it is the current owner on the parcel file. Each site records which of these sources was used. The Land Bank itself is never counted as a developer, since it is the seller.

Only organization names are published. Private individuals, including family trusts, appear as "Individual owner".


## Order of running the code

python 01_cleaning/01a_city_api.py
python 01_cleaning/01b_dlba.py
python 01_cleaning/01c_join.py
python 02_analyze/02_analysis.py
python 03_visualize/03a_static_maps.py
python 03_visualize/03b_web_map.py

Each script saves its results as files that the next script reads, and the scripts can be run from any folder. 
The first run of 01a downloads the city data and keeps a raw copy in data/raw/, which later runs reuse. 
01b needs the DLBA files in data/raw/dlba/. 
Without them the pipeline cannot be rebuilt past 01a (tested with AI), but the finished data in data/final/ and the map in docs/ still work.

## Repository layout

01_cleaning/ holds the three cleaning scripts. 01a downloads the city data, 01b cleans the DLBA files, and 01c joins everything into one list of development sites.

02_analyze/02_analysis.py builds the developer table and runs five analyses: housing types (A1), location by neighborhood and council district (A2), sites per year (A3), project scale against firm scale (A4), and a comparison with DLBA's developer list (A5).

03_visualize/ holds 03a_static_maps.py, which draws the maps for the report, and 03b_web_map.py, which builds the web map.

data/final/ holds the finished data. developments.gpkg has every site as a point, dlba_developments.gpkg has the DLBA-sourced sites only, developers.csv has one row per named developer, and site_firms.csv links each site to its developer and firm scale.

outputs/figures/ and outputs/tables/ hold the charts, maps and tables used in the report.

docs/index.html is the web map that GitHub Pages publishes.

data/raw/ and data/clean/ hold downloads and intermediate files. They are left out of the repository because the parcel file is larger than GitHub allows and the DLBA files contain private names.

CODE_GUIDE.md describes each script and function in more detail.


## Results at a glance

The final dataset has 1,368 sites with 10,506 housing units. 541 are permitted, 505 completed and 322 in the pipeline, and 429 are DLBA-sourced.

Among sites with a known unit count, 80% are projects of one to four units, but those projects hold only 9% of the units.

189 organizations were named as developers. The ten largest account for 48% of the units built by named developers.

Most activity is in council districts 5 and 6.


## Limitations

Unit counts on permits are often blank. When they are, the count is read from the permit description or assumed from the housing type (one unit for a single-family home or townhouse, two for a two-family home). Pipeline lots have no unit count yet.

Each permit counts as one project, so a developer who files one permit per house looks larger than one who files a single permit for a whole building.

Many developers build through single-project LLCs named after an address or a year, which hides the parent company. As a result, only two developers on DLBA's list (Develop Detroit and Hantz Woodlands) were matched by name.

The current owner is the weakest developer source, since a finished home has often been sold to the person living in it.

Permit records start in December 2018, and 2026 is a partial year.

Only 485 of the 724 completed construction records could be matched to a parcel by address, and only 52 of DLBA's 381 sold lots have a "New" permit so far.


## Use of AI

Claude Code Opus 5.5 by Anthropic, helped write and debug parts of the code, mainly the API paging in 01a, the developer assignment in 01c, and the analysis in 02 to parse through developers (qualitative) as permitted by instructor. This is also disclosed in the report.


## Code conventions

Each script starts with its imports, followed by a short description and a list of its numbered sections. 

Comments sit on the line above the code they describe. 

Developer names are cleaned with plain string rules.
