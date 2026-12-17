#!/usr/bin/env python3
"""Export notes for the portal: web/data/annotations.json {citekey: {annotation, wheelie, habitat, lme, evidence, time_span, set}}.

Notes come from (1) the full-text annotations of the Arctic Ecology 2e ch.11 review (IceEcology records.json, matched by DOI),
or (2) notes written for this portal by the reader agents (geo/agent_out, set "new"). wheelie = the agent's status/trend line.
Only our own annotation text is exported (no PDFs, no report text).
"""
import json, os, pathlib, glob
REPO = pathlib.Path(__file__).resolve().parents[2]
PROJ = pathlib.Path(os.environ.get("SAMBR_PROJECT", pathlib.Path.home() / "Documents/Research/Projects/2026-SAMBR"))
D = PROJ / "2_data/literature/seaice_biota"
IL = pathlib.Path.home() / "Documents/IceEcologyBook/literature"
refs = json.load(open(D / "refs.json"))
ice = {r["doi"].lower(): r for r in json.load(open(IL / "records.json")) if r.get("doi") and r.get("annotation")}
geo = {x["citekey"]: x for f in sorted(glob.glob(str(D / "geo/agent_out/geo_*.json"))) for x in json.load(open(f))}
out = {}
for r in refs:
    k = r["citekey"]; g = geo.get(k, {}); i = ice.get((r["doi"] or "").lower())
    if g.get("fulltext_ok") is False: g = {}; i = None   # the text we hold is another paper
    text, kind = (i["annotation"], "ch11") if i else ((g.get("annotation"), "new") if g.get("annotation") else (None, None))
    if not text: continue
    st = g.get("status_trend")
    out[k] = {"annotation": text.strip(), "wheelie": None if not st or st.lower().startswith("no trend") else st,
              "habitat": g.get("habitat"), "lme": [x for x in (g.get("lme_guess") or []) if x != "outside"],
              "evidence": [g["study_type"]] if g.get("study_type") else [], "time_span": (i or {}).get("time_span") or g.get("obs_years"), "set": kind}
(REPO / "web/data/annotations.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print(len(out), "notes", {s: sum(v["set"] == s for v in out.values()) for s in ("ch11", "new")})
