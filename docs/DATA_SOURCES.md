# Data sources and audit

Audited Nov 18, 2026, against the files in `data/` and a fresh download of the World Bank Pink Sheet (updated Nov 3, 2026). Column-by-column definitions are in [DATA_DICTIONARY.md](DATA_DICTIONARY.md); this page says where each number comes from, how it flows into the models and the app, and what the checks found.

## Sources of truth

| What | Source of truth | Series / endpoint | Frequency | In the repo | Used for |
|---|---|---|---|---|---|
| Tanker traffic at 28 chokepoints | IMF PortWatch | ArcGIS `Daily_Chokepoints_Data` (`n_tanker`, `n_total`, capacity) | Daily | `data/raw/portwatch_chokepoints_daily.csv`, Jan 1, 2019 – Nov 8, 2026 | Every model's inputs; the map's circles |
| Chokepoint locations | IMF PortWatch | ArcGIS `PortWatch_chokepoints_database` | Static | `data/processed/chokepoint_locations.csv` (`build_chokepoint_locations.py`) | The map |
| Brent and WTI, daily | EIA spot prices, via FRED | `DCOILBRENTEU`, `DCOILWTICO` | Daily | `data/raw/fred_DCOILBRENTEU.csv`, `fred_DCOILWTICO.csv`, through Nov 3, 2026 | The weekly Brent − WTI gap (the main model) |
| Brent, WTI and Dubai, monthly | World Bank Pink Sheet | `CMO-Historical-Data-Monthly.xlsx`, "Crude oil, Brent / WTI / Dubai" | Monthly | `data/raw/worldbank_pinksheet_monthly.csv` (`wb_brent`, `wb_wti`, `dubai`), through Oct 2026 | Every monthly gap: Brent − Dubai, WTI − Dubai, monthly Brent − WTI; the Dubai price on the map |
| Region, passage type, oil-chokepoint flag, China-route flag | The team (typed in the get_data notebook, cell 4) | EIA's list of world oil transit chokepoints for the oil flag; our own judgment for China's routes | Static | `data/processed/chokepoint_info.csv` | Groupings in the exploratory_analysis and modeling notebooks; the Dubai models use the 8 China routes |
| World outline | Natural Earth 1:110m land (public domain) | `ne_110m_land.geojson` | Static | `app/assets/world-land.svg` (`build_world_map.py`) | The map's background |

**Dropped:** the IMF's monthly Brent, WTI and Dubai (FRED `POILBREUSDM`, `POILWTIUSDM`, `POILDUBUSDM`). In 2026 they disagree with both the EIA and the World Bank (audit below), so nothing uses them and their raw files were removed.

Other files in `data/raw/` (EIA stocks, GPR, OWID, STEO, the other FRED macro series) belong to the earlier crude-price work built by `build_dataset.py` and `build_extended_data.py`. Nothing in the three notebooks or the dashboard reads them.

## How the data flows

1. **The get_data notebook** downloads PortWatch and FRED only if their raw files are missing (so every run gives the same results), and reads the saved World Bank file. It sums tankers by week (Friday) and month, compares each with that chokepoint's previous 52 weeks (or 12 months), drops Bering and Magellan (under 10 tankers a week), drops unfinished weeks and months, and **lags the weekly traffic by one week**. It writes `chokepoints_weekly.csv` (369 weeks, Oct 18, 2019 – Nov 6, 2026), `chokepoints_monthly.csv` (84 months, Nov 2019 – Oct 2026), `chokepoints_long.csv` and `chokepoint_info.csv`.
2. **The exploratory_analysis notebook** explores those files. It writes no data.
3. **The modeling notebook** fits every model and writes `results/experiments_07.csv`.
4. **The dashboard** (`app/model.py`) reads the processed files, refits the modeling notebook's models and shows `experiments_07.csv` in its model tables.

## Audit results

This audit is why the IMF series were dropped.


| Check | Result | Verdict |
|---|---|---|
| Saved World Bank file vs the fresh Pink Sheet | 85 months, Brent and Dubai identical (largest difference $0.00) | Up to date (the Pink Sheet is updated monthly; this one on Nov 3) |
| PortWatch completeness | 80,332 rows, 28 chokepoints, every day from Jan 1, 2019 to Nov 8, 2026, no missing days, no duplicates | Clean |
| Processed tables | Weekly: 369 rows, no blanks. Monthly: 84 rows | Clean |
| Brent: World Bank vs EIA daily (monthly average) | Mean difference $0.51 in 2019–2025, $0.87 in 2026; correlation 0.999 | Agree |
| WTI: World Bank vs EIA daily (monthly average) | $0.32 in 2019–2025, $1.52 in 2026; correlation 0.999 | Agree |
| Brent: World Bank vs IMF | $0.83 in 2019–2025, but **$5.37 in 2026**; worst Apr 2026, IMF $17.59 lower | IMF is the outlier |
| Dubai: World Bank vs IMF | $0.97 in 2019–2025, but **$9.28 in 2026**; worst Mar 2026, IMF $34.81 higher | IMF is the outlier |

**What the IMF disagreement does to the gaps** (average, $ a barrel):

| Gap | Source | Oct 2019–Dec 2025 | Closure, Mar–Oct 2026 |
|---|---|---|---|
| Brent − WTI | World Bank | 4.20 | 13.20 |
| Brent − WTI | EIA daily (monthly average) | 4.04 | 10.44 |
| Brent − WTI | IMF | 3.73 | 3.53 |
| Brent − Dubai | World Bank | 1.16 | 15.46 |
| Brent − Dubai | IMF | 0.78 | −3.51 |
| WTI − Dubai | World Bank | −3.04 | 2.26 |
| WTI − Dubai | IMF | −2.95 | −7.04 |

The first column starts in Oct 2019, the weekly table's first month. The monthly model table starts a month later (Nov 2019), so the notebooks, README and slides quote slightly different World Bank averages for 2019–2025: 4.19, 1.16 and −3.02.

The IMF's 2026 Brent disagrees with both EIA's daily spot price and the World Bank, so the "two Dubai sources disagree" problem that the three notebooks used to report was really an IMF problem. The World Bank agrees with EIA on Brent and WTI, so it is now our only monthly source.

## Known issues

| Issue | Effect | Fix |
|---|---|---|
| PortWatch and FRED are downloaded only when their files are missing | Data stops at Nov 8 (PortWatch) and Nov 3, 2026 (FRED) until someone refreshes | See "How to refresh" below |
| The modeling notebook's single validation split is fragile | Refreshing FRED to Nov 17 (two more weeks) completed the last week, which had only two days of prices. That flipped its wide-gap flag and reshuffled the split. A different model then wins the validation round, and validation R² values move by up to 0.9, while the 5-fold numbers move by at most 0.03 | Quote the 5-fold (out-of-fold) results, as the README already does; expect the validation table to change after any refresh |
| Monthly R² swings with the random split | Over 20 different splits of the quarters, the small forest's out-of-fold R² ranges 0.61–0.77 for Brent − Dubai (stable), but −0.21 to 0.21 for WTI − Dubai (mean 0.09). With EIA WTI instead of World Bank WTI it was −0.07 to 0.27, so the old 0.24 was a lucky split and a different WTI source | Read WTI − Dubai as "traffic explains almost none of it", not as a fixed number |
| `chokepoint_info.csv` is typed by hand | Its China-route flag is our judgment, not a published list | Cite where the routes come from in the get_data notebook |

## Can the models get better?

Same honest test as the modeling notebook: five folds that keep whole quarters together. R² is on unseen quarters; "2019–25" is R² on the weeks before the closure only.

| Brent − WTI, weekly (369 weeks) | R² | Typical miss | R², 2019–25 |
|---|---|---|---|
| Always guess the average | −0.01 | $3.78 | −0.13 |
| **Now:** random forest on last week's traffic (the modeling notebook) | 0.32 | $3.10 | 0.05 |
| + each strait's 4-week average traffic | **0.45** | **$2.78** | **0.19** |
| + 4-week average + weeks Hormuz has been closed | 0.46 | not measured | not measured |
| + weeks Hormuz has been closed only | 0.39 | $2.94 | 0.03 |
| Last 4 weeks as separate inputs (104 inputs) | 0.31 | $3.12 | 0.17 |
| Tanker capacity instead of ship counts | 0.32 | $3.11 | 0.03 |
| The 8 EIA oil chokepoints only | 0.28 | $3.19 | 0.02 |
| Boosted trees instead of a random forest | 0.32 | $3.11 | −0.11 |
| Last week's gap only (momentum, no traffic; the modeling notebook Part A benchmark) | 0.79 | $1.74 | 0.73 |
| Random forest on traffic + last week's gap (the modeling notebook) | 0.70 | $2.06 | 0.69 |

- **The 4-week average is a real improvement.** It beat the current model in 8 of 8 different random splits of the quarters (mean R² 0.45 vs 0.34), and it helps before 2026 too. A disruption that lasts several weeks matters more than one bad week.
- **Momentum dominates.** Last week's gap predicts this week's far better than traffic does, and adding traffic doesn't improve on it. That doesn't change the answer to our question (traffic shows up in the gap mainly through Hormuz), but it is the honest ceiling for "predicting" the gap.
- **The limit is the data, not the model.** One closure (35 weeks) carries the result. No model choice fixes that.

| Monthly, World Bank prices (84 months) | R² (small forest) | Baseline R² |
|---|---|---|
| Brent − WTI, all 26 chokepoints | 0.41 | −0.02 |
| Brent − Dubai, China's 8 routes | 0.75 | −0.02 |
| WTI − Dubai, China's 8 routes | 0.08 | −0.05 |

## Price sources: the decision (Nov 18, 2026)

The World Bank publishes monthly averages only, so it can't replace the daily prices behind the weekly Brent − WTI model. We kept that model weekly on EIA daily prices (which agree with the World Bank, correlation 0.999 by month) and use the World Bank for every monthly price. The IMF is dropped. Rebuilding everything monthly on the World Bank was the alternative: it would cut the main model from 369 weeks to 84 months and the closure from 35 weeks to 8 months.

## How to refresh

1. Delete `data/raw/portwatch_chokepoints_daily.csv` and `data/raw/fred_DCOIL*.csv` (both are only downloaded when missing).
2. Run `python build_extended_data.py` for a new World Bank file (it also rebuilds the pre-pivot datasets).
3. Run the get_data, exploratory_analysis and modeling notebooks.
4. Compare the new `results/experiments_07.csv` with the old one. If the numbers changed, update the ones quoted in the README, slides and app captions.
