#!/usr/bin/env python3
"""Make reader packets (geo + notes) for every reference with a full text that is not yet in agent_out.

Full texts come from the Arctic Ecology ch.11 (IceEcology) literature store: fetch_state.json paths,
txt_ro/ (reading-order text), txt/, pdfs/ (pdftotext on demand into seaice_biota/txt/).
Usage: build_packets.py [--size N] [--start K]
"""
import json, os, pathlib, subprocess, sys, glob, argparse
PROJ = pathlib.Path(os.environ.get("SAMBR_PROJECT", pathlib.Path.home() / "Documents/Research/Projects/2026-SAMBR"))
D = PROJ / "2_data/literature/seaice_biota"; G = D / "geo"
IL = pathlib.Path.home() / "Documents/IceEcologyBook/literature"
ap = argparse.ArgumentParser(); ap.add_argument("--size", type=int, default=7); ap.add_argument("--start", type=int, default=1)
a = ap.parse_args()
refs = json.load(open(D / "refs.json"))
rec = {r["doi"].lower(): r for r in json.load(open(IL / "records.json")) if r.get("doi")}
st = json.load(open(IL / "fetch_state.json"))["papers"]
done = {x["citekey"] for f in glob.glob(str(G / "agent_out/geo_*.json")) for x in json.load(open(f))}
queued = {x["citekey"] for f in glob.glob(str(G / "packets/geo_*.json")) for x in json.load(open(f))}
(D / "txt").mkdir(exist_ok=True)

def text_for(r):
    d = (r["doi"] or "").lower(); cks = []
    if d in rec: cks.append(rec[d]["citekey"])
    s = st.get(d, {})
    if s.get("citekey"): cks.append(s["citekey"])
    pdf = None
    if s.get("done") and s.get("path"):
        p = pathlib.Path(s["path"])
        if p.suffix == ".pdf" and p.exists(): pdf = p
    for ck in cks:
        for t in (IL / "txt_ro" / f"{ck}.txt", IL / "txt" / f"{ck}.txt"):
            if t.exists() and t.stat().st_size > 3000: return t, pdf or next((q for q in [IL / "pdfs" / f"{ck}.pdf"] if q.exists()), None)
    if s.get("done") and s.get("path"):
        p = pathlib.Path(s["path"])
        if p.suffix == ".txt" and p.exists(): return p, None
    for ck in cks:
        q = IL / "pdfs" / f"{ck}.pdf"
        if q.exists(): pdf = pdf or q
    if pdf:
        t = D / "txt" / f"{r['citekey']}.txt"
        if not t.exists(): subprocess.run(["pdftotext", str(pdf), str(t)])
        if t.exists() and t.stat().st_size > 3000: return t, pdf
    return None, None

todo, nofull = [], []
for r in refs:
    if r["citekey"] in done or r["citekey"] in queued: continue
    t, pdf = text_for(r)
    if not t: nofull.append(r["citekey"]); continue
    old = rec.get((r["doi"] or "").lower(), {})
    note = old.get("annotation")
    todo.append({"citekey": r["citekey"], "doi": r["doi"], "title": r["title"] or (r["raw"] or "")[:200], "year": r["year"],
                 "authors": (r["raw"] or r["first"])[:160], "fecs": r["fecs"], "text": str(t), "pdf": str(pdf) if pdf else None,
                 "need_note": not bool(note), "existing_note": (note or "")[:1500] or None})
n = a.start
for i in range(0, len(todo), a.size):
    (G / "packets" / f"geo_{n:02d}.json").write_text(json.dumps(todo[i:i + a.size], ensure_ascii=False, indent=1)); n += 1
print(len(todo), "papers ->", f"packets {a.start:02d}..{n-1:02d};", sum(x["need_note"] for x in todo), "need notes;", len(nofull), "without full text")
(D / "no_fulltext.json").write_text(json.dumps(nofull))
