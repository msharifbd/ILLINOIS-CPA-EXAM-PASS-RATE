"""Extract per-school, per-section pass/fail counts from the Illinois CPA pass-rate files.

Usage: python3 -I extract.py <raw_folder> <out_csv>
Output columns: year, source_file, school_raw, section, failed, passed, total
"""
import csv, re, sys, os
from collections import defaultdict
import pdfplumber

RAW, OUT = sys.argv[1], sys.argv[2]
SECTIONS_OLD = ["AUD", "BEC", "FAR", "REG", "ALL"]
SECTIONS_NEW = ["AUD", "BEC", "FAR", "REG", "BAR", "ISC", "TCP", "ALL"]
INT_RE = re.compile(r"^\d[\d,]*$")
NUM_RE = re.compile(r"^([\d,.]+%?|#+)$")


def to_int(s):
    s = (s or "").strip().replace(",", "")
    if s in ("", "-"):
        return 0
    return int(float(s))


rows_out = []
checks = []  # (year, school, section, msg)


def emit(year, src, school, section, f, p, t=None):
    school = re.sub(r"\s+", " ", school).strip()
    if t is not None and f + p != t:
        checks.append((year, school, section, f"F+P={f+p} != Total={t}"))
    rows_out.append(dict(year=year, source_file=src, school_raw=school, section=section,
                         failed=f, passed=p, total=f + p))


# ---------------------------------------------------------------- CSV files
def parse_csv_2014(path, src):
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    for r in rows[6:]:
        if len(r) < 22 or not r[1].strip():
            continue
        name = r[1]
        if r[0].strip().lower() == "total":
            continue
        for i, sec in enumerate(["AUD", "BEC", "FAR", "REG"]):
            b = 2 + i * 5
            emit(2014, src, name, sec, to_int(r[b]), to_int(r[b + 2]), to_int(r[b + 4]))
        # ALL = sum of the four sections
        f = sum(to_int(r[2 + i * 5]) for i in range(4))
        p = sum(to_int(r[4 + i * 5]) for i in range(4))
        emit(2014, src, name, "ALL", f, p, to_int(r[22]))


def parse_csv_std(path, src, year):
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    hdr = rows[1]
    starts = [(i, h.strip()) for i, h in enumerate(hdr) if h.strip() in
              ("AUD", "BEC", "FAR", "REG", "BAR", "ISC", "TCP", "ALL SECTIONS")]
    blocks = []
    for k, (i, h) in enumerate(starts):
        # header row 2 has 'Total' at the last column of each block
        end = next(j for j in range(i, len(rows[2])) if rows[2][j].strip() == "Total")
        blocks.append(("ALL" if h == "ALL SECTIONS" else h, i, end))
    for r in rows[4:]:
        if not r or not r[0].strip():
            # blank name => end of school table
            if any(c.strip() for c in r):
                pass
            continue
        name = r[0].strip()
        if name.lower().startswith("total") or name.startswith("*"):
            continue
        for sec, i, end in blocks:
            emit(year, src, name, sec, to_int(r[i]), to_int(r[i + 1]), to_int(r[end]))
        # stop at first blank-name row handled by continue; the trailing repeat header has blank names


# ---------------------------------------------------------------- PDF files
def group_rows(words, tol=2.5):
    rows = []
    for w in sorted(words, key=lambda w: w["top"]):
        if rows and abs(rows[-1][0] - w["top"]) <= tol:
            rows[-1][1].append(w)
        else:
            rows.append([w["top"], [w]])
    return [(t, sorted(ws, key=lambda w: w["x0"])) for t, ws in rows]


def parse_pdf_std(path, src, year, sections):
    with pdfplumber.open(path) as pdf:
        words = pdf.pages[0].extract_words(x_tolerance=1)
    rows = group_rows(words)
    # header row = first row with the most 'Total' tokens
    # header = every word above the first school row (first row that starts with a name and has numbers)
    first_data = next(i for i, (t, ws) in enumerate(rows)
                      if not NUM_RE.match(ws[0]["text"]) and sum(bool(NUM_RE.match(w["text"])) for w in ws) >= 3
                      and "Exam" not in ws[0]["text"])
    hdr = [w for t, ws in rows[:first_data] for w in ws]
    ofs = [w for w in hdr if w["text"] == "of"]
    # a "Total" that ends "% of Total" is a column caption, not a total column
    totals = [w for w in hdr if w["text"] == "Total"
              and not any(abs(o["top"] - w["top"]) < 3 and 0 <= w["x0"] - o["x1"] < 8 for o in ofs)]
    assert len(totals) == len(sections), (src, len(totals))
    fp = [w for w in hdr if w["text"] in ("F", "P")]
    sums = [w for w in hdr if w["text"].startswith("Sum")]
    cols = []  # (x1, section, kind)
    prev = 0
    for sec, tw in zip(sections, totals):
        letters = [w for w in fp if prev < w["x1"] < tw["x1"]]
        has_sum = any(prev < w["x0"] < tw["x1"] for w in sums)
        prev = tw["x1"]
        kinds = ["F", "P"] + (["sumF", "sumP"] if has_sum else [])
        for kind, w in zip(kinds, letters):
            cols.append((w["x1"], sec, kind))
        cols.append((tw["x1"], sec, "T"))
    first_x = min(c[0] for c in cols)
    for top, ws in rows:
        name_ws = []
        for w in ws:
            if NUM_RE.match(w["text"]) or w["x1"] > first_x - 2:
                break
            name_ws.append(w)
        if not name_ws or len(name_ws) == len(ws):
            continue
        name = " ".join(w["text"] for w in name_ws)
        if any(k in name.upper() for k in ("EXAM SECTIONS", "TOTAL", "ALL SCHOOLS")):
            continue
        vals = defaultdict(int)
        for w in ws:
            if w in name_ws or not INT_RE.match(w["text"]):
                continue
            x = w["x1"]
            c = min(cols, key=lambda c: abs(c[0] - x))
            if abs(c[0] - x) > 9:
                checks.append((year, name, "?", f"unassigned token {w['text']}@{x:.0f}"))
                continue
            key = (c[1], c[2])
            if key in vals:
                checks.append((year, name, c[1], f"collision {key} {w['text']}"))
            vals[key] = to_int(w["text"])
        for sec in sections:
            emit(year, src, name, sec, vals[(sec, "F")], vals[(sec, "P")], vals[(sec, "T")])


def parse_pdf_2013(path, src):
    with pdfplumber.open(path) as pdf:
        words = pdf.pages[0].extract_words(x_tolerance=1)
    cols = {154: ("AUD", "F"), 165: ("AUD", "P"), 232: ("BEC", "F"), 244: ("BEC", "P"),
            312: ("FAR", "F"), 326: ("FAR", "P"), 389: ("REG", "F"), 398: ("REG", "P"),
            468: ("ALL", "F"), 487: ("ALL", "P")}
    for top, ws in group_rows(words):
        name_ws = [w for w in ws if w["x1"] < 140 and not INT_RE.match(w["text"])]
        if not name_ws:
            continue
        name = " ".join(w["text"] for w in name_ws)
        if "ALL SCHOOLS" in name.upper():
            continue
        vals = defaultdict(int)
        for w in ws:
            if w["x1"] < 140 or not INT_RE.match(w["text"]):
                continue
            k = min(cols, key=lambda c: abs(c - w["x1"]))
            if abs(k - w["x1"]) > 4:
                checks.append((2013, name, "?", f"unassigned {w['text']}@{w['x1']:.0f}"))
                continue
            vals[cols[k]] = to_int(w["text"])
        for sec in ["AUD", "BEC", "FAR", "REG"]:
            emit(2013, src, name, sec, vals[(sec, "F")], vals[(sec, "P")])
        f = sum(vals[(s, "F")] for s in ["AUD", "BEC", "FAR", "REG"])
        p = sum(vals[(s, "P")] for s in ["AUD", "BEC", "FAR", "REG"])
        if (f, p) != (vals[("ALL", "F")], vals[("ALL", "P")]):
            checks.append((2013, name, "ALL", f"section sum {f},{p} != school {vals[('ALL','F')]},{vals[('ALL','P')]}"))
        emit(2013, src, name, "ALL", vals[("ALL", "F")], vals[("ALL", "P")])


COLS_2024 = {  # right-edge x of each integer column (read from the data; values are right-aligned)
    "AUD": (148, 157, 169, 181, 245), "BEC": (250, 254, 262, 266, 315),
    "FAR": (324, 332, 344, 357, 422), "REG": (430, 438, 451, 463, 526),
    "BAR": (533, 540, 550, 561, 625), "ISC": (631, 638, 649, 659, 723),
    "TCP": (729, 738, 748, 761, 824), "ALL": (835, 846, 858, 872, 937)}


def parse_pdf_2024(path, src):
    with pdfplumber.open(path) as pdf:
        words = pdf.pages[0].extract_words(x_tolerance=1)
    cols = [(x, sec, kind) for sec, xs in COLS_2024.items()
            for x, kind in zip(xs, ["F", "P", "sumF", "sumP", "T"])]
    for top, ws in group_rows(words):
        name_ws = []
        for w in ws:
            if NUM_RE.match(w["text"]) or w["x1"] > 140:
                break
            name_ws.append(w)
        if not name_ws or len(name_ws) == len(ws):
            continue
        name = " ".join(w["text"] for w in name_ws)
        if any(k in name.upper() for k in ("EXAM SECTIONS", "TOTAL")):
            continue
        vals = defaultdict(int)
        for w in ws:
            if w in name_ws or not INT_RE.match(w["text"]):
                continue
            c = min(cols, key=lambda c: abs(c[0] - w["x1"]))
            if abs(c[0] - w["x1"]) > 2.5:
                checks.append((2024, name, "?", f"unassigned {w['text']}@{w['x1']:.0f}"))
                continue
            vals[(c[1], c[2])] = to_int(w["text"])
        for sec in COLS_2024:
            f, p = vals[(sec, "F")], vals[(sec, "P")]
            # orientation check: failing average must be < 75, passing average >= 75
            if f and not vals[(sec, "sumF")] / f < 75:
                checks.append((2024, name, sec, "fail avg >= 75"))
            if p and not vals[(sec, "sumP")] / p >= 75:
                checks.append((2024, name, sec, "pass avg < 75"))
            emit(2024, src, name, sec, f, p, vals[(sec, "T")])


FILES_IL = {
    "School-exam-stats-2012.pdf": (2012, "pdf"),
    "School-exam-stats-2013.pdf": (2013, "pdf2013"),
    "ILL_PASS_RATE_2014-2-1(Table_1).csv": (2014, "csv2014"),
    "2015-Illinois-School-Pass-Rates.pdf": (2015, "pdf"),
    "IL_PASS_RATE_2016_F(Illinois Stats 2016) (1).csv": (2016, "csv"),
    "IL_PASS_RATE_2017_F.pdf": (2017, "pdf"),
    "IL_PASS_RATE_2018_F-2(Illinois Stats 2016).csv": (2018, "csv"),
    "IL_PASS_RATE_2019_F(Illinois Stats 2016).csv": (2019, "csv"),
    "IL_PASS_RATE_2020(Illinois Stats 2020).csv": (2020, "csv"),
    "2021-IL-Pass-Rate.pdf": (2021, "pdf"),
    "IL_PASS_RATE_2022(Illinois Stats 2022).csv": (2022, "csv"),
    "IL_PASS_RATE_2023(Illinois Stats 2023).csv": (2023, "csv"),
    "IL_PASS_RATE_2024.pdf": (2024, "pdf"),
    "IL_PASS_RATE_2025(Illinois Stats 2025).csv": (2025, "csv"),
}

FILES_OOS = {  # schools outside Illinois whose graduates sat in Illinois
    "2020-Select-Schools-Pass-Rate(Stats 2020).csv": (2020, "csv"),
    "IL_PASS_RATE_SELECT_SCHOOLS_2021.pdf": (2021, "pdf"),
    # header inside this file says 2021, but its numbers differ from the 2021 PDF; year taken from the file name
    "IL_PASS_RATE_SELECT_SCHOOLS_2022(Stats 2022).csv": (2022, "csv"),
    # file name says 2003; header and "(Stats 2023)" say 2023
    "IL_PASS_RATE_2003_SELECT_SCHOOLS(Stats 2023).csv": (2023, "csv"),
    "IL_STATS_2024_Select_Schools.pdf": (2024, "pdf_oos2024"),
    "IL_PASS_RATE_2025_Select_Schools( Select Schools Stats 2025).csv": (2025, "csv"),
}
WHICH = sys.argv[3] if len(sys.argv) > 3 else "il"
FILES = FILES_OOS if WHICH == "oos" else FILES_IL

for fn, (year, kind) in FILES.items():
    path = os.path.join(RAW, fn)
    if kind == "csv2014":
        parse_csv_2014(path, fn)
    elif kind == "csv":
        parse_csv_std(path, fn, year)
    elif kind == "pdf2013":
        parse_pdf_2013(path, fn)
    elif kind == "pdf_oos2024":
        parse_pdf_std(path, fn, year, ["AUD", "FAR", "REG", "BAR", "ISC", "TCP", "ALL"])
    elif year == 2024:
        parse_pdf_2024(path, fn)
    else:
        parse_pdf_std(path, fn, year, SECTIONS_OLD)

with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
    w.writeheader()
    w.writerows(rows_out)
print(f"{len(rows_out)} rows")
print(f"{len(checks)} check issues")
for c in checks[:60]:
    print(c)
