# Data Dictionary

All processed datasets live in `data/processed/` and are rebuilt from public sources by two scripts run from the repo root:

| Script | Writes | Rows | Period |
|---|---|---|---|
| `build_dataset.py` | `oil_dataset_weekly.csv` | 405 weeks (Fridays) | 2019-01-25 to 2026-10-23 |
| `build_extended_data.py` | `oil_daily.csv` | 4,801 trading days | 2007-05-10 to 2026-09-28 |
| `build_extended_data.py` | `oil_monthly.csv` | 319 months (month-end) | 2000-01-31 to 2026-09-30 |
| `build_extended_data.py` | `steo_monthly.csv` | 201 months (month-end) | 2010-02-28 to 2026-10-31 |
| `build_extended_data.py` | `hormuz_daily.csv` | 2,542 calendar days | 2019-11-10 to 2026-10-25 |

Every file has a `date` index column and **no missing values**. Rows with any gap are dropped rather than filled with invented values. Each source is also saved as downloaded in `data/raw/`.

Rebuilding downloads the latest data, so row counts and model results can shift slightly from the committed files.

---

## Sources

| Source | Series | Frequency | Raw file | Used in |
|---|---|---|---|---|
| FRED (EIA data) | `DCOILWTICO` WTI Cushing spot, USD/bbl | Daily | `fred_DCOILWTICO.csv` | weekly, daily, monthly |
| FRED (EIA data) | `DCOILBRENTEU` Europe Brent spot, USD/bbl | Daily | `fred_DCOILBRENTEU.csv` | weekly, daily, monthly |
| FRED (CBOE) | `OVXCLS` CBOE Crude Oil ETF Volatility Index | Daily | `fred_OVXCLS.csv` | daily |
| FRED (Federal Reserve) | `DTWEXBGS` Nominal Broad US Dollar Index (Jan 2006 = 100) | Daily | `fred_DTWEXBGS.csv` | weekly, daily |
| FRED (Federal Reserve) | `DEXUSEU` US dollars per euro | Daily | `fred_DEXUSEU.csv` | monthly |
| FRED (BLS) | `CPIAUCSL` CPI, all urban consumers, SA (1982–84 = 100) | Monthly | `fred_CPIAUCSL.csv` | weekly, monthly |
| FRED (Federal Reserve) | `FEDFUNDS` effective federal funds rate, % | Monthly | `fred_FEDFUNDS.csv` | weekly, monthly |
| FRED (Federal Reserve) | `INDPRO` industrial production index (2017 = 100) | Monthly | `fred_INDPRO.csv` | weekly, monthly |
| FRED (BLS) | `UNRATE` unemployment rate, % | Monthly | `fred_UNRATE.csv` | weekly, monthly |
| FRED (BLS) | `CPIENGSL` CPI energy, SA (1982–84 = 100) | Monthly | `fred_CPIENGSL.csv` | monthly |
| FRED (BLS) | `CUSR0000SETB01` CPI gasoline (all types), SA | Monthly | `fred_CUSR0000SETB01.csv` | monthly |
| FRED (BEA) | `GDP` nominal GDP, billions USD, SAAR | Quarterly | `fred_GDP.csv` | weekly, monthly |
| EIA | `WCESTUS1` US commercial crude stocks excl. SPR, thousand bbl | Weekly | `eia_WCESTUS1.csv` | weekly, monthly |
| EIA | `WCRFPUS2` US crude field production, thousand bbl/day | Weekly | `eia_WCRFPUS2.csv` | weekly, monthly |
| EIA | `WGTSTUS1` US total gasoline stocks, thousand bbl | Weekly | `eia_WGTSTUS1.csv` | monthly |
| EIA | `WCSSTUS1` Strategic Petroleum Reserve stocks, thousand bbl | Weekly | `eia_WCSSTUS1.csv` | monthly |
| EIA | `WPULEUS3` refinery utilization, % of operable capacity | Weekly | `eia_WPULEUS3.csv` | monthly |
| IMF PortWatch | Daily Strait of Hormuz transits (vessel counts and capacity) | Daily | `portwatch_hormuz_daily.csv` | weekly, hormuz |
| Caldara & Iacoviello | Geopolitical Risk Index: daily `GPRD`, monthly `GPR` | Daily, monthly | `gpr_daily.csv`, `gpr_monthly.csv` | daily, monthly |
| Our World in Data | World oil production and consumption, TWh | Annual | `owid_world_oil.csv` | weekly |
| World Bank | Pink Sheet monthly prices: Dubai, Brent and WTI crude ($/bbl), US and Europe natural gas ($/mmbtu) | Monthly | `worldbank_pinksheet_monthly.csv` | monthly |
| EIA STEO | Short-Term Energy Outlook archives (one release per month since Jan 2010): WTI forecast `WTIPUUS` and OECD commercial inventories `PASC_OECD_T3` | Monthly | `steo_vintages.csv` | steo |

EIA weekly series come from EIA's history files (`eia.gov/dnav/pet/hist_xls/<ID>w.xls`), because FRED's CSV endpoint doesn't serve them. IMF PortWatch is read from its public ArcGIS API (`Daily_Chokepoints_Data`). The World Bank file link changes every month, so the script reads it from worldbank.org/en/research/commodity-markets. STEO releases come from `eia.gov/outlooks/steo/archives/<mon><yy>_base.xlsx` (or `.xls`). `steo_vintages.csv` caches the extracted values, so later runs only download new releases.

### Listed in the README but not included

| Source | Why |
|---|---|
| hormuz.now `/api/daily.csv` | Only about 2 weeks of history (from 2026-10-19). IMF PortWatch, its long-run source, covers 2019 onward instead. |
| OECD inventories (direct) | No simple free download. EIA's STEO estimates of OECD commercial inventories are used instead (`steo_monthly.csv`). |
| EIA crude futures (contracts 1–4) | EIA stopped publishing them in April 2024. |

### Citations

- U.S. Energy Information Administration (EIA), petroleum supply and spot price data.
- Federal Reserve Bank of St. Louis, FRED. Each series' original provider is listed above. Some FRED series (e.g. OVX, © CBOE) carry copyright notes; check the series page before redistributing.
- IMF PortWatch, portwatch.imf.org (vessel transits from AIS data).
- Caldara, D. and Iacoviello, M. (2022). "Measuring Geopolitical Risk." *American Economic Review*, 112(4), 1194–1225. Data: matteoiacoviello.com/gpr.htm.
- Our World in Data, energy dataset (CC BY 4.0).
- World Bank, Commodity Price Data ("Pink Sheet"), worldbank.org/en/research/commodity-markets (CC BY 4.0).
- U.S. EIA, Short-Term Energy Outlook, archived monthly releases, eia.gov/outlooks/steo/outlook.php.

---

## How look-ahead is avoided

A predictor must only use information that was available on the row's date.

- **Monthly and quarterly macro data** (CPI, industrial production, unemployment, fed funds, GDP) are stamped at the *end* of their period, never the start.
  - **Weekly file:** carried forward from that point.
  - **Monthly file:** also shifted back one more month, because these series are published 2–6 weeks after the period ends.
- **Annual OWID values** apply from January 1 of the *following* year.
- **Seasonal deviations** compare with the same calendar month in the *previous* 5 years only.
- **Targets** are always future values (`shift(-k)`). When a target spans several periods (4-week or 21-day volatility), the modeling notebook drops training rows whose target window reaches into the test period.
- **Known simplification:** exact release dates aren't modeled.
  - **Weekly file:** CPI for October becomes available from the first Friday in November, about two weeks before its mid-November release, so macro features there are slightly optimistic.
  - **Monthly file:** CPI for October is used from the end of November, after it's released.

---

## `oil_dataset_weekly.csv`

One row per week, dated Friday. Daily series take the week's last available value. Hormuz series are averaged per day, so partial weeks stay comparable. Lags, moving averages and changes are computed on the full history from 2000, so 2019 rows are complete.

| Column | Units | Definition |
|---|---|---|
| `wti` | USD/bbl | WTI spot, last trading day of the week |
| `brent` | USD/bbl | Brent spot, last trading day of the week |
| `usd_index` | index | Nominal broad dollar index, last value of the week |
| `cpi` | index | CPI (latest completed month, carried forward) |
| `fed_funds` | % | Effective fed funds rate (latest completed month) |
| `indpro` | index | Industrial production (latest completed month) |
| `unrate` | % | Unemployment rate (latest completed month) |
| `gdp` | billions USD, SAAR | Nominal GDP (latest completed quarter) |
| `crude_stocks` | thousand bbl | Commercial crude stocks excl. SPR, week ending Friday |
| `crude_production` | thousand bbl/day | US crude field production |
| `hormuz_transits` | vessels/day | Average daily transits through the Strait of Hormuz, all vessel types |
| `hormuz_tankers` | vessels/day | Average daily tanker transits |
| `hormuz_tanker_capacity` | PortWatch capacity units/day | Average daily tanker carrying capacity in transit |
| `hormuz_capacity` | PortWatch capacity units/day | Average daily carrying capacity in transit, all vessel types |
| `world_oil_production_twh` | TWh | World oil production, previous calendar year |
| `world_oil_consumption_twh` | TWh | World oil consumption, previous calendar year |
| `wti_lag1` | USD/bbl | Last week's WTI |
| `wti_pct_chg` | fraction | WTI % change vs last week (0.05 = +5%) |
| `wti_ma4` | USD/bbl | 4-week moving average of WTI |
| `brent_lag1`, `brent_pct_chg`, `brent_ma4` | as above | Same for Brent |
| `brent_wti_spread` | USD/bbl | `brent − wti`. Exactly collinear with the two prices, so the notebook excludes it from OLS. |
| `stocks_chg` | thousand bbl | Weekly change in crude stocks |
| `stocks_pct_chg` | fraction | Weekly % change in crude stocks |
| `production_chg` | thousand bbl/day | Weekly change in crude production |
| `cpi_yoy` | fraction | CPI change over 52 weeks |
| `usd_pct_chg` | fraction | Weekly % change in the dollar index |
| `hormuz_transits_ma4` | vessels/day | 4-week moving average of `hormuz_transits` |
| `wti_vol4` | fraction | Standard deviation of `wti_pct_chg` over the last 4 weeks |
| **`target_wti_next`** | USD/bbl | **Target:** next week's WTI |
| **`target_wti_ret_next`** | fraction | **Target:** next week's % change, `wti(t+1) / wti(t) − 1` |
| **`target_wti_up_next`** | 0/1 | **Target:** 1 if next week's WTI is higher |

---

## `oil_daily.csv`

One row per WTI trading day from 2007-05-10 (when OVX begins). Brent, the dollar index and GPR are carried forward at most 5 days to cover holidays.

WTI spot was −$36.98 on 2020-04-20 (FRED), which makes log returns undefined. The returns for 2020-04-20 and 2020-04-21 are blank, and the volatility windows skip them. Six trading days (2020-04-17 to 2020-04-24) are dropped: 04-17's next-day return falls on 04-20, and from 04-20 to 04-24 the 5-day volatility has fewer than 4 valid returns.

| Column | Units | Definition |
|---|---|---|
| `wti`, `brent` | USD/bbl | Spot prices |
| `ovx` | annualized % | CBOE crude oil volatility index: the 30-day volatility implied by oil ETF options, i.e. the market's own volatility forecast |
| `usd_index` | index | Nominal broad dollar index |
| `gpr` | index (1985–2019 avg = 100) | Daily Geopolitical Risk Index, based on newspaper coverage of geopolitical tensions |
| `gpr_ma7` | index | 7-day moving average of `gpr` |
| `wti_logret`, `brent_logret` | log return | `ln(price_t / price_{t−1})` |
| `usd_logret` | log return | Daily log change of the dollar index |
| `rv21_past` | annualized % | Realized volatility over the last 21 trading days: `std(wti_logret) × √252 × 100` (at least 15 valid days) |
| `rv5_past` | annualized % | Same over the last 5 trading days (at least 4 valid days) |
| **`target_rv21_next`** | annualized % | **Target:** realized volatility over the *next* 21 trading days, i.e. `rv21_past` measured 21 trading days later |
| **`target_wti_logret_next`** | log return | **Target:** next trading day's WTI log return |

The notebook also creates `abs_wti_logret = |wti_logret|` as a feature.

---

## `oil_monthly.csv`

One row per month, dated at month end, from January 2000. It uses **stationary** features only (returns, changes, YoY growth, seasonal deviations), because trending levels like CPI or GDP let models confuse a time trend with a signal. EIA weekly series use the last reading of the month. Macro series are lagged one month for release delays.

| Column | Units | Definition |
|---|---|---|
| `wti`, `brent` | USD/bbl | Monthly average spot price. Levels for reference; not used as predictors. |
| `wti_ret`, `brent_ret` | log return | Log change in the monthly average price |
| `brent_wti_spread` | USD/bbl | Monthly average Brent − WTI |
| `rv_month` | annualized % | Realized volatility of WTI daily log returns within the month |
| `refinery_util` | % | Refinery utilization, last week of the month |
| `crude_stocks_chg` | fraction | Month-over-month % change in commercial crude stocks |
| `crude_stocks_seasonal_dev` | fraction | `(stocks − average of the same month in the prior 5 years) / stocks`. Positive means stocks are unusually high. |
| `gasoline_stocks_seasonal_dev` | fraction | Same for gasoline stocks |
| `refinery_util_seasonal_dev` | percentage points | Utilization minus the average of the same month in the prior 5 years |
| `spr_chg` | fraction | Month-over-month % change in SPR stocks |
| `crude_production_yoy` | fraction | 12-month % change in crude production |
| `unrate` | % | Unemployment rate, previous month |
| `fed_funds` | % | Fed funds rate, previous month |
| `gdp_yoy` | fraction | Nominal GDP growth over 4 quarters, latest quarter known one month earlier |
| `cpi_yoy` | fraction | CPI inflation over 12 months, previous month |
| `indpro_yoy` | fraction | Industrial production growth over 12 months, previous month |
| `unrate_chg` | percentage points | Monthly change in `unrate` |
| `fed_funds_chg` | percentage points | Monthly change in `fed_funds` |
| `usd_per_eur_ret` | log return | Log change in the monthly average USD per EUR. Positive means the dollar weakened. |
| `cpi_energy_yoy` | fraction | Energy CPI inflation over 12 months, previous month |
| `cpi_gasoline_yoy` | fraction | Gasoline CPI inflation over 12 months, previous month |
| `dubai_brent_spread` | USD/bbl | World Bank monthly Dubai − Brent price (Middle East sour crude vs North Sea) |
| `natgas_us_ret` | log return | Monthly log change in US (Henry Hub) natural gas price |
| `natgas_eu_ret` | log return | Monthly log change in European natural gas price |
| `gpr` | index | Monthly Geopolitical Risk Index |
| `gpr_chg` | log change | Monthly log change in `gpr` |
| **`target_wti_ret_next`** | log return | **Target:** next month's `wti_ret` |
| **`target_wti_up_next`** | 0/1 | **Target:** 1 if next month's average WTI is higher |
| **`target_rv_next`** | annualized % | **Target:** next month's `rv_month` |

---

## `steo_monthly.csv`

One row per month, dated at the end of the month in which the STEO release came out (from February 2010). It starts later than `oil_monthly.csv` because the archives begin in 2010, so it's a separate file; join it on `date`. STEO is published in the first or second week of each month, so a row only contains information EIA had then.

| Column | Units | Definition |
|---|---|---|
| `steo_wti_forecast_next` | USD/bbl | EIA's forecast, in this month's release, of **next** month's average WTI price. Benchmark for `oil_monthly.csv`'s `target_wti_ret_next` via `log(steo_wti_forecast_next / wti)`. |
| `oecd_stocks_rt` | million bbl | EIA's estimate, in this month's release, of OECD commercial oil inventories for the **previous** month: a real-time value, not a later revision |
| `oecd_stocks_chg` | fraction | Month-over-month % change in `oecd_stocks_rt` |

---

## Chokepoint files (the get_data notebook)

Built by `notebooks/get_data.ipynb` from IMF PortWatch (daily ships at 28 chokepoints, `data/raw/portwatch_chokepoints_daily.csv`), FRED (daily Brent `DCOILBRENTEU` and WTI `DCOILWTICO`) and the World Bank Pink Sheet (monthly Brent, WTI and Dubai).

| File | One row per | Key columns |
|---|---|---|
| `chokepoint_locations.csv` | chokepoint (28) | `lat`, `lon` from IMF PortWatch's chokepoint database, saved by `build_chokepoint_locations.py`; used by the dashboard's map |
| `chokepoint_info.csv` | chokepoint (28) | `region`, `passage_type` (Strait, Canal, Cape, Passage), `eia_oil_chokepoint` (EIA's main oil chokepoints), `china_oil_route` (on China's oil import routes) |
| `chokepoints_weekly.csv` | week (Fri), Oct 2019 to Nov 2026 | `brent`, `wti` (weekly average of daily prices), `brent_wti_gap` (average daily Brent − WTI), `gap_is_wide` (1 if the gap is above \$5.68, the 2019–2025 75th percentile), and one column per chokepoint: **last week's** tanker transits vs that chokepoint's previous-52-week average, in % |
| `chokepoints_long.csv` | chokepoint × week | `tankers`, `normal_tankers`, `deviation_pct` (this week, not lagged), the info columns, `traffic_status` (Severe slowdown < −50%, Slowdown −50 to −15%, Normal ±15%, Busier > +15%), `season`, `gap_level`, prices |
| `chokepoints_monthly.csv` | month, Nov 2019 to Oct 2026 | `wb_brent`, `wb_wti`, `dubai` (World Bank monthly averages), `brent_dubai_gap_wb`, `wti_dubai_gap_wb`, `brent_wti_gap_monthly` (all World Bank), and monthly tanker traffic vs the previous-12-month average per chokepoint |

**Cleaning:**
- **Negative price:** dropped the −\$36.98 WTI day (2020-04-20).
- **Tiny chokepoints:** dropped Bering and Magellan (median under 10 tankers a week).
- **Unfinished periods:** dropped the last partial week and month.
- **No baseline:** the first 52 weeks have no "normal" yet, so they are dropped.

**Dubai caveat:** Dubai is only free as a monthly average (World Bank), and Oman prices are not freely available. We dropped the IMF's monthly prices (FRED `POIL*`): in 2026 they disagree with both the EIA and the World Bank (see `docs/DATA_SOURCES.md`).

## `hormuz_daily.csv`

Strait of Hormuz traffic relative to its own normal, one row per calendar day (IMF PortWatch). Each row is shifted 7 days later, because PortWatch publishes weekly. The first rows start in late 2019, after a year of history is available to define "normal".

| Column | Units | Definition |
|---|---|---|
| `hormuz_dev` | log ratio | `ln(1 + 7-day average transits) − ln(1 + average daily transits over the prior 365 days)`. 0 is normal; −0.69 is about half of normal. |
| `hormuz_tanker_dev` | log ratio | Same for tanker transits |
| `hormuz_chg28` | log change | Change in `ln(1 + 7-day average transits)` over 28 days |

---

## Known limitations

- **Hormuz coverage:** IMF PortWatch starts in 2019, which is why the weekly file starts there. The daily and monthly files leave Hormuz out so they can cover longer periods.
- **Model results:** in the earlier crude-price modeling notebook (not in this repo), price levels, returns and direction don't beat naive forecasts (EIA's STEO forecast edges out naive by about 8% with fair timing), while volatility does (strongest on the daily file with OVX).
- **Revisions:** FRED and EIA series are downloaded in their latest revised form, not as first published. Revisions are usually small for prices and stocks but can matter for GDP and industrial production.
