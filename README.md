# Grocery SOH Tracker

KPN Fresh Chennai – SKU stock on hand, hour by hour, for 36 stores.

**Link:** https://sakthi-kpn.github.io/Grocery_SOH_Tracker/

- **Today (live):** read from *Extract 1* of the SOH Tracker Google Sheet (Connected Sheet, refreshed hourly). The page re-reads it every 15 minutes.
- **Last 15 days:** `history/` – one file per day, built from `data/`.
- **All days (archive):** `data/SOH_YYYY-MM-DD.csv` – one CSV per day, never deleted.
- **Daily job:** `.github/workflows/save-d1.yml` runs at 11:00 AM IST, downloads *Extract 2* (yesterday), saves it to `data/` and rebuilds `history/`. Use *Actions → Save D-1 SOH data → Run workflow* to run it by hand.
