Will put into README.txt later

The following is the workflow and guidelines for the project.

## Research question
Where is small-scale residential development occurring in Detroit, at what scale, and who is doing it?

Universe: all ground-up new residential construction citywide, 2019–2026. DLBA-sourced sites are a highlighted subset (`is_dlba`), not a filter.

## Coding etiquette & preferences
- Comments explaining the code go on the line above the code, not at the end of the same line.
- Leave a blank line between sections of code.
- Each file has its imports at the very top, then a large docstring explaining the file's structure and workflow, then numbered sections that follow that docstring.
- Technical scope stays roughly within Labs 1–9: pandas/geopandas data manipulation, joins, API calls, projections, static maps, and a Leaflet (Folium) web map. No network analysis or fuzzy-matching libraries; names are cleaned with string rules.
- File names: lowercase, numbered, underscores only. No spaces or `&`, because in zsh `&` sends a command to the background.
- Paths are built from `Path(__file__)`, so any script runs from any folder.
- Scripts don't import each other. Each stage reads the saved outputs of the previous stage.

## Programming structure
```
01_cleaning/
  01a_city_api.py       City of Detroit API: permits (New), parcels (+ owner flag), property sales (grantee)
  01b_dlba.py           DLBA files: infill sold, completed construction, developer list; address normalizing
  01c_join.py           Combine all sources -> developments + developers (with provenance)
02_analyze/
  02_analysis.py        A1–A5 tables and non-spatial charts
03_visualize/
  03a_static_maps.py    Heatmap + development-type map (GIS map standards)
  03b_web_map.py        Folium interactive map -> docs/index.html (GitHub Pages)
data/raw/      git-ignored   DLBA files (data/raw/dlba/) + raw API downloads
data/clean/    git-ignored   one cleaned file per source
data/final/    committed     developments.gpkg, dlba_developments.gpkg, developers.csv, developer_notes.csv, data_dictionary.md
outputs/figures/, outputs/tables/   committed
docs/index.html                     committed, served by GitHub Pages (Settings -> Pages -> main /docs)
```
Run order: `01a -> 01b -> 01c -> 02 -> 03a -> 03b`.

## Definitions (answers to the open issues)
**DLBA-transacted development.** A site is DLBA-sourced (`is_dlba`) when its parcel appears in DLBA's infill-sold file, or its permit says `is_purchased_from_dlba = Yes`.

**Status** (from the most advanced source available):
- Pipeline: DLBA sold the lot for construction, but there is no permit yet.
- Permitted: there is a "New" building permit.
- Completed: the site is in DLBA's completed new-construction file.

**Small developers vs. small developments.** Both are measured and cross-tabulated.
- Project scale (units per project): 1 / 2–4 / 5–19 / 20+
- Firm scale (projects since 2019): Micro 1 / Small 2–4 / Mid 5–9 / Large 10+

**Developer assignment** (first available wins; `developer_source` and `confidence` are recorded):
1. DLBA organizational buyer (high)
2. Property-sale grantee, closest sale before the permit date, within 3 years (medium)
3. Current parcel owner, `taxpayer_1` (low)

Names are published for organizations only. Private individuals become "Individual owner", and their real names stay in git-ignored files.

## Techstack & planned workflow
### 01 Cleaning
- **01a city API:** permits where `permit_type = 'New'` (about 1,100). Parcels keep `taxpayer_1` and add an `owner_is_org` flag. Property sales since 2016 (grantor, grantee).
- **01b DLBA:** standardize formats; `norm_address()` uppercases, removes punctuation, strips street types and shortens directions (exact matches go from 69 to 278). Never output `Contact: Full Name`. The Pre-Development Areas JSON has no geometry, so use council districts (2, 3, 5, 6) instead.
- **01c join:**
  - Standardize `proposed_use_type` into `dev_type`, and drop non-residential sites.
  - Units come from `num_units`, then from `dev_type` (One Family = 1, Two-Family = 2), then from `work_description`.
  - Remove duplicates across sources by parcel or address.
  - Assign the developer, status and scale.
  - Outputs:
    - `developments.gpkg`: all sites, as points (for Folium)
    - `dlba_developments.gpkg`: the DLBA subset (for static maps)
    - `developers.csv`: one row per developer

### 02 Analyze (non-spatial charts included where they help)
- **A1 Development types:** sites and units by `dev_type`.
- **A2 Where:** neighborhoods and council districts with the most development, citywide vs. DLBA-sourced.
- **A3 Velocity:** permits per year, 2019–2026, with 2026 marked year-to-date, alongside DLBA construction sales.
- **A4 Who and at what scale:** project scale × firm scale cross-tab. Share of sites vs. share of units in small projects (DLBA's file: 1–4 unit rows = 668 of 7,809 units). Top developers. Concentration: share of units built by the top 10 developers.
- **A5 Benchmark:** how many of DLBA's 24 listed developers the method finds, and whether the scale labels agree. Also report the match rates between sources (52 of 381 DLBA lots have a permit; 485 of 724 completed rows are mappable).
- **AI-assisted (permitted; disclosed in the report):** for the top ~30 organizations, record `org_type` (for-profit builder / nonprofit-CDC / institutional / investor) and a source URL in `developer_notes.csv`.

### 03 Visualize
- **Static** (title, legend, scale bar, north arrow, data credit, 300 dpi):
  - hexbin or KDE heatmap of new units over the city boundary
  - map of points colored by development type
  - charts: units by year stacked by project scale; firm-scale bar chart; cross-tab heatmap
- **Interactive** (Folium -> `docs/index.html`):
  - title box and custom legend
  - layers: heatmap; points sized by units and colored by status; DLBA-only; city boundary
  - popups showing developer, firm scale, units, type, date, status and source
  - developer search if time allows
- **Report:** 2–3 annotated screenshots that explain how to use the map.

## Deliverables checklist (rubric)
- [ ] Research question, motivation and methods (3)
- [ ] Data cleaning and analysis with interpretation (~10)
- [ ] Map and chart quality (scale bar, north arrow, legend, title) with interpretation (~10)
- [ ] Working web map on GitHub Pages, explained in the report (~10)
- [ ] Engagement with readings (5)
- [ ] Format: GitHub template, README, `requirements.txt`, reproducible run order (2)
- [ ] Disclosure of AI-assisted coding

## Timeline (due 12:00 noon)
| Time | Task |
|---|---|
| 01:00–01:30 | Repo restructure, git fix, environment |
| 01:30–03:30 | 01 cleaning |
| 03:30–05:30 | 02 analysis |
| 05:30–07:30 | 03 visualize |
| 07:30–08:00 | GitHub Pages live, test the link |
| 08:00–11:00 | Report |
| 11:00–12:00 | Buffer, PDF, submit |

**Drop if behind:** grouping permits into multi-permit projects (keep 1 permit = 1 project), AI classification beyond the top 15, the KDE (keep the hexbin), and developer search on the map.

# Priorities
1. The deliverable meets the grading rubric.
2. Code stays within the technical scope of Labs 1–9.
3. Reproducible: another researcher can run 01a -> 03b from the README.
