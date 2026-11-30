# Data sources

This page says where every number in the project comes from, what we do to it, and how we checked it. Column-by-column definitions are in [DATA_DICTIONARY.md](DATA_DICTIONARY.md).

## The two things we measure

**1. Tanker traffic.** How many oil tankers pass each chokepoint, every day.

- **Who collects it:** IMF PortWatch. It follows ships by satellite, using the tracking signal every large ship sends out.
- **What we take:** the daily tanker count at each of 28 chokepoints, from Jan 1, 2019 to Nov 8, 2026.
- **Saved as:** `data/raw/portwatch_chokepoints_daily.csv`.

**2. Oil prices.** What a barrel of Brent and a barrel of WTI cost, every trading day.

- **Who collects it:** the U.S. Energy Information Administration (EIA). We download it from FRED, the St. Louis Fed's data site, as series `DCOILBRENTEU` (Brent) and `DCOILWTICO` (WTI).
- **What we take:** the daily spot price of each, through Nov 3, 2026.
- **Saved as:** `data/raw/fred_DCOILBRENTEU.csv` and `data/raw/fred_DCOILWTICO.csv`.

The **gap** is Brent minus WTI. It is the one thing our models try to explain.

## Helper tables

| What | Where it comes from | Saved as | Used for |
|---|---|---|---|
| Where each chokepoint is (latitude, longitude) | IMF PortWatch's chokepoint database (`build_chokepoint_locations.py`) | `data/processed/chokepoint_locations.csv` | The dashboard's map |
| Facts about each chokepoint: region, passage type, EIA oil chokepoint, China oil route | Typed in by the team (`get_data.ipynb`, Step 1). The oil flag follows the EIA's list of world oil transit chokepoints. The China-route flag is our own judgment | `data/processed/chokepoint_info.csv` | Groups in the EDA and the models |
| Outline of the world's land | Natural Earth 1:110m land, public domain (`build_world_map.py`) | `app/assets/world-land.svg` | The map's background |

## From raw files to results

1. **`get_data.ipynb`** reads the raw files. It downloads PortWatch and FRED only if those files are missing, so every run gives the same answer. Then it:
   - adds up tankers by week (weeks end on Friday),
   - compares each week with that chokepoint's average over the previous 52 weeks,
   - drops Bering and Magellan (fewer than 10 tankers a week),
   - drops the last week if it isn't finished,
   - averages the daily Brent minus WTI gap by week,
   - moves traffic down one week, so each row pairs this week's gap with **last week's** traffic.

   It writes `chokepoints_long.csv` (the master dataset: one row per chokepoint per week), `chokepoints_weekly.csv` (the same data with one row per week, for the models) and `chokepoint_info.csv`.
2. **`exploratory_analysis.ipynb`** makes the charts and summary tables from those files. It writes no data.
3. **`modeling.ipynb`** fits every model and writes every result to `results/experiments_07.csv`.
4. **The dashboard** (`app/model.py`) reads the clean tables, refits the models and shows `experiments_07.csv` in its tables.

## How we checked the data

| Check | Result |
|---|---|
| Is any PortWatch day missing? | No. 80,332 rows: 28 chokepoints, every day from Jan 1, 2019 to Nov 8, 2026, with no gaps and no duplicates |
| Are there blanks in the clean tables? | No. `chokepoints_weekly.csv` has 369 weeks (Oct 18, 2019 to Nov 6, 2026) and no blank cells |
| Do the notebooks rebuild the same tables? | Yes. Re-running `get_data.ipynb` on a clean copy rebuilds `chokepoints_long.csv` and `chokepoints_weekly.csv` with the same values |

## Known issues

| Issue | What it means | What to do |
|---|---|---|
| PortWatch and FRED are downloaded only when their files are missing | The data stops at Nov 8 (PortWatch) and Nov 3, 2026 (FRED) until someone refreshes it | See "How to refresh" below |
| The single validation split in `modeling.ipynb` is fragile | Adding two more weeks of prices once reshuffled the split: a different model won the validation round and validation R² values moved by up to 0.9, while the 5-fold numbers moved by at most 0.03 | Quote the 5-fold (out-of-fold) results, as the README does |
| `chokepoint_info.csv` is typed by hand | Its China-route flag is our judgment, not a published list | Treat the China-route group as an illustration |
| One event carries the result | The 2026 Hormuz closure is 35 of the 369 weeks | Read the findings as "what happened in this closure", not as a rule |

## Can the models get better?

The same test as `modeling.ipynb`: five folds that keep whole quarters together. R² is measured on quarters the model never saw. "2019–25" is R² on the weeks before the closure only.

| Brent − WTI, weekly (369 weeks) | R² | Typical miss | R², 2019–25 |
|---|---|---|---|
| Always guess the average | −0.01 | $3.78 | −0.13 |
| **Now:** random forest on last week's traffic (`modeling.ipynb`) | 0.32 | $3.10 | 0.05 |
| + each strait's 4-week average traffic | **0.45** | **$2.78** | **0.19** |
| + 4-week average + weeks Hormuz has been closed | 0.46 | not measured | not measured |
| + weeks Hormuz has been closed only | 0.39 | $2.94 | 0.03 |
| Last 4 weeks as separate inputs (104 inputs) | 0.31 | $3.12 | 0.17 |
| Tanker capacity instead of ship counts | 0.32 | $3.11 | 0.03 |
| The 8 EIA oil chokepoints only | 0.28 | $3.19 | 0.02 |
| Boosted trees instead of a random forest | 0.32 | $3.11 | −0.11 |
| Last week's gap only (no traffic; the Part A benchmark) | 0.79 | $1.74 | 0.73 |
| Random forest on traffic + last week's gap | 0.70 | $2.06 | 0.69 |

- **The 4-week average is a real improvement.** It beat the current model in 8 of 8 different random splits of the quarters (mean R² 0.45 vs 0.34), and it helps before 2026 too. A disruption that lasts several weeks matters more than one bad week.
- **Last week's gap dominates.** It predicts this week's gap far better than traffic does, and adding traffic doesn't improve on it. That doesn't change the answer to our question (traffic shows up in the gap mainly through Hormuz), but it is the honest ceiling for predicting the gap.
- **The limit is the data, not the model.** One closure (35 weeks) carries the result. No model choice fixes that.

## How to refresh

1. Delete `data/raw/portwatch_chokepoints_daily.csv` and `data/raw/fred_DCOIL*.csv` (both are only downloaded when missing).
2. Run `get_data.ipynb`, then `exploratory_analysis.ipynb`, then `modeling.ipynb`.
3. Compare the new `results/experiments_07.csv` with the old one. If the numbers changed, update the ones quoted in the README, slides and app captions.
