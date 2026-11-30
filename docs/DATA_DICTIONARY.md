# Data Dictionary

The clean tables live in `data/processed/`.

## The chokepoint tables

Built by `notebooks/get_data.ipynb` from IMF PortWatch (daily tankers at 28 chokepoints, `data/raw/portwatch_chokepoints_daily.csv`) and FRED (daily Brent `DCOILBRENTEU` and WTI `DCOILWTICO`).

| File | One row per | Size |
|---|---|---|
| **`chokepoints_long.csv`** (the master dataset) | chokepoint × week | 9,620 rows × 17 columns, Oct 2019 to Nov 2026 |
| `chokepoints_weekly.csv` | week (Friday) | 369 rows: the same data with one column per chokepoint, for the models |
| `chokepoint_info.csv` | chokepoint (28) | typed in by the team |
| `chokepoint_locations.csv` | chokepoint (28) | saved by `build_chokepoint_locations.py` |

### `chokepoints_long.csv`

| Column | Type | Meaning |
|---|---|---|
| `week` | date | The Friday that ends the week |
| `chokepoint` | categorical | One of the 26 chokepoints we keep |
| `tankers` | numeric | Tankers that passed that week |
| `normal_tankers` | numeric | That chokepoint's average weekly tankers over the previous 52 weeks |
| `deviation_pct` | numeric | `tankers` compared with `normal_tankers`, in %. 0 is normal, −50 is half the usual traffic. This week's value, not lagged |
| `region` | categorical | Middle East, Europe, East Asia, Southeast Asia & Oceania, Americas, Africa |
| `passage_type` | categorical | Strait, Canal, Cape or Passage |
| `eia_oil_chokepoint` | categorical | Yes if the EIA lists it as a main oil chokepoint |
| `china_oil_route` | categorical | Yes if it is on China's main oil import routes (our judgment) |
| `brent`, `wti` | numeric | Weekly average of the daily spot price, USD a barrel |
| `brent_wti_gap` | numeric | Weekly average of daily Brent − WTI, USD a barrel |
| `gap_is_wide` | 0/1 | 1 if the gap is above \$5.68, the 75th percentile of 2019–2025 |
| `gap_level` | categorical | Wide or Normal (the same flag in words) |
| `traffic_status` | categorical | Severe slowdown (below −50%), Slowdown (−50 to −15%), Normal (±15%), Busier (above +15%) |
| `season` | categorical | Winter, Spring, Summer, Fall |
| `year` | numeric | Calendar year of the week |

### `chokepoints_weekly.csv`

`week`, `brent`, `wti`, `brent_wti_gap`, `gap_is_wide` as above, then one column per chokepoint holding **last week's** `deviation_pct`. Lagging by one week means a model only uses traffic that was already known.

### `chokepoint_info.csv` and `chokepoint_locations.csv`

`chokepoint_info.csv`: `chokepoint`, `region`, `passage_type`, `eia_oil_chokepoint`, `china_oil_route` for all 28 PortWatch chokepoints. `chokepoint_locations.csv`: `chokepoint`, `lat`, `lon` from IMF PortWatch's chokepoint database, used by the dashboard's map.

### Cleaning

- **Negative price:** dropped the −\$36.98 WTI day (2020-04-20).
- **Tiny chokepoints:** dropped Bering and Magellan (median under 10 tankers a week).
- **Unfinished week:** dropped the last partial week.
- **No baseline:** the first 52 weeks have no "normal" yet, so they are dropped.

## Citations

- IMF PortWatch, portwatch.imf.org (vessel transits from AIS ship-tracking data).
- U.S. Energy Information Administration (EIA), Brent and WTI spot prices, downloaded from the Federal Reserve Bank of St. Louis, FRED (series `DCOILBRENTEU`, `DCOILWTICO`).
- Natural Earth, 1:110m land (public domain), for the dashboard's map outline.

## Known limitations

- **Coverage:** IMF PortWatch starts in 2019, and the first 52 weeks are used to define "normal", so the tables start in October 2019.
- **Revisions:** FRED and EIA prices are downloaded in their latest form, not as first published. Revisions to spot prices are usually small.
