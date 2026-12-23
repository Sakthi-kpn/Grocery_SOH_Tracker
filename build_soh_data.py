"""
SOH Tracker - history builder
Reads the Excel / CSV files in the 'data' folder and writes one file per day into the
'history' folder (history/2026-12-19.json ...) plus history/index.json.
Keeps the latest 15 days. The dashboard lists these days in its Date dropdown;
today is always read live from the Google Sheet.

Works with both Excel layouts:
  - live sheet layout: outlet_id, outlet_name, dt, KSIN, KPN_title, L1_Category, h06..h21
  - old layout:        outlet_id, outlet_name, dt, hr, KSIN, KPN_title, L1_Category, SOH_COUNT

Run:  python build_soh_data.py      (or double-click Update_SOH_History.bat)
Needs: pip install openpyxl
"""
import csv
import glob
import json
import os
import re
import sys
import time
from datetime import date, datetime


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("SOH_ROOT", HERE)          # folder that holds data/ and history/
DATA_DIR = os.path.join(ROOT, "data")
HIST_DIR = os.path.join(ROOT, "history")
KEEP_DAYS = 15
HR_FROM, HR_TO = 6, 21
NH = HR_TO - HR_FROM + 1


def to_iso(v):
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    s = str(v or "").strip()
    if len(s) >= 10 and s[4] == "-":
        return s[:10]
    if "/" in s:  # m/d/yyyy
        m, d, y = s.split(" ")[0].split("/")
        return f"{y}-{int(m):02d}-{int(d):02d}"
    return s


def num(v):
    if v is None or str(v).strip() == "":
        return None
    try:
        q = float(v)
    except ValueError:
        return None
    return int(q) if q == int(q) else round(q, 3)


def clean_ksin(v):
    k = str(v).strip()
    return k[:-2] if k.endswith(".0") else k


class Day:
    def __init__(self):
        self.stores, self.skus, self.cells = {}, {}, {}
        self.rows = self.dups = 0

    def put(self, o, name, k, title, cat, hr, q):
        if o not in self.stores:
            self.stores[o] = str(name or o).replace("KPN Fresh ", "").strip()
        if k not in self.skus:
            self.skus[k] = (str(title or ""), str(cat or "Unmapped"))
        a = self.cells.setdefault((o, k), [None] * NH)
        i = hr - HR_FROM
        if a[i] is not None:
            self.dups += 1
            return
        a[i] = q
        self.rows += 1

    def to_json(self, d):
        st = list(self.stores)
        si = {o: i for i, o in enumerate(st)}
        sk = list(self.skus)
        ki = {k: i for i, k in enumerate(sk)}
        snap = {}
        cells = []
        for (o, k), a in self.cells.items():
            cells.append([si[o], ki[k]] + a)
            s = snap.setdefault(si[o], [0] * NH)
            for i, v in enumerate(a):
                if v is not None:
                    s[i] = 1
        return {
            "date": d, "hrFrom": HR_FROM, "hrTo": HR_TO,
            "stores": [[o, self.stores[o]] for o in st],
            "skus": [[k, self.skus[k][0], self.skus[k][1]] for k in sk],
            "snap": [[s] + v for s, v in snap.items()],
            "cells": cells,
        }


def sheets_of(path):
    if path.lower().endswith(".csv"):
        with open(path, newline="", encoding="utf-8-sig") as fh:
            yield os.path.basename(path), iter(list(csv.reader(fh)))
        return
    from openpyxl import load_workbook          # only needed for .xlsx files
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        yield ws.title, ws.iter_rows(values_only=True)
    wb.close()


def read_file(path, days):
    for title, it in sheets_of(path):
        head = next(it, None)
        if not head:
            continue
        h = [str(x).strip().lower() if x is not None else "" for x in head]
        if "outlet_id" not in h or "ksin" not in h:
            continue
        io, iname, idt, ik = h.index("outlet_id"), h.index("outlet_name"), h.index("dt"), h.index("ksin")
        it_, ic = h.index("kpn_title"), h.index("l1_category")
        wide = [(j, int(x[1:])) for j, x in enumerate(h) if re.fullmatch(r"h\d{1,2}", x)]
        n = 0
        for r in it:
            o = r[io]
            if not o:
                continue
            d = to_iso(r[idt])
            day = days.setdefault(d, Day())
            k = clean_ksin(r[ik])
            if wide:
                for j, hr in wide:
                    if HR_FROM <= hr <= HR_TO:
                        q = num(r[j] if j < len(r) else None)
                        if q is not None:
                            day.put(o, r[iname], k, r[it_], r[ic], hr, q)
            else:
                try:
                    hr = int(float(r[h.index("hr")]))
                except (TypeError, ValueError):
                    continue
                if HR_FROM <= hr <= HR_TO:
                    q = num(r[h.index("soh_count")])
                    day.put(o, r[iname], k, r[it_], r[ic], hr, 0 if q is None else q)
            n += 1
        print(f"  {title}: {n:,} rows")


def main():
    files = [f for f in glob.glob(os.path.join(DATA_DIR, "*.xlsx")) + glob.glob(os.path.join(DATA_DIR, "*.csv"))
             if not os.path.basename(f).startswith("~$")]
    if not files:
        sys.exit(f"No .xlsx / .csv files found in {DATA_DIR}")
    os.makedirs(HIST_DIR, exist_ok=True)
    t0 = time.time()

    existing = {os.path.basename(f)[:-5] for f in glob.glob(os.path.join(HIST_DIR, "????-??-??.json"))}
    # daily files SOH_YYYY-MM-DD.csv: only the latest KEEP_DAYS, and only if new / changed
    dated = {}
    for f in files:
        m = re.fullmatch(r"SOH_(\d{4}-\d{2}-\d{2})\.csv", os.path.basename(f))
        if m:
            dated[f] = m.group(1)
    window = set(sorted(set(dated.values()), reverse=True)[:KEEP_DAYS])
    todo = []
    for f in files:
        d = dated.get(f)
        if d is not None:
            if d not in window:
                continue
            j = os.path.join(HIST_DIR, f"{d}.json")
            if os.path.exists(j) and os.path.getmtime(j) >= os.path.getmtime(f):
                continue
        todo.append(f)
    days = {}
    for f in sorted(todo, key=os.path.getmtime):
        print("Reading", os.path.basename(f), "...")
        read_file(f, days)

    for d, day in sorted(days.items()):
        out = os.path.join(HIST_DIR, f"{d}.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(day.to_json(d), fh, separators=(",", ":"), ensure_ascii=False)
        print(f"  {d}: {day.rows:,} SKU-hours, {len(day.stores)} stores -> history/{d}.json "
              f"({os.path.getsize(out) / 1e6:.1f} MB)" + (f", {day.dups:,} duplicates ignored" if day.dups else ""))
        existing.add(d)

    keep = sorted(existing, reverse=True)[:KEEP_DAYS]
    for d in existing - set(keep):
        os.remove(os.path.join(HIST_DIR, f"{d}.json"))
        print("  removed old day", d)
    with open(os.path.join(HIST_DIR, "index.json"), "w", encoding="utf-8") as fh:
        json.dump({"dates": keep}, fh)          # same output on laptop and GitHub -> no pull conflicts

    print(f"\nHistory now has {len(keep)} day(s): {', '.join(sorted(keep))}")
    print(f"Done in {time.time() - t0:.0f}s.")


if __name__ == "__main__":
    main()
