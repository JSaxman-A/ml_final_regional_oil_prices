# AI assisted
"""Build app/assets/world-land.svg, the world outline under the dashboard's price map.

Source: Natural Earth 1:110m land (public domain), downloaded once:
  curl -L -o ne_110m_land.geojson https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_land.geojson
Run:  python build_world_map.py ne_110m_land.geojson
The projection must match app/price_map.py (5 px per degree, lon -112..150, lat 72..-42).
"""
import json
import sys
from pathlib import Path

W, H = 1310, 570
X = lambda lon: (lon + 112) * 5
Y = lambda lat: (72 - lat) * 5

paths = []
for feature in json.load(open(sys.argv[1]))['features']:
    geometry = feature['geometry']
    polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
    for polygon in polygons:
        points, last = [], None
        for lon, lat in polygon[0]:             # outer ring only; lakes are not drawn
            p = (round(X(lon), 1), round(Y(lat), 1))
            if last is None or abs(p[0] - last[0]) + abs(p[1] - last[1]) >= 1.5:   # drop points closer than 1.5 px
                points.append(p)
                last = p
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        if len(points) < 3 or max(xs) < 0 or min(xs) > W or max(ys) < 0 or min(ys) > H:
            continue                            # off the map
        paths.append('M' + 'L'.join(f'{x:g} {y:g}' for x, y in points) + 'Z')

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
       f'<rect width="{W}" height="{H}" fill="#EAF0F7"/>'
       f'<path d="{"".join(paths)}" fill="#FFFFFF" stroke="#C9D1DC" stroke-width="0.8" stroke-linejoin="round"/></svg>')
out = Path(__file__).resolve().parent / 'app' / 'assets' / 'world-land.svg'
out.write_text(svg)
print(f'{len(paths)} land shapes, {len(svg):,} bytes -> {out}')
