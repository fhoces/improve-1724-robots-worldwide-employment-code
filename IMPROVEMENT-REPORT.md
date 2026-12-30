# Improvement report: robots and employment in developed and emerging countries

| | |
|---|---|
| Study | Robots worldwide: The impact of automation on employment and trade |
| Authors | Francesco Carbonero, Ekkehard Ernst and Enzo Weber, 2018 |
| Version used | ILO Research Department Working Paper No. 36, October 2018, https://www.ilo.org/publications/robots-worldwide-impact-automation-employment-and-trade |
| Census score before | 2 of 6: method described in detail; no code or data published |
| Census score after | 3 of 6: code written from the paper, from the named inputs to Table 3 (and Table 4 behind a switch), tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 7.90 dollars at API list prices: 4.26 for the searches, the code and its checks and 3.64 for the second check and this repository |

## 1. Summary
The authors published no code and no data, and the robot counts they use (International Federation of Robotics, World Robotics) are sold. This repository adds code, written from the paper, that goes from the IFR robot stocks and the public World Input-Output Database (WIOD) files to the regressions of Tables 3 (OLS) and 4 (instrumental variables). The code was run only on made-up files of the same layout, so no number of the paper is reproduced; on the real WIOD file, one input step reproduces the employee counts of Table 1 for all 41 countries to the thousand (for China, whose employee count is blank in WIOD, with its count of persons engaged).

## 2. What the authors published
The paper only. Places searched for code or data:
- 11 and 12 December 2026 (census intake and reading): the ILO publication page (only the PDF), the PDF's links, Zenodo, GitHub, Harvard Dataverse, OpenAlex, Crossref and one web search. No code or data.
- 28 December 2026: DataCite (no candidate), Crossref (no journal version), OpenAlex by title and by the first author's list of works (no journal version), GitHub repository search by title and by author (nothing related). A later version exists as IAB Discussion Paper 7/2020 with the same title and authors. Its estimate differs (about -11 percent instead of -14 percent, China left out, 103 instead of 117 emerging cells), it offers results "available upon request" and no files, and it cannot stand in for the 2018 numbers.

## 3. What was improved
- `code/pipeline.py` and `code/run_all.py` carry out the chain of section 2 and 3.1 of the paper: the IFR industries and the 56 WIOD industries are mapped to 15 sectors; Mexico and Canada, which the IFR reports as part of North America before they are separate, are carried back with the later growth of each IFR industry, before unspecified robots are allocated (page 2); values are converted to dollars at WIOD rates; for each country and sector the trend of the log of employment, robots, value added and the wage is the slope of a regression on a linear year trend, 2005 to 2014; the labour-intensity dummy compares employees per unit of capital in 2005 with the country mean (page 7); equation 2 is estimated by weighted least squares with country and sector fixed effects, weights equal to employment in 2005 and robust standard errors, for the world, developed and emerging countries, with and without the interaction. The TP index (one over the standard deviation of the shares of robots across applications, page 7) and a two-stage least squares estimator are included.
- `code/settings.json` holds every choice the paper leaves open, each as a named switch with its place in the paper (`out/choices.tsv`).
- `test/make_fake.py` writes made-up files in the layout of the real ones; `test/independent.py` is a second version of the chain, written apart; `test/test_all.py` runs the checks; `test/check_part_a.py` compares the WIOD step with Table 1.

## 4. How it was checked
- On made-up files with the layout of the real ones (the 2016 WIOD release: 43 countries, 56 industries, 16 variables, the blank employee counts of China; IFR files with North America before 2011, aggregate rows, codes outside the 15 sectors, unspecified robots, cells with no robots in early years): 26 checks, all passed (`out/checks.txt`). The kept cells are 360 developed and 117 emerging, the sizes of Tables 3 and 4. Every cell trend agrees with the separate version of the chain to 1e-13; the Table 3 coefficients and standard errors agree with the statsmodels package to 1e-8. On an exact variant (no noise), the interaction columns return the set coefficients to 1e-6. One check was loosened after the first run: the recovery of the set coefficient (-0.34) on the noisy files used a band of 0.03, smaller than the sampling error of about 0.035; it now uses two standard errors (estimate -0.298).
- Six planted errors, each must fail a check, all caught (`out/planted.txt`): Korea put among the emerging countries; weights from 2014 instead of 2005; robots of metal products added to basic metals; Slovakia and Slovenia swapped in the merge key; trends from end points instead of the regression slope; the wage computed over persons engaged instead of employees.
- Second check, by a new agent that did not build the code: its own version of the chain, written from the paper and the note of choices made before the first run, gave the same emerging-country coefficient on the made-up files to six decimals (-0.3474 on the exact set, -0.3314 on the noisy set, 117 cells each), and its own sum of WIOD employees matched Table 1 for all 41 countries. It found that the made-up files set persons engaged at exactly 1.15 times employees, so a wage or employment series built on the wrong one of the two passed every check. The made-up persons engaged now vary by country, industry and year (China keeps the fixed ratio, since its persons engaged stand in for the blank employees); the sixth planted error was added and fails five checks. No number of the checks changed. Three more planted errors of the second check (exchange rates of the wrong year, two WIOD industries left out of wood and paper, the wage error before the fix) were caught after the fix.
- On the real WIOD file (part A): the sum of employees over all industries in 2014 equals the "Employees" column of Table 1 for 40 of 41 countries (`test/check_part_a.py` prints each country). For China, whose employee count is blank in WIOD, the printed value equals WIOD's total persons engaged. The code now uses that count for any country with a blank employee count (a switch, set after this check, with a dated line in the note of choices written before the first run).
- A second run from a clean copy gave identical files.
- What fell short: the instrumental-variables estimate of Table 4, the main output of the census score, cannot be built as printed (section 5).

## 5. What it does not do
- It does not reproduce any number of Tables 3 or 4. That needs the IFR data.
- Table 4 is not rebuilt: the paper describes a country-level instrument and country fixed effects in a cross-section of one row per country and sector, which leaves the instrument no variation, and it does not state another form. The code stops with this message by default; a switch drops the country fixed effects from both stages, which is our variant and not the paper's estimate. So the census level rests on the OLS estimate of Table 3 for emerging countries (-0.031, standard error 0.018, 117 cells), whose every step is stated.
- The off-shoring results (Tables 5 and 6) and the appendix table are not built.
- The 15th sector, the rule for emerging countries and the reason 138 of 615 cells are dropped are our readings (section 6).

## 6. Choices the paper does not state
All are switches in `code/settings.json`, listed in `out/choices.tsv`. The ones that matter most:
- Emerging countries: those outside the IMF list of advanced economies (April 2018): 12 of the 41. This agrees with every country the paper names on page 3.
- The 15 sectors: the 14 of Table 2 plus metal products (our guess); IFR "other vehicles", "all other manufacturing" and "all other non-manufacturing" left out.
- Dropped cells: a cell with no robots in any year is dropped, since the log of zero does not exist (option: log of one plus the stock).
- Unspecified robots allocated to sectors in proportion to their stock, country by country and year by year.
- The US before Mexico and Canada are separate: North America minus the two imputed countries. Mexico and Canada are carried back industry by industry of the IFR file, unspecified robots included, and then allocated to sectors; carrying back the sector totals after the allocation changes their robot trends by a nearly constant amount within each country, the emerging-country coefficient on the made-up files by less than 0.000001 and the developed-country one by 0.0003 (through the US).
- The IFR aggregate rows (all manufacturing, total) are not read. A country whose manufacturing robots are reported only as a total would lose them; check this in the IFR file before a run.
- Wage: compensation of employees per employee, in dollars. Labour intensity: employees over the capital stock in 2005, against the unweighted country mean.
- Standard errors: HC1 (Stata's "robust").
- TP index: shares over the detailed application codes, unspecified left out; the trend of its log.

## 7. How to get the data
- IFR World Robotics, operational stock of industrial robots by country, industry and year, and by country, application and year (2005 to 2014): sold by the International Federation of Robotics. Not obtained. Save as `ifr_industry.csv` and `ifr_application.csv`; map the column names in `code/settings.json`.
- WIOD Socio Economic Accounts and exchange rates, 2016 release: public, from the WIOD page of the University of Groningen (DataverseNL, doi 10.34894/PJ2M1C). Obtained on 28 December 2026; addresses and checksums in `inputs/SOURCES.tsv`. Not held in this repository.

## 8. How to run it
Python 3.11 with pandas, numpy, openpyxl and statsmodels (tests only). From the folder `improved/`:
- `python3 code/run_all.py <inputs folder> [<output folder>]`: with the WIOD files only, it writes the employees of part A and stops the regressions with a message; with the IFR files too, it writes `cross_section.tsv` and `tables.tsv`.
- `python3 test/test_all.py --planted`: all checks on made-up files and the planted errors.
- `python3 test/check_part_a.py out/partA_employees_2014.tsv <text of the paper>`: part A against Table 1, read at run time from a plain-text copy of the paper's PDF (one table cell per line).

## 9. Files
- `improved/code/`: the chain (`pipeline.py`, `run_all.py`) and the settings (`settings.json`).
- `improved/test/`: the generator of made-up files (`make_fake.py`), the separate version of the chain (`independent.py`), the checks and planted errors (`test_all.py`), the check of part A (`check_part_a.py`), and the two printed targets for a run on the real data (`targets.tsv`).
- `improved/out/`: checks, planted errors, choices, and the WIOD employees by country in 2014 (part A).
- `improved/inputs/SOURCES.tsv`: the addresses and checksums of the WIOD files. No data file is held.
