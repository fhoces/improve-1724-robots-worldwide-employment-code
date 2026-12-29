# Code for the employment regressions of "Robots worldwide", written from the paper

The study is "Robots worldwide: The impact of automation on employment and trade" (Carbonero, Ernst and Weber, ILO Research Department
Working Paper No. 36, October 2018). The code goes from the IFR robot stocks and the WIOD 2016 files to Tables 3 and 4 of the paper.
**It has never been run on the authors' data. It has no result for Tables 3 and 4.** What was done and checked: [the report](../IMPROVEMENT-REPORT.md).

## The chain
1. `code/pipeline.py`: maps IFR industries and WIOD industries to 15 sectors, carries Mexico and Canada back before the IFR reports them apart
   from North America, allocates unspecified robots, converts to dollars at WIOD rates, takes the trend of each log series over 2005 to 2014,
   sets the labour-intensity dummy of 2005, and estimates equation 2 by weighted least squares with country and sector fixed effects for the
   world, developed and emerging countries. The TP index and a two-stage least squares estimator are included (Table 4; see section 5 of the report).
2. `code/run_all.py`: runs the chain and writes `cross_section.tsv` and `tables.tsv`; without the IFR files it writes the WIOD employees by
   country (part A) and stops.

`code/settings.json` holds every choice the paper leaves open; `out/choices.tsv` gives each its place in the paper.

## How to run it on the IFR data

    python3 code/run_all.py <folder with ifr_industry.csv, ifr_application.csv, Socio_Economic_Accounts.xlsx, Exchange_Rates.xlsx> [<output folder>]

The printed targets for such a run are in `test/targets.tsv`. A match: within 4 percent and the same sign, and rounding to the printed digits
(-0.031 means from -0.0315 to -0.0305), with the standard error beside it and N equal to the printed N.

## The tests, on made-up files

    python3 test/test_all.py --planted
    python3 test/make_fake.py <folder> <realistic|exact> [seed]     # writes one set of made-up files

The made-up countries' values are invented and say nothing about the study.
