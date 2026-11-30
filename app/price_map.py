# AI-generated with Claude Code (Anthropic) from the team's prompts; tested as described in docs/AI_USAGE.md
"""The dashboard's main visual: regional oil prices on a world map, the routes between them with their price gaps,
and tanker traffic at each chokepoint. Built as HTML (shown with st.html) so the price cards sit on their routes,
as in the team's Claude Design board. No Streamlit imports, so it can be tested.
"""
import base64
import html
from pathlib import Path

import numpy as np
import pandas as pd

import model as M

W, H = 1310, 570                       # same projection as build_world_map.py
X = lambda lon: (lon + 112) * 5
Y = lambda lat: (72 - lat) * 5
LAND = Path(__file__).resolve().parent / 'assets' / 'world-land.svg'
# chokepoints labeled on the map: (short name, label offset x, y from the circle)
LABELS = {'Strait of Hormuz': ('Hormuz', 18, -10), 'Bab el-Mandeb Strait': ('Bab el-Mandeb', 16, -8), 'Suez Canal': ('Suez', 16, -18),
          'Cape of Good Hope': ('Cape of Good Hope', 16, -14), 'Kerch Strait': ('Kerch', 14, -34),
          'Malacca Strait': ('Malacca', -100, 22), 'Taiwan Strait': ('Taiwan', 16, -16), 'Luzon Strait': ('Luzon', 18, 0),
          'Bohai Strait': ('Bohai', -96, 8), 'Panama Canal': ('Panama', -104, -14)}
# fill, ring, label background, label text for each traffic status (red/orange/white/blue also differ in lightness)
LOOK = {'Severe slowdown': ('#B42318', '#7A271A', '#FEE4E2', '#7A271A'), 'Slowdown': ('#F79009', '#93370D', '#FEF0C7', '#7A2E0E'),
        'Normal': ('#FFFFFF', '#667085', '#FFFFFF', '#344054'), 'Busier': ('#1570EF', '#194185', '#D1E9FF', '#194185')}


def money(x: float, sign: bool = False) -> str:
    """$7.36, or +$7.36 / −$9.81 with sign=True."""
    s = '−' if round(x, 2) < 0 else ('+' if sign else '')   # -0.001 shows as $0.00, not −$0.00
    return f'{s}${abs(x):,.2f}'


def r2_text(r2: float) -> str:
    """0.32, or −0.14 with a real minus sign."""
    return f'{r2:.2f}'.replace('-', '−')


def pct(x: float) -> str:
    v = int(round(x))
    return '0%' if v == 0 else f'{"+" if v > 0 else "−"}{abs(v)}%'


def usual_gaps(data: M.Data) -> dict:
    """Each gap's 2019-2025 average: its usual level before the 2026 closure."""
    gaps = M.dubai_gaps(data).loc[:'2025-12-01']
    return {'brent_wti': data.weekly.loc[:'2025-12-31', 'brent_wti_gap'].mean(),
            'brent_dubai': gaps['brent_dubai_wb'].mean(), 'wti_dubai': gaps['wti_dubai_wb'].mean()}


def normal_ranges(data: M.Data) -> dict:
    """Each gap's normal range: its 10th to 90th percentile in 2019-2025. Outside it = wider or narrower than usual."""
    gaps = M.dubai_gaps(data).loc[:'2025-12-01']
    return {'brent_wti': data.weekly.loc[:'2025-12-31', 'brent_wti_gap'].quantile([0.1, 0.9]).tolist(),
            'brent_dubai': gaps['brent_dubai_wb'].quantile([0.1, 0.9]).tolist(),
            'wti_dubai': gaps['wti_dubai_wb'].quantile([0.1, 0.9]).tolist()}


# status -> chip background, chip text, card border
TONE = {'Wider than usual': ('#FEF0C7', '#93370D', '#FEC84B'),
        'Narrower than usual': ('#FEF0C7', '#93370D', '#FEC84B'), 'Normal range': ('#F2F4F7', '#344054', '#D0D5DD')}


def comparisons(data: M.Data, week, expected: dict | None = None, r2: dict | None = None,
                model_label: str = 'Model expects') -> list:
    """The three regional comparisons for a week, all described the same way (for the map cards and the what-if tiles).
    `expected` / `r2`: the model's expected gap and its out-of-fold R², keyed by gap ('brent_wti', 'brent_dubai_wb', ...);
    `model_label` names that number on the map cards ('Scenario' once the user has moved a slider).
    `moved` / `held`: in a scenario, the first price moves with the gap and the second is held at its real value."""
    week = pd.Timestamp(week)
    p = M.prices_for_week(data, week)
    wb = p['wb']
    usual, ranges = usual_gaps(data), normal_ranges(data)
    rows = [{'key': 'brent_wti', 'model_key': 'brent_wti', 'title': 'Brent − WTI', 'color': '#1D4ED8',
             'actual': p['brent_wti'],
             'source': f'Week ending {week:%b} {week.day}, {week.year} · FRED',
             'second_text': 'Single source (daily prices)',
             'prices': f'Brent {money(p["brent"])} − WTI {money(p["wti"])}', 'moved': 'Brent', 'held': ('WTI', p['wti'])}]
    if wb is not None:
        wb_brent, wti_month = wb['dubai'] + wb['gap'], wb['dubai'] + wb['wti_gap']
        rows += [{'key': 'brent_dubai', 'model_key': 'brent_dubai_wb', 'title': 'Brent − Dubai', 'color': '#B45309',
                  'actual': wb['gap'], 'source': f'{wb["month"]:%b %Y} avg · World Bank',
                  'second_text': 'Single source (monthly averages)',
                  'prices': f'Brent {money(wb_brent)} − Dubai {money(wb["dubai"])}', 'moved': 'Brent', 'held': ('Dubai', wb['dubai'])},
                 {'key': 'wti_dubai', 'model_key': 'wti_dubai_wb', 'title': 'WTI − Dubai', 'color': '#7F56D9',
                  'actual': wb['wti_gap'], 'source': f'{wb["month"]:%b %Y} avg · World Bank',
                  'second_text': 'Single source (monthly averages)',
                  'prices': f'WTI {money(wti_month)} − Dubai {money(wb["dubai"])}', 'moved': 'WTI', 'held': ('Dubai', wb['dubai'])}]
    for c in rows:
        low, high = ranges[c['key']]
        c['status'] = ('Wider than usual' if c['actual'] > high
                       else 'Narrower than usual' if c['actual'] < low else 'Normal range')
        c['usual'] = usual[c['key']]
        c['expected'] = None if expected is None else expected[c['model_key']]
        c['r2'] = None if r2 is None else r2[c['model_key']]
        c['model_label'] = model_label
    return rows


ONE_LINE = 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'   # card rows never wrap, so all three cards line up


def _comparison_card(left, top, c) -> str:
    """One comparison card; all three share this layout: name, actual, source, source note, model, usual + status."""
    chip_bg, chip_text, border = TONE[c['status']]
    model = '' if c['expected'] is None else (
        f'<div style="{ONE_LINE}font-size:12px;color:#344054;margin-top:2px">{c["model_label"]} <b>{money(c["expected"], True)}</b> '
        f'<span style="color:{"#067647" if c["r2"] >= 0.2 else "#B42318"}">· R² {r2_text(c["r2"])}</span></div>')
    return _div(left, top, f'width:224px;height:170px;box-sizing:border-box;padding:10px 12px;background:#FFFFFF;'
                f'border:2px solid {border};border-radius:12px;display:flex;flex-direction:column;gap:2px',
                f'<div style="display:flex;align-items:center;gap:6px;font-size:11px;font-weight:600;letter-spacing:0.06em;'
                f'text-transform:uppercase;color:#344054"><span style="width:10px;height:10px;border-radius:3px;'
                f'background:{c["color"]};display:inline-block"></span>{c["title"]}</div>'
                f'<div style="font-size:26px;font-weight:600;line-height:32px">{money(c["actual"], True)}</div>'
                f'<div style="{ONE_LINE}font-size:12px;color:#475467">{c["source"]}</div>'
                f'<div style="{ONE_LINE}font-size:12px;color:#344054">{c["second_text"]}</div>{model}'
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:auto;'
                f'font-size:12px;color:#475467"><span>usual {money(c["usual"])}</span><span style="padding:2px 8px;'
                f'border-radius:999px;font-weight:600;background:{chip_bg};color:{chip_text}">{c["status"]}</span></div>')


def _land() -> str:
    """The inside of world-land.svg (sea rectangle and land path), to draw under everything else."""
    svg = LAND.read_text()
    return svg[svg.index('>') + 1:svg.rindex('</svg>')]


def _polyline(points, style) -> str:
    xy = ' '.join(f'{X(lon):.1f},{Y(lat):.1f}' for lat, lon in points)
    return f'<polyline points="{xy}" fill="none" stroke-linecap="round" stroke-linejoin="round" {style}/>'


def _width(gap) -> float:
    return float(np.clip(1.5 + 0.4 * abs(gap), 2, 14))


def _div(left, top, style, inner) -> str:
    """An element placed on the map; positions are % of the map so it can shrink to fit narrower screens."""
    return f'<div style="position:absolute;left:{left / W * 100:.2f}%;top:{top / H * 100:.2f}%;{style}">{inner}</div>'


def price_map_html(data: M.Data, week, traffic: pd.Series | None = None, expected: dict | None = None,
                   r2: dict | None = None, selected: str | None = None, model_label: str = 'Model expects') -> str:
    """The map for one week, as an HTML string. `traffic`: what-if traffic (% vs normal) to draw instead of the week's;
    `expected` / `r2`: the models' expected gaps and their out-of-fold R² (see comparisons)."""
    week = pd.Timestamp(week)
    p = M.prices_for_week(data, week)
    wb = p['wb']
    actual_traffic, tankers, normal = data.traffic.loc[week], data.tankers.loc[week], data.normal.loc[week]
    traffic = actual_traffic if traffic is None else traffic
    size_base = data.normal.loc[:'2025-12-31', data.chokepoints].mean()

    svg = [_land(),
           _polyline(M.PRICE_ROUTES['Cape bypass'], 'stroke="#98A2B3" stroke-width="2.5" stroke-dasharray="6 6"'),
           _polyline([M.PRICE_HUBS['Dubai']] + M.CHINA_ROUTE_PATH, 'stroke="#B45309" stroke-width="3" stroke-dasharray="9 6"')]
    if wb is not None:
        svg.append(_polyline(M.PRICE_ROUTES['Brent-Dubai'], f'stroke="#B45309" stroke-width="{_width(wb["gap"]):.1f}"'))
    svg.append(_polyline(M.PRICE_ROUTES['Brent-WTI'], f'stroke="#1D4ED8" stroke-width="{_width(p["brent_wti"]):.1f}"'))

    divs = []
    for c in data.chokepoints:
        lat, lon = data.info.loc[c, ['lat', 'lon']]
        status = M.status_of(traffic[c])
        fill, ring, label_bg, label_text = LOOK[status]
        r = (10 + 12 * np.sqrt(size_base[c] / size_base.max())) / 2
        if c == selected:
            svg.append(f'<circle cx="{X(lon):.1f}" cy="{Y(lat):.1f}" r="{r + 6:.1f}" fill="none" stroke="#101828" stroke-width="3"/>')
        tip = (f'{c}: {pct(traffic[c])} vs normal ({status.lower()})' +
               (f', what-if (actually {pct(actual_traffic[c])})' if round(traffic[c]) != round(actual_traffic[c]) else
                f', {tankers[c]:.0f} tankers this week (normal {normal[c]:.0f})'))
        # circles are divs (not svg) so their hover note survives Streamlit's HTML sanitizer
        divs.append(_div(X(lon) - r, Y(lat) - r, f'width:{2 * r:.0f}px;height:{2 * r:.0f}px;box-sizing:border-box;'
                         f'border-radius:50%;background:{fill};border:2px solid {ring}', '').replace('<div ', f'<div title="{html.escape(tip)}" ', 1))
        if c in LABELS:
            short, dx, dy = LABELS[c]
            divs.append(_div(X(lon) + dx, Y(lat) + dy, f'white-space:nowrap;padding:3px 8px;border-radius:8px;font-size:12px;'
                             f'line-height:16px;background:{label_bg};border:1px solid {ring};color:{label_text}',
                             f'<b>{short}</b> {pct(traffic[c])}'))
    for hub in ['WTI', 'Brent', 'Dubai']:
        lat, lon = M.PRICE_HUBS[hub]
        svg.append(f'<circle cx="{X(lon):.1f}" cy="{Y(lat):.1f}" r="6" fill="#FFFFFF" stroke="#101828" stroke-width="4"/>')

    hub_style = 'width:176px;box-sizing:border-box;padding:8px 12px;background:#FFFFFF;border-radius:12px;border:2px solid '
    label = 'font-size:11px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:'
    price = 'font-size:22px;font-weight:600;line-height:28px'
    divs.append(_div(8, 112, hub_style + '#101828', f'<div style="{label}#475467">WTI · U.S. (Cushing)</div>'
                     f'<div style="{price}">{money(p["wti"])}</div>'))
    divs.append(_div(388, 0, hub_style + '#101828', f'<div style="{label}#475467">Brent · North Sea</div>'
                     f'<div style="{price}">{money(p["brent"])}</div>'))
    if wb is not None:
        divs.append(_div(852, 140, hub_style + '#101828', f'<div style="{label}#475467">Dubai · Persian Gulf</div>'
                         f'<div style="{price}">{money(wb["dubai"])} <span style="font-size:12px;font-weight:500;'
                         f'color:#475467">{wb["month"]:%b} avg</span></div>'))
    divs.append(_div(1106, 78, hub_style + '#B45309', f'<div style="{label}#93370D">China · buyer</div>'
                     '<div style="font-size:13px;font-weight:600">Pays Dubai-linked prices</div>'
                     '<div style="font-size:11px;color:#475467">no free Shanghai price</div>'))

    for (left, top), c in zip([(246, 196), (504, 214), (336, 384)], comparisons(data, week, expected, r2, model_label)):
        divs.append(_comparison_card(left, top, c))

    # land, routes and hub dots go in as one svg image: st.html strips inline <svg> but keeps a data-URI <img>
    picture = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
               + ''.join(svg) + '</svg>')
    src = 'data:image/svg+xml;base64,' + base64.b64encode(picture.encode()).decode()
    return (f'<div style="overflow-x:auto;border:1px solid #E4E7EC;border-radius:12px">'
            f'<div style="position:relative;width:100%;min-width:1100px;max-width:{W}px;aspect-ratio:{W}/{H};margin:0 auto;'
            f'font-family:Inter,sans-serif;color:#101828">'
            f'<img src="{src}" style="position:absolute;left:0;top:0;width:100%;height:100%" '
            f'alt="World map of regional oil prices, the routes between them and tanker traffic at chokepoints">'
            + ''.join(divs) + '</div></div>')
