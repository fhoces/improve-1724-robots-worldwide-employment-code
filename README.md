# Improvement of "Robots worldwide: The impact of automation on employment and trade" (Carbonero, Ernst and Weber)

ILO Research Department Working Paper No. 36, October 2018.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, that goes from the robot stocks of the International Federation of Robotics (IFR) and the public World Input-Output
Database (WIOD) files to the employment regressions of Tables 3 (OLS) and 4 (instrumental variables). **The IFR counts are sold and were not
obtained, so the code has been run on made-up files only, and no number of Tables 3 or 4 was compared with the paper. It has never run on the
authors' data.** One input step runs on the real WIOD file and gives the employee counts of Table 1.
Everything is in `improved/`. It holds none of the authors' materials and no data.

## Where to get the original materials

- **The paper**: https://www.ilo.org/publications/robots-worldwide-impact-automation-employment-and-trade (ILO Research Department Working
  Paper No. 36, October 2018). No code and no data of the authors were found for it. Section 2 of the report lists the places searched.
- **IFR World Robotics** (operational stock of industrial robots by country, industry and year, and by country, application and year, 2005 to
  2014): sold by the International Federation of Robotics, https://ifr.org/worldrobotics/. Save the two tables as `ifr_industry.csv` and
  `ifr_application.csv` and map their column names in `improved/code/settings.json`.
- **WIOD, 2016 release** (Socio Economic Accounts and exchange rates): public, from the WIOD page of the University of Groningen,
  https://www.rug.nl/ggdc/valuechain/wiod/wiod-2016-release, stored on DataverseNL (doi 10.34894/PJ2M1C):
  `Socio_Economic_Accounts.xlsx` (https://dataverse.nl/api/access/datafile/199095) and `Exchange_Rates.xlsx`
  (https://dataverse.nl/api/access/datafile/199097). Checksums in `improved/inputs/SOURCES.tsv`.

## Running

Python 3 with numpy, pandas, openpyxl and statsmodels (tests only). From `improved/`:

    python3 test/test_all.py --planted                # made-up files, 26 checks and six planted errors; under a minute
    python3 code/run_all.py <folder with the WIOD files> out_wiod   # part A; the regressions stop until the IFR files are added

The command for a holder of the IFR data is in `improved/README.md`.
