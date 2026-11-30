# Do slowdowns at the world’s shipping chokepoints show up in the price gaps between regional oils, and which chokepoints matter most?

*DS 6021 Final Project: Oil Price Prediction*

**Course:** DS 6021: Introduction to Predictive Modeling  
**Due:** Sunday, December 6, 2026 (11:59 PM)  
**Presentation:** December 7, 2026  
**Team:** [Add group members here in alphabetical order of last names]

## Project Overview

Oil is priced differently in different places: **Brent** (North Sea, loaded onto ships), **WTI** (inland U.S.) and **Dubai** (Middle East, the benchmark most Asian buyers, including China, pay). The *gap* between two of them reflects how easy it is to move oil between regions. We use daily ship traffic at **26 of the world's shipping chokepoints** (IMF PortWatch, 2019–2026) to ask whether slowdowns show up in those gaps, and which chokepoints matter most, with a closer look at the routes China's oil imports take.

**Research question:** Do slowdowns at the world's shipping chokepoints show up in the price gaps between regional oils, and which chokepoints matter most?

### Impact
Refiners, traders, shippers and import-dependent countries like China pay these gaps. Knowing which chokepoints actually move them, and which slowdowns don't, tells them which disruptions to hedge against and which to ignore.

### Earlier work
Before Nov 11 the project forecast crude prices. `build_dataset.py` and `build_extended_data.py` still build those datasets (the `oil_*`, `steo_monthly` and `hormuz_daily` files); the chokepoint notebooks and the dashboard do not read them.

## Data Sources (All Free & Public)

Full column-by-column documentation, units, transformations and citations are in **[docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md)**.

| Source | Series | Frequency | Status |
|--------|--------|-----------|--------|
| FRED / EIA | `DCOILWTICO` WTI spot, `DCOILBRENTEU` Brent spot | Daily | ✅ Weekly, daily and monthly files |
| EIA | `WCESTUS1` crude stocks, `WCRFPUS2` production | Weekly | ✅ From EIA history files (FRED's CSV endpoint doesn't serve these) |
| EIA | Weekly Petroleum Status Report: `WGTSTUS1` gasoline stocks, `WCSSTUS1` SPR, `WPULEUS3` refinery utilization | Weekly | ✅ Monthly file |
| FRED | `CPIAUCSL`, `FEDFUNDS`, `INDPRO`, `UNRATE`, `GDP` | Monthly / quarterly | ✅ Weekly and monthly files |
| FRED | `DTWEXBGS` broad dollar index, `DEXUSEU` USD per EUR | Daily | ✅ |
| FRED / CBOE | `OVXCLS` crude oil volatility index | Daily | ✅ Daily file |
| IMF PortWatch | Daily transits (tankers and all ships) at **28 chokepoints** (2019+) | Daily | ✅ `chokepoints_*.csv` (the get_data notebook) |
| Caldara & Iacoviello | Geopolitical Risk Index | Daily / monthly | ✅ Daily and monthly files |
| Our World in Data | World oil production and consumption | Annual | ✅ Weekly file |
| hormuz.now | `/api/daily.csv` | Daily | ⚠️ Only ~2 weeks of history; replaced by IMF PortWatch |
| BLS (via FRED) | CPI by category: `CPIENGSL` energy, `CUSR0000SETB01` gasoline | Monthly | ✅ Monthly file |
| OECD | Commercial inventories | Monthly | ✅ Via EIA STEO estimates (`steo_monthly.csv`); no simple direct OECD download |
| World Bank | Pink Sheet: Brent, WTI and Dubai crude, US and Europe natural gas | Monthly | ✅ Monthly file, `chokepoints_monthly.csv` (our one source for monthly prices) |
| EIA | STEO forecasts (benchmark), one archived release per month since 2010 | Monthly | ✅ `steo_monthly.csv` |
| EIA | Crude futures, contracts 1–4 | Daily | ❌ EIA stopped publishing in April 2024 |

## Repository Structure

```
notebooks/
  get_data.ipynb              download, clean and build the chokepoint tables (run first)
  exploratory_analysis.ipynb  EDA (run second)
  modeling.ipynb              regression, classification, PCA, k-means, experiment log (run third)
app/                          the Chokepoint Watch dashboard (Streamlit)
data/raw/                     files as downloaded
data/processed/               clean tables the notebooks and dashboard read
results/experiments_07.csv    every model result, written by modeling.ipynb
docs/                         data dictionary, data sources and audit, dashboard plan, AI usage, rubric
build_chokepoint_locations.py chokepoint latitude/longitude for the map
build_world_map.py            world outline for the map
build_dataset.py              earlier crude-price work: weekly dataset
build_extended_data.py        World Bank monthly prices, plus the earlier daily, monthly, STEO and Hormuz datasets
```

## Getting Started

```bash
pip install -r requirements.txt
jupyter notebook notebooks/            # run get_data, then exploratory_analysis, then modeling
streamlit run app/streamlit_app.py     # the Chokepoint Watch dashboard
python build_dataset.py                # optional: refresh the earlier weekly crude dataset
python build_extended_data.py          # optional: refresh the World Bank prices and the earlier datasets
```

The processed CSVs are included, so rebuilding is optional; it downloads the latest data, which can shift results slightly. `get_data.ipynb` downloads PortWatch and FRED only when their raw files are missing. `modeling.ipynb` needs scikit-learn 1.8+, like Lab 8.

### Datasets

| File | Rows | Period | Use |
|---|---|---|---|
| `chokepoints_weekly.csv` | 369 weeks | Oct 2019–Nov 2026 | Brent–WTI gap (and a wide/normal flag) with last week's tanker traffic vs normal at 26 chokepoints: the model table |
| `chokepoints_long.csv` | 9,620 rows | Oct 2019–Nov 2026 | One row per chokepoint × week, with 8 categorical variables (region, passage type, oil chokepoint, China oil route, traffic status, season, gap level, chokepoint): for EDA |
| `chokepoints_monthly.csv` | 84 months | Nov 2019–Oct 2026 | Brent–Dubai, WTI–Dubai and Brent–WTI gaps (all World Bank), with monthly traffic vs normal |
| `chokepoint_info.csv` | 28 rows | | Region, passage type, EIA oil chokepoint and China-route flags |
| `chokepoint_locations.csv` | 28 rows | | Latitude and longitude of each chokepoint (IMF PortWatch), for the dashboard's map |
| `oil_dataset_weekly.csv` | 405 weeks | 2019–2026 | Next-week price, % change and direction; includes Hormuz traffic |
| `oil_daily.csv` | 4,801 days | 2007–2026 | Next-month volatility with OVX and geopolitical risk |
| `oil_monthly.csv` | 319 months | 2000–2026 | Stationary fundamentals; walk-forward tests |
| `steo_monthly.csv` | 201 months | 2010–2026 | EIA's own WTI forecast (benchmark) and real-time OECD inventories |
| `hormuz_daily.csv` | 2,542 days | 2019–2026 | Strait of Hormuz traffic vs its normal level (earlier work) |

See [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) for every column and how look-ahead is avoided.

### Dashboard: Chokepoint Watch (`app/streamlit_app.py`)

A world map of regional oil prices and the gaps between them, over tanker traffic at the 26 chokepoints, with a what-if tool.
- **Price map:** WTI, Brent and Dubai at their hubs, linked by the sea routes between them (including China's main oil route). Three cards with one layout give the Brent − WTI, Brent − Dubai and WTI − Dubai gaps: actual, source, what the model expects, and whether the gap is in its normal range. Each chokepoint is colored by how far its tanker traffic is from normal. Jump to a world event (from the 2020 COVID oil crash to the 2026 Hormuz closure) or drag the week slider.
- **What if a strait slows down?** A slider for every strait. The map and each gap's model prediction update, and each slider shows what closing that strait would do to each gap.
- **Our model vs the actual gap:** the model's predictions on unseen data against the actual gap, for any of the three gaps.
- **Below:** the gaps over time (click to pick a week), the chokepoints that move the gap most, any one chokepoint's history, and tabs on which chokepoints matter, China and how we know.

The plan and components are in [docs/DASHBOARD.md](docs/DASHBOARD.md). To deploy on Streamlit Community Cloud, point it at `app/streamlit_app.py`; it installs `app/requirements.txt`.

### Chokepoint findings

- **The Strait of Hormuz dominates.** When its tanker traffic collapsed in 2026 (−92% on average from March), the Brent–WTI gap averaged \$10.66 a barrel, vs \$4.06 before, and peaked at \$30.56.
- **Not every slowdown matters.** In 2024 tankers left the Red Sea (Bab el-Mandeb −61%, Suez −53% at worst) for the Cape of Good Hope, but the Brent–WTI gap didn't widen (\$3.94 vs \$4.10 in 2020–2023).
- **Without 2026 the links are weak.** Hormuz's correlation with the gap drops from −0.54 to −0.21, and no other chokepoint goes beyond ±0.23.
- **Brent–Dubai rests on one event.** With World Bank prices, Hormuz explains the Asian gap well, but with 84 months the result comes from the 8 months of the 2026 closure. (We dropped the IMF's monthly prices: in 2026 they disagree with both the EIA and the World Bank. See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).)
- **China's routes rerouted rather than stopped.** After Hormuz closed, Malacca and Bohai lost about 10% of their tankers, while Luzon and Makassar got busier.


**modeling.ipynb** Weeks are split into fitting, validation and test sets that keep whole quarters together, as Lab 8 kept each person's data together. We choose models on validation, test once, then repeat with each of the 5 parts as the test set.

| Question | Answer |
|---|---|
| Do slowdowns show up in the Brent–WTI gap? | **Only the Hormuz closure.** Trees and random forests explain about a third of the gap's weekly variation (out-of-fold R² 0.32), nearly all of it from the 35 closed weeks. On 2019–2025 alone, R² is at most 0.07. The single Lab 8-style test set (which held spring 2026) showed no gain (RMSE \$4.90 vs \$4.91): traffic flags the crisis, but the gap swung from \$1 to \$21 a month during it. |
| Does traffic beat a simple forecast? | **No.** Last week's gap alone predicts this week's with out-of-fold R² 0.79 (typical miss \$1.74 vs \$3.11 for traffic), and adding traffic to it gives 0.70. The gap moves slowly. Traffic answers our question, whether slowdowns show up in the gap, but it isn't the best forecast. |
| Which chokepoints matter most? | **Hormuz alone matters the most** Lasso keeps it in 98% of bootstrap samples, and shuffling it costs the random forest \$1.50 of accuracy, vs at most \$0.07 for any other chokepoint. Kerch (67%) and Suez (50%) come next, with small effects. |
| Is the gap unusually wide? (classification) | A weak alarm: the random forest is 79% accurate vs 77% for the baseline, and catches 26% of wide weeks. |
| PCA / k-means | Chokepoints mostly move independently: 16 of 26 components are needed for 80% of the variance, and k-means silhouettes are about 0.05. Both describe the 2024 Suez-route drop and the 2026 rerouting toward the Philippine and Indonesian straits, but neither predicts the gap better than Lasso or trees. |
| China (Brent–Dubai, the Asian benchmark) | **Hormuz again.** China's routes (really Hormuz) explain the gap well (R² up to 0.76, World Bank prices), and a slowdown widens it. |
| U.S. vs Gulf (WTI–Dubai) | **Moved less than the Brent gaps.** WTI went from \$3.02 below Dubai (2019–2025) to \$2.26 above it during the closure (World Bank prices), while Brent rose further above both. Only a small random forest beats the average, barely (R² 0.08). |

## Methods Used for the Chokepoint Question 

- **Regression:** OLS, Ridge, Lasso, PCR, decision tree, random forest, KNN (19 candidates).
- **Classification:** logistic regression (L2 and L1, as in Lab 8), classification tree, random forest, KNN.
- **Unsupervised:** PCA on the 26 chokepoints, and k-means clustering of chokepoints.
- **Assumptions:** checked before the experiment log (independence, straight line, constant error size, normal errors, VIF). The biggest issue is that neighboring weeks are alike (lag-1 autocorrelation 0.89), which is why every split keeps whole quarters together.
- **Evaluation:** fit/validation/test sets grouped by quarter and stratified by wide-gap weeks, with one final test, then a 5-fold check. Robustness checks without 2026, and with groups of chokepoints. Every result is logged in `results/experiments_07.csv`.
