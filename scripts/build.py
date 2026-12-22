"""Build UK long-term immigration, emigration and net migration by nationality from the Office for National
Statistics (ONS).

Current series: the newest "Long-term international migration, provisional" workbook, found on the ONS dataset page
(the file address changes with each release, in May and November). Writes
  data/net-migration.csv       table 1: all, British, EU+ and non-EU+, 12-month periods ending each quarter since June 2012
  data/by-reason.csv           tables 4a and 4b: reason for coming, EU+ visa holders and non-EU+ nationals
  data/top-nationalities.csv   tables 3a to 3f: the ten largest nationalities in each group
  data/uncertainty.csv         table 2: ONS's range around each estimate since June 2022
Older series: table 2.00, a finished file from November 2020, read from archive/ (checked by sha256). Writes
  data/legacy-1964-2019.csv    calendar years 1964 to 2019, survey-based, not comparable with the current series

Needs openpyxl and xlrd. Run: python3 scripts/build.py
"""
import csv
import datetime
import hashlib
import io
import re
import urllib.request
from pathlib import Path

import openpyxl
import xlrd

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://www.ons.gov.uk"
PAGE = (SITE + "/peoplepopulationandcommunity/populationandmigration/internationalmigration/datasets/"
        "longterminternationalimmigrationemigrationandnetmigrationflowsprovisional")
LEGACY = ROOT / "archive" / "2.00ltimcitizenship1964to2019.xls"
LEGACY_SHA256 = "d448e412ae598dfeaaa2337e5c4232322b116c9b4908d3d58a9124e294f86039"
UA = {"User-Agent": "DataHub (+https://datahub.io)"}
MONTHS = {"Mar": (3, 31), "Jun": (6, 30), "Sep": (9, 30), "Dec": (12, 31)}
FLOWS = {"Immigration": "immigration", "Emigration": "emigration", "Net migration": "net_migration"}
FLOW_ORDER = list(FLOWS)
STATUS = {"": "Unflagged", "P": "Provisional", "R": "Revised", "PR": "Provisional and revised"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def newest_workbook():
    """Links look like .../yearendingjune2026/<name>.xlsx. The page also has a /current/ link, which is often dead."""
    html = get(PAGE).decode("utf-8")
    found = []
    for link in set(re.findall(r'/file\?uri=[^"\s]+\.xlsx', html)):
        m = re.search(r"/yearending(march|june|september|december)(\d{4})/", link)
        if m:
            found.append((int(m[2]), ["march", "june", "september", "december"].index(m[1]), link))
    assert found, "no workbook links on the ONS page"
    url = SITE + max(found)[2]
    raw = get(url)
    assert raw[:2] == b"PK", f"not an xlsx file: {url}"
    return url, raw


def clean(text):
    """Header text without its [note 1] and [definition 2] markers, spacing or line breaks."""
    return " ".join(re.sub(r"\[[^\]]*\]", " ", str(text)).split())


def period(text):
    """'YE Jun 25 P R' to ('2025-06-30', 'Provisional and revised')."""
    m = re.fullmatch(r"YE (Mar|Jun|Sep|Dec) (\d\d)((?: [PR])*)", " ".join(str(text).split()))
    assert m, f"unexpected period {text!r}"
    month, day = MONTHS[m[1]]
    return f"20{m[2]}-{month:02d}-{day}", STATUS["".join(sorted(m[3].split()))]


def people(value):
    assert isinstance(value, (int, float)) and value % 1000 == 0, f"not a whole number of thousands: {value!r}"
    return int(value)


def table(book, sheet, header):
    rows = [r for r in book[sheet].iter_rows(values_only=True)]
    at = next(i for i, r in enumerate(rows) if clean(r[0]) == header[0])
    assert [clean(c) for c in rows[at] if c is not None] == header, f"sheet {sheet}: {rows[at]}"
    return [r[:len(header)] for r in rows[at + 1:] if r[0] is not None]


def pivot(records, keys):
    """One row per key with immigration, emigration and net migration side by side."""
    out = {}
    for rec, flow, value in records:
        row = out.setdefault(tuple(rec[k] for k in keys), dict(rec))
        assert FLOWS[flow] not in row, f"repeated {rec} {flow}"
        row[FLOWS[flow]] = value
    for k, row in out.items():
        assert all(c in row for c in FLOWS.values()), f"missing flow for {k}"
        gap = row["immigration"] - row["emigration"] - row["net_migration"]
        assert abs(gap) <= 1000, f"net migration does not follow from the flows: {row}"  # each is rounded separately
    return list(out.values())


def write(name, header, rows, key):
    keys = [tuple(r[k] for k in key) for r in rows]
    assert len(set(keys)) == len(keys), f"{name}: repeated keys"
    with open(ROOT / "data" / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def quarters(first, last):
    out, (y, m) = [], (int(first[:4]), int(first[5:7]))
    while f"{y}-{m:02d}" <= last[:7]:
        out.append(f"{y}-{m:02d}-{dict(MONTHS.values())[m]}")
        y, m = (y + 1, 3) if m == 12 else (y, m + 3)
    return out


def net_migration(book):
    names = ["All", "British", "EU+", "Non-EU+"]
    recs = []
    for r in table(book, "1", ["Flow", "Period", "All Nationalities", "British", "EU+", "Non-EU+"]):
        end, status = period(r[1])
        method = "June 2021 onwards" if end >= "2021-06-30" else "Before June 2021"
        for name, v in zip(names, r[2:]):
            recs.append(({"year_ending": end, "nationality": name, "status": status, "method": method}, r[0], people(v)))
    rows = pivot(recs, ["year_ending", "nationality"])
    rows.sort(key=lambda r: (r["year_ending"], names.index(r["nationality"])))
    ends = sorted({r["year_ending"] for r in rows})
    assert ends[0] == "2012-06-30" and ends == quarters(ends[0], ends[-1]) and len(ends) >= 57, "gap in the periods"
    assert len(rows) == 4 * len(ends)
    for i in range(0, len(rows), 4):
        for c in FLOWS.values():
            assert abs(rows[i][c] - sum(r[c] for r in rows[i + 1:i + 4])) <= 2000, f"parts do not add up: {rows[i]}"
    write("net-migration", ["year_ending", "nationality", *FLOWS.values(), "status", "method"], rows, ["year_ending", "nationality"])
    return {(r["year_ending"], r["nationality"]): r for r in rows}


REASONS = {
    "All reasons": ("All", "All"), "All Work Related": ("Work", "All"), "Work: Main applicant": ("Work", "Main applicants"),
    "Work: Dependant": ("Work", "Dependants"), "All Study Related": ("Study", "All"),
    "Study: Main applicant": ("Study", "Main applicants"), "Study: Dependant": ("Study", "Dependants"),
    "Family": ("Family", "All"), "All Humanitarian": ("Humanitarian", "All"),
    "Humanitarian: BNO": ("Humanitarian", "Hong Kong BN(O)"), "Humanitarian: Resettlement": ("Humanitarian", "Resettlement"),
    "Humanitarian: Ukraine": ("Humanitarian", "Ukraine"), "Asylum": ("Asylum", "All"), "Other": ("Other", "All")}


def by_reason(book, main):
    cols = list(REASONS)
    recs = []
    for sheet, group, heads in [("4a", "EU+ visa holders", cols[:8] + ["Other", "Asylum"]), ("4b", "Non-EU+", cols)]:
        for r in table(book, sheet, ["Flow", "Period", *heads]):
            end, status = period(r[1])
            for head, v in zip(heads, r[2:]):
                reason, detail = REASONS[head]
                recs.append(({"year_ending": end, "nationality_group": group, "reason": reason, "detail": detail,
                              "status": status}, r[0], people(v)))
    key = ["year_ending", "nationality_group", "reason", "detail"]
    rows = pivot(recs, key)
    order = list(REASONS.values())
    rows.sort(key=lambda r: (r["nationality_group"], r["year_ending"], order.index((r["reason"], r["detail"]))))
    at = {tuple(r[k] for k in key): r for r in rows}
    for (end, group, reason, detail), row in at.items():
        for c in FLOWS.values():
            if (reason, detail) == ("All", "All"):
                parts = [r[c] for k, r in at.items() if k[:2] == (end, group) and k[2] != "All" and k[3] == "All"]
                assert abs(row[c] - sum(parts)) <= 4000, f"reasons do not add up: {row}"
                if group == "Non-EU+":
                    assert row[c] == main[(end, group)][c], f"table 4b differs from table 1: {row}"
    assert min(k[0] for k in at if k[1] == "Non-EU+") == "2019-06-30"
    write("by-reason", ["year_ending", "nationality_group", "reason", "detail", *FLOWS.values(), "status"], rows, key)


def top_nationalities(book):
    rows = []
    for sheet, group, flow in [("3a", "EU+ visa holders", "Immigration"), ("3b", "EU+ visa holders", "Emigration"),
                               ("3c", "EU settled status", "Immigration"), ("3d", "EU settled status", "Emigration"),
                               ("3e", "Non-EU+", "Immigration"), ("3f", "Non-EU+", "Emigration")]:
        settled = group == "EU settled status"
        head = ["Estimate"] if settled else ["All reasons", "Work - related", "Study - related", "Other"]
        body = table(book, sheet, ["Nationality", "Flow", "Period", *head])
        assert len({clean(r[0]) for r in body}) == 10, f"sheet {sheet}: not ten nationalities"
        for r in body:
            assert r[1].strip() == flow, r
            end, status = period(r[2])
            for reason, v in zip(["All", "Work", "Study", "Other"], r[3:]):
                rows.append({"year_ending": end, "nationality_group": group, "nationality": clean(r[0]), "flow": flow,
                             "reason": reason, "people": people(v), "status": status})
            if not settled:
                assert abs(r[3] - sum(r[4:7])) <= 2000, r
    write("top-nationalities", ["year_ending", "nationality_group", "nationality", "flow", "reason", "people", "status"],
          rows, ["year_ending", "nationality_group", "nationality", "flow", "reason"])


def uncertainty(book, main):
    heads = {"All": ["All Nationalities", "All Lower bound", "All Upper bound"]}
    heads.update({n: [n, f"{n} Lower bound", f"{n} Upper bound"] for n in ["British", "EU+", "Non-EU+"]})
    rows = []
    for r in table(book, "2", ["Flow", "Period", *sum(heads.values(), [])]):
        end, _ = period(r[1])
        for i, name in enumerate(heads):
            est, low, high = map(people, r[2 + 3 * i:5 + 3 * i])
            assert low <= est <= high and est == main[(end, name)][FLOWS[r[0]]], (r, name)
            rows.append({"year_ending": end, "nationality": name, "flow": r[0], "estimate": est, "lower": low, "upper": high})
    rows.sort(key=lambda r: (r["year_ending"], list(heads).index(r["nationality"]), FLOW_ORDER.index(r["flow"])))
    write("uncertainty", ["year_ending", "nationality", "flow", "estimate", "lower", "upper"], rows, ["year_ending", "nationality", "flow"])


def legacy():
    raw = LEGACY.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == LEGACY_SHA256, "archived legacy file changed"
    s = xlrd.open_workbook(file_contents=raw).sheet_by_name("Table 2.00")
    names = ["All", "British", "Non-British", "EU", "EU15", "EU8", "EU2", "Non-EU"]
    groups = ["All Citizenships", "British Citizenship", "Non-British Citizenship", "EU Citizenship2", "EU15 Citizenship",
              "EU8 Citizenship", "EU2 Citizenship", "Non-EU Citizenship3"]
    assert [v for v in s.row_values(10)[1:25] if v] == groups and s.row_values(12)[1:25] == ["Immigration", "Emigration", "Balance"] * 8
    assert s.cell_value(9, 25) == "thousands" and s.row_values(12)[25].startswith("Original Balance")
    rows = []
    for i in range(14, 70):
        r = s.row_values(i)
        year = int(float(r[0]))
        assert year == 1964 + i - 14
        for g, name in enumerate(names):
            cells = r[1 + 3 * g:4 + 3 * g]
            if all(c in (":", "z") for c in cells):  # not available / group did not exist yet
                continue
            assert all(isinstance(c, float) and c == int(c) for c in cells), (year, name, cells)
            inflow, outflow, net = int(cells[0]), -int(cells[1]), int(cells[2])
            assert inflow >= 0 and outflow >= 0
            first = ""
            if name == "All" and 2001 <= year <= 2011:  # net migration revised after the 2011 Census, flows were not
                first = int(r[25])
                assert abs(inflow - outflow - first) <= 1
            else:
                assert abs(inflow - outflow - net) <= 1, (year, name, cells)
            rows.append({"year": year, "citizenship": name, "immigration": inflow * 1000, "emigration": outflow * 1000,
                         "net_migration": net * 1000, "net_migration_before_revision": "" if first == "" else first * 1000})
    assert (rows[0]["year"], rows[-1]["year"]) == (1964, 2019)
    write("legacy-1964-2019", ["year", "citizenship", *FLOWS.values(), "net_migration_before_revision"], rows, ["year", "citizenship"])


def main():
    url, raw = newest_workbook()
    print(url, hashlib.sha256(raw).hexdigest(), sep="\n")
    book = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
    (ROOT / "data").mkdir(exist_ok=True)
    rows = net_migration(book)
    assert max(e for e, _ in rows) <= datetime.date.today().isoformat()
    by_reason(book, rows)
    top_nationalities(book)
    uncertainty(book, rows)
    legacy()


if __name__ == "__main__":
    main()
