# AI assisted generation error handling 
"""
DS 6021 Oil Price Prediction - consolidated dataset builder.

Pulls every public source listed in the repo README, resamples to weekly
(Friday, W-FRI, same as notebook 01), and writes:
    data/raw/*.csv                         one file per source, as downloaded
    data/processed/oil_dataset_weekly.csv  merged + engineered features + targets

Run:  python build_dataset.py
"""
import io
import os
import time

import numpy as np
import pandas as pd
import requests

RAW = 'data/raw'
OUT = 'data/processed'
os.makedirs(RAW, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
START = '2019-01-01'  # IMF PortWatch Hormuz data begins 2019-01-01


def get(url, **params):
    r = requests.get(url, params=params, timeout=120)
    r.raise_for_status()
    return r


# ---------------------------------------------------------------- 1. FRED
# name -> (series id, how to collapse to weekly)
FRED = {
    'wti':          ('DCOILWTICO',   'last'),   # USD/bbl, daily
    'brent':        ('DCOILBRENTEU', 'last'),   # USD/bbl, daily
    'usd_index':    ('DTWEXBGS',     'last'),   # trade-weighted USD, daily
    'cpi':          ('CPIAUCSL',     'ffill'),  # monthly
    'fed_funds':    ('FEDFUNDS',     'ffill'),  # monthly
    'indpro':       ('INDPRO',       'ffill'),  # monthly
    'unrate':       ('UNRATE',       'ffill'),  # monthly
    'gdp':          ('GDP',          'ffill'),  # quarterly
}


def load_fred(series_id, name):
    text = get('https://fred.stlouisfed.org/graph/fredgraph.csv', id=series_id).text
    if not text.startswith('observation_date'):
        raise ValueError(f'FRED returned non-CSV for {series_id}')
    df = pd.read_csv(io.StringIO(text), parse_dates=['observation_date'])
    df.to_csv(f'{RAW}/fred_{series_id}.csv', index=False)
    df = df.rename(columns={'observation_date': 'date', series_id: name}).set_index('date')
    df[name] = pd.to_numeric(df[name], errors='coerce')  # FRED uses '.' for missing
    return df[[name]]


# 2. EIA weekly
EIA = {
    'crude_stocks':     'WCESTUS1',  # thousand bbl, excl. SPR
    'crude_production': 'WCRFPUS2',  # thousand bbl/day
}


def load_eia(series_id, name):
    content = get(f'https://www.eia.gov/dnav/pet/hist_xls/{series_id}w.xls').content
    df = pd.read_excel(io.BytesIO(content), sheet_name='Data 1', skiprows=2)
    df.columns = ['date', name]
    df.to_csv(f'{RAW}/eia_{series_id}.csv', index=False)
    df['date'] = pd.to_datetime(df['date'])
    return df.set_index('date')[[name]].astype(float)


#3. Hormuz traffic
def load_portwatch():
    """IMF PortWatch daily transits through the Strait of Hormuz (2019+). hormuz.now's long-run source."""
    url = ('https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/'
           'Daily_Chokepoints_Data/FeatureServer/0/query')
    rows = []
    # One year per request (< 1000-row page limit). The server randomly answers
    for year in range(2019, pd.Timestamp.today().year + 1):
        for attempt in range(40):
            r = requests.post(url, timeout=120, data=dict(
                where=f"portname='Strait of Hormuz' AND year={year}",
                outFields='date,n_total,n_tanker,capacity_tanker,capacity',
                returnGeometry='false', f='json'))
            r.raise_for_status()
            d = r.json()
            if 'error' not in d:
                break
            time.sleep(1.5)
        else:
            raise RuntimeError(f'PortWatch failed for {year}: {d["error"]}')
        rows += [f['attributes'] for f in d.get('features', [])]
    df = pd.DataFrame(rows)
    df.to_csv(f'{RAW}/portwatch_hormuz_daily.csv', index=False)
    df['date'] = pd.to_datetime(df['date'])
    df = df.drop_duplicates('date').set_index('date').sort_index()
    return df.rename(columns={'n_total': 'hormuz_transits', 'n_tanker': 'hormuz_tankers',
                              'capacity_tanker': 'hormuz_tanker_capacity',
                              'capacity': 'hormuz_capacity'})


# 4. Our World in Data (annual, global)
def load_owid():
    df = pd.read_csv(io.StringIO(get(
        'https://owid-public.owid.io/data/energy/owid-energy-data.csv').text))
    world = df.loc[df['country'] == 'World', ['year', 'oil_production', 'oil_consumption']]
    world.to_csv(f'{RAW}/owid_world_oil.csv', index=False)
    # A year's total is only known after it ends, so stamp it on Jan 1 of the NEXT year (no look-ahead).
    world['date'] = pd.to_datetime((world['year'] + 1).astype(str) + '-01-01')
    return world.set_index('date')[['oil_production', 'oil_consumption']].rename(
        columns=lambda c: f'world_{c}_twh')


# 5. Resample + merge
def to_weekly(df, how):
    if how == 'last':
        return df.resample('W-FRI').last()
    if how == 'mean':
        return df.resample('W-FRI').mean()
    return df.resample('W-FRI').last().ffill()

def period_end(df, freq):
    df = df.copy()
    df.index = df.index.to_period(freq).to_timestamp(how='end').normalize()
    return df

def build():
    frames = []
    for name, (sid, how) in FRED.items():
        s = load_fred(sid, name)
        if how == 'ffill':
            s = period_end(s, 'Q' if sid == 'GDP' else 'M')
        frames.append(to_weekly(s, how))
        print(f'  FRED {sid:13s} {s.index.min().date()} -> {s.index.max().date()}')

    for name, sid in EIA.items():
        s = load_eia(sid, name)
        frames.append(to_weekly(s, 'last'))
        print(f'  EIA  {sid:13s} {s.index.min().date()} -> {s.index.max().date()}')

    pw = load_portwatch()
    frames.append(to_weekly(pw, 'mean'))  # avg per day: partial weeks stay comparable
    print(f'  PortWatch Hormuz    {pw.index.min().date()} -> {pw.index.max().date()}')

    ow = load_owid()
    frames.append(to_weekly(ow, 'ffill'))
    print(f'  OWID world oil      {ow.index.min().year} -> {ow.index.max().year}')

    df = pd.concat(frames, axis=1, sort=True)
    slow = ['cpi', 'fed_funds', 'indpro', 'unrate', 'gdp'] + list(ow.columns)
    df[slow] = df[slow].ffill()  # carry slow series into weeks past their own last stamp
    df = df[df['wti'].notna()]  # rows without a target are useless

    # 6. Features 
    for col in ['wti', 'brent']:
        df[f'{col}_lag1'] = df[col].shift(1)
        df[f'{col}_pct_chg'] = df[col].pct_change(fill_method=None)
        df[f'{col}_ma4'] = df[col].rolling(4).mean()
    df['brent_wti_spread'] = df['brent'] - df['wti']
    df['stocks_chg'] = df['crude_stocks'].diff()
    df['stocks_pct_chg'] = df['crude_stocks'].pct_change(fill_method=None)
    df['production_chg'] = df['crude_production'].diff()
    df['cpi_yoy'] = df['cpi'].pct_change(52, fill_method=None)
    df['usd_pct_chg'] = df['usd_index'].pct_change(fill_method=None)
    df['hormuz_transits_ma4'] = df['hormuz_transits'].rolling(4).mean()
    df['wti_vol4'] = df['wti_pct_chg'].rolling(4).std()

    #7. Targets (next week)
    df['target_wti_next'] = df['wti'].shift(-1)
    df['target_wti_ret_next'] = df['wti'].shift(-1) / df['wti'] - 1
    df['target_wti_up_next'] = np.where(df['target_wti_ret_next'].isna(), np.nan,
                                        (df['target_wti_ret_next'] > 0).astype(float))

    # Same row check before filtering
    assert df['target_wti_next'].iloc[:-1].equals(df['wti'].iloc[1:].set_axis(df.index[:-1]))

    # keep only complete 2019+ rows.
    full = df.loc[START:]
    df = full.dropna()
    dropped = full.index.difference(df.index)
    print(f'  dropped {len(dropped)} incomplete weeks: {[d.date().isoformat() for d in dropped]}')
    df.index.name = 'date'
    return df


if __name__ == '__main__':
    print('Downloading sources...')
    df = build()

    # self-checks
    assert df.index.is_monotonic_increasing and df.index.is_unique
    assert (df.index.dayofweek == 4).all(), 'all rows should be Fridays'
    assert df.notna().all().all(), 'no blanks expected'

    path = f'{OUT}/oil_dataset_weekly.csv'
    df.to_csv(path)
    print(f'\nSaved {path}: {df.shape[0]:,} weeks x {df.shape[1]} columns, '
          f'{df.index.min().date()} -> {df.index.max().date()}')
