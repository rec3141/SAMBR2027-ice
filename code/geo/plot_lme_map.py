"""PNG choropleth: number of cited papers with sampling sites in each Arctic LME (CAFF ABDS LMEs).
Usage: uv run --with geopandas --with matplotlib python code/geo/plot_lme_map.py <ne_50m_land.shp>"""
import csv, sys, collections, pathlib
import geopandas as gpd, matplotlib.pyplot as plt, matplotlib.patheffects as pe
from matplotlib.patches import Patch
from shapely.geometry import box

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


def draw(papers, title, out):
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
    _plot(lme, n, n_located, domain_only, len(papers), title, out)


def _plot(lme, n, n_located, domain_only, n_papers, title, out):
    land = LAND
    fig, ax = plt.subplots(figsize=(9, 9.6), dpi=200)
    fig.patch.set_facecolor("white")
    lme.plot(ax=ax, color=lme["color"], edgecolor="white", linewidth=1.2, zorder=1)
    land.plot(ax=ax, color="#d9d4cc", edgecolor="#b8b2a8", linewidth=0.3, zorder=2)
    halo = [pe.withStroke(linewidth=2.6, foreground="white")]
    anchors = gpd.GeoSeries(gpd.points_from_xy(*zip(*[v for v in LABEL_AT.values() if v])), crs="EPSG:4326").to_crs(CRS)
    AT = dict(zip([k for k, v in LABEL_AT.items() if v], anchors))
    for _, r in lme.iterrows():
        if r["lme"] in LABEL_AT and LABEL_AT[r["lme"]] is None: continue
        pt = AT.get(r["lme"]) or r.geometry.representative_point()
        name = r["label"].split(". ", 1)[-1].replace(" - ", " –\n").replace("Canadian High Arctic-North Greenland", "Canadian High Arctic–\nN. Greenland")
        ax.annotate(f"{name}\n{r['n']}", (pt.x, pt.y), ha="center", va="center", fontsize=6.6, color="#1a1a1a",
                path_effects=halo, zorder=4, linespacing=1.05,
                fontweight="bold" if r["n"] >= 25 else "normal")
    xmin, ymin, xmax, ymax = lme.total_bounds
    pad = 150_000
    ax.set_xlim(xmin - pad, xmax + pad); ax.set_ylim(ymin - pad, ymax + pad)
    ax.set_axis_off()
    handles = [Patch(facecolor=ZERO, edgecolor="#cccccc", label="0")] + \
          [Patch(facecolor=c, label=f"{lo}–{hi}" if hi < 10**6 else f"{lo}+") for lo, hi, c in BINS]
    ax.legend(handles=handles, title="Papers", loc="upper right", bbox_to_anchor=(0.97, 0.93), frameon=False, fontsize=8, title_fontsize=8.5)
    ax.set_title(title, fontsize=12, loc="left", pad=10)
    fig.text(0.02, 0.025,
         f"Number of cited papers with at least one sampling site in each LME (CAFF ABDS LMEs); a paper sampling several LMEs counts in each.\n"
         f"{n_located} of {n_papers} references have sites assigned to an LME; {len(domain_only)} more have only pan-Arctic or global domains "
         f"(models, remote sensing, compilations) and are not counted.\nSource: cryomics.org/SAMBR2027-ice",
         fontsize=7, color="#555555", va="bottom")
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(out, n_located, "located;", dict(n))


def year(p):
    try: return int(str(p["year"])[:4])
    except ValueError: return None

draw(ALL_PAPERS, "SAMBR sea-ice biota report: all cited studies per Large Marine Ecosystem",
     ROOT / "web/data/seaice_papers_per_LME_all.png")
recent = [p for p in ALL_PAPERS if (year(p) or 0) >= 2017]
draw(recent, f"SAMBR sea-ice biota report: cited studies published 2017-{max(year(p) or 0 for p in ALL_PAPERS)} per LME",
     ROOT / "web/data/seaice_papers_per_LME_2017on.png")