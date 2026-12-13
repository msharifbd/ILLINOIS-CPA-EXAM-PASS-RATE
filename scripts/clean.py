"""Turn the extracted rows into clean, analysis-ready tables.

Usage: python3 -I clean.py long_raw.csv <out_dir> [oos_raw.csv]
  long_raw.csv : Illinois schools (extract.py ... il)
  oos_raw.csv  : schools outside Illinois whose graduates sat in Illinois (extract.py ... oos)
"""
import sys, os, re
import pandas as pd

SRC, OUT = sys.argv[1], sys.argv[2]
OOS = sys.argv[3] if len(sys.argv) > 3 else None
os.makedirs(OUT, exist_ok=True)

# raw name (as printed in the source files) -> canonical name
ALIASES = {
    "BARAT COLLEGE": "Barat College of DePaul University",
    "BARAT COLLEGE OF DEPAUL UNIVERSITY": "Barat College of DePaul University",
    "BENEDICTINE UNIVERSITY": "Benedictine University",
    "ILLINOIS BENEDICTINE COLLEGE": "Benedictine University",
    "BLACK HAWK COLLEGE": "Black Hawk College",
    "BLACK HAWK COLLEGE QUAD-CITIES": "Black Hawk College",
    "CITY COLLEGE OF CHICAGO-HAROLD WASHINGTON": "City Colleges of Chicago",
    "CITY COLLEGE OF CHICAGO-RICHARD J DALEY COLLEGE": "City Colleges of Chicago",
    "CITY COLLEGE OF CHICAGO-TRUMAN COLLEGE": "City Colleges of Chicago",
    "CITY COLLEGE OF CHICAGO-WRIGHT COLLEGE": "City Colleges of Chicago",
    "CITY COLLEGES OF CHICAGO": "City Colleges of Chicago",
    "COLLEGE OF SAINT FRANCIS": "University of St. Francis",
    "SAINT FRANCIS UNIVERSITY": "University of St. Francis",
    "UNIVERSITY OF ST FRANCIS": "University of St. Francis",
    "COLUMBIA COLLEGE": "Columbia College Chicago",
    "COLUMBIA COLLEGE CHICAGO": "Columbia College Chicago",
    "CONCORDIA UNIVERSITY": "Concordia University Chicago",
    "DE PAUL UNIVERSITY": "DePaul University",
    "DEPAUL UNIVERSITY": "DePaul University",
    "DEVRY INSTITUTE OF TECHNOLOGY": "DeVry University",
    "DEVRY UNIVERSITY": "DeVry University",
    "DEVRY UNIVERSITY AT ADDIS": "DeVry University",
    "KELLER GRADUATE SCHOOL OF": "Keller Graduate School of Management (DeVry)",
    "KELLER GRADUATE SCHOOL OF MANAGEMENT/DEVRY UNIV": "Keller Graduate School of Management (DeVry)",
    "KELLER GRADUATE SCHOOL OF MGMT/DEVRY UNIV": "Keller Graduate School of Management (DeVry)",
    "DOMINCAN UNIVERSITY": "Dominican University",
    "DOMINICAN UNIVERSITY": "Dominican University",
    "EASTERN ILLINOIS UNIVERSI": "Eastern Illinois University",
    "ELMHURST COLLEGE": "Elmhurst University",
    "GOVERNORS STATE UNIVERSIT": "Governors State University",
    "GREENVILLE COLLEGE": "Greenville University",
    "ILLINOIS INSTITUTE OF TEC": "Illinois Institute of Technology",
    "ILLINOIS WESLEYAN UNIVERS": "Illinois Wesleyan University",
    "JOHN MARSHALL LAW SCHOOL": "John Marshall Law School",
    "JUDSON COLLEGE": "Judson University",
    "LINCOLN CHRISTIAN COLL": "Lincoln Christian University",
    "LINCOLN CHRISTIAN COLLEGE AND SEMINARY": "Lincoln Christian University",
    "LINCOLN LAND COMMUNITY CO": "Lincoln Land Community College",
    "LOYOLA UNIVERSITY CHICAGO": "Loyola University Chicago",
    "LOYOLA UNIVERSITY OF CHICAGO": "Loyola University Chicago",
    "MACCORMAC COLLEGE": "MacCormac College",
    "MACMURRAY COLLEGE": "MacMurray College",
    "MCHENRY COUNTY COLLEGE": "McHenry County College",
    "MCKENDREE COLLEGE": "McKendree University",
    "MORAINE VALLEY COMMUNITY": "Moraine Valley Community College",
    "NORTHEASTERN ILLINOIS UNI": "Northeastern Illinois University",
    "NORTHERN ILLINOIS UNIVERS": "Northern Illinois University",
    "OLIVET NAZARENE UNIVERSIT": "Olivet Nazarene University",
    "QUINCY COLLEGE": "Quincy University",
    "QUINCY UNIVERSITY": "Quincy University",
    "ROBERT MORRIS COLLEGE": "Robert Morris University Illinois",
    "ROCKFORD COLLEGE": "Rockford University",
    "ROCKFORD UNIVERSITY": "Rockford University",
    "SAINT XAVIER COLLEGE": "Saint Xavier University",
    "SAINT XAVIER UNIVERSITY": "Saint Xavier University",
    "SIU-CARBONDALE": "Southern Illinois University Carbondale",
    "SOUTHERN ILL UNIV - CARB": "Southern Illinois University Carbondale",
    "SIU-EDWARDSVILLE": "Southern Illinois University Edwardsville",
    "SOUTHERN ILL UNIV - ED'VILLE": "Southern Illinois University Edwardsville",
    "SOUTHEWESTERN ILLINOIS CO": "Southwestern Illinois College",
    "TRINITY COLLEGE": "Trinity International University",
    "U OF I - CHICAGO": "University of Illinois Chicago",
    "UNIVERSITY OF ILL-CHICAGO": "University of Illinois Chicago",
    "UNIVERSITY OF ILL-URBANA": "University of Illinois Urbana-Champaign",
    "UNIVERSITY OF ILLINOIS URBANA CAMPUS": "University of Illinois Urbana-Champaign",
    "UNIVERSITY OF ILLINOIS AT": "University of Illinois Springfield",
    "UNIVERSITY OF ILLINOIS SPRINGFIELD": "University of Illinois Springfield",
    "WESTERN ILLINOIS UNIVERSI": "Western Illinois University",
    "WILLIAM RAINEY HARPER COLLEGE": "Harper College",
}
# exact duplicate of University of Illinois Springfield in every year it appears (UIS's former name)
DROP = {"SANGAMON STATE UNIVERSITY"}

PUBLIC_4YR = {
    "Chicago State University", "Eastern Illinois University", "Governors State University",
    "Illinois State University", "Northeastern Illinois University", "Northern Illinois University",
    "Southern Illinois University Carbondale", "Southern Illinois University Edwardsville",
    "University of Illinois Chicago", "University of Illinois Springfield",
    "University of Illinois Urbana-Champaign", "Western Illinois University",
}
PUBLIC_2YR = {
    "Black Hawk College", "Carl Sandburg College", "City Colleges of Chicago", "College of DuPage",
    "College of Lake County", "Danville Area Community College", "Elgin Community College",
    "Harper College", "Illinois Central College", "Lake Land College",
    "Lewis and Clark Community College", "Lincoln Land Community College", "McHenry County College",
    "Moraine Valley Community College", "Oakton Community College", "Parkland College",
    "Southwestern Illinois College", "Triton College",
}
FOR_PROFIT = {"DeVry University", "Keller Graduate School of Management (DeVry)", "Kendall College",
              "Midstate College"}
TWO_YEAR_PRIVATE = {"MacCormac College", "Midstate College"}
# Schools outside Illinois: raw name (cut to 25 characters in the source) -> (name, state, sector)
OOS_SCHOOLS = {
    "INDIANA UNIVERSITY AT BLO": ("Indiana University Bloomington", "IN", "Public"),
    "MARQUETTE UNIVERSITY": ("Marquette University", "WI", "Private"),
    "MICHIGAN STATE UNIVERSITY": ("Michigan State University", "MI", "Public"),
    "PURDUE UNIVERSITY MAIN CA": ("Purdue University (main campus)", "IN", "Public"),
    "SAINT LOUIS UNIVERSITY MA": ("Saint Louis University (main campus)", "MO", "Private"),
    "UNIVERSITY OF IOWA": ("University of Iowa", "IA", "Public"),
    "UNIVERSITY OF MICHIGAN-AN": ("University of Michigan-Ann Arbor", "MI", "Public"),
    "UNIVERSITY OF MISSOURI-CO": ("University of Missouri-Columbia", "MO", "Public"),
    "UNIVERSITY OF MISSOURI-SA": ("University of Missouri-St. Louis", "MO", "Public"),
    "UNIVERSITY OF NOTRE DAME": ("University of Notre Dame", "IN", "Private"),
    # the source cuts the name at "WISCONSIN-M": Madison or Milwaukee cannot be told apart
    "UNIVERSITY OF WISCONSIN-M": ("University of Wisconsin-M (Madison or Milwaukee)", "WI", "Public"),
    "WASHINGTON UNIVERSITY IN": ("Washington University in St. Louis", "MO", "Private"),
    "WEBSTER UNIVERSITY": ("Webster University", "MO", "Private"),
    "WESTERN MICHIGAN UNIVERSI": ("Western Michigan University", "MI", "Public"),
}

SECTION_LABEL = {
    "AUD": "Auditing & Attestation (AUD)", "BEC": "Business Environment & Concepts (BEC)",
    "FAR": "Financial Accounting & Reporting (FAR)", "REG": "Regulation (REG)",
    "BAR": "Business Analysis & Reporting (BAR)", "ISC": "Information Systems & Controls (ISC)",
    "TCP": "Tax Compliance & Planning (TCP)",
}


def canon(raw):
    if raw in ALIASES:
        return ALIASES[raw]
    if raw == "COLLEGE OF DU PAGE":
        return "College of DuPage"
    t = raw.title()
    for a, b in [(" Of ", " of "), (" And ", " and "), (" At ", " at "), ("Mcpherson", "McPherson")]:
        t = t.replace(a, b)
    return t


raw = pd.read_csv(SRC)
raw = raw[~raw.school_raw.isin(DROP)]
raw["school"] = raw.school_raw.map(canon)
raw["location"] = "Illinois"
if OOS:
    oos = pd.read_csv(OOS)
    unknown = set(oos.school_raw) - set(OOS_SCHOOLS)
    assert not unknown, unknown
    oos["school"] = oos.school_raw.map(lambda r: OOS_SCHOOLS[r][0])
    oos["location"] = "Outside Illinois"
    raw = pd.concat([raw, oos], ignore_index=True)
OOS_BY_NAME = {v[0]: v for v in OOS_SCHOOLS.values()}

sec = raw[raw.section != "ALL"].copy()
# merge campuses / duplicate rows that map to the same school in the same year
sec = (sec.groupby(["year", "school", "location", "section"], as_index=False)
          .agg(failed=("failed", "sum"), passed=("passed", "sum"),
               source_file=("source_file", "first"),
               source_names=("school_raw", lambda s: " | ".join(sorted(set(s))))))
sec["taken"] = sec.failed + sec.passed
sec = sec[sec.taken > 0].copy()  # a 0/0 cell means the school had no takers for that section
sec["pass_rate"] = (sec.passed / sec.taken).round(4)

# school attributes
schools = pd.DataFrame({"school": sorted(sec.school.unique())})
def sector(s):
    if s in OOS_BY_NAME:
        return OOS_BY_NAME[s][2]
    if s in PUBLIC_4YR or s in PUBLIC_2YR:
        return "Public"
    return "Private"
def control(s):
    if s in OOS_BY_NAME:
        return "Public" if OOS_BY_NAME[s][2] == "Public" else "Private nonprofit"
    if s in PUBLIC_4YR or s in PUBLIC_2YR:
        return "Public"
    return "Private for-profit" if s in FOR_PROFIT else "Private nonprofit"
def level(s):
    return "2-year" if (s in PUBLIC_2YR or s in TWO_YEAR_PRIVATE) else "4-year / graduate"
schools["sector"] = schools.school.map(sector)
schools["control"] = schools.school.map(control)
schools["level"] = schools.school.map(level)
schools["state"] = schools.school.map(lambda s: OOS_BY_NAME[s][1] if s in OOS_BY_NAME else "IL")
schools["location"] = schools.school.map(lambda s: "Outside Illinois" if s in OOS_BY_NAME else "Illinois")
# comparison group used by the dashboards
schools["group"] = [("Outside Illinois" if loc == "Outside Illinois" else f"Illinois {sec.lower()}")
                    for loc, sec in zip(schools.location, schools.sector)]
names = raw.groupby("school").school_raw.agg(lambda s: " | ".join(sorted(set(s))))
yrs = sec.groupby("school").year.agg(["min", "max", "nunique"])
schools = schools.merge(names.rename("names_in_source_files"), left_on="school", right_index=True)
schools = schools.merge(yrs.rename(columns={"min": "first_year", "max": "last_year", "nunique": "years_reported"}),
                        left_on="school", right_index=True)
schools.insert(0, "school_id", range(1, len(schools) + 1))

sec = sec.drop(columns="location").merge(
    schools[["school", "school_id", "sector", "control", "level", "state", "location", "group"]], on="school")
sec["section_name"] = sec.section.map(SECTION_LABEL)
sec["exam_version"] = sec.section.map(lambda s: "Core (all years)" if s in ("AUD", "FAR", "REG")
                                      else ("Pre-2024 (BEC)" if s == "BEC" else "2024+ discipline"))
sec = sec[["year", "school_id", "school", "location", "state", "group", "sector", "control", "level", "section", "section_name",
           "exam_version", "failed", "passed", "taken", "pass_rate", "source_file", "source_names"]]
sec = sec.sort_values(["year", "school", "section"]).reset_index(drop=True)

# school-year wide table with every section + overall
wide = sec.pivot_table(index=["year", "school_id", "school", "location", "state", "group", "sector", "control", "level"],
                       columns="section", values=["passed", "taken"], aggfunc="sum")
order = ["AUD", "BEC", "FAR", "REG", "BAR", "ISC", "TCP"]
out = wide.index.to_frame(index=False)
for s in order:
    t = wide[("taken", s)].values if ("taken", s) in wide.columns else None
    p = wide[("passed", s)].values if ("passed", s) in wide.columns else None
    out[f"{s.lower()}_taken"] = t
    out[f"{s.lower()}_passed"] = p
    out[f"{s.lower()}_pass_rate"] = (out[f"{s.lower()}_passed"] / out[f"{s.lower()}_taken"]).round(4)
out["overall_taken"] = out[[f"{s.lower()}_taken" for s in order]].sum(axis=1).astype(int)
out["overall_passed"] = out[[f"{s.lower()}_passed" for s in order]].sum(axis=1).astype(int)
out["overall_failed"] = out.overall_taken - out.overall_passed
out["overall_pass_rate"] = (out.overall_passed / out.overall_taken).round(4)
out["core_taken"] = out[["aud_taken", "far_taken", "reg_taken"]].sum(axis=1).astype(int)
out["core_passed"] = out[["aud_passed", "far_passed", "reg_passed"]].sum(axis=1).astype(int)
out["core_pass_rate"] = (out.core_passed / out.core_taken.where(out.core_taken > 0)).round(4)
out["small_sample"] = out.overall_taken < 10
for c in out.columns:
    if c.endswith("_taken") or c.endswith("_passed"):
        out[c] = out[c].astype("Int64")
out = out.sort_values(["year", "school"]).reset_index(drop=True)

sec.to_csv(f"{OUT}/cpa_section_results_long.csv", index=False)
out.to_csv(f"{OUT}/cpa_school_year_summary.csv", index=False)
schools.to_csv(f"{OUT}/schools.csv", index=False)
print(len(sec), "section rows;", len(out), "school-years;", len(schools), "schools")
print(schools.groupby(["sector", "control", "level"]).size())
