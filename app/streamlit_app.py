# AI-generated with Claude Code (Anthropic) from the team's prompts; tested as described in docs/AI_USAGE.md
"""Chokepoint Watch: do shipping slowdowns show up in oil price gaps, and which chokepoints matter most?

Run from the repo root:  streamlit run app/streamlit_app.py
Plan and components: docs/DASHBOARD.md. Methods: notebooks/modeling.ipynb.
"""
import html
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import model as M
import price_map as PM

ASSETS = Path(__file__).resolve().parent / 'assets'  # logo and mark exported from the team's Figma file

st.set_page_config(page_title='Chokepoint Watch', page_icon=str(ASSETS / 'mark.svg'), layout='wide',
                   initial_sidebar_state='collapsed')
st.logo(str(ASSETS / 'logo.svg'), size='large', icon_image=str(ASSETS / 'mark.svg'))

# Design tokens (keep in sync with .streamlit/config.toml)
C = {'text': '#101828', 'muted': '#667085', 'grid': '#EAECF0', 'gray': '#98A2B3',
     'primary': '#1D4ED8', 'slow': '#B42318', 'busy': '#1D4ED8'}
STALE_AFTER_DAYS = 21
GAP = 'brent_wti_gap'
HORMUZ = 'Strait of Hormuz'
# world events -> their week, newest first ('Latest' and the peak-gap week are added once the data is loaded).
# The calm week has every major oil chokepoint within 15% of normal; the others are the week each event showed in the data.
HORMUZ_EVENT = 'Hormuz closure · Mar 2026'   # the first week its traffic was more than half below normal
EVENT_DATES = {HORMUZ_EVENT: '2026-03-06', 'Calm week · Jun 2025': '2025-06-06', 'Red Sea attacks · Feb 2024': '2024-02-16',
               'Kerch Strait shut · Aug 2023': '2023-08-18', 'Russia invades Ukraine · Mar 2022': '2022-03-04',
               'Ever Given blocks Suez · Mar 2021': '2021-03-26', 'COVID oil crash · Apr 2020': '2020-04-24'}
# the what-if sliders: Hormuz and China's main route first, then roughly west to east
SLIDER_ORDER = [HORMUZ, 'Malacca Strait', 'Bohai Strait', 'Makassar Strait', 'Bab el-Mandeb Strait', 'Suez Canal',
                'Cape of Good Hope', 'Gibraltar Strait', 'Bosporus Strait', 'Kerch Strait', 'Dover Strait', 'Oresund Strait',
                'Panama Canal', 'Yucatan Channel', 'Mona Passage', 'Windward Passage', 'Sunda Strait', 'Lombok Strait',
                'Taiwan Strait', 'Luzon Strait', 'Korea Strait', 'Tsugaru Strait', 'Mindoro Strait', 'Balabac Strait',
                'Ombai Strait', 'Torres Strait']

st.html("""<style>
[class*="st-key-card"] { background: #FFFFFF; }
[class*="st-key-card"] [data-testid="stMetricValue"] { font-size: 2rem; }
.block-container { padding-top: 2rem; max-width: 1400px; }
</style>""")


def day(d) -> str:
    """Nov 6, 2026 (works on every operating system)."""
    return f'{d:%b} {d.day}, {d.year}'


def pct(x: float) -> str:
    """+12%, -5% or 0% (never -0% or +0%)."""
    return '0%' if round(x) == 0 else f'{x:+.0f}%'


def short(name: str) -> str:
    """Strait of Hormuz -> Hormuz, Malacca Strait -> Malacca (canals, capes and passages keep their full name)."""
    return name.replace('Strait of ', '').replace(' Strait', '')


def usd(x: float) -> str:
    """Dollar amount for markdown text (an unescaped pair of $ would render as LaTeX)."""
    return f'\\${x:,.2f}'


# ---------------------------------------------------------------- data + models (cached)
def _data_version() -> tuple:
    """Changes whenever a data file is rebuilt, which refreshes the caches below."""
    files = sorted(M.DATA_DIR.glob('chokepoint*.csv')) + [M.RESULTS_DIR / 'experiments_07.csv']
    return tuple((p.name, p.stat().st_mtime_ns) for p in files)


@st.cache_resource(show_spinner=False)
def load(version: tuple) -> M.Data:
    return M.load_data()


@st.cache_resource(show_spinner='Fitting the models and ranking the chokepoints (first load only, about 20 seconds)…')
def compute(version: tuple) -> dict:
    d = load(version)
    return {'oof': M.out_of_fold(d.weekly, d.chokepoints),
            'importance': M.importance_table(d.weekly, d.chokepoints),
            'forests': M.gap_forests(d),
            'wide_prob': M.wide_gap_probabilities(d.weekly, d.chokepoints),
            'pca': M.pca_summary(d.weekly, d.chokepoints),
            'clusters': M.chokepoint_clusters(d.weekly, d.chokepoints)}


try:
    version = _data_version()
    data = load(version)
except (FileNotFoundError, ValueError, KeyError) as e:
    st.error(f'**The data files could not be loaded.** {e}\n\nRe-run `notebooks/get_data.ipynb`, '
             '`notebooks/modeling.ipynb` and `python build_chokepoint_locations.py`.', icon='🚫')
    st.stop()

weekly, info, chokepoints = data.weekly, data.info, data.chokepoints
weeks = list(weekly.index)
PEAK = f'Peak gap · {weekly[GAP].idxmax():%b %Y}'
EVENTS = {'Latest': weeks[-1], PEAK: weekly[GAP].idxmax(),
          **{label: min(weeks, key=lambda w: abs(w - pd.Timestamp(when))) for label, when in EVENT_DATES.items()}}
if sorted(SLIDER_ORDER) != sorted(chokepoints):
    st.error('The slider list does not match the chokepoints in the data; update SLIDER_ORDER in app/streamlit_app.py.')
    st.stop()

# ---------------------------------------------------------------- state and callbacks
if 'week' not in st.session_state:
    st.session_state['week'] = weeks[-1]
if 'chokepoint' not in st.session_state:
    st.session_state['chokepoint'] = HORMUZ


def nearest_week(when) -> pd.Timestamp:
    return min(weeks, key=lambda w: abs(w - pd.Timestamp(when)))


def jump_to_event(key: str):
    """Move the week to the chosen event (from either event picker) and show it selected in both."""
    choice = st.session_state.get(key)
    if choice is not None:
        st.session_state['week'] = EVENTS[choice]
        st.session_state.pop('sliders_week', None)   # reload the event's traffic even when it is already the chosen week
    st.session_state['event'] = st.session_state['event_whatif'] = choice


def on_week_slider():
    st.session_state['event'] = st.session_state['event_whatif'] = None  # the slider moved away from any event


def set_sliders(values: pd.Series):
    """Put every what-if slider at these traffic levels (% vs normal, kept within -100 to +100)."""
    for c in chokepoints:
        st.session_state[f'tr-{c}'] = int(np.clip(round(values[c]), -100, 100))


def on_timeline_click():
    """Clicking a point on the timeline picks that week."""
    points = st.session_state.get('timeline', {}).get('selection', {}).get('points', [])
    if points and points[0].get('x') is not None:
        st.session_state['week'] = nearest_week(points[0]['x'])
        st.session_state['event'] = st.session_state['event_whatif'] = None


with st.sidebar:
    st.caption('Do shipping slowdowns show up in oil price gaps, and which chokepoints matter most?')
    st.divider()
    latest = weeks[-1].date()
    st.caption(f'**Data:** IMF PortWatch (ship traffic), FRED / EIA (daily Brent and WTI). '
               f'Latest full week ends {day(latest)}.')
    st.caption('**Methods:** the three notebooks in the project repository.')
    st.caption('Educational project for DS 6021. Not financial advice.')

results = compute(version)
oof, importance, forests = results['oof'], results['importance'], results['forests']
wide_prob, pca, clusters = results['wide_prob'], results['pca'], results['clusters']

# ---------------------------------------------------------------- 1. the answer, first
closed = weekly[HORMUZ] < -50          # last week's Hormuz traffic more than half below normal (the model table's rows)
shut = data.traffic.loc[weekly.index, HORMUZ] < -50   # this week's: for shading the closure on charts
gap_closed, gap_open = weekly.loc[closed, GAP].mean(), weekly.loc[~closed, GAP].mean()
top, runner_up = importance.index[0], importance.index[1]
clear_winner = importance['permutation_rmse'].iloc[0] > 5 * importance['permutation_rmse'].iloc[1]
head, chip = st.columns([5, 1.3], vertical_alignment='top')
head.title(f'Only the {top} clearly moves the oil price gap' if clear_winner
           else f'The {top} moves the oil price gap most', anchor=False)
head.markdown(f':gray[When Hormuz tanker traffic was more than half below normal ({int(closed.sum())} weeks, '
              f'{weekly.index[closed].min():%b %Y}–{weekly.index[closed].max():%b %Y}), the gap between Brent (North Sea) '
              f'and WTI (U.S.) crude averaged {usd(gap_closed)} a barrel, against {usd(gap_open)} in other weeks. '
              f'Slowdowns at the other {len(chokepoints) - 1} chokepoints barely moved it.]')
stale = (date.today() - latest).days > STALE_AFTER_DAYS
chip.badge(f'Data through {day(latest)}', icon=':material/schedule:' if stale else ':material/check_circle:',
           color='orange' if stale else 'green')
if stale:
    st.warning(f'The latest data is from {day(latest)}. Re-run the get_data notebook to refresh it.', icon='⚠️')

week = st.session_state['week']
traffic_now = data.traffic.loc[week]          # this week's tanker traffic vs normal (%), per chokepoint
row = weekly.loc[week]
chokepoint = st.session_state['chokepoint']

# what-if sliders start at LAST week's traffic, the input the Brent-WTI forest predicts this week's gap from,
# and go back to it whenever the week changes
traffic_last = weekly.loc[week, chokepoints]
if st.session_state.get('sliders_week') != week:
    set_sliders(traffic_last)
    st.session_state['sliders_week'] = week
traffic_whatif = pd.Series({c: float(st.session_state[f'tr-{c}']) for c in chokepoints})
changed = traffic_whatif != traffic_last.clip(-100, 100).round()
edited = int(changed.sum())
expected = M.what_if(forests, traffic_whatif)                                   # the model, with the sliders' traffic
traffic_real = traffic_last.clip(-100, 100).round()
expected_real = M.what_if(forests, traffic_real)                                # the model, with the real traffic
r2 = {gap: f['r2'] for gap, f in forests.items()}
compare = PM.comparisons(data, week, expected, r2)
# a scenario starts from what really happened and adds the model's estimate of the user's changes
for c in compare:
    c['real_model'] = expected_real[c['model_key']]
    c['rmse'] = forests[c['model_key']]['rmse']
    c['effect'] = c['expected'] - c['real_model'] if edited else 0.0
    c['scenario'] = c['actual'] + c['effect']

# ---------------------------------------------------------------- 2. the map: prices, the routes between them, traffic
usual = PM.usual_gaps(data)
ranges = PM.normal_ranges(data)


def week_story(when) -> str:
    """One plain sentence on what the chosen week shows, written from the data."""
    gap, hormuz = weekly.loc[when, GAP], traffic_now[HORMUZ]
    slow = traffic_now[traffic_now < -15].sort_values()
    money = PM.money
    if edited:
        return (f'What-if: you changed tanker traffic at {edited} strait{"s" * (edited != 1)}. The circles and the card’s '
                f'scenario value show your settings; prices are still the actual prices for the week ending {day(when)}.')
    if when == EVENTS[PEAK]:
        return f'The widest Brent–WTI gap in the data: {money(gap)}, with Hormuz {abs(round(hormuz))}% below normal.'
    if when == EVENTS[HORMUZ_EVENT]:
        later = weekly.loc[when + pd.Timedelta(days=1):when + pd.Timedelta(weeks=12), GAP]
        return (f'The first week of the closure: Hormuz {abs(round(hormuz))}% below normal, while Brent–WTI was still '
                f'{money(gap)}; {(later.idxmax() - when).days // 7} weeks later it reached {money(later.max())}.')
    if when == EVENTS['Red Sea attacks · Feb 2024']:
        return (f'Ships avoided the Red Sea (Bab el-Mandeb {pct(traffic_now["Bab el-Mandeb Strait"])}) and went round Africa '
                f'(Cape {pct(traffic_now["Cape of Good Hope"])}). The Brent–WTI gap stayed near normal: {money(gap)}.')
    if when == EVENTS['Kerch Strait shut · Aug 2023']:
        return (f'Kerch Strait tanker traffic fell to zero ({pct(traffic_now["Kerch Strait"])}) during the Black Sea war. '
                f'The Brent–WTI gap barely moved: {money(gap)}.')
    if when == EVENTS['Russia invades Ukraine · Mar 2022']:
        return (f'A week after Russia invaded Ukraine (Feb 24, 2022): Kerch Strait traffic {pct(traffic_now["Kerch Strait"])} '
                f'and Brent at {money(row["brent"])}. The Brent–WTI gap rose to {money(gap)}, but Hormuz traffic was normal.')
    if when == EVENTS['Ever Given blocks Suez · Mar 2021']:
        return (f'The Ever Given blocked the Suez Canal for six days (Mar 23–29, 2021). Suez tanker traffic '
                f'{pct(traffic_now["Suez Canal"])} that week, yet the Brent–WTI gap stayed at {money(gap)}.')
    if when == EVENTS['COVID oil crash · Apr 2020']:
        return (f'Oil demand collapsed and WTI fell below zero on Apr 20, 2020. Traffic at most chokepoints was normal or above '
                f'(Suez {pct(traffic_now["Suez Canal"])}), yet the Brent–WTI gap shrank to {money(gap)}: gaps also move for '
                'reasons traffic can’t show.')
    lead = (f'Hormuz is {abs(round(hormuz))}% below normal. ' if hormuz < -50 else '')
    level = ('wider than usual' if gap > ranges['brent_wti'][1] else
             'narrower than usual' if gap < ranges['brent_wti'][0] else 'in its normal range')
    slowest = f' Slowest chokepoint: {slow.index[0]} ({pct(slow.iloc[0])}).' if len(slow) else ''
    return (f'{lead}The Brent–WTI gap is {money(gap)}, {level} (usual {money(usual["brent_wti"])}). '
            f'{len(slow)} of {len(chokepoints)} chokepoints are more than 15% below normal.{slowest}')


with st.container(border=True, key='card-map'):
    st.markdown(f'**Brent and WTI prices, the route between them, and tanker traffic** · :gray[week ending {day(week)}]')
    st.caption('Each price sits where it is set; the line between them is the sea route that links them, and '
               'the card on it is their price gap. Hover a circle for its traffic.')
    st.pills('Jump to', list(EVENTS), key='event', on_change=jump_to_event, args=('event',), label_visibility='collapsed')
    # the map shows this week's traffic, with any strait the user moved shown at its what-if value
    scenario_by_model = {c['model_key']: c['scenario'] for c in compare}
    st.html(PM.price_map_html(data, week, traffic=traffic_now.where(~changed, traffic_whatif) if edited else None,
                              expected=scenario_by_model if edited else expected, r2=r2,
                              model_label='Scenario' if edited else 'Model expects',
                              selected=chokepoint))
    story_bg, story_border = ('#FEF3F2', '#FDA29B') if row[GAP] > ranges['brent_wti'][1] and not edited else ('#F9FAFB', '#E4E7EC')
    st.html(f'<div style="padding:14px 16px;background:{story_bg};border:1px solid {story_border};border-radius:12px;'
            f'font-size:15px;line-height:22px">{html.escape(week_story(week))}</div>')
    dot = lambda color, ring: (f'<span style="display:inline-block;width:12px;height:12px;box-sizing:border-box;border-radius:50%;'
                               f'background:{color};border:2px solid {ring};vertical-align:-1px;margin-right:6px"></span>')
    line = lambda color, dash: (f'<span style="display:inline-block;width:22px;height:0;border-top:{"3px dashed" if dash else "4px solid"} '
                                f'{color};vertical-align:middle;margin-right:6px"></span>')
    st.html('<div style="display:flex;flex-direction:column;gap:6px;font-size:13px;color:#344054">'
            '<div style="display:flex;flex-wrap:wrap;gap:6px 16px"><b>Chokepoints, tanker traffic vs normal:</b>'
            + ''.join(f'<span>{dot(*PM.LOOK[s][:2])}{text}</span>' for s, text in [
                ('Severe slowdown', 'Severe slowdown (below −50%)'), ('Slowdown', 'Slowdown (−50% to −15%)'),
                ('Normal', 'Normal (±15%)'), ('Busier', 'Busier (above +15%)')])
            + '<span style="color:#475467">Bigger circles carry more tankers.</span></div>'
            '<div style="display:flex;flex-wrap:wrap;gap:6px 16px"><b>Routes:</b>'
            f'<span>{line("#1D4ED8", False)}Brent ↔ WTI, across the Atlantic</span>'
            f'<span>{line("#B45309", True)}China’s main oil route</span>'
            '<span style="color:#475467">Thicker line = wider price gap. Routes are illustrative.</span></div></div>')
    st.select_slider('Week ending', options=weeks, key='week', format_func=day, on_change=on_week_slider)

# ---------------------------------------------------------------- 3. what if a strait slows down? (sliders drive the forests)
RULER = {'brent_wti': (-5, 45)}   # $ a barrel, the tile's ruler


def scenario_tile(c: dict, edited: bool) -> str:
    """One what-if tile: the real gap, what the model expects, and the scenario (real gap + the model's change)."""
    lo, hi = RULER[c['key']]
    pos = lambda v: f'{min(100.0, max(0.0, (v - lo) / (hi - lo) * 100)):.1f}'
    m, label = PM.money, 'font-size:12px;color:#475467'
    big = 'font-family:\'Space Grotesk\',Inter,sans-serif;font-size:24px;font-weight:600;line-height:32px'
    eff, scen, model = c['effect'], c['scenario'], c['expected']
    tiny = abs(eff) < 0.005
    eff_color = '#475467' if not edited or tiny else ('#B42318' if eff > 0 else '#067647')
    held_name, held_price = c['held']
    lo_mark, hi_mark = min(c['actual'], scen), max(c['actual'], scen)
    cell = 'display:flex;flex-direction:column;min-width:0;padding-left:10px;border-left:1px solid #E4E7EC'
    return (
        f'<div style="flex:1 1 300px;min-width:0;padding:14px 16px;border:1px solid #E4E7EC;border-radius:12px;'
        f'background:#FFFFFF;display:flex;flex-direction:column;gap:10px">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><span style="display:flex;'
        f'align-items:center;gap:6px;font-size:11px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:#344054">'
        f'<span style="width:10px;height:10px;border-radius:3px;background:{c["color"]};display:inline-block"></span>{c["title"]}</span>'
        f'<span style="padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600;'
        f'background:{"#EFF4FF" if edited else "#F2F4F7"};color:{"#1D4ED8" if edited else "#344054"}">'
        f'{"Scenario" if edited else "Real traffic"}</span></div>'
        f'<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px">'
        f'<div style="display:flex;flex-direction:column;min-width:0"><span style="{label}">● Real gap</span>'
        f'<span style="{big}">{m(c["actual"], True)}</span></div>'
        f'<div style="{cell}"><span style="{label}">○ Model expects</span><span style="{big};color:#344054">{m(model, True)}</span></div>'
        f'<div style="{cell}"><span style="{label}">◆ Scenario gap</span><span style="{big};color:{c["color"] if edited else "#98A2B3"}">'
        f'{m(scen, True) if edited else "—"}</span></div></div>'
        f'<div style="font-size:13px;color:#344054">Effect of your changes: <b style="color:{eff_color}">'
        f'{("$0.00" if tiny else ("▲ " if eff > 0 else "▼ ") + m(eff, True)) if edited else "none yet"}</b> <span style="{label}">'
        f'{"(model with your traffic minus model with the real traffic; added to the real gap)" if edited else "(move a slider to build a scenario)"}'
        f'</span></div>'
        f'<div style="display:flex;flex-direction:column;gap:2px"><div style="position:relative;height:26px">'
        f'<div style="position:absolute;left:0;right:0;top:12px;height:2px;background:#EAECF0"></div>'
        f'<div style="position:absolute;left:{pos(0)}%;top:5px;width:1px;height:16px;background:#98A2B3"></div>'
        f'<div style="position:absolute;left:{pos(lo_mark)}%;width:{float(pos(hi_mark)) - float(pos(lo_mark)):.1f}%;top:11px;'
        f'height:4px;border-radius:2px;background:{c["color"]};opacity:0.45"></div>'
        f'<div style="position:absolute;left:{pos(model)}%;top:6px;width:14px;height:14px;margin-left:-7px;border-radius:50%;'
        f'background:#FFFFFF;border:2.5px solid #344054;box-sizing:border-box"></div>'
        f'<div style="position:absolute;left:{pos(c["actual"])}%;top:6px;width:14px;height:14px;margin-left:-7px;border-radius:50%;'
        f'background:#101828;border:2px solid #FFFFFF;box-sizing:border-box"></div>'
        + (f'<div style="position:absolute;left:{pos(scen)}%;top:5px;width:15px;height:15px;margin-left:-7.5px;'
           f'transform:rotate(45deg);background:{c["color"]};border:2px solid #FFFFFF;box-sizing:border-box"></div>' if edited else '')
        + f'</div><div style="display:flex;justify-content:space-between;{label}"><span>{m(lo)}</span>'
        f'<span>● real · ○ model{" · ◆ scenario" if edited else ""}</span><span>{m(hi)}</span></div></div>'
        f'<div style="font-size:14px"><b>{"Implied prices:" if edited else "Prices:"}</b> '
        f'{c["moved"]} {m(held_price + (scen if edited else c["actual"]))} · {held_name} {m(held_price)}{" (held)" if edited else ""}</div>'
        f'<div style="display:flex;flex-direction:column;gap:2px;padding-top:8px;border-top:1px dashed #D0D5DD">'
        f'<span style="{label}"><b style="color:#344054">What really happened</b> · {c["source"]}</span>'
        f'<span style="font-size:13px;color:#344054">{c["prices"]} = {m(c["actual"], True)}</span>'
        f'<span style="{label}">Model with the real traffic: {m(c["real_model"], True)} · typical miss {m(c["rmse"])} · R² on unseen data '
        f'<span style="color:{"#067647" if c["r2"] >= 0.2 else "#B42318"}">{PM.r2_text(c["r2"])}</span></span></div></div>')


with st.container(border=True, key='card-whatif'):
    head_col, button_col = st.columns([1.5, 1], vertical_alignment='top')
    head_col.markdown('**What if a strait slows down?**')
    head_col.caption('Pick a world event, then move any strait’s tanker traffic to build a scenario. The tile starts '
                     'from what really happened that week and adds the model’s estimate of your changes, so the scenario '
                     'gap, its marker and the implied prices move as you drag; the real prices and gap stay underneath. '
                     'Sliders start at last week’s traffic, the model’s input for this week. Model: a small random forest '
                     '(the modeling notebook, Part F).')
    b1, b2, b3 = button_col.columns(3)
    b1.button('All straits closed', on_click=set_sliders, args=(pd.Series(-100.0, index=chokepoints),), width='stretch')
    b2.button('Reset to the event', on_click=set_sliders, args=(traffic_last,), width='stretch')
    b3.button('All straits normal', on_click=set_sliders, args=(pd.Series(0.0, index=chokepoints),), width='stretch')
    st.pills('Start from a world event', list(EVENTS), key='event_whatif', on_change=jump_to_event, args=('event_whatif',))
    n_closed = int((traffic_whatif <= -95).sum())
    if edited:
        moved = [f'{n.replace("Strait of ", "").replace(" Strait", "")} {PM.pct(traffic_whatif[n])} (real {PM.pct(traffic_real[n])})'
                 for n in SLIDER_ORDER if changed[n]]
        status = ('#EFF4FF', '#B2CCFF', 'Your scenario:',
                  ' · '.join(moved[:4]) + (f' · and {len(moved) - 4} more' if len(moved) > 4 else ''))
    else:
        status = ('#F9FAFB', '#E4E7EC', 'Real traffic,', f'week ending {day(week)}. Move any slider below to build a scenario.')
    warn = (f'{n_closed} straits closed at once never happened in the data, so the model is guessing.'
            if n_closed >= 3 else '')
    st.html(f'<div style="display:flex;flex-wrap:wrap;gap:6px 12px;padding:12px 14px;border-radius:12px;background:{status[0]};'
            f'border:1px solid {status[1]};font-size:14px"><b>{status[2]}</b><span>{html.escape(status[3])}</span>'
            f'<span style="color:#B42318;font-weight:600">{warn}</span></div>')
    st.html('<div style="display:flex;flex-wrap:wrap;gap:12px">' + ''.join(scenario_tile(c, edited) for c in compare) + '</div>')
    st.caption('Under each slider: what closing that strait (−100%) would add to the Brent − WTI gap in your scenario. '
               '\\$0.00 means the model learned no effect for it.')
    effects = M.closing_effects(forests, traffic_whatif)
    md_money = lambda x: '\\$0.00' if abs(x) < 0.005 else ('+' if x > 0 else '−') + f'\\${abs(x):.2f}'
    columns = st.columns(4)
    for i, name in enumerate(SLIDER_ORDER):
        with columns[i % 4]:
            st.slider(name, -100, 100, key=f'tr-{name}', format='%d%%')
            e = effects.loc[name]
            st.caption('Already closed' if traffic_whatif[name] <= -100 else
                       f'Closing it: :blue[{md_money(e["brent_wti"])}]')

# ---------------------------------------------------------------- 4. our model vs the actual gap
GAP_LABELS = {'brent_wti': 'Brent − WTI'}
GAP_COLORS = {'brent_wti': C['primary']}
with st.container(border=True, key='card-model'):
    st.markdown('**Our model vs the actual gap**')
    st.caption('Each point is predicted by a forest that never saw that period’s quarter, so this is how well chokepoint '
               'traffic predicts the gap on unseen data.')
    choice = 'brent_wti'
    f = forests[choice]
    m1, m2, m3 = st.columns([1, 1, 2])
    m1.metric('R² on unseen data', PM.r2_text(f['r2']), help='1 = perfect, 0 = no better than always guessing the average.')
    m2.metric('Typical miss (RMSE)', f'${f["rmse"]:.2f}', f'vs ${f["baseline_rmse"]:.2f} guessing the average',
              delta_color='off', delta_arrow='off')
    verdict = ('Traffic explains a good part of this gap.' if f['r2'] >= 0.5 else
               'Traffic explains part of this gap.' if f['r2'] >= 0.2 else 'Traffic does no better than guessing the average.')
    freq = 'weekly, last week’s traffic at all 26 straits'
    good = f['r2'] >= 0.2
    m3.html(f'<div style="padding:12px 14px;border-radius:12px;border:1px solid {"#ABEFC6" if good else "#E4E7EC"};'
            f'background:{"#ECFDF3" if good else "#F9FAFB"}"><div style="font-size:15px;font-weight:600">{verdict}</div>'
            f'<div style="font-size:13px;color:#475467">Random forest (60 trees, depth ≤ 4), {freq} · '
            f'{len(f["actual"])} weeks</div></div>')
    fit = go.Figure()
    fit.add_vrect(x0=weekly.index[shut].min(), x1=weekly.index[shut].max(), fillcolor='#FEF3F2', line_width=0,
                  layer='below', annotation_text='Hormuz closed', annotation_position='top left',
                  annotation_font=dict(size=11, color=C['slow']))
    fit.add_scatter(x=f['actual'].index, y=f['actual'], name=f'Actual {GAP_LABELS[choice]}',
                    line=dict(color=GAP_COLORS[choice], width=2), hovertemplate='$%{y:.2f}')
    fit.add_scatter(x=f['oof'].index, y=f['oof'], name='Model (unseen data)',
                    line=dict(color=C['text'], width=1.8, dash='dash'), hovertemplate='$%{y:.2f}')
    fit.add_vline(x=week, line_color=C['text'], line_width=1.5)
    fit.add_hline(y=0, line_color=C['gray'], line_width=1)
    fit.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0), hovermode='x unified',
                      legend=dict(orientation='h', yanchor='bottom', y=1.0, xanchor='right', x=1, entrywidth=230),
                      yaxis=dict(tickformat='$,.0f', gridcolor=C['grid']))
    st.plotly_chart(fit, config={'displayModeBar': False})

    # model vs reality at each world event: the actual gap and the out-of-fold prediction for the event's week
    rows = [{'name': label.split(' · ')[0], 'period': f'week ending {day(when)}', 'actual': f['actual'][when],
             'pred': f['oof'][when], 'chosen': when == week} for label, when in EVENTS.items()]
    st.markdown(f'**Model vs reality at each world event** · :gray[{GAP_LABELS[choice]}]')
    st.caption('Filled dot: the actual gap. Open dot: what the model predicted without ever seeing that period. The line '
               'is the miss, red when it is more than \\$5. These honest test predictions can differ from the what-if '
               'tiles, which use the model trained on all the data.')
    events_fig = go.Figure()
    for i, r in enumerate(rows):
        miss = r['pred'] - r['actual']
        events_fig.add_scatter(x=[r['actual'], r['pred']], y=[i, i], mode='lines', showlegend=False, hoverinfo='skip',
                               line=dict(color=C['slow'] if abs(miss) > 5 else C['gray'], width=3))
        events_fig.add_annotation(x=1.0, xref='paper', xanchor='left', y=i, showarrow=False, font=dict(size=12,
                                  color=C['slow'] if abs(miss) > 5 else C['muted']),
                                  text=f'{PM.money(r["actual"], True)} → {PM.money(r["pred"], True)}<br>'
                                       + ('on target' if abs(miss) < 0.005 else f'model {PM.money(abs(miss))} too {"high" if miss > 0 else "low"}'))
        if r['chosen']:
            events_fig.add_hrect(y0=i - 0.45, y1=i + 0.45, fillcolor='#EFF4FF', line_width=0, layer='below')
    ys = list(range(len(rows)))
    events_fig.add_scatter(x=[r['actual'] for r in rows], y=ys, mode='markers', name='Actual gap',
                           marker=dict(size=13, color=GAP_COLORS[choice]),
                           customdata=[[r['name'], r['period']] for r in rows],
                           hovertemplate='%{customdata[0]}, %{customdata[1]}: actual $%{x:.2f}<extra></extra>')
    events_fig.add_scatter(x=[r['pred'] for r in rows], y=ys, mode='markers', name='Model (unseen data)',
                           marker=dict(size=12, color='#FFFFFF', line=dict(color=C['text'], width=2.5)),
                           customdata=[[r['name'], r['period']] for r in rows],
                           hovertemplate='%{customdata[0]}, %{customdata[1]}: model $%{x:.2f}<extra></extra>')
    events_fig.add_vline(x=0, line_color=C['gray'], line_dash='dot', line_width=1)
    # fixed margins: Plotly measures labels before the app's font loads, so automatic margins clip them
    events_fig.update_layout(height=40 + 46 * len(rows), margin=dict(l=190, r=190, t=10, b=0), hovermode='closest',
                             showlegend=False,
                             xaxis=dict(tickformat='$,.0f', gridcolor=C['grid'], zeroline=False),
                             yaxis=dict(tickvals=ys, autorange='reversed', showgrid=False, automargin=False,
                                        ticktext=[f'<b>{r["name"]}</b>' if r['chosen'] else r['name'] for r in rows]))
    st.plotly_chart(events_fig, config={'displayModeBar': False})

# ---------------------------------------------------------------- 5. the gap over time (click to pick a week) and the ranking
chart_col, rank_col = st.columns([3, 2])
with chart_col, st.container(border=True, key='card-gaps', height='stretch'):
    st.markdown('**The gap over time** · :gray[click a point to pick that week]')
    timeline = go.Figure()
    timeline.add_vrect(x0=weekly.index[shut].min(), x1=weekly.index[shut].max(), fillcolor='#FEF3F2', line_width=0,
                       layer='below', annotation_text='Hormuz closed', annotation_position='top left',
                       annotation_font=dict(size=11, color=C['slow']))
    timeline.add_scatter(x=weekly.index, y=weekly[GAP], name='Brent − WTI (weekly)', line=dict(color=C['primary'], width=1.8),
                         hovertemplate='Week ending %{x|%b %d, %Y}: $%{y:.2f}<extra>Brent − WTI</extra>')
    timeline.add_vline(x=week, line_color=C['text'], line_width=1.5)
    timeline.add_hline(y=0, line_color=C['gray'], line_width=1)
    timeline.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0), dragmode=False, hovermode='closest',
                           clickmode='event+select', legend=dict(orientation='h', yanchor='top', y=-0.1, x=0, font=dict(size=11)),
                           yaxis=dict(tickformat='$,.0f', gridcolor=C['grid']), xaxis=dict(showgrid=False))
    st.plotly_chart(timeline, key='timeline', on_select=on_timeline_click, selection_mode='points',
                    config={'displayModeBar': False})
    st.caption('Brent − WTI, weekly average of daily prices (EIA, via FRED).')

with rank_col, st.container(border=True, key='card-rank', height='stretch'):
    st.markdown('**Which chokepoints move the gap?**')
    st.caption(f'How much worse the random forest predicts the Brent–WTI gap when one chokepoint’s traffic is shuffled '
               f'($ a barrel). Top 5 of {len(chokepoints)}.')
    top5 = importance['permutation_rmse'].head(5)
    st.html('<div style="display:flex;flex-direction:column;gap:12px;font-size:14px">' + ''.join(
        f'<div><div style="display:flex;justify-content:space-between"><span style="font-weight:{600 if i == 0 else 400}">{name}</span>'
        f'<span style="font-weight:600;color:{C["slow"] if i == 0 else C["muted"]}">+${v:.2f}</span></div>'
        f'<div style="height:10px;background:#F2F4F7;border-radius:6px;margin-top:4px"><div style="width:{max(v / top5.iloc[0] * 100, 1):.1f}%;'
        f'height:10px;border-radius:6px;background:{C["slow"] if i == 0 else C["muted"]}"></div></div></div>'
        for i, (name, v) in enumerate(top5.items())) + '</div>')
    st.caption(f'Lasso keeps {top} in {importance.loc[top, "lasso_kept_pct"]:.0f}% of 300 resamples of quarters. '
               'Details in “Which chokepoints matter?” below.')

# ---------------------------------------------------------------- 6. details for one chokepoint
with st.container(border=True, key='card-detail'):
    pick_col, chart_col2 = st.columns([1, 2.2])
    with pick_col:
        st.selectbox('Chokepoint', sorted(chokepoints), key='chokepoint', help='It gets a dark ring on the map.')
        facts = info.loc[chokepoint]
        imp = importance.loc[chokepoint]
        rank = int(imp['rank'])
        if rank == 1 and clear_winner:
            st.badge(f'Matters most · rank 1 of {len(chokepoints)}', color='red', icon=':material/priority_high:')
        elif imp['lasso_kept_pct'] >= 50:
            st.badge(f'Small effect · rank {rank} of {len(chokepoints)}', color='orange')
        else:
            st.badge(f'Little or no effect · rank {rank} of {len(chokepoints)}', color='gray')
        tags = [facts['region'], facts['passage_type']]
        tags += ['EIA oil chokepoint'] if facts['eia_oil_chokepoint'] == 'Yes' else []
        tags += ['On China’s oil routes'] if facts['china_oil_route'] == 'Yes' else []
        st.caption(' · '.join(tags))
        st.markdown(f'Week ending {day(week)}: **{pct(traffic_now[chokepoint])}** vs normal '
                    f'({M.status_of(traffic_now[chokepoint]).lower()}), {data.tankers.loc[week, chokepoint]:.0f} tankers.')
        st.caption(f'Lasso kept it in **{imp["lasso_kept_pct"]:.0f}%** of 300 resamples; correlation with the '
                   f'Brent–WTI gap {imp["corr_with_gap"]:+.2f}.')
    with chart_col2:
        detail = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.5, 0.5])
        detail.add_scatter(x=data.traffic.index, y=data.traffic[chokepoint], name='Traffic vs normal (%)', showlegend=False,
                           line=dict(color=C['slow'], width=1.5), row=1, col=1, hovertemplate='%{y:+.0f}%')
        detail.add_scatter(x=weekly.index, y=weekly[GAP], name='Brent − WTI (weekly)', line=dict(color=C['primary'], width=1.5),
                           row=2, col=1, hovertemplate='$%{y:.2f}')
        detail.add_vline(x=week, line_dash='dot', line_color=C['muted'])
        detail.add_hline(y=0, line_color=C['gray'], line_width=1, row=1, col=1)
        detail.add_hline(y=0, line_color=C['gray'], line_width=1, row=2, col=1)
        detail.update_yaxes(title_text='tankers', ticksuffix='%', gridcolor=C['grid'], row=1, col=1)
        detail.update_yaxes(title_text='price gap', tickformat='$,.0f', gridcolor=C['grid'], row=2, col=1)
        detail.update_layout(height=360, margin=dict(l=0, r=0, t=6, b=0), hovermode='x unified',
                             legend=dict(orientation='h', yanchor='top', y=-0.12, x=0, font=dict(size=11)))
        st.plotly_chart(detail, config={'displayModeBar': False})

# ---------------------------------------------------------------- 7. five tabs, named as questions
tabs_card = st.container(border=True, key='card-tabs')
matter_tab, wide_tab, together_tab, china_tab, how_tab = tabs_card.tabs([
    'Which chokepoints matter?', 'Is the gap unusually wide?', 'Do chokepoints move together?', 'What about China?',
    'How do we know?'])
model_tab = method_tab = how_tab   # model results first, then method and data, in the same tab
log = data.experiments

with matter_tab:
    top = importance.iloc[0]
    second = importance.iloc[1]
    st.markdown(f'**{importance.index[0]} is the chokepoint that matters.** Shuffling its traffic makes the random forest '
                f'{usd(top["permutation_rmse"])} a barrel less accurate; the next one ({importance.index[1]}) costs '
                f'{usd(second["permutation_rmse"])}.')
    a, b = st.columns(2)
    by_kept = importance.sort_values('lasso_kept_pct', ascending=False).head(10)[::-1]
    fig_kept = go.Figure(go.Bar(x=by_kept['lasso_kept_pct'], y=by_kept.index, orientation='h', marker_color=C['primary'],
                                hovertemplate='%{y}: kept in %{x:.0f}% of resamples<extra></extra>'))
    fig_kept.update_layout(height=340, margin=dict(l=0, r=10, t=30, b=0),
                           title=dict(text='How often Lasso keeps each chokepoint (300 resamples of quarters)', font=dict(size=14)),
                           xaxis=dict(ticksuffix='%', range=[0, 100], gridcolor=C['grid']))
    a.plotly_chart(fig_kept, config={'displayModeBar': False})
    by_perm = importance.head(10)[::-1]
    fig_perm = go.Figure(go.Bar(x=by_perm['permutation_rmse'], y=by_perm.index, orientation='h', marker_color=C['primary'],
                                hovertemplate='%{y}: +$%{x:.2f} error when shuffled<extra></extra>'))
    fig_perm.update_layout(height=340, margin=dict(l=0, r=10, t=30, b=0),
                           title=dict(text='Extra error when a chokepoint’s traffic is shuffled ($ per barrel)', font=dict(size=14)),
                           xaxis=dict(tickprefix='$', gridcolor=C['grid']))
    b.plotly_chart(fig_perm, config={'displayModeBar': False})
    st.markdown('**Using only some chokepoints** (error on quarters the model never saw; lower is better)')
    groups_table = (log[log['Part'].str.startswith('C:')][['Model', 'How many', 'Random forest RMSE', 'Lasso RMSE']]
                    .rename(columns={'Model': 'Chokepoints used', 'How many': 'Count'}).set_index('Chokepoints used'))
    st.dataframe(groups_table, column_config={
        'Count': st.column_config.NumberColumn(format='%d'),
        'Random forest RMSE': st.column_config.NumberColumn(format='$%.2f'),
        'Lasso RMSE': st.column_config.NumberColumn(format='$%.2f')})
    st.caption('Without Hormuz, Lasso is no better than predicting the average gap every week (the last row).')

with wide_tab:   # classification (the modeling notebook, Part B)
    is_wide = weekly['gap_is_wide']
    st.markdown(f'**Can tanker traffic warn of an unusually wide gap?** A week is “wide” when the gap is above '
                f'{usd(weekly.loc[is_wide == 0, GAP].max())}, the 75th percentile of 2019–2025: {int(is_wide.sum())} of '
                f'{len(weekly)} weeks. Each week’s probability comes from a classifier that never saw that week’s quarter.')
    pick_col, slide_col = st.columns([1, 2])
    classifier = pick_col.selectbox('Classifier', [name for name in wide_prob.columns if not name.startswith('Baseline')],
                                    key='classifier', help='The notebook selected the random forest on validation log loss.')
    threshold = slide_col.slider('Flag a week as wide when its probability is above', 0.10, 0.90, 0.50, 0.05,
                                 key='wide_threshold')
    alarm = M.alarm_scores(is_wide, wide_prob[classifier], threshold)
    never = M.alarm_scores(is_wide, wide_prob['Baseline (class frequencies)'])   # the baseline never flags a week
    cols = st.columns(4)
    cols[0].metric('Accuracy', f'{alarm["accuracy"]:.0%}', f'baseline {never["accuracy"]:.0%}', delta_color='off',
                   delta_arrow='off', border=True)
    cols[1].metric('Wide weeks caught', f'{alarm["recall"]:.0%}', f'{alarm["tp"]} of {alarm["tp"] + alarm["fn"]}',
                   delta_color='off', delta_arrow='off', border=True)
    cols[2].metric('False alarms', f'{alarm["fp"]}', f'of {alarm["fp"] + alarm["tn"]} normal weeks', delta_color='off',
                   delta_arrow='off', border=True)
    cols[3].metric('Log loss', f'{alarm["log_loss"]:.3f}', f'baseline {never["log_loss"]:.3f}', delta_color='off',
                   delta_arrow='off', border=True)
    a, b = st.columns([1, 2])
    counts = [[alarm['tn'], alarm['fp']], [alarm['fn'], alarm['tp']]]
    matrix = go.Figure(go.Heatmap(z=counts, x=['Predicted normal', 'Predicted wide'], y=['Actually normal', 'Actually wide'],
                                  text=counts, texttemplate='%{text}', textfont=dict(size=18), showscale=False,
                                  colorscale=[[0, '#EFF4FF'], [1, C['primary']]], hoverinfo='skip'))
    matrix.update_layout(height=300, margin=dict(l=0, r=10, t=30, b=0), yaxis=dict(autorange='reversed'),
                         title=dict(text='Weeks by what was predicted and what happened', font=dict(size=14)))
    a.plotly_chart(matrix, config={'displayModeBar': False})
    chance = go.Figure()
    chance.add_scatter(x=wide_prob.index, y=wide_prob[classifier], name='Predicted chance of a wide gap',
                       line=dict(color=C['primary'], width=1.5), hovertemplate='%{y:.0%}')
    chance.add_scatter(x=wide_prob.index[is_wide == 1], y=wide_prob.loc[is_wide == 1, classifier], mode='markers',
                       name='Weeks that were wide', marker=dict(color=C['slow'], size=5), hovertemplate='%{y:.0%}')
    chance.add_hline(y=threshold, line_dash='dash', line_color=C['text'], line_width=1)
    chance.update_layout(height=300, margin=dict(l=0, r=0, t=30, b=0), hovermode='x unified',
                         title=dict(text='Predicted chance each week; dots above the dashed line were caught', font=dict(size=14)),
                         legend=dict(orientation='h', yanchor='top', y=-0.12, x=0, font=dict(size=11)),
                         yaxis=dict(tickformat='.0%', range=[0, 1], gridcolor=C['grid']))
    b.plotly_chart(chance, config={'displayModeBar': False})
    st.caption(f'**A weak alarm.** Many wide weeks had nothing to do with shipping: 2022 alone had '
               f'{int(is_wide.loc["2022"].sum())}. Lowering the threshold catches more wide weeks but raises more false alarms.')
    st.markdown('**All 7 candidates from the modeling notebook** (chosen on validation log loss; lower is better)')
    st.dataframe(log[log['Part'] == 'B: classification (validation)']
                 [['Model', 'Validation accuracy', 'Validation macro F1', 'Validation log loss']]
                 .assign(**{'Validation accuracy': lambda t: t['Validation accuracy'] * 100})
                 .sort_values('Validation log loss').set_index('Model'),
                 column_config={'Validation accuracy': st.column_config.NumberColumn(format='%.0f%%'),
                                'Validation macro F1': st.column_config.NumberColumn(format='%.2f'),
                                'Validation log loss': st.column_config.NumberColumn(format='%.3f')})

with together_tab:   # unsupervised learning (the modeling notebook, Parts D and E)
    st.markdown('**Do chokepoints slow down together?** If they did, a few shared patterns could stand in for all '
                f'{len(chokepoints)}. They mostly don’t: each chokepoint moves on its own.')
    pca_col, kmeans_col = st.columns(2)
    with pca_col:
        st.markdown('**PCA** · shared patterns in the weekly traffic')
        m1, m2 = st.columns(2)
        m1.metric('Components for 80% of the variance', f'{pca["n_for_80"]} of {len(chokepoints)}', border=True)
        m2.metric('The first component explains', f'{pca["share"][0]:.1f}%', border=True)
        numbers = list(range(1, len(chokepoints) + 1))
        scree = go.Figure(go.Bar(x=numbers, y=pca['share'], name='Each component', marker_color=C['gray'],
                                 hovertemplate='PC%{x}: %{y:.1f}%<extra></extra>'))
        scree.add_scatter(x=numbers, y=pca['cumulative'], name='Cumulative', line=dict(color=C['primary'], width=1.8),
                          hovertemplate='First %{x}: %{y:.0f}%<extra></extra>')
        scree.add_hline(y=80, line_dash='dash', line_color=C['text'], line_width=1)
        scree.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0),
                            legend=dict(orientation='h', yanchor='top', y=-0.2, x=0, font=dict(size=11)),
                            xaxis=dict(title='component'), yaxis=dict(ticksuffix='%', gridcolor=C['grid']))
        st.plotly_chart(scree, config={'displayModeBar': False})
        leaders = pca['loadings']['PC1'].abs().nlargest(5).index
        closest = pca['corr_with_gap'].abs().idxmax()
        st.caption(f'Largest weights in the first component: {", ".join(short(n) for n in leaders)}. The component '
                   f'most related to the gap is {closest} (correlation {pca["corr_with_gap"][closest]:+.2f}). Because the signal '
                   'sits in one chokepoint and not in a shared pattern, regression on components does worse than Lasso.')
    with kmeans_col:
        st.markdown('**k-means** · groups of chokepoints whose traffic rises and falls together')
        k = st.slider('Number of clusters (k)', min(clusters), max(clusters), 4, key='k')
        group = clusters[k]
        m1, m2 = st.columns(2)
        m1.metric('Silhouette score', f'{group["silhouette"]:.2f}', 'near 0 means loose groups', delta_color='off',
                  delta_arrow='off', border=True)
        m2.metric('R² from the cluster averages', f'{group["r2"]:.2f}',
                  f'{M.score(weekly[GAP], oof["Lasso"])["r2"]:.2f} with Lasso on all {len(chokepoints)}', delta_color='off',
                  delta_arrow='off', border=True)
        by_k = go.Figure(go.Scatter(x=list(clusters), y=[clusters[n]['silhouette'] for n in clusters], mode='lines+markers',
                                    line=dict(color=C['gray'], width=1.8), hovertemplate='k = %{x}: %{y:.3f}<extra></extra>',
                                    marker=dict(size=[14 if n == k else 7 for n in clusters],
                                                color=[C['primary'] if n == k else C['gray'] for n in clusters])))
        by_k.update_layout(height=220, margin=dict(l=0, r=0, t=10, b=0), xaxis=dict(title='k', dtick=1),
                           yaxis=dict(title='silhouette', range=[0, 0.25], gridcolor=C['grid']))
        st.plotly_chart(by_k, config={'displayModeBar': False})
        silhouettes = [clusters[n]['silhouette'] for n in clusters]
        st.caption(f'No k gives clean groups: the silhouette score stays between {min(silhouettes):.2f} and '
                   f'{max(silhouettes):.2f}, far from 1.')
    of, traffic = group['cluster_of'], group['traffic']
    members = pd.DataFrame({'Chokepoints': of.groupby(of).apply(lambda s: ', '.join(short(n) for n in s.index)),
                            'Traffic vs normal, 2024': traffic.loc['2024'].mean().map(pct),
                            'Traffic vs normal, since Mar 2026': traffic.loc['2026-03':].mean().map(pct),
                            'Correlation with the gap': traffic.corrwith(weekly[GAP]).map('{:+.2f}'.format)})
    members.index = [f'Cluster {n + 1}' for n in members.index]
    st.table(members)   # a table, not a dataframe, so the long lists of chokepoints wrap and stay readable
    st.caption(f'Hormuz sits in cluster {of[HORMUZ] + 1} with {int((of == of[HORMUZ]).sum()) - 1} other chokepoints. '
               'Averaging it with them washes out its signal, so clustering describes the traffic but does not predict the gap.')

with model_tab:
    scores = {name: M.score(weekly[GAP], oof[name]) for name in oof.columns}
    st.markdown('**How well do the models predict weeks they never saw?** Each week is predicted by a model trained '
                'without that week’s quarter.')
    cols = st.columns(4)
    for col, name in zip(cols, ['Baseline (average gap)', 'Random forest', 'Tree (depth 2)', 'Lasso']):
        col.metric(name, f'R² {scores[name]["r2"]:.2f}', f'RMSE ${scores[name]["rmse"]:.2f}', delta_color='off',
                   delta_arrow='off', border=True)
    fit = go.Figure()
    fit.add_scatter(x=weekly.index, y=weekly[GAP], name='Actual gap', line=dict(color=C['text'], width=1.8),
                    hovertemplate='$%{y:.2f}')
    fit.add_scatter(x=oof.index, y=oof['Random forest'], name='Random forest (out-of-fold)',
                    line=dict(color=C['primary'], width=1.8), hovertemplate='$%{y:.2f}')
    fit.add_scatter(x=oof.index, y=oof['Baseline (average gap)'], name='Baseline (average gap)',
                    line=dict(color=C['gray'], width=1.2, dash='dot'), hovertemplate='$%{y:.2f}')
    fit.add_vline(x=week, line_dash='dot', line_color=C['muted'])
    fit.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0), hovermode='x unified',
                      legend=dict(orientation='h', yanchor='bottom', y=1.0, xanchor='right', x=1),
                      yaxis=dict(tickprefix='$', gridcolor=C['grid']))
    st.plotly_chart(fit, config={'displayModeBar': False})
    s_closed = M.score(weekly.loc[closed, GAP], oof.loc[closed, 'Random forest'])['rmse']
    b_closed = M.score(weekly.loc[closed, GAP], oof.loc[closed, 'Baseline (average gap)'])['rmse']
    s_open = M.score(weekly.loc[~closed, GAP], oof.loc[~closed, 'Random forest'])['rmse']
    b_open = M.score(weekly.loc[~closed, GAP], oof.loc[~closed, 'Baseline (average gap)'])['rmse']
    st.caption(f'Almost all of the gain comes from the {int(closed.sum())} weeks when Hormuz was closed: error '
               f'{usd(s_closed)} vs {usd(b_closed)} for the baseline. In the other weeks it is {usd(s_open)} vs {usd(b_open)}.')
    st.markdown('**All 19 candidates from the modeling notebook** (chosen on the validation set; lower RMSE is better)')
    candidates = (log[log['Part'] == 'A: regression (validation)'][['Model', 'Fitting RMSE', 'Validation RMSE', 'Validation R2']]
                  .sort_values('Validation RMSE').set_index('Model'))
    st.dataframe(candidates, height=280, column_config={
        'Fitting RMSE': st.column_config.NumberColumn(format='$%.2f'),
        'Validation RMSE': st.column_config.NumberColumn(format='$%.2f'),
        'Validation R2': st.column_config.NumberColumn('Validation R²', format='%.2f')})
    final_test = log[log['Part'] == 'A: regression (final test)'].set_index('Model')['Test RMSE']
    st.caption(f'The one final test set happened to hold spring 2026, when the gap swung wildly while Hormuz stayed closed. '
               f'There the selected model scored {usd(final_test.iloc[0])} vs {usd(final_test.iloc[1])} for the baseline: '
               'no gain. That is why we also report the check across all five quarter-groups above.')
    benchmark = log[log['Part'] == 'A: benchmark without traffic (5-fold)'].set_index('Model')
    if "Last week's gap (no traffic)" in benchmark.index:
        momentum = benchmark.loc["Last week's gap (no traffic)"]
        st.caption(f'**For scale:** simply using last week’s gap scores R² {momentum["Out-of-fold R2"]:.2f} (typical miss '
                   f'{usd(momentum["Out-of-fold RMSE"])}), better than any traffic model, because the gap moves slowly. Traffic '
                   'answers our question, whether slowdowns show up in the gap; it isn’t the best way to forecast it.')

with china_tab:
    st.markdown('**China’s oil routes.** China is the world’s largest crude importer, and much of its oil comes '
                'through Hormuz, then Malacca (or Lombok, Makassar and Sunda), then the Taiwan or Luzon straits and Bohai.')
    st.markdown(f'**China’s route chokepoints, week ending {day(week)}**')
    china_names = [c for c in chokepoints if info.loc[c, 'china_oil_route'] == 'Yes']
    china_now = traffic_now[china_names].sort_values()
    bars = go.Figure(go.Bar(x=china_now.values, y=china_now.index, orientation='h',
                            marker_color=[C['slow'] if v < 0 else C['busy'] for v in china_now.values],
                            text=[pct(v) for v in china_now.values], textposition='outside', cliponaxis=False,
                            hovertemplate='%{y}: %{x:+.0f}% vs normal<extra></extra>'))
    bars.update_layout(height=280, margin=dict(l=0, r=30, t=6, b=0),
                       xaxis=dict(ticksuffix='%', gridcolor=C['grid'], title='tankers vs normal'))
    st.plotly_chart(bars, config={'displayModeBar': False})
    closure = data.traffic.loc['2026-03-01':, china_names].mean()
    st.caption(f'On average since Hormuz closed (March 2026): Malacca {pct(closure["Malacca Strait"])}, Bohai '
               f'{pct(closure["Bohai Strait"])}, Luzon {pct(closure["Luzon Strait"])}, Makassar '
               f'{pct(closure["Makassar Strait"])}. China’s routes rerouted rather than stopped.')

with method_tab:
    st.divider()
    st.markdown(f"""
**The question.** Do slowdowns at the world's shipping chokepoints show up in the price gaps between regional oils, and
which chokepoints matter most?

**The answer.** Mostly no, with one big exception: the Strait of Hormuz. When it closed in 2026, the Brent–WTI gap more
than doubled. Other slowdowns, including the 2024 Red Sea crisis, left the gap unchanged.

**The data.**
- **Ship traffic:** daily tanker counts at 28 chokepoints from IMF PortWatch (satellite ship-tracking), 2019 to now. We
  use the 26 with at least 10 tankers a week.
- **Traffic vs normal:** each week's tankers compared with that chokepoint's average over the previous 52 weeks, in %.
- **Price gap:** weekly average of daily Brent minus WTI (EIA spot prices, from FRED).

**The models.** Each week's gap is predicted from **last week's** traffic at the 26 chokepoints, with a random forest,
a decision tree and Lasso. As in our Lab 8, weeks are split so that whole quarters stay together: neighboring weeks are
too similar to put on both sides of a split. Details and all experiments: `notebooks/modeling.ipynb`.

**Limitations**
- The result rests on one event (the 2026 Hormuz closure, {int((weekly[HORMUZ] < -50).sum())} weeks).
- Traffic flags a crisis but not its size: the gap also depends on U.S. exports, inventories and sanctions.
- The China route line on the map is illustrative, not a tracked shipping lane.
- Educational project, not financial advice.

**Sources.** IMF PortWatch (portwatch.imf.org); FRED series `DCOILBRENTEU`, `DCOILWTICO`.
Column definitions: `docs/DATA_DICTIONARY.md`.
""")
    export = weekly[[GAP]].join(oof).join(data.traffic.add_suffix(' (traffic vs normal %)'))
    st.download_button('Download the weekly data and predictions (CSV)', export.to_csv().encode(),
                       file_name='chokepoints_weekly_with_predictions.csv', mime='text/csv', icon=':material/download:')
