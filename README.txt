## Project Description:
==========================
Project 1. Mapping Detroit's Small-Scale Residential Development Ecosystem
DLBA is developing a Pre-Development Program that would target small-scale developers undertaking infill housing development. Pre-development refers to work that happens before a site is transferred to a developer, addressing barriers that might otherwise make a small project difficult or costly to pursue. As part of this work, DLBA is interested in better understanding Detroit's small-scale residential development landscape and the developers who may be able to undertake infill projects. Small-scale developers may be particularly relevant to DLBA because much of its inventory consists of individual vacant lots rather than large development sites.
Using this real-world planning question as a case study, students will investigate:
Where is small-scale residential development occurring in Detroit, at what scale, and who is doing it?
Major projects and large developers are relatively visible through development trackers, news coverage, and industry networks. Smaller residential projects are more difficult to identify systematically, even though these developers may be especially relevant to infill development.
For this project, the initial focus would be a map of ground-up residential, multifamily or mixed-use development that creates new housing, with particular attention to smaller-scale projects, and who are the developers behind these developments.
Students are encouraged to explore additional information layers such as building permits (which signals future development), creative ways to link development sites with developers, or scraping from other public domain sources to find relevant data.
**Why Existing Resources Are Not Enough**

Existing resources capture **different pieces of the development landscape but do not systematically connect them**.

Detroit Development Trackers target large-scale projects but may not capture the full universe of smaller residential development. Building permits provide broader coverage of construction activity, but permits do not necessarily provide a clean identification of the developer behind a project, and multiple permits may correspond to the same development. Developer directories identify firms but do not necessarily provide a comprehensive record of what and where each developer has built.

The core challenge is therefore **data construction and record linkage**: can multiple incomplete sources be combined to identify developments, connect projects to developers, and characterize the scale and geography of small-scale residential development?

Potential methods include data wrangling, geocoding, entity and record matching, web scraping, text classification, and targeted manual verification.

## Project assumptions and planned approach
==========================
Research Question 

DLBA Project #1:
Where is small-scale residential development occurring in Detroit, at what scale, and who is doing it?

Project Goal

Interactive map of ground-up residential, multifamily or mixed-use development that creates new housing, with particular attention to smaller-scale projects, and who are the developers behind these developments.

Approach

Define different development types and double check verifiability (e.g. New construction, renovations, demolitions, etc.) and filter out sections with incomplete or unreliable datasets
Access the following three type of information:
Building permits (future and current)
Assessor parcels 
DLBA land transfers & sales
Assign each site to a developer and unit count
Standardize all names (some dataframes may have all upper/lower case letters)
Build a developer table that count the number of projects, total units, and other relevant information

Anticipated Challenge/Difficulties

Permit descriptions are free text, so unit counts will be messy.
Owner fields may be blank or list the contractor instead.
Assessor data lags actual construction.
Permit data (found so far) only goes back to 2019.

**Expected Student Work**

Students should submit **a PDF report** on Canvas for the project, including the following contents:

1. A link to a GitHub repository that contains the dataset, reproducible code that allows another researcher to understand the data and replicate the project, as well as this PDF itself (See Github template for details)
2. A link to a static/interactive web map (can be hosted on GitHub)
3. A writing report on what you worked on, where the data come from, how they are processed, what methods are used, etc., along with **a reflection/reading discussion section per course requirement**. This report should be text-based rather than any mixed formats of code and text.

Specifically, as the central methodological exercise, students will **practice constructing a reproducible dataset** of recent residential developments and associated developers in Detroit, with particular attention to small-scale and infill development. The dataset may include:

- Development location
- Development type and scale
- Approximate development date/status
- Developer or development entity
- Developer characteristics, such as the number and scale of known projects
- Data source(s) and provenance

Students should also develop an interactive map or other visualization to explore the spatial distribution of development activity and developers. The purpose of these materials is to demonstrate students' ability to construct, document, analyze, and communicate a planning dataset.
## Project Workflow
======================
01_cleaning_data
Collects the essential data

API calls the City of Detroit Building Permits & City of Detroit Parcels
DLBA Parcels
Merge the parcel data and building Permits to have only the parcels transacted out to developers, and are going to be developed

# [Might apply the data from archived project prompt #3 of amenities? And then reveal the ]
======================
02_analyze
# Develop a list of developers, and use AI (agentic?) and manual checks to categorize if the developer is "small" since it is qualitative
[Find a good definitive answer to what counts as small... size of project or size of firm?]


03_visualization
=======================
# Two main goals: create a heatmap that reveals the clusterness or hotspots of new development
and create an interactive map where the developer information is cleaned
[The interactive map could be significantly more useful if the ]




