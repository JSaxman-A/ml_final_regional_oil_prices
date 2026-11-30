# AI-generated with Claude Code (Anthropic) from the team's prompts; tested as described in docs/AI_USAGE.md
"""Download the latitude and longitude of each chokepoint from IMF PortWatch (for the dashboard's map).

Output: data/processed/chokepoint_locations.csv  (chokepoint, lat, lon)
Run:    python build_chokepoint_locations.py
"""
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
url = ('https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/'
       'PortWatch_chokepoints_database/FeatureServer/0/query')

# the site sometimes answers "Invalid URL" to a good request, so wait and try again
for attempt in range(40):
    answer = requests.post(url, timeout=120, data={
        'where': '1=1', 'outFields': 'portname,lat,lon', 'returnGeometry': 'false', 'f': 'json'}).json()
    if 'error' not in answer:
        break
    time.sleep(1.5)
else:
    raise RuntimeError(f'PortWatch failed: {answer["error"]}')

locations = pd.DataFrame([feature['attributes'] for feature in answer['features']])
locations = locations.rename(columns={'portname': 'chokepoint'}).sort_values('chokepoint')
locations[['lat', 'lon']] = locations[['lat', 'lon']].round(4)

# every chokepoint in our data must have a location, inside valid ranges
info = pd.read_csv(ROOT / 'data' / 'processed' / 'chokepoint_info.csv')
missing = set(info['chokepoint']) - set(locations['chokepoint'])
assert not missing, f'no location for: {missing}'
assert locations['lat'].between(-90, 90).all() and locations['lon'].between(-180, 180).all()

locations.to_csv(ROOT / 'data' / 'processed' / 'chokepoint_locations.csv', index=False)
print('saved', len(locations), 'chokepoint locations')
