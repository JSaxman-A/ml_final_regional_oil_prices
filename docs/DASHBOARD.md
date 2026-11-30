# Chokepoint Watch: dashboard plan

An interactive Streamlit app for our research question: **do slowdowns at the world's shipping chokepoints show up in the price gaps between regional oils, and which chokepoints matter most?** It is built on the three notebooks.

Run it locally from the repo root:

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

## Users and questions

| User | Question | Where it's answered |
|---|---|---|
| Classmate or grader | What did you find? | Headline cards, map, "Which chokepoints matter" tab |
| Oil trader or analyst | A chokepoint just slowed down. Should I expect the gap to move? | Map, what-if panel, chokepoint panel |
| Skeptic | Should I trust the model? | "Model results" tab, "Method & data" tab |
| Anyone interested in China | What about China's oil routes? | Route overlay on the map, "China" tab |

## Layout (desktop, version 4)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ 1 THE ANSWER: "Only the Strait of Hormuz clearly moves the oil price gap" │
├──────────────────────────────────────────────────────────────────────────┤
│ 2 THE PRICE MAP: world events to jump to (one row)                        │
│   WTI, Brent, Dubai and China at their hubs; the routes between them;     │
│   three comparison cards with one layout; 26 chokepoints by traffic.      │
│   One sentence on the week, a legend, the week slider.                    │
├──────────────────────────────────────────────────────────────────────────┤
│ 3 WHAT IF A STRAIT SLOWS DOWN?        All closed · Reset · All normal     │
│   world events · actual vs model for the three gaps · 26 sliders, each    │
│   with what closing that strait would do to each gap                      │
├──────────────────────────────────────────────────────────────────────────┤
│ 4 OUR MODEL VS THE ACTUAL GAP: pick one of three gaps; R², typical miss,  │
│   verdict; actual vs out-of-fold prediction over time                     │
├──────────────────────────────────────────────┬───────────────────────────┤
│ 5 THE GAPS OVER TIME (click to pick a week)  │ 6 WHICH CHOKEPOINTS MOVE  │
├──────────────────────────────────────────────┴───────────────────────────┤
│ 7 ONE CHOKEPOINT: picker, verdict badge, its traffic and the gaps         │
├──────────────────────────────────────────────────────────────────────────┤
│ 8 TABS: Which chokepoints matter? · What about China? · How do we know?   │
└──────────────────────────────────────────────────────────────────────────┘
```

Version 4 (Nov 11) builds the team's Claude Design board "Map + price gaps (combined)" after three rounds of feedback on it: the comparison cards share one layout, a slider for every strait drives the models, the presets are real world events, and a chart compares the model with the actual gap. The what-if panel replaces the old "What if one closes?" tab.

### Why this layout

Version 1 put every control in the sidebar, four number cards above the map, and the answer inside the first tab. Version 2 follows the points that four published dashboard guides agree on: Tableau's dashboard best practices, Microsoft Power BI's dashboard design tips, Esri's "Author effective dashboards" for ArcGIS, and Nielsen Norman Group's article on dashboards and preattentive processing.

| Guidance | Sources | What we changed |
|---|---|---|
| The most important view goes top-left and is the biggest | Tableau, Power BI, ArcGIS | The map moved up and got wider |
| Few views per screen; essentials without scrolling | Tableau, Power BI, ArcGIS, NN/g | Four cards became two numbers; five tabs became four |
| Summary first, detail on demand | Power BI, ArcGIS | The answer is the title; the chokepoint panel fills in when you select one |
| Keep related things together | ArcGIS, NN/g | Filter chips sit on the map; the week controls sit under it |
| Make the message obvious; give numbers context | Tableau, Power BI, ArcGIS | The title states the finding; the gap is shown against its usual value; each chokepoint gets a plain verdict |

None of the guides says where a time slider should go or when to use tabs. Putting the week controls under the map is our application of "keep related things together".

## Components

| # | Component | Streamlit element | Data and logic |
|---|---|---|---|
| 1 | **Logo header** | `st.logo` | "Chokepoint Watch" wordmark and mark, exported from the Figma file |
| 2 | **The answer** | `st.title` + caption | States the finding, with the gap when Hormuz traffic was more than half below normal vs other weeks |
| 3 | **World events** | `st.pills` (one on the map, one on the what-if panel, kept in step) | Latest, the peak-gap week, Hormuz closure (week ending Mar 6, 2026, the first with traffic more than half below normal), calm week (Jun 2025: all 8 major oil chokepoints within 15% of normal), Red Sea attacks (Feb 2024), Kerch Strait shut (Aug 2023), Russia invades Ukraine (Mar 2022), Ever Given blocks Suez (Mar 2021), COVID oil crash (Apr 2020). Each loads its week; the sentence under the map is written from that week's data |
| 4 | **Price map** | `st.html` (built by `app/price_map.py`) | World outline from Natural Earth (`build_world_map.py`). Prices at their hubs; routes whose width grows with the gap; 26 chokepoint circles colored by traffic (the what-if traffic when sliders were moved, with the actual value on hover) |
| 5 | **Comparison cards** | part of the map, same function as the what-if tiles (`price_map.comparisons`) | Same six rows for all three: name; actual gap; source and period; a source note (single source, daily or monthly prices); what the model expects with its out-of-fold R² (red below 0.2); usual level (2019–2025 average) and a status from one rule: "Wider/Narrower than usual" (outside the 2019–2025 10th–90th percentile range), else "Normal range" |
| 6 | **What-if panel** | `st.button` × 3, 26 × `st.slider`, `st.html` tiles | A scenario builder. Sliders start at last week's traffic (the Brent − WTI forest's input for this week) and reset when the week or event changes; buttons set all straits closed, reset to the event, or set all straits normal. A status bar says whether you are looking at real traffic or your scenario, and lists each strait you moved next to its real value. Each tile shows ● the real gap, ○ what the model expects for the sliders' traffic, and ◆ the scenario gap = the real gap + (model with your traffic − model with the real traffic), with all three on a ruler, the implied prices (the second price held at its real value) and, under a dashed line, what really happened. Under each slider: what closing that strait would add to each gap; a warning when 3 or more straits are closed |
| 7 | **What-if models** | `model.gap_forests` | Small random forests (60 trees, depth ≤ 4; the modeling notebook Part H shows they match the big forest on Brent − WTI, R² 0.32). Brent − WTI: last week's traffic at all 26 straits. Dubai gaps: the month's traffic at China's 8 routes (Parts F and G). The same % feeds every model |
| 8 | **Our model vs the actual gap** | `st.segmented_control`, 2 × `st.metric`, `st.plotly_chart` | Three gaps (Brent − WTI, weekly; Brent − Dubai and WTI − Dubai, monthly World Bank prices). Out-of-fold R², RMSE vs always guessing the average, a verdict, and actual vs out-of-fold prediction over time with the closure shaded. Below it, **model vs reality at each world event**: a dumbbell row per event (actual gap ● vs out-of-fold prediction ○, red when the miss is over $5), the chosen event highlighted |
| 9 | **The gaps over time** | `st.plotly_chart` (click to pick a week) | Brent − WTI weekly; Brent − Dubai and WTI − Dubai monthly (World Bank) |
| 10 | **Which chokepoints move a gap?** | `st.html` bars | Top 5 by permutation importance of the selected random forest (Part C) |
| 11 | **One chokepoint** | `st.selectbox`, `st.badge`, `st.plotly_chart` | Verdict badge, its traffic over time above the three gaps |
| 12 | **Tabs** | bar charts, tables, markdown | Which chokepoints matter (Part C), China (Part F), how we know (out-of-fold results, all 19 candidates, the last-week's-gap benchmark, method, limitations, sources, CSV download) |

**WTI − Dubai.** Monthly World Bank WTI minus World Bank Dubai. It averaged −$3.02 in 2019–2025 (WTI below Dubai) and +$2.26 during the 2026 closure (Mar–Oct).

## Production concerns

- **Same models as the notebook.** `app/model.py` holds Streamlit-free functions that repeat the modeling notebook's splits and models.
- **Speed.** Model fitting, the bootstrap and permutation importance are cached (`st.cache_resource`), keyed on the data files' modification times, so moving the week slider only redraws.
- **Honesty.** Each gap is shown against its usual level. Every card shows what the model expects next to the actual gap, with the model's R² on unseen data, so weak models are flagged. The model-vs-actual chart shows the misses (in the peak week the forest expected about $11 against an actual $30.56). The what-if panel warns when the sliders describe something that never happened. The tiles show each model's typical miss next to its R².
- **Failure handling.** Missing or malformed data files show a clear message with the fix, not a traceback.
- **Accessibility.** Slowdowns are stated in text and numbers, not only color: labeled chokepoints show their %, the others state it on hover. The four traffic colors (red, orange, white, blue) differ in lightness as well as hue. The map image has alt text.

## Visual design

Same tokens as before (`.streamlit/config.toml`), from the team's Figma file:

| Token | Value | Use |
|---|---|---|
| Background / surface | `#F6F7F9` / `#FFFFFF` | Page / cards |
| Text / muted | `#101828` / `#667085` | Body / captions |
| Primary | `#1D4ED8` | Selected items, model line |
| Slower than normal | `#B42318` | Fewer tankers |
| Busier than normal | `#1D4ED8` | More tankers |
| Secondary series | `#98A2B3` | Baseline, context |
