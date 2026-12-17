"""PNG choropleth: number of cited papers with sampling sites in each Arctic LME (CAFF ABDS LMEs).
Usage: uv run --with geopandas --with matplotlib python code/geo/plot_lme_map.py <ne_50m_land.shp>"""
import csv, sys, collections, pathlib
import numpy as np
import geopandas as gpd, matplotlib.pyplot as plt, matplotlib.patheffects as pe
from matplotlib.patches import Patch
from shapely.geometry import box, Point

ROOT = pathlib.Path(__file__).resolve().parents[2]
CRS = "EPSG:3413"  # NSIDC polar stereographic north
ALL_PAPERS = list(csv.DictReader(open(ROOT / "data/geo/seaice_papers_geo.csv")))
SITES = list(csv.DictReader(open(ROOT / "data/geo/seaice_sites.csv")))
LME0 = gpd.read_file(ROOT / "web/data/lme.geojson")
LAND = gpd.read_file(sys.argv[1]).clip(box(-180, 40, 180, 90)).to_crs(CRS)
# hand-placed label anchors (lon, lat) where the polygon's own point collides; None = no label (tiny, 0-count fringe LMEs)
LABEL_AT = {"Northern Bering-Chukchi Sea": (-170, 68.5), "East Siberian Sea": (158, 73.5), "Beaufort Sea": (-142, 71.8),
            "Canadian High Arctic-North Greenland": (-80, 80.5), "Greenland Sea-East Greenland": (-8, 77.5),
            "Norwegian Sea": (12, 67.5), "Iceland Shelf": (-17, 66.8), "Central Arctic Ocean": (-150, 84),
            "Aleutian Islands": None, "West Bering Sea": None, "Faroe Plateau": None}

# sequential blue ramp (light -> dark), binned
BINS = [(1, 4, "#b6d5f8"), (5, 9, "#84b9f3"), (10, 24, "#519ced"), (25, 49, "#257de0"), (50, 99, "#1b64be"), (100, 10**6, "#0e3d7e")]
ZERO = "#eeeeee"
def col(v):
    if v == 0: return ZERO
    return next(c for lo, hi, c in BINS if lo <= v <= hi)


def site_points(keys):
    """One point per non-domain site of the given papers (box/transect sites at their centre)."""
    xs, ys = [], []
    for st in SITES:
        if st["citekey"] not in keys or st["scale"] in ("domain", "summary_box"): continue
        try:
            if st["lat"] and st["lon"]: la, lo = float(st["lat"]), float(st["lon"])
            else:
                la = (float(st["lat_min"]) + float(st["lat_max"])) / 2; lo = (float(st["lon_min"]) + float(st["lon_max"])) / 2
        except (TypeError, ValueError): continue
        if la < 45: continue
        ys.append(la); xs.append(lo)
    return gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs="EPSG:4326").to_crs(CRS)


def draw(papers, title, out, dots=False):
    n = collections.Counter(l.strip() for p in papers for l in (p["lme_polygon"] or "").split(";") if l.strip())
    keys = {p["citekey"] for p in papers}
    n_located = sum(1 for p in papers if p["lme_polygon"])
    domain_only = ({s["citekey"] for s in SITES if s["scale"] == "domain"} & keys) - {p["citekey"] for p in papers if p["lme_polygon"]}
    lme = LME0.copy()
    lme["n"] = lme["lme"].map(n).fillna(0).astype(int)
    lme = lme.to_crs(CRS)
    # LME polygons are stored split at the antimeridian; merge the pieces so no seam line is drawn
    lme["geometry"] = lme.geometry.make_valid().buffer(2000).buffer(-2000)
    lme["color"] = lme["n"].map(col)
    pts = site_points(keys) if dots else None
    _plot(lme, n, n_located, domain_only, len(papers), title, out, pts)


def _plot(lme, n, n_located, domain_only, n_papers, title, out, pts=None):
    land = LAND
    fig, ax = plt.subplots(figsize=(9, 9.6), dpi=200)
    fig.patch.set_facecolor("white")
    lme.plot(ax=ax, color=lme["color"], edgecolor="white", linewidth=1.2, zorder=1)
    land.plot(ax=ax, color="#d9d4cc", edgecolor="#b8b2a8", linewidth=0.3, zorder=2)
    if pts is not None:
        ax.scatter(pts.x, pts.y, s=2.2, color="#1a1a1a", alpha=0.28, linewidths=0, zorder=3)
    halo = [pe.withStroke(linewidth=2.6, foreground="white")]
    xmin, ymin, xmax, ymax = lme.total_bounds
    pad = 150_000
    ax.set_xlim(xmin - pad, xmax + pad); ax.set_ylim(ymin - pad, ymax + pad)
    anchors = gpd.GeoSeries(gpd.points_from_xy(*zip(*[v for v in LABEL_AT.values() if v])), crs="EPSG:4326").to_crs(CRS)
    AT = dict(zip([k for k, v in LABEL_AT.items() if v], anchors))
    px, py = (np.asarray(pts.x), np.asarray(pts.y)) if pts is not None else (np.array([]), np.array([]))
    fig.canvas.draw()
    rend = fig.canvas.get_renderer(); inv = ax.transData.inverted()
    placed = []  # data-space boxes of labels already placed
    order = lme.assign(_a=lme.geometry.area).sort_values("_a")  # small regions first: fewest options
    for _, r in order.iterrows():
        if r["lme"] in LABEL_AT and LABEL_AT[r["lme"]] is None: continue
        pt0 = AT.get(r["lme"]) or r.geometry.representative_point()
        name = r["label"].split(". ", 1)[-1].replace(" - ", " –\n").replace("Canadian High Arctic-North Greenland", "Canadian High Arctic–\nN. Greenland")
        t = ax.annotate(f"{name}\n{r['n']}", (pt0.x, pt0.y), ha="center", va="center", fontsize=6.6, color="#1a1a1a",
                        path_effects=halo, zorder=4, linespacing=1.05, fontweight="bold" if r["n"] >= 25 else "normal")
        if len(px):
            bb = t.get_window_extent(rend); (x0, y0), (x1, y1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
            hw, hh = (x1 - x0) / 2 * 1.1, (y1 - y0) / 2 * 1.15
            best = None
            step = 30_000
            region = r.geometry.buffer(40_000)  # label box must sit (almost) entirely inside its own LME
            def fits(cx, cy):
                return all(region.contains(Point(cx + a * hw * 0.9, cy + b * hh * 0.9)) for a in (-1, 0, 1) for b in (-1, 0, 1))
            for dx in np.arange(-450_000, 450_001, step):
                for dy in np.arange(-450_000, 450_001, step):
                    cx, cy = pt0.x + dx, pt0.y + dy
                    if not fits(cx, cy): continue
                    hits = np.count_nonzero((abs(px - cx) < hw) & (abs(py - cy) < hh))
                    clash = sum(1 for (a, b, c, d) in placed if abs(a - cx) < hw + c and abs(b - cy) < hh + d)
                    score = hits * 10 + clash * 1000 + np.hypot(dx, dy) / 50_000
                    if best is None or score < best[0]: best = (score, cx, cy)
            if best: t.xy = t.xyann = (best[1], best[2])
            placed.append((t.xy[0], t.xy[1], hw, hh))
    ax.set_axis_off()
    handles = [Patch(facecolor=ZERO, edgecolor="#cccccc", label="0")] + \
          [Patch(facecolor=c, label=f"{lo}–{hi}" if hi < 10**6 else f"{lo}+") for lo, hi, c in BINS]
    ax.legend(handles=handles, title="Papers", loc="upper right", bbox_to_anchor=(0.97, 0.93), frameon=False, fontsize=8, title_fontsize=8.5)
    ax.set_title(title, fontsize=12, loc="left", pad=10)
    fig.text(0.02, 0.025,
         f"Number of cited papers with at least one sampling site in each LME (CAFF ABDS LMEs); a paper sampling several LMEs counts in each.\n"
         f"{n_located} of {n_papers} references have sites assigned to an LME; {len(domain_only)} more have only pan-Arctic or global domains "
         f"(models, remote sensing, compilations) and are not counted."
         + (f"\nDots: {len(pts)} sampling sites of these papers (boxes and transects plotted at their centre)." if pts is not None else "") + "\nSource: cryomics.org/SAMBR2027-ice",
         fontsize=7, color="#555555", va="bottom")
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(out, n_located, "located;", dict(n))


def year(p):
    try: return int(str(p["year"])[:4])
    except ValueError: return None

recent = [p for p in ALL_PAPERS if (year(p) or 0) >= 2017]
for dots, suf in ((False, ""), (True, "_sites")):
    draw(ALL_PAPERS, "SAMBR sea-ice biota report: all cited studies per Large Marine Ecosystem",
         ROOT / f"web/data/seaice_papers_per_LME_all{suf}.png", dots)
    draw(recent, f"SAMBR sea-ice biota report: cited studies published 2017-{max(year(p) or 0 for p in ALL_PAPERS)} per LME",
         ROOT / f"web/data/seaice_papers_per_LME_2017on{suf}.png", dots)