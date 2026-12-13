
The Dashboard is live in https://py.cafe/. The url is - https://py.cafe/app/msharifbd/illinois-cpa-exam-0



# Illinois CPA exam pass rates by school, 2012–2025

This folder has the cleaned dataset and a Vizro dashboard that compares schools on CPA exam pass rates for candidates who sat in Illinois. It covers every Illinois school for 2012–2025, plus 14 selected schools outside Illinois for 2020–2025.

## Run the dashboard

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:8050. It has four pages:

| Page | What it shows | Controls |
|---|---|---|
| Overview | Pass-rate cards for all Illinois, Illinois public, Illinois private and outside Illinois; a yearly trend; and each group by exam section | Years, exam sections, schools (group), school level |
| School rankings | Schools ranked by pass rate, colored by group, with the all-Illinois rate as a dashed line, plus a sortable table | Years, sections, schools (group), level, minimum attempts |
| Compare schools | Year-by-year lines and a section heatmap for the schools you pick | Schools, years, sections |
| Data | The full cleaned table | School, year, location, group, section |

Every chart adds up sections passed and sections attempted **after** filtering and then divides them. That means the pass rate is always correct for any combination of years and sections you choose, rather than an average of averages.

## Data files (`data/`)

**`cpa_section_results_long.csv`**: one row per school, year and exam section (3,169 rows: 2,841 for Illinois schools and 328 for out-of-state schools). The dashboard uses this file.

| Column | Meaning |
|---|---|
| year | Exam year (2012–2025) |
| school_id, school | Standardized school name (92 schools: 78 in Illinois, 14 outside) |
| location | Illinois or Outside Illinois |
| state | The school's state (IL, IN, IA, MI, MO, WI) |
| group | Illinois public / Illinois private / Outside Illinois (the dashboards compare these) |
| sector | Public or Private |
| control | Public / Private nonprofit / Private for-profit |
| level | 4-year / graduate, or 2-year |
| section, section_name | AUD, BEC, FAR, REG (all years); BAR, ISC, TCP (2024+) |
| exam_version | Core (all years) / Pre-2024 (BEC) / 2024+ discipline |
| failed, passed, taken | Section attempts |
| pass_rate | passed ÷ taken |
| source_file, source_names | The file and the school names as printed in that file |

**`cpa_school_year_summary.csv`**: one row per school and year (843 rows), in wide format. For each section it has `*_taken`, `*_passed` and `*_pass_rate`. It also has `overall_*` (all sections), `core_*` (AUD + FAR + REG) and `small_sample` (fewer than 10 attempts).

**`schools.csv`**: one row per school. It has the sector, control and level, every spelling of the name found in the source files, and the first and last year the school appears.

## How the data was cleaned

1. **Extraction.** The Illinois files (9 CSVs and 5 PDFs) came in four different layouts. The out-of-state files (4 CSVs and 2 PDFs) were read the same way. The PDFs were read by the position of each number on the page, and every row was checked so that failed + passed = the report's own total for each section. Every year matches the report totals exactly, for both sets of files.
2. **Name matching.** Names were mapped to one standard form across years. For example, "U OF I - CHICAGO" and "UNIVERSITY OF ILL-CHICAGO" both become University of Illinois Chicago. The 2013 report cuts names off at 25 characters. Renamed schools take their current name (Elmhurst College → Elmhurst University, Illinois Benedictine College → Benedictine University, and so on). Separate City Colleges of Chicago campuses were combined, and so were DeVry's two 2014 entries.
3. **Duplicate removed.** "Sangamon State University" (University of Illinois Springfield's old name) repeats UIS's numbers exactly in every year it appears, so it was dropped. The reports' own state totals count UIS twice. The totals here count it once.
4. **Overall pass rate** = all sections passed ÷ all sections attempted. This counts section attempts, not candidates.

## Things to know

- **Outside Illinois is a sample.** It is 14 selected schools (Indiana, Iowa, Michigan, Missouri, Wisconsin), counting only their graduates who sat the exam in Illinois, and only for 2020–2025. These are not the schools' national results, and not every out-of-state school. Set the years to 2020–2025 when comparing them with Illinois schools.
- **Out-of-state file notes.** The 2022 file is headed "2021", but its numbers differ from the 2021 file, so it is read as 2022 (from its file name). The 2023 file is named "2003" but is headed 2023. Names are cut to 25 characters in the source, so "UNIVERSITY OF WISCONSIN-M" can't be told apart as Madison or Milwaukee and keeps that name. "MISSOURI-SA" was read as University of Missouri-St. Louis.
- **BEC → BAR/ISC/TCP.** The exam changed in 2024. Use AUD + FAR + REG for a like-for-like trend over 2012–2025.
- **Small schools.** A school with 3 attempts can show 0% or 100%. The rankings page has a minimum-attempts slider, set to 25 by default.
- **Assumptions.** In 2013, "UNIVERSITY OF ILLINOIS AT" (cut off in the source) was matched to University of Illinois Springfield, the only campus not otherwise listed that year. "TRINITY COLLEGE" (2013) was matched to Trinity International University. John Marshall Law School is classed as private, because it was independent until 2019. In 2015 it shows one AUD fail with no total in the source, and that value is kept as printed.
- **Classification.** Public/private comes from each institution's governance, not from the source files.

## Rebuild from the raw files

`scripts/extract.py` reads the raw folder, and `scripts/clean.py` builds the tables:

```bash
python scripts/extract.py "<Illinois raw folder>" long_raw.csv il
python scripts/extract.py "<outside-Illinois raw folder>" oos_raw.csv oos
python scripts/clean.py long_raw.csv data oos_raw.csv
```


