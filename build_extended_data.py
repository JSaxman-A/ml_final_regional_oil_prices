# AI Assisted
"""
DS 6021 Oil Price Prediction - extended datasets (daily + monthly).

Writes three files next to the weekly dataset (build_dataset.py is unchanged):
    data/processed/oil_daily.csv    trading days 2007+ : prices, OVX, geopolitical risk,
                                    past and next-month realized volatility
    data/processed/oil_monthly.csv  months 2000+ : stationary features (changes, YoY,
                                    seasonal deviations, CPI categories, World Bank prices)
                                    and next-month targets
    data/processed/steo_monthly.csv months 2010+ : EIA STEO forecast of next month's WTI
                                    (benchmark) and real-time OECD commercial inventories
    data/processed/retail_weekly.csv weeks 2007+ : US pump prices (gasoline, diesel), wholesale
                                    and crude predictors, next-month targets (household notebook)
    data/processed/hormuz_daily.csv calendar days 2020+ : Strait of Hormuz traffic vs normal

Run from the repo root:  python build_extended_data.py
"""
import io
import os
import re

import numpy as np
import pandas as pd

from build_dataset import OUT, RAW, get, load_eia, load_fred, load_portwatch, period_end

ANNUALIZE = np.sqrt(252)  # trading days per year
WINDOW = 21               # ~1 trading month


# ---------------------------------------------------------------- loaders
def load_gpr_daily():
    """Caldara & Iacoviello Geopolitical Risk Index, daily (matteoiacoviello.com/gpr.htm)."""
    content = get('https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls').content
    df = pd.read_excel(io.BytesIO(content))
    df = df[['DAY', 'GPRD', 'GPRD_MA7']]
    df.to_csv(f'{RAW}/gpr_daily.csv', index=False)
    df['date'] = pd.to_datetime(df['DAY'].astype(str), format='%Y%m%d')
    return df.set_index('date')[['GPRD', 'GPRD_MA7']].rename(columns={'GPRD': 'gpr', 'GPRD_MA7': 'gpr_ma7'})


def load_gpr_monthly():
    content = get('https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls').content
    df = pd.read_excel(io.BytesIO(content))[['month', 'GPR']].dropna()
    df.to_csv(f'{RAW}/gpr_monthly.csv', index=False)
    return df.set_index('month').rename(columns={'GPR': 'gpr'})


def load_worldbank():
    """World Bank 'Pink Sheet' monthly commodity prices. The file link changes monthly, so read it from the page."""
    page = get('https://www.worldbank.org/en/research/commodity-markets').text
    links = re.findall(r'https?://[^"\']*CMO-Historical-Data-Monthly\.xlsx', page)
    if not links:
        raise RuntimeError('World Bank Pink Sheet link not found on the commodity-markets page')
    raw = pd.read_excel(io.BytesIO(get(links[0]).content), sheet_name='Monthly Prices', header=None)
    names = raw.iloc[4].astype(str).str.strip()
    data = raw.iloc[6:].copy()
    data.columns = ['month'] + list(names[1:])
    cols = {'Crude oil, Dubai': 'dubai', 'Crude oil, Brent': 'wb_brent', 'Crude oil, WTI': 'wb_wti',
            'Natural gas, US': 'natgas_us', 'Natural gas, Europe': 'natgas_eu'}
    data = data[['month'] + list(cols)].rename(columns=cols)
    data['month'] = pd.to_datetime(data['month'].astype(str).str.replace('M', '-'), format='%Y-%m')
    data = data.set_index('month').apply(pd.to_numeric, errors='coerce')  # '…' marks missing
    data.to_csv(f'{RAW}/worldbank_pinksheet_monthly.csv')
    data.index = data.index.to_period('M').to_timestamp(how='end').normalize()
    return data


MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']


def _steo_series(xls, sheet, code):
    """One STEO row as a Series indexed by month-end date."""
    t = pd.read_excel(xls, sheet, header=None)
    row = t.index[t.iloc[:, 0].astype(str).str.strip().str.lower() == code.lower()]
    if len(row) == 0:
        raise KeyError(f'{code} not in {sheet}')
    years = pd.to_numeric(t.iloc[2], errors='coerce').ffill()
    months = t.iloc[3].astype(str).str.strip().str.lower().str[:3]
    keep = years.notna() & months.isin(MONTHS)
    idx = [pd.Timestamp(int(y), MONTHS.index(m) + 1, 1) + pd.offsets.MonthEnd(0)
           for y, m in zip(years[keep], months[keep])]
    return pd.Series(pd.to_numeric(t.iloc[row[0]][keep], errors='coerce').values, index=idx)


def load_steo_vintages(start='2010-01'):
    """EIA Short-Term Energy Outlook archives, one file per monthly release.

    From the release published in month t, keep only what was known then:
      steo_wti_forecast_next  EIA's forecast of WTI's average for month t+1 ($/bbl)
      oecd_stocks_rt          EIA's estimate of OECD commercial inventories for month t-1 (million bbl)
    """
    cache = f'{RAW}/steo_vintages.csv'
    done = pd.read_csv(cache, parse_dates=['release_month']) if os.path.exists(cache) else pd.DataFrame()
    have = set(done['release_month']) if len(done) else set()
    rows = []
    for release in pd.date_range(start, pd.Timestamp.today(), freq='MS'):
        if release in have:
            continue
        stem = f'https://www.eia.gov/outlooks/steo/archives/{MONTHS[release.month - 1]}{release:%y}_base'
        for ext in ('.xlsx', '.xls'):
            try:
                xls = pd.ExcelFile(io.BytesIO(get(stem + ext).content))
                break
            except Exception:
                xls = None
        if xls is None:
            print(f'  STEO {release:%Y-%m}: not found, skipped')
            continue
        this_month = release + pd.offsets.MonthEnd(0)
        wti = _steo_series(xls, '2tab', 'WTIPUUS')
        oecd = _steo_series(xls, '3atab', 'pasc_oecd_t3')
        rows.append({'release_month': release,
                     'steo_wti_forecast_next': wti.get(this_month + pd.offsets.MonthEnd(1)),
                     'oecd_stocks_rt': oecd.get(this_month - pd.offsets.MonthEnd(1))})
    if not rows:
        return done  # nothing new; don't rewrite the cache (avoids float round-trip noise in git)
    out = pd.concat([done, pd.DataFrame(rows)]).sort_values('release_month')
    out.to_csv(cache, index=False)  # cached: only new releases are downloaded on later runs
    return out


def build_steo():
    """data/processed/steo_monthly.csv: EIA forecast benchmark + real-time OECD inventories (2010+)."""
    v = load_steo_vintages()
    df = v.assign(date=v['release_month'] + pd.offsets.MonthEnd(0)).set_index('date')
    df = df[['steo_wti_forecast_next', 'oecd_stocks_rt']]
    df['oecd_stocks_chg'] = df['oecd_stocks_rt'].pct_change(fill_method=None)
    # oecd_stocks_rt in row t is EIA's estimate for month t-1 (all EIA knew in early month t)
    df.index.name = 'date'
    return df.dropna()


def log_returns(price):
    # WTI spot was -$36.98 on 2020-04-20; a log return is undefined there, so those days become NaN.
    return np.log(price.where(price > 0)).diff()


def seasonal_dev(s):
    """Deviation from the average of the same calendar month over the previous 5 years (no look-ahead)."""
    prior = pd.concat([s.shift(12 * k) for k in range(1, 6)], axis=1).mean(axis=1, skipna=False)
    return s - prior


# ---------------------------------------------------------------- daily
def build_daily():
    wti = load_fred('DCOILWTICO', 'wti')
    brent = load_fred('DCOILBRENTEU', 'brent')
    ovx = load_fred('OVXCLS', 'ovx')        # CBOE crude oil volatility index (annualized %, forward-looking)
    usd = load_fred('DTWEXBGS', 'usd_index')
    gpr = load_gpr_daily()

    df = wti.join([brent, ovx, usd], how='left').join(gpr, how='left')
    df[['brent', 'usd_index', 'gpr', 'gpr_ma7']] = df[['brent', 'usd_index', 'gpr', 'gpr_ma7']].ffill(limit=5)
    df = df[df['wti'].notna()]

    df['wti_logret'] = log_returns(df['wti'])
    df['brent_logret'] = log_returns(df['brent'])
    df['usd_logret'] = np.log(df['usd_index']).diff()

    # Realized volatility (annualized %) over the past and the next 21 trading days.
    rv = lambda r: r.rolling(WINDOW, min_periods=15).std() * ANNUALIZE * 100
    df['rv21_past'] = rv(df['wti_logret'])
    df['rv5_past'] = df['wti_logret'].rolling(5, min_periods=4).std() * ANNUALIZE * 100
    df['target_rv21_next'] = rv(df['wti_logret']).shift(-WINDOW)
    df['target_wti_logret_next'] = df['wti_logret'].shift(-1)
    # target on day t must equal the trailing vol measured 21 trading days later (checked before rows are dropped)
    assert np.allclose(df['target_rv21_next'].iloc[:-WINDOW], df['rv21_past'].iloc[WINDOW:], equal_nan=True)

    df = df.loc['2007-05-10':]  # OVX starts here
    df = df.dropna()  # also drops 2020-04-17, whose next-day return runs into the negative-price day
    df.index.name = 'date'
    return df


# ---------------------------------------------------------------- monthly
def asof_before(series, dates):
    """Value of a daily series as of the day before each date (what was known when the week's price was posted)."""
    left = pd.DataFrame({'date': dates - pd.Timedelta(days=1)})
    right = series.dropna().rename('v').rename_axis('date').reset_index()
    return pd.merge_asof(left, right, on='date')['v'].values


def build_retail():
    """Weekly US average pump prices (EIA survey, Mondays) with wholesale and crude predictors, 2007+."""
    retail = {'gas': load_fred('GASREGW', 'gas')['gas'],            # regular gasoline, $/gal, all formulations
              'diesel': load_fred('GASDESW', 'diesel')['diesel']}  # on-highway diesel, $/gal
    wholesale = {'gas': load_fred('DGASUSGULF', 'gas_wh')['gas_wh'],         # Gulf Coast conventional gasoline spot
                 'diesel': load_fred('DDFUELUSGULF', 'diesel_wh')['diesel_wh']}  # Gulf Coast ULSD spot
    wti = load_fred('DCOILWTICO', 'wti')['wti']
    ovx = load_fred('OVXCLS', 'ovx')['ovx']
    gpr = load_gpr_daily()['gpr_ma7']

    dates = retail['gas'].index.intersection(retail['diesel'].index)
    df = pd.DataFrame(index=dates)
    df['wti'] = asof_before(wti.where(wti > 0), dates)
    df['ovx'] = asof_before(ovx, dates)
    df['gpr_ma7'] = asof_before(gpr, dates)
    df['wti_chg4'] = np.log(df['wti']).diff(4)

    for f in ['gas', 'diesel']:
        df[f] = retail[f].reindex(dates)
        df[f'{f}_wholesale'] = asof_before(wholesale[f], dates)
        r = np.log(df[f]).diff()
        w = np.log(df[f'{f}_wholesale']).diff()
        df[f'{f}_chg1'] = r                       # pump price change this week
        df[f'{f}_chg1_lag1'] = r.shift(1)
        for k in range(1, 5):                     # wholesale change k weeks ago (k=1: latest week)
            df[f'{f}_wh_chg{k}'] = w.shift(k - 1)
        df[f'{f}_gap'] = np.log(df[f'{f}_wholesale'] / df[f])  # wholesale relative to pump price
        df[f'{f}_gap_chg4'] = df[f'{f}_gap'].diff(4)
        df[f'{f}_vol8'] = r.rolling(8).std() * np.sqrt(52) * 100       # pump-price volatility, annualized %
        df[f'{f}_wh_vol8'] = w.rolling(8).std() * np.sqrt(52) * 100    # wholesale volatility, annualized %
        # Targets: average pump price over the next 4 weekly surveys vs this week's price
        avg_next = df[f].rolling(4).mean().shift(-4)
        df[f'target_{f}_avg4_logchg'] = np.log(avg_next / df[f])
        df[f'target_{f}_up4'] = np.where(df[f'target_{f}_avg4_logchg'].isna(), np.nan,
                                         (df[f'target_{f}_avg4_logchg'] > 0).astype(float))
        i = 600  # self-check on one row: the target really is the mean of the next 4 weekly prices
        assert np.isclose(avg_next.iloc[i], df[f].iloc[i + 1:i + 5].mean())

    df = df.loc['2007-06-01':]
    df = df.dropna(subset=[c for c in df if not c.startswith('target_')])  # keep recent weeks whose targets are pending
    df.index.name = 'date'
    return df


def build_hormuz_daily():
    """Strait of Hormuz traffic relative to its own recent normal (IMF PortWatch), lagged for publication."""
    pw = load_portwatch()[['hormuz_transits', 'hormuz_tankers']].asfreq('D')
    week = np.log1p(pw.rolling(7, min_periods=5).mean())
    normal = np.log1p(pw.rolling(365, min_periods=300).mean()).shift(7)  # prior year, excluding the current week
    out = pd.DataFrame({
        'hormuz_dev': week['hormuz_transits'] - normal['hormuz_transits'],      # log ratio: -0.69 = half of normal
        'hormuz_tanker_dev': week['hormuz_tankers'] - normal['hormuz_tankers'],
        'hormuz_chg28': week['hormuz_transits'] - week['hormuz_transits'].shift(28),
    })
    # PortWatch updates weekly, so assume a row is only known 7 days later
    out = out.shift(7).dropna()
    out.index.name = 'date'
    return out


def build_monthly():
    month_end = lambda s, how='last': getattr(s.resample('ME'), how)()

    wti_d = load_fred('DCOILWTICO', 'wti')['wti']
    brent_d = load_fred('DCOILBRENTEU', 'brent')['brent']
    df = pd.DataFrame({'wti': month_end(wti_d, 'mean'), 'brent': month_end(brent_d, 'mean')})
    df['wti_ret'] = np.log(df['wti']).diff()
    df['brent_ret'] = np.log(df['brent']).diff()
    df['brent_wti_spread'] = df['brent'] - df['wti']

    daily_ret = log_returns(wti_d)
    df['rv_month'] = daily_ret.resample('ME').std() * ANNUALIZE * 100

    # EIA weekly series -> last reading of each month (published within ~a week, so known at month end)
    eia = {'crude_stocks': 'WCESTUS1', 'gasoline_stocks': 'WGTSTUS1', 'spr_stocks': 'WCSSTUS1',
           'refinery_util': 'WPULEUS3', 'crude_production': 'WCRFPUS2'}
    for name, sid in eia.items():
        df[name] = month_end(load_eia(sid, name)[name])
    df['crude_stocks_chg'] = df['crude_stocks'].pct_change(fill_method=None)
    df['crude_stocks_seasonal_dev'] = seasonal_dev(df['crude_stocks']) / df['crude_stocks']
    df['gasoline_stocks_seasonal_dev'] = seasonal_dev(df['gasoline_stocks']) / df['gasoline_stocks']
    df['refinery_util_seasonal_dev'] = seasonal_dev(df['refinery_util'])
    df['spr_chg'] = df['spr_stocks'].pct_change(fill_method=None)
    df['crude_production_yoy'] = df['crude_production'].pct_change(12, fill_method=None)

    # Macro: released ~2-6 weeks after the period, so shift one month to what was known at month end.
    for name, sid, freq in [('cpi', 'CPIAUCSL', 'M'), ('indpro', 'INDPRO', 'M'),
                            ('unrate', 'UNRATE', 'M'), ('fed_funds', 'FEDFUNDS', 'M')]:
        s = period_end(load_fred(sid, name), freq)[name]
        df[name] = s.reindex(df.index).shift(1)
    gdp = period_end(load_fred('GDP', 'gdp'), 'Q')['gdp']
    df['gdp_yoy'] = gdp.pct_change(4, fill_method=None).reindex(df.index).ffill().shift(1)
    df['cpi_yoy'] = df['cpi'].pct_change(12, fill_method=None)
    df['indpro_yoy'] = df['indpro'].pct_change(12, fill_method=None)
    df['unrate_chg'] = df['unrate'].diff()
    df['fed_funds_chg'] = df['fed_funds'].diff()

    # Dollar: USD per EUR (1999+). The broad trade-weighted index only starts in 2006.
    eur = load_fred('DEXUSEU', 'usd_per_eur')['usd_per_eur']
    df['usd_per_eur_ret'] = np.log(month_end(eur, 'mean')).diff()

    # BLS CPI categories (via FRED), lagged one month like the other macro series
    for name, sid in [('cpi_energy', 'CPIENGSL'), ('cpi_gasoline', 'CUSR0000SETB01')]:
        s = period_end(load_fred(sid, name), 'M')[name].reindex(df.index).shift(1)
        df[f'{name}_yoy'] = s.pct_change(12, fill_method=None)

    # World Bank monthly prices: Dubai crude and natural gas (US Henry Hub, Europe)
    wb = load_worldbank().reindex(df.index)
    df['dubai_brent_spread'] = wb['dubai'] - wb['wb_brent']
    df['natgas_us_ret'] = np.log(wb['natgas_us']).diff()
    df['natgas_eu_ret'] = np.log(wb['natgas_eu']).diff()

    gpr = load_gpr_monthly()['gpr']
    gpr.index = gpr.index.to_period('M').to_timestamp(how='end').normalize()
    df['gpr'] = gpr.reindex(df.index)
    df['gpr_chg'] = np.log(df['gpr']).diff()

    df['target_wti_ret_next'] = df['wti_ret'].shift(-1)
    df['target_wti_up_next'] = np.where(df['target_wti_ret_next'].isna(), np.nan,
                                        (df['target_wti_ret_next'] > 0).astype(float))
    df['target_rv_next'] = df['rv_month'].shift(-1)

    # Levels kept for reference only (non-stationary: don't use as predictors).
    df = df.drop(columns=['crude_stocks', 'gasoline_stocks', 'spr_stocks', 'crude_production', 'cpi', 'indpro'])
    df = df.loc['2000-01-01':]
    df = df.dropna(subset=[c for c in df.columns if not c.startswith('target')])
    df = df[df['target_wti_ret_next'].notna()]
    df.index.name = 'date'
    return df


if __name__ == '__main__':
    print('Building daily dataset...')
    daily = build_daily()
    assert daily.index.is_monotonic_increasing and daily.index.is_unique
    assert daily.notna().all().all(), 'daily: no blanks expected'
    # target is the past-21-day vol stamped 21 trading days later
    daily.to_csv(f'{OUT}/oil_daily.csv')
    print(f'  Saved oil_daily.csv: {len(daily):,} days x {daily.shape[1]} columns, '
          f'{daily.index.min().date()} -> {daily.index.max().date()}')

    print('Building monthly dataset...')
    monthly = build_monthly()
    assert monthly.index.is_monotonic_increasing and monthly.index.is_unique
    assert monthly.notna().all().all(), 'monthly: no blanks expected'
    monthly.to_csv(f'{OUT}/oil_monthly.csv')
    print(f'  Saved oil_monthly.csv: {len(monthly):,} months x {monthly.shape[1]} columns, '
          f'{monthly.index.min().date()} -> {monthly.index.max().date()}')

    print('Building retail weekly dataset...')
    retail_all = build_retail()
    retail = retail_all.dropna()
    latest = retail_all.loc[retail_all.index > retail.index.max()]  # targets not known yet: what the app forecasts
    assert retail.index.is_monotonic_increasing and retail.notna().all().all()
    assert len(latest) <= 4 and latest.filter(like='target_').isna().all().all()
    retail.to_csv(f'{OUT}/retail_weekly.csv')
    latest.drop(columns=latest.filter(like='target_').columns).to_csv(f'{OUT}/retail_latest.csv')
    print(f'  Saved retail_latest.csv: {len(latest)} recent weeks with targets still pending')
    print(f'  Saved retail_weekly.csv: {len(retail):,} weeks x {retail.shape[1]} columns, '
          f'{retail.index.min().date()} -> {retail.index.max().date()}')

    print('Building Hormuz daily dataset...')
    hormuz = build_hormuz_daily()
    hormuz.to_csv(f'{OUT}/hormuz_daily.csv')
    print(f'  Saved hormuz_daily.csv: {len(hormuz):,} days, {hormuz.index.min().date()} -> {hormuz.index.max().date()}')

    print('Building STEO dataset (first run downloads ~200 monthly releases)...')
    steo = build_steo()
    assert steo.index.is_monotonic_increasing and steo.index.is_unique
    assert steo.notna().all().all(), 'steo: no blanks expected'
    steo.to_csv(f'{OUT}/steo_monthly.csv')
    print(f'  Saved steo_monthly.csv: {len(steo):,} months x {steo.shape[1]} columns, '
          f'{steo.index.min().date()} -> {steo.index.max().date()}')
