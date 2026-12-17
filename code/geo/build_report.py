"""Write data/geo/no_location_report.md: every paper without all-exact sampling positions, grouped, with the reason."""
import csv, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
REFS = pathlib.Path.home() / "Documents/Research/Projects/2026-SAMBR/2_data/literature/seaice_biota/refs.json"
P = list(csv.DictReader(open(ROOT / "data/geo/seaice_papers_geo.csv")))
R = {r["citekey"]: r for r in json.load(open(REFS))}
groups = {}
for p in P:
    r = p["no_location_reason"]
    if not r: continue
    st = p["study_type"]
    if p["fulltext"] != "yes": g = "No full text"
    elif st == "review" or r.startswith("review"): g = "Review / synthesis (no own stations)"
    elif st in ("model", "remote_sensing") or r.startswith("model"): g = "Model / remote-sensing domain (no stations)"
    elif st == "lab" or "isolat" in r: g = "Lab / culture study (isolation site)"
    else: g = "Field study: positions not printed exactly"
    groups.setdefault(g, []).append((p["citekey"], R[p["citekey"]].get("doi") or "", r))
n_ok = sum(not p["no_location_reason"] for p in P)
out = ["# Papers without exact sampling positions", "",
       f"{len(P)} references; {n_ok} have every sampling site at exact coordinates. The rest, grouped, with the reason recorded for each.", ""]
for g in ["Field study: positions not printed exactly", "Lab / culture study (isolation site)", "No full text",
          "Model / remote-sensing domain (no stations)", "Review / synthesis (no own stations)"]:
    L = sorted(groups.get(g, []))
    out += [f"## {g} ({len(L)})", "", "| Paper | DOI | Reason |", "|---|---|---|"]
    out += [f"| {k} | {d} | {r.replace('|', '/')} |" for k, d, r in L] + [""]
(ROOT / "data/geo/no_location_report.md").write_text("\n".join(out))
print(n_ok, "all-exact;", {g: len(v) for g, v in groups.items()})
