# How this project's code works, in plain language

This guide explains what every file and every function does, written so you
can follow it without a programming background. Read it from top to bottom
once, then use it as a lookup when you open a file.

---

## 1. The big picture

The project answers one question: **where is small-scale housing being built
in Detroit, how big are those projects, and who is building them?**

No single dataset answers that, so the code works like an assembly line with
three stations:

1. **Cleaning (folder `01_cleaning`).** Collect the raw material: download
   the city's records and read the files DLBA gave us, then tidy each one so
   names, dates and addresses are written the same way everywhere. At the end
   of this station, all the sources are combined into one list of
   development sites, each with a developer attached.
2. **Analyze (folder `02_analyze`).** Count and compare: which types of
   housing, which neighborhoods, how activity changes over the years, and
   which developers are small or large.
3. **Visualize (folder `03_visualize`).** Turn the results into maps and
   charts for the report, and into an interactive map anyone can open on
   the web.

Each station **saves its results as files**, and the next station **opens
those files**. The stations never reach into each other's code. So if
something breaks in station 3, you only need to rerun station 3, not
download everything again.

**Run order:** `01a` → `01b` → `01c` → `02` → `03a` → `03b`

---

## 2. The tools (the "tech stack")

| Tool | What it is, in everyday terms | Where it's used |
|---|---|---|
| **Python** | The programming language everything is written in. | Everywhere |
| **pandas** | A spreadsheet you control with code: rows, columns, filters, sums. | Everywhere |
| **geopandas** | pandas plus a "location" column, so each row can be a point or a shape on a map. | Anything with maps |
| **requests** | Lets Python visit a web address and bring back the answer, like a browser with no window. | `01a` (city data) |
| **openpyxl** | Lets pandas open Excel files. | `01b` (DLBA developer list) |
| **matplotlib** | Draws charts and static maps as image files. | `02`, `03a` |
| **matplotlib-scalebar** | Adds the scale bar the grading rubric asks for. | `03a` |
| **pygris** | Downloads official U.S. Census boundaries (Detroit's city outline). | `03a`, `03b` |
| **folium** | Builds an interactive web map, the same kind of map as Lab 9. | `03b` |
| **GitHub Pages** | GitHub's free website hosting. It turns `docs/index.html` into a public web page. | Publishing the map |

To install all of them in any Python environment, run:
`pip install -r requirements.txt`

---

## 3. The folders

| Folder | What's in it | Uploaded to GitHub? |
|---|---|---|
| `data/raw/` | Untouched downloads from the city and the DLBA files. | **No.** Too large, and the DLBA files contain private people's names. |
| `data/clean/` | One tidied file per source, made by `01a` and `01b`. | **No** (same reasons) |
| `data/final/` | The finished dataset: development sites and developers. Organization names only. | Yes |
| `outputs/figures/`, `outputs/tables/` | Charts, static maps and summary tables for the report. | Yes |
| `docs/` | The interactive map (`index.html`). | Yes. GitHub Pages publishes it. |

Anyone who downloads the repo can open the map and the final data straight
away. To rebuild everything from scratch, they need the DLBA files placed in
`data/raw/dlba/`.

---

## 4. File by file

### `01_cleaning/01a_city_api.py`: get the city's data

**What it produces** (in `data/clean/`):
- `permits_new.csv`: every "New" building permit (about 1,100). A "New"
  permit means a brand-new building, not a renovation.
- `parcels_points.gpkg`: every property in Detroit (about 378,000), each as
  one dot at the middle of the lot, with its current owner, neighborhood and
  council district.
- `sales.csv`: past sales of the permit properties, including **who bought
  them**. The buyer is often the developer.

**The functions:**
- **`fetch_page`** asks the city's server for one page of records. If the
  server hiccups, it waits 5 seconds and tries again, up to 3 times.
- **`download`** asks how many records there are in total, then calls
  `fetch_page` repeatedly. The server only gives out 1,000 records at a time,
  so it keeps going until it has all of them.
- **`get`** is the main entry point. If a saved copy of the dataset already
  exists in `data/raw/`, it opens that instead of downloading again, which
  saves minutes on every run. It then tidies the data: removes extra spaces,
  turns empty text into "missing", drops broken shapes, and runs the
  dataset's own cleaning function (below).
- **`is_org`** looks at a name and decides whether it's an organization. It
  checks for words like LLC, INC, HOUSING, DEVELOPMENT, CHURCH or CDC. "ABC
  Homes LLC" counts as an organization; "Jane Smith" does not. This decides
  whose names can be published.
- **`to_dates`** turns the city's date formats into real dates. The city
  stores some dates as a count of milliseconds since 1970.
- **`clean_parcels`** tidies the property list:
  - makes a clean parcel ID (removes the trailing ".")
  - marks lots owned by the Land Bank
  - marks lots owned by organizations
  - calculates lot size in square metres
- **`clean_permits`** tidies the permits: clean parcel ID, real dates, and
  "Yes/No" answers turned into true/false.
- **`clean_sales`** tidies the sales: clean parcel ID, real dates, and
  whether the buyer is an organization.
- **`get_sales`** downloads sales only for the properties that have a
  new-construction permit. The full sales list has 546,000 rows, so asking
  for just our ~1,100 properties (100 at a time) takes seconds instead of
  minutes.
- **`DATASETS`** is not a function. It's the settings list: for each city
  dataset, it records the web address, which columns to download, which
  records to keep (for permits, only "New") and which cleaning function to
  use.

### `01_cleaning/01b_dlba.py`: tidy the DLBA files *(to fill in)*

**What it produces:** cleaned copies of three DLBA files:
- the lots DLBA sold for construction, with the buyer organization
- DLBA's list of completed new homes (2016–2026)
- DLBA's list of 24 known developers

**The functions:**
- **`norm_address`** (done) writes every address the same way:
  - capital letters
  - no punctuation
  - no street types ("St", "Ave")
  - short directions ("W" instead of "West")

  Without it, "1348 Bagley St." and "1348 BAGLEY" wouldn't match. With it,
  address matches between sources go from 69 to 278.
- **`load_infill_sold`** reads the sold-lots file. It keeps the buyer
  *organization*, writes "Individual buyer" when there isn't one, and
  **throws away the column with private people's names**.
- **`load_completed`** reads DLBA's completed-homes file. That file comes in
  a web format (JSON), so this function unpacks it into a normal table.
- **`load_developer_list`** reads DLBA's Excel list of 24 developers, used
  later to check our results.

Two DLBA files are skipped on purpose. The "Pre-Development Areas" file has
no shapes, so it can't be mapped; we use council districts instead. The
"HeatMap" file is an exact copy of the completed-homes file.

### `01_cleaning/01c_join.py`: put everything together

**What it produces** (in `data/final/`):
- `developments.gpkg`: one dot per development site, from all sources
- `dlba_developments.gpkg`: only the sites that came from the Land Bank

**The rules it follows:**
- **Status.** Pipeline means DLBA sold the lot but no permit yet. Permitted
  means there is a new-construction permit. Completed means the site is in
  DLBA's completed list.
- **Project scale.** 1 unit / 2–4 units / 5–19 units / 20+ units.

**The functions:**
- **`load_sources`** opens the cleaned files from `01a` (and `01b`, once it
  is finished).
- **`dev_type_from_use`** *(to fill in)* groups the city's many spellings of
  building use ("One Family", "ONE FAMILY DWELLING", "SFR") into a few clear
  types: Single-family, Two-family, Townhouse, Multifamily, Mixed-use.
- **`units_for_permit`** *(to fill in)* works out how many homes a permit
  creates:
  1. the permit's own unit count, if it has one
  2. otherwise the building type (single-family = 1)
  3. otherwise a number written in the description ("12 unit building")
- **`clean_name`** (done) writes developer names the same way, so "ABC
  Homes, L.L.C." and "ABC HOMES LLC" count as one developer.
- **`buyer_before_permit`** (done) finds, for each permit, who bought the
  property most recently *before* the permit was filed, within 3 years. The
  person or company that buys a lot and then pulls a building permit is
  almost always the developer.
- **`assign_developer`** (done) picks one developer per site, trying three
  sources in order:
  1. **the DLBA buyer**, most trustworthy ("high" confidence)
  2. **the buyer in the last sale before the permit** ("medium")
  3. **the current owner** on the city's tax roll ("low"; the owner may be a
     later buyer, not the builder)

  It also records **which source** the name came from, because the project
  brief asks for each record's source. If the "buyer" is the Land Bank
  itself, it is skipped, since DLBA sold the lot rather than built on it.
- **`combine_sources`** *(to fill in)* merges permits, DLBA's completed homes
  and DLBA's sold lots into one list. When the same site appears in more
  than one source, it keeps one row and notes all the sources.
- **`to_points`** *(to fill in)* gives each site a location on the map: the
  permit's own coordinates if it has them, otherwise the middle of its lot.
- **`public_developer_name`** (done) is the privacy step. Organizations keep
  their names; private individuals become "Individual owner". The original
  names never leave this script.

**Test result on real data** (1,134 permits):
- 67 names came from DLBA buyers, 301 from sales, and 680 from current
  owners; 86 have no name.
- 311 different organizations were found.
- Many are one-project companies (for example "3701 LINCOLN LLC"). Linking
  those to their parent developer is the next step, in `02`.

### `02_analyze/02_analysis.py`: count and compare

**What it produces:** `data/final/developers.csv`, plus tables and charts in
`outputs/`.

**The functions and sections:**
- **`build_developer_table`** (done) makes one row per developer:
  - how many projects and how many homes
  - first and last year active
  - which neighborhoods they work in
  - what share of their lots came from DLBA

  It also labels each developer by size: Micro (1 project), Small (2–4),
  Mid (5–9) or Large (10+).
- **`add_developer_notes`** (done) attaches hand-checked notes for the top
  ~30 developers from `developer_notes.csv`:
  - what kind of organization each one is (builder, nonprofit, investor)
  - which parent company owns a one-project LLC
  - a website or news link as evidence

  This is the AI-assisted research step that will be disclosed in the
  report.
- **A1 to A5** *(to fill in)* are the five analyses:
  - **A1** types of housing
  - **A2** which neighborhoods, citywide vs. Land Bank sites
  - **A3** whether building is speeding up or slowing down, year by year
  - **A4** small projects vs. small developers, side by side
  - **A5** how many of DLBA's own 24 developers our method found

### `03_visualize/03a_static_maps.py`: maps for the report *(to fill in)*

- **`detroit_boundary`** (done) downloads Detroit's official city outline
  from the Census.
- **`add_map_furniture`** (done) adds what the grading rubric asks for on
  every map: title, scale bar, north arrow and a data credit line.
- The three maps to build:
  - a **heat map** showing where new homes cluster
  - a **type map** coloring each site by housing type
  - a **DLBA map** showing Land Bank sites by status

### `03_visualize/03b_web_map.py`: the interactive map *(to fill in)*

Builds the web map that is published to GitHub Pages:
- **`base_map`** (done) is a light grey background map. It needs no API key,
  which avoids the problem you had with GeoViewer.
- **Layers** you can switch on and off:
  - the heat map
  - sites colored by status, with size showing number of homes
  - Land Bank sites only
  - the city boundary
- **`popup_html`** builds what you see when you click a dot: developer,
  their size, number of homes, type, date, status and data source.
- A **legend** and a **title box**, which the rubric requires.

The map's data is stored inside the HTML file itself, so it works for
anyone with the link. They don't need Python or the DLBA files.

---

## 5. Words you'll see in the code

| Word | Meaning |
|---|---|
| **parcel** | One property lot. Its ID (`parcel_id`) is how sources are matched. |
| **permit** | City permission to build. A "New" permit means a new building. |
| **grantee / grantor** | Buyer / seller in a property sale. |
| **taxpayer_1** | The current owner on the city's tax records. |
| **CRS** | The map's coordinate system. 4326 is latitude/longitude; 2253 is Michigan's system measured in feet, used for accurate distances. |
| **centroid** | The middle point of a lot, used to place it on the map as a dot. |
| **provenance** | Where a piece of information came from. Required by the project brief. |
| **`.gpkg`** | GeoPackage, a single file that holds a table *with* locations. |
| **TODO** | A placeholder that marks code still to be written. |
