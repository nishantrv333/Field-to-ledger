"""Turn Natural Earth country shapes into small SVG paths for the dashboard. Only needed if the maps change.

Usage: python src/make_maps.py countries-10m.geo.json countries-110m.geo.json   (GeoJSON made from the world-atlas npm package)
Writes data/maps.json, which is kept in the repo. Needs two extra packages: shapely and pycountry.
"""
import json
import math
import sys
from pathlib import Path

import pycountry
from shapely import affinity, make_valid
from shapely.geometry import Polygon, box, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
FIX = {"Taiwan": "TWN", "Kosovo": "XKX", "N. Cyprus": "CYP", "Somaliland": "SOM"}


def unwrap(g):
    """Shapes that cross 180 degrees jump from +180 to -180. Carry them on past 180 instead."""
    out = []
    for p in getattr(g, "geoms", [g]):
        x = [c[0] for c in p.exterior.coords]
        if max(x) - min(x) > 180:
            turn = lambda ring: [(c[0] + 360 if c[0] < 0 else c[0], c[1]) for c in ring.coords]
            p = Polygon(turn(p.exterior), [turn(r) for r in p.interiors])
        out.append(make_valid(p))
    return unary_union(out)


def load(path):
    for f in json.load(open(path))["features"]:
        if f["geometry"]:
            code = pycountry.countries.get(numeric=str(f.get("id") or "").zfill(3))
            name = f["properties"]["name"]
            yield (code.alpha_3 if code else FIX.get(name)), name, unwrap(shape(f["geometry"]))


def path(g, xy, digits):
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type != "Polygon":
            continue
        for ring in [p.exterior, *p.interiors]:
            pts = [tuple(round(v, digits) for v in xy(*c[:2])) for c in ring.coords]
            pts = [a for a, b in zip(pts, [None] + pts) if a != b]
            if len(pts) > 3:
                fmt = lambda v: f"{v:.{digits}f}".rstrip("0").rstrip(".") if digits else str(int(v))
                out.append("M" + "L".join(f"{fmt(x)} {fmt(y)}" for x, y in pts[:-1]) + "Z")
    return "".join(out)


# ---- western Indonesia and its neighbours. One unit of x = 0.0227 degrees, so the farms fall in a 1000-wide box
W, S, E, N = 94.2, -9.6, 116.9, 6.4
k = 1000 / (E - W)
xy = lambda lon, lat: ((lon - W) * k, (N - lat) * k)
home, near = [], []
for iso, name, g in load(sys.argv[1]):
    g = g.intersection(box(84, -14, 130, 13))
    if not g.is_empty:
        (home if iso == "IDN" else near).append(g)
big = lambda g, a: unary_union([p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > a])
indo = dict(w=1000, h=round((N - S) * k), west=W, north=N, k=round(k, 4),
            land=path(big(unary_union(home), 0.006).simplify(0.024), xy, 0), near=path(big(unary_union(near), 0.02).simplify(0.05), xy, 0))

# ---- world, Natural Earth projection centred on 150 E so Indonesia sits in the middle
MID = 150


def ne(lon, lat):
    l, p = math.radians(lon), math.radians(lat)
    p2 = p * p
    p4 = p2 * p2
    return (500 + 1000 / 5.48 * l * (0.8707 - 0.131979 * p2 + p4 * (-0.013791 + p4 * (0.003971 * p2 - 0.001529 * p4))),
            250 - 1000 / 5.48 * p * (1.007226 + p2 * (0.015085 + p4 * (-0.044475 + 0.028874 * p2 - 0.005916 * p4))))


def recentre(g):
    cut = MID - 180
    left, right = g.intersection(box(-180, -90, cut, 90)), g.intersection(box(cut, -90, cut + 360, 90))
    parts = [affinity.translate(p, d) for p, d in ((left, 360 - MID), (right, -MID)) if not p.is_empty]
    return unary_union(parts).buffer(0.01) if parts else g


world, centre = {}, {}
for iso, name, g in load(sys.argv[2]):
    if name == "Antarctica":
        continue
    g = recentre(g)
    world[iso or name] = path(big(g, 0.6).simplify(0.35) if g.area > 1 else g, ne, 0)
for iso, name, g in load(sys.argv[1]):
    if iso and name != "Antarctica":
        g = recentre(g)
        main = max(getattr(g, "geoms", [g]), key=lambda p: p.area)
        x, y = ne(*main.representative_point().coords[0])
        centre.setdefault(iso, [round(x, 1), round(y, 1)])
centre["IDN"] = [round(v, 1) for v in ne(110 - MID, -5)]
json.dump(dict(indo=indo, world=world, centre=centre), open(ROOT / "data/maps.json", "w"), separators=(",", ":"))
print({k: len(json.dumps(v)) for k, v in dict(indo=indo, world=world, centre=centre).items()})
