#!/usr/bin/env python3
"""refs_parsed.json -> refs.json: add in-text citations missing from the list, assign DOIs, make citekeys.

DOI sources (in order): printed in the entry; the earlier compiled-list seed (IceEcology seeds/sambr_seaice_biota_refs.json);
Crossref bibliographic lookup (accepted when title similarity >= 0.9 and year within 1). Cached in crossref_cache.json.
"""
import json, os, pathlib, re, time, difflib, urllib.request, urllib.parse, collections, unicodedata
PROJ = pathlib.Path(os.environ.get("SAMBR_PROJECT", pathlib.Path.home() / "Documents/Research/Projects/2026-SAMBR"))
D = PROJ / "2_data/literature/seaice_biota"
SEED = pathlib.Path.home() / "Documents/IceEcologyBook/literature/seeds/sambr_seaice_biota_refs.json"
refs = json.load(open(D / "refs_parsed.json"))

# in-text citations whose year differs from the list entry (reviewer's check): fold into the list entry
YEAR_ALIAS = {("Aune", 2020): 2021, ("Beuchel", 2001): 2002, ("Heinrichs", 2026): 2024, ("Leasi", 2019): 2021,
              ("Previdi", 2023): 2021, ("Schaafsma", 2023): 2024, ("Pettersson", 2025): 2026}
# cited in the text but missing from the list (DOIs checked against Crossref, 2026-12-17)
EXTRA = [
 ("Collins", 2010, "01", "10.1111/j.1462-2920.2010.02179.x"), ("Junge", 2004, "01", "10.1128/aem.70.1.550-557.2004"),
 ("Yergeau", 2017, "01", "10.1038/srep42242"), ("Müller", 2018, "01", "10.3389/fmicb.2018.00024"),
 ("de Sousa", 2019, "01", "10.1007/s00248-018-01314-2"), ("Thiele", 2022, "01", "10.3390/microorganisms10081618"),
 ("Priest", 2023, "01", "10.1038/s41396-023-01461-6"), ("Woodgate", 2012, "01", "10.1029/2012gl054092"),
 ("Hassett", 2016, "02", None),  # 'Hassett et al. 2016' = Hassett & Gradinger 2016 (in list)
 ("Gerland", 2023, "03", "10.1525/elementa.2022.00088"), ("Sumata", 2023, "03", "10.1038/s41586-022-05686-x"),
 ("van Leeuwe", 2018, "03", "10.1525/elementa.267"), ("van Leeuwe", 2022, "03", "10.1525/elementa.2021.00029"),
 ("Juul-Pedersen", 2008, "03", "10.3354/meps07165"), ("Renaud", 2007, "03", "10.1016/j.jmarsys.2006.07.006"),
 ("Ricker", 2018, "03", "10.5194/tc-12-3017-2018"), ("Søgaard", 2021, "03", "10.1038/s41598-021-82413-y"),
 ("Melnikov", 1997, "03", None),
 ("Siebert", 2009, "04", "10.1007/s00227-008-1106-9"), ("Pitusi", 2026, "04", "10.64898/2026.10.16.759596"),
 ("Tchesunov", 1986, "04", None),
 ("Flores", 2023, "05", "10.1038/s41558-023-01779-1"),  # cited as 'Veyssière et al. 2023'
 ("Kohlbach", 2023, "04", "10.1016/j.pocean.2023.103018"),  # likely match (only Kohlbach-first 2023 paper on Barents ice-associated carbon)
]
MATCH_NOTE = {("Kohlbach", 2023): "likely match: the report's 'Kohlbach et al. 2023' is not in its reference list; this is the only Kohlbach-first 2023 paper on ice-associated carbon"}
UNRESOLVED = ["Flores et al. 2020 (macrofauna/meiofauna sections; no Flores-first 2020 sea-ice paper found — possibly Flores et al. 2019)",
              "'Wangh et al. 2018' (macrofauna section; typo in the report, paper not identified)"]
EXTRA_TITLES = {"Melnikov": "The Arctic sea ice ecosystem (book; Gordon and Breach)",
                "Tchesunov": "Free-living nematodes of the sea ice (in Russian)"}

def fold(s): return unicodedata.normalize("NFKD", s.replace("ø", "o").replace("æ", "ae")).encode("ascii", "ignore").decode().lower()
def last(s): return fold(s).replace("-", " ").split()[-1]
def nt(s): return re.sub(r"[^a-z0-9]", "", fold(s or ""))

# apply year aliases: move citations from unmatched to the list entry (re-scan unmatched list)
unm = json.load(open(D / "unmatched_citations.json"))
for nm, y, s, fec, n in unm:
    ty = YEAR_ALIAS.get((nm, y))
    if nm.startswith("Cornils"): ty = "inpress"
    if nm == "Matley": ty = 2012
    if not ty: continue
    for r in refs:
        if last(r["first"]) == last(nm) and (r["year"] == ty or (ty == "inpress" and r["year"] is None)):
            r["fec_cites"][fec] = r["fec_cites"].get(fec, 0) + n
            r["fecs"] = sorted(r["fec_cites"]); r["cited"] = True
            r.setdefault("cited_as", []).append(f"{nm} {y}")
            break
for nm, y, fec, doi in EXTRA:
    if doi is None and nm == "Hassett": continue
    refs.append({"raw": None, "first": nm, "second": None, "etal": True, "year": y, "suffix": "", "title": EXTRA_TITLES.get(nm, ""),
                 "doi_printed": doi, "fec_cites": {fec: 1}, "fecs": [fec], "cited": True, "not_in_list": True,
                 "match_note": MATCH_NOTE.get((nm, y))})

seed = json.load(open(SEED))
seed_by_raw = {nt(s["raw_entry"])[:60]: s for s in seed}
cache_f = D / "crossref_cache.json"
cache = json.load(open(cache_f)) if cache_f.exists() else {}
def crossref(r):
    q = r["raw"]
    if q in cache: return cache[q]
    u = "https://api.crossref.org/works?" + urllib.parse.urlencode({"query.bibliographic": q[:300], "rows": 3, "mailto": "icebib@example.org"})
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "IceEcology-bib/1.0"}), timeout=30))
        items = [{"doi": it["DOI"].lower(), "title": (it.get("title") or [""])[0], "year": (it.get("issued", {}).get("date-parts") or [[None]])[0][0],
                  "journal": (it.get("container-title") or [""])[0], "authors": "; ".join(f'{a.get("family","")}, {a.get("given","")}' for a in it.get("author", []))} for it in d["message"]["items"]]
    except Exception as e:
        print("crossref err", e); return []
    cache[q] = items; time.sleep(0.25); return items

refs = [r for r in refs if not (r["raw"] and r["raw"].startswith("Friedrich, C. 1997. Ökologische") and r["raw"].endswith("Meereises. Berichte zur Polarforschung 246. Bremerhaven: Alfred-Wegener-Institut für Polar- und Meeresforschung."))]  # listed twice
for r in refs:
    if r["raw"] and r["raw"][:5] in ("CAOFA", "PAME "): r["first"] = r["raw"][:5].strip(); r["report"] = True
    if r["raw"] and "arXiv:2601.05838" in r["raw"]: r["doi_printed"] = "10.48550/arxiv.2601.05838"
seen = collections.Counter()
for r in refs:
    r["doi"], r["doi_source"] = r.get("doi_printed"), "printed" if r.get("doi_printed") else None
    if r["doi"] and "9781118846582" in r["doi"]: r["doi"] = r["doi_source"] = None   # wrong DOI pasted into Gradinger 1999
    if not r["doi"] and r["raw"]:
        s = seed_by_raw.get(nt(r["raw"])[:60])
        if s and s.get("doi"): r["doi"], r["doi_source"] = s["doi"].lower(), "seed"
    if not r["doi"] and r["raw"] and r["year"] and len(r["title"]) > 15:
        for it in crossref(r):
            sim = difflib.SequenceMatcher(None, nt(it["title"]), nt(r["title"])).ratio()
            if sim >= 0.9 and it["year"] and abs(it["year"] - r["year"]) <= 1:
                r["doi"], r["doi_source"] = it["doi"], f"crossref {sim:.2f}"; break
    base = (r["first"] if r["first"].isupper() else re.sub(r"[^A-Za-z]", "", fold(r["first"]).title().replace(" ", ""))) + str(r["year"] or "InPress")
    seen[base] += 1
    r["citekey"] = base if seen[base] == 1 else base + "abcdefgh"[seen[base] - 1]
cache_f.write_text(json.dumps(cache, ensure_ascii=False))
DOI_FIX = {"Poltermann2001": "10.1007/s003000000177",
           # seed/Crossref had picked preprint or conference-abstract DOIs; these are the published papers cited
           "Babb2023": "10.1029/2023jc020157", "Bocquet2024": "10.1029/2023jc020848",
           "Hartmann2025": "10.1021/acs.est.4c08014", "Jackson2024": "10.1038/s41598-024-77821-9",
           "Tedesco2019": "10.1126/sciadv.aav4830",
           "Mcminn2004": "10.1017/s0025315404010112h",  # printed DOI lacks the trailing h that Cambridge registered
           "Johnson1961": None}  # a book (Cramer); seed DOI was a 1962 Mycologia book review  # seed had matched it to the 1998 paper's DOI
for r in refs:
    r.pop("doi_printed", None)
    if r["citekey"] in DOI_FIX: r["doi"], r["doi_source"] = DOI_FIX[r["citekey"]], "manual"
(D / "unresolved_citations.json").write_text(json.dumps(UNRESOLVED, indent=1))
(D / "refs.json").write_text(json.dumps(refs, ensure_ascii=False, indent=1))
print(len(refs), "refs;", sum(bool(r["doi"]) for r in refs), "with DOI", collections.Counter((r["doi_source"] or "none").split()[0] for r in refs))
print("no DOI:", [r["citekey"] for r in refs if not r["doi"]])
