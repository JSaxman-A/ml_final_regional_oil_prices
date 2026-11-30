# AI-generated with Claude Code (Anthropic) from the team's prompts; tested as described in docs/AI_USAGE.md
"""Data and models for the Chokepoint Watch dashboard (same methods as notebooks/modeling.ipynb).

Pure functions, no Streamlit imports, so they can be tested and reused.
Target: this week's Brent-WTI gap. Predictors: last week's tanker traffic vs normal (%) at 26 chokepoints.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Lasso
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / 'data' / 'processed'
RESULTS_DIR = ROOT / 'results'
SEED = 6021
NOT_CHOKEPOINTS = ['brent', 'wti', 'brent_wti_gap', 'gap_is_wide']
# Illustrative path of China's main oil import route from the Persian Gulf (lat, lon), drawn on the map.
# It passes Hormuz, Malacca, the Taiwan Strait and Bohai; way-points in open sea keep the line off land.
CHINA_ROUTE_PATH = [(26.30, 56.86), (24.5, 58.8), (15.0, 63.0), (5.6, 80.5), (6.2, 94.5), (4.0, 99.6), (1.52, 102.67), (1.2, 104.4),
                    (9.0, 110.5), (18.5, 116.5), (24.72, 119.83), (31.0, 123.5), (37.0, 123.2), (38.37, 120.90)]
# Where each regional price is set (lat, lon), drawn on the map. Dubai sits a little inland so it doesn't cover Hormuz.
PRICE_HUBS = {'WTI': (35.99, -96.77), 'Brent': (59.5, 1.5), 'Dubai': (24.0, 52.5)}
# Illustrative tanker routes between the price hubs (lat, lon), with open-sea way-points to keep the lines off land.
PRICE_ROUTES = {
    # U.S. Gulf Coast, Florida Strait, across the Atlantic, north of Scotland into the North Sea: no major chokepoint
    'Brent-WTI': [PRICE_HUBS['WTI'], (29.4, -94.7), (25.0, -88.0), (24.2, -81.0), (30.0, -70.0), (45.0, -35.0),
                  (56.0, -12.0), (59.8, -4.0), PRICE_HUBS['Brent']],
    # North Sea, Dover, Gibraltar, the Mediterranean, Suez, the Red Sea, Bab el-Mandeb, Hormuz
    'Brent-Dubai': [PRICE_HUBS['Brent'], (53.0, 2.8), (51.0, 1.45), (49.5, -4.0), (44.0, -9.8), (37.0, -9.8),
                    (35.94, -5.75), (37.3, 2.0), (37.0, 11.5), (33.8, 24.0), (31.6, 32.3), (30.59, 32.44),
                    (27.6, 33.9), (20.0, 38.6), (12.79, 43.35), (12.2, 50.0), (17.0, 57.5), (22.6, 60.2),
                    (26.30, 56.86), (25.8, 54.5), PRICE_HUBS['Dubai']],
    # the long way round Africa, used when ships avoid the Red Sea
    'Cape bypass': [(37.0, -9.8), (28.0, -16.5), (14.0, -20.0), (2.0, -6.0), (-18.0, 8.0), (-34.93, 20.88),
                    (-31.0, 36.0), (-12.0, 50.5), (5.0, 56.0), (17.0, 57.5)],
}
STATUS_BINS =[-np.inf, -50, -15, 15, np.inf]
STATUS_LABELS = ['Severe slowdown', 'Slowdown', 'Normal', 'Busier']


@dataclass
class Data:
    weekly: pd.DataFrame      # one row per week: gap + last week's traffic at each chokepoint (the model table)
    traffic: pd.DataFrame     # one row per week, one column per chokepoint: THIS week's traffic vs normal (%)
    tankers: pd.DataFrame     # same shape: tanker transits that week
    normal: pd.DataFrame      # same shape: the previous 52 weeks' average
    monthly: pd.DataFrame     # monthly World Bank gaps (Brent-Dubai, WTI-Dubai) and monthly traffic
    info: pd.DataFrame        # per chokepoint: region, passage type, flags, lat, lon
    experiments: pd.DataFrame  # the modeling notebook's experiment log
    chokepoints: list


def load_data(data_dir: Path = DATA_DIR, results_dir: Path = RESULTS_DIR) -> Data:
    weekly = pd.read_csv(data_dir / 'chokepoints_weekly.csv', index_col='week', parse_dates=True)
    long = pd.read_csv(data_dir / 'chokepoints_long.csv', parse_dates=['week'])
    monthly = pd.read_csv(data_dir / 'chokepoints_monthly.csv', index_col='month', parse_dates=True)
    info = pd.read_csv(data_dir / 'chokepoint_info.csv').set_index('chokepoint')
    locations = pd.read_csv(data_dir / 'chokepoint_locations.csv').set_index('chokepoint')
    experiments = pd.read_csv(results_dir / 'experiments_07.csv')

    missing = set(NOT_CHOKEPOINTS) - set(weekly.columns)
    if missing:
        raise ValueError(f'chokepoints_weekly.csv is missing columns: {sorted(missing)}')
    chokepoints = [c for c in weekly.columns if c not in NOT_CHOKEPOINTS]
    if weekly[chokepoints + NOT_CHOKEPOINTS].isna().any().any():
        raise ValueError('chokepoints_weekly.csv has blank values; re-run the get_data notebook')
    no_place = set(chokepoints) - set(locations.index)
    if no_place:
        raise ValueError(f'chokepoint_locations.csv has no location for: {sorted(no_place)}')

    info = info.join(locations).loc[chokepoints]
    wide = {col: long.pivot(index='week', columns='chokepoint', values=col)[chokepoints]
            for col in ['deviation_pct', 'tankers', 'normal_tankers']}
    return Data(weekly, wide['deviation_pct'], wide['tankers'], wide['normal_tankers'], monthly, info,
                experiments, chokepoints)


def status_of(deviation_pct: float) -> str:
    """Traffic status label, same cut-offs as the get_data notebook."""
    return str(pd.cut([deviation_pct], bins=STATUS_BINS, labels=STATUS_LABELS)[0])


def dubai_gaps(data: Data) -> pd.DataFrame:
    """Monthly Brent - Dubai and WTI - Dubai, all World Bank prices (the get_data notebook)."""
    m = data.monthly
    return pd.DataFrame({'brent_dubai_wb': m['brent_dubai_gap_wb'], 'wti_dubai_wb': m['wti_dubai_gap_wb'], 'dubai_wb': m['dubai']})


def prices_for_week(data: Data, week) -> dict:
    """Brent and WTI for the week, plus the monthly Dubai gaps for the week's own month (or, when that month isn't
    published yet, the latest month). The dashboard labels which month it shows."""
    row = data.weekly.loc[week]
    out = {'brent': row['brent'], 'wti': row['wti'], 'brent_wti': row['brent_wti_gap']}
    known = dubai_gaps(data).loc[:pd.Timestamp(week)].dropna()
    out['wb'] = None if known.empty else {'month': known.index[-1], 'gap': known['brent_dubai_wb'].iloc[-1],
                                          'wti_gap': known['wti_dubai_wb'].iloc[-1], 'dubai': known['dubai_wb'].iloc[-1]}
    return out


# ---------------------------------------------------------------- models (as in the modeling notebook)
def make_models() -> dict:
    return {
        'Baseline (average gap)': DummyRegressor(strategy='mean'),
        'Random forest': RandomForestRegressor(n_estimators=500, min_samples_leaf=2, random_state=SEED, n_jobs=-1),
        'Lasso': Pipeline(steps=[('preprocess', StandardScaler()), ('model', Lasso(alpha=0.5, max_iter=50000))]),
        'Tree (depth 2)': DecisionTreeRegressor(max_depth=2, min_samples_leaf=5, random_state=SEED),
    }


def quarter_of(index: pd.DatetimeIndex) -> pd.Index:
    return index.year.astype(str) + 'Q' + index.quarter.astype(str)


def quarter_parts(weekly: pd.DataFrame, chokepoints: list) -> list:
    """5 parts that keep whole quarters together and spread the wide-gap weeks evenly."""
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    return list(splitter.split(weekly[chokepoints], weekly['gap_is_wide'], groups=quarter_of(weekly.index)))


def out_of_fold(weekly: pd.DataFrame, chokepoints: list) -> pd.DataFrame:
    """Each week's gap predicted by models that never saw that week's quarter."""
    X, y = weekly[chokepoints], weekly['brent_wti_gap']
    models = make_models()
    preds = pd.DataFrame(index=weekly.index, columns=list(models), dtype=float)
    for train_rows, held_out_rows in quarter_parts(weekly, chokepoints):
        for name, model in models.items():
            fitted = clone(model).fit(X.iloc[train_rows], y.iloc[train_rows])
            preds.iloc[held_out_rows, preds.columns.get_loc(name)] = fitted.predict(X.iloc[held_out_rows])
    return preds


def score(y: pd.Series, pred: pd.Series) -> dict:
    err = y - pred
    return {'rmse': float(np.sqrt(np.mean(err ** 2))),
            'r2': float(1 - np.sum(err ** 2) / np.sum((y - y.mean()) ** 2))}


def importance_table(weekly: pd.DataFrame, chokepoints: list, n_boot: int = 300) -> pd.DataFrame:
    """How much each chokepoint matters, three ways (the modeling notebook, Part C)."""
    X, y = weekly[chokepoints], weekly['brent_wti_gap']
    quarter = quarter_of(weekly.index)

    lasso = make_models()['Lasso'].fit(X, y)
    coef = pd.Series(lasso.named_steps['model'].coef_, index=chokepoints)

    # bootstrap: resample whole quarters, refit Lasso, count how often each chokepoint is kept
    np.random.seed(SEED)
    all_quarters = quarter.unique()
    kept = np.zeros(len(chokepoints))
    for _ in range(n_boot):
        sample = np.random.choice(all_quarters, size=len(all_quarters), replace=True)
        rows = np.concatenate([np.where(quarter == q)[0] for q in sample])
        boot = make_models()['Lasso'].fit(X.iloc[rows], y.iloc[rows])
        kept += boot.named_steps['model'].coef_ != 0

    # permutation importance of the random forest on each held-out part
    perm = []
    for train_rows, held_out_rows in quarter_parts(weekly, chokepoints):
        forest = RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=SEED, n_jobs=-1)
        forest.fit(X.iloc[train_rows], y.iloc[train_rows])
        forest.n_jobs = 1  # predicting on one thread is ~3x faster here (small data, many predict calls); same result
        result = permutation_importance(forest, X.iloc[held_out_rows], y.iloc[held_out_rows], n_repeats=10,
                                        random_state=SEED, scoring='neg_root_mean_squared_error')
        perm.append(result.importances_mean)

    table = pd.DataFrame({'lasso_coef': coef, 'lasso_kept_pct': kept / n_boot * 100,
                          'permutation_rmse': np.mean(perm, axis=0),
                          'corr_with_gap': X.corrwith(y)})
    table['rank'] = table['permutation_rmse'].rank(ascending=False).astype(int)
    return table.sort_values('permutation_rmse', ascending=False)


# ---------------------------------------------------------------- the dashboard's what-if forests (the modeling notebook, Parts F, G, H)
GAPS = ['brent_wti', 'brent_dubai_wb', 'wti_dubai_wb']


def small_forest() -> RandomForestRegressor:
    """60 trees, at most 4 levels: as accurate as the selected forest on Brent-WTI (the modeling notebook Part H), fast to redraw."""
    return RandomForestRegressor(n_estimators=60, max_depth=4, min_samples_leaf=3, random_state=SEED, n_jobs=-1)


def gap_table(data: Data, gap: str) -> tuple:
    """Predictors and target for one gap: Brent-WTI weekly from last week's traffic at all 26 chokepoints (Part A);
    the Dubai gaps monthly from the month's traffic at China's 8 routes (Parts F and G)."""
    if gap == 'brent_wti':
        return data.weekly[data.chokepoints].assign(y=data.weekly['brent_wti_gap']), data.chokepoints
    china = [c for c in data.chokepoints if data.info.loc[c, 'china_oil_route'] == 'Yes']
    return data.monthly[china].assign(y=dubai_gaps(data)[gap]).dropna(), china


def _gap_parts(data: Data, gap: str, table: pd.DataFrame) -> list:
    if gap == 'brent_wti':
        return quarter_parts(data.weekly, data.chokepoints)
    wide = (table['y'] > table['y'].quantile(0.75)).astype(int)
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    return list(splitter.split(table, wide, groups=quarter_of(table.index)))


def gap_forests(data: Data) -> dict:
    """For each gap: the small forest fit on all its data, plus out-of-fold predictions and scores (5 folds by quarter)."""
    out = {}
    for gap in GAPS:
        table, cols = gap_table(data, gap)
        oof = pd.Series(index=table.index, dtype=float)
        average = oof.copy()   # the baseline: the average gap of the weeks (months) each fold was trained on
        for train_rows, held_out_rows in _gap_parts(data, gap, table):
            fitted = small_forest().fit(table.iloc[train_rows][cols], table.iloc[train_rows]['y'])
            oof.iloc[held_out_rows] = fitted.predict(table.iloc[held_out_rows][cols])
            average.iloc[held_out_rows] = table.iloc[train_rows]['y'].mean()
        final = small_forest().fit(table[cols], table['y'])
        final.n_jobs = 1   # predicting a few rows is faster on one thread
        s = score(table['y'], oof)
        out[gap] = {'model': final, 'cols': cols, 'actual': table['y'], 'oof': oof, 'r2': s['r2'], 'rmse': s['rmse'],
                    'baseline_rmse': score(table['y'], average)['rmse']}
    return out


def what_if(forests: dict, traffic: pd.Series, monthly_traffic: pd.Series | None = None) -> dict:
    """Each gap the forests expect for this traffic (% vs normal, one value per chokepoint).

    The Brent-WTI forest was trained on LAST week's traffic, so `traffic` should be last week's.
    The Dubai forests were trained on monthly traffic; pass it as `monthly_traffic` (else `traffic` is used)."""
    out = {}
    for gap, f in forests.items():
        source = traffic if gap == 'brent_wti' or monthly_traffic is None else monthly_traffic
        out[gap] = float(f['model'].predict(source[f['cols']].to_frame().T.astype(float))[0])
    return out


def closing_effects(forests: dict, traffic: pd.Series, monthly_traffic: pd.Series | None = None,
                    gaps=('brent_wti', 'brent_dubai_wb', 'wti_dubai_wb')) -> pd.DataFrame:
    """How much each gap would change if one chokepoint closed (-100%), starting from this traffic (as in what_if)."""
    out = {}
    for gap in gaps:
        f = forests[gap]
        source = traffic if gap == 'brent_wti' or monthly_traffic is None else monthly_traffic
        rows = pd.DataFrame([source[f['cols']].astype(float)] * (len(traffic) + 1), index=['now'] + list(traffic.index))
        for c in traffic.index:
            if c in f['cols']:
                rows.loc[c, c] = -100.0
        pred = pd.Series(f['model'].predict(rows[f['cols']]), index=rows.index)
        out[gap] = (pred - pred['now']).drop('now')
    return pd.DataFrame(out)
