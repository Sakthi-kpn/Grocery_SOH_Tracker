"""
SOH Tracker - save yesterday's (D-1) data
Runs daily at 11:00 AM (GitHub Actions in the repo, or Windows Task Scheduler on the laptop).
1. Downloads Extract 2 (yesterday's data) of the SOH Tracker sheet -> data/SOH_YYYY-MM-DD.csv
   (every day is kept in data/ - nothing is deleted there)
2. Rebuilds history/ (last 15 days) for the dashboard via build_soh_data.py
A log is written to save_soh_day.log.
"""
import csv
import os
import sys
import time
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("SOH_ROOT", HERE)
SHEET_ID = "1Zh3r3j6lxF-8cApubMh0fcrwCxtQJ3PNnnHblq3pDbw"
GID = "1778179087"                     # Extract 2 = yesterday (D-1)
DATA_DIR = os.path.join(ROOT, "data")
# GitHub keeps save_soh_day.log in the repo; the laptop writes its own (not uploaded) log
LOG = os.path.join(ROOT, "save_soh_day.log" if os.environ.get("GITHUB_ACTIONS") else "save_soh_day_local.log")


def log(msg):
    line = f"{datetime.now():%d-%b-%Y %H:%M:%S}  {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def download():
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}&t={int(time.time())}"
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                txt = r.read().decode("utf-8-sig")
            if txt.lstrip().lower().startswith(("<!doctype", "<html")):
                raise RuntimeError("got a web page, not CSV (is the sheet still shared 'Anyone with the link'?)")
            return txt
        except Exception as e:                      # noqa: BLE001
            log(f"download attempt {attempt} failed: {e}")
            time.sleep(20)
    raise SystemExit("Could not download the sheet")


def to_date(v):
    v = v.strip().split(" ")[0]
    return datetime.strptime(v, "%m/%d/%Y").date() if "/" in v else datetime.strptime(v[:10], "%Y-%m-%d").date()


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    txt = download()
    rows = list(csv.reader(txt.splitlines()))
    if len(rows) < 2:
        raise SystemExit(log("Extract 2 is empty - nothing saved") or 1)
    di = [h.strip().lower() for h in rows[0]].index("dt")
    d = to_date(rows[1][di])
    out = os.path.join(DATA_DIR, f"SOH_{d:%Y-%m-%d}.csv")
    with open(out, "w", encoding="utf-8", newline="") as fh:
        fh.write(txt)
    log(f"saved data/{os.path.basename(out)}: {len(rows) - 1:,} rows")

    sys.path.insert(0, HERE)
    import build_soh_data
    build_soh_data.main()
    log("history updated")


if __name__ == "__main__":
    main()
