#!/usr/bin/env python3
"""Parse the SAMBR sea-ice biota long report: reference list -> refs.json, with FEC(s) from the citing sections.

Input : $SAMBR_PROJECT/2_data/literature/seaice_biota/long.txt  (pandoc --track-changes=accept of the
        'SAMBR Sea ice biota update_long' docx; the draft itself is internal and NOT in this repo)
Output: $SAMBR_PROJECT/2_data/literature/seaice_biota/refs_parsed.json
"""
import json, os, pathlib, re, unicodedata, collections
PROJ = pathlib.Path(os.environ.get("SAMBR_PROJECT", pathlib.Path.home() / "Documents/Research/Projects/2026-SAMBR"))
D = PROJ / "2_data/literature/seaice_biota"
L = (D / "long.txt").read_text().split("\n")

FECS = {"01": "Sea ice microbes", "02": "Sea ice fungi", "03": "Sea ice algae and other protists",
        "04": "Sea ice meiofauna", "05": "Sea ice macrofauna", "06": "Cross-cutting (ice physics, syntheses, uses)"}
def find(pfx, start=0):
    return next(i for i, l in enumerate(L) if i >= start and l.strip().startswith(pfx))
i_mic, i_fun, i_alg = find("FEC sea ice microbes"), find("FEC sea ice fungi"), find("FEC sea ice algae")
i_mei, i_mac, i_sum = find("FEC sea ice meiofauna"), find("FEC sea ice macrofauna"), find("Summary of key findings")
i_ref = find("References", i_sum); i_add = find("ADD", i_ref)
SECT = [("06", 0, i_mic), ("01", i_mic, i_fun), ("02", i_fun, i_alg), ("03", i_alg, i_mei), ("04", i_mei, i_mac),
        ("05", i_mac, i_sum), ("06", i_sum, i_ref)]

def fold(s): return unicodedata.normalize("NFKD", s.replace("ø","o").replace("Ø","O").replace("æ","ae")).encode("ascii", "ignore").decode().lower()
def last(s): return fold(s).replace("-", " ").split()[-1] if s.strip() else ""

# ---- reference entries
ents, cur = [], None
START = re.compile(r"^[A-ZÀ-ÞØÆÅ][\w'’\-ÀÁÂÄÅÆÇÉÈÊËÍÏÑÓÖØÚÜßàáâäåæçèéêëíïñóöøúüý]+(?: [A-Z][\w\-]+)?(?:,| et al| \(| and| &| [0-9]{4}| n\.d\.)|^(?:van|von|de|der|du|le|la) [A-Z]")
for l in L[i_ref + 1:i_add]:
    s = l.strip()
    if not s: continue
    if cur and not START.match(s) or (cur and re.match(r"^(of the|Topical|Change,|Polar Research \d)", s)):
        cur += " " + s
    else:
        if cur: ents.append(cur)
        cur = s
if cur: ents.append(cur)

refs = []
for e in ents:
    m = re.search(r"\b((?:19|20)\d\d)([a-z]?)\b", e)
    year, suf = (int(m.group(1)), m.group(2)) if m else (None, "")
    first = re.split(r"[,(]| and | et al", e)[0].strip()
    first = re.sub(r"\s+[A-Z]\.?$", "", first)
    auth_part = e[:m.start()] if m else e
    n_auth = len(re.findall(r"[A-Z]\.(?:[A-Z]\.|-[A-Z]\.)*(?:,| and| &|$| et)", auth_part))
    second = None
    mm = re.search(r"(?:and|&)\s+([A-ZÀ-Þ][\w'’\-À-ÿ]+(?: [a-z]+ [A-Z][\w\-]+)?)", auth_part)
    if mm and " et al" not in auth_part and n_auth <= 2: second = mm.group(1)
    rest = e[m.end():].lstrip("). ") if m else ""
    title = re.split(r"(?<=[a-z0-9\)\?])\. ", rest, maxsplit=1)[0].strip() if rest else ""
    doi = re.search(r"(10\.\d{4,9}/[^\s,;]+)", e)
    refs.append({"raw": e, "first": first, "second": second, "etal": " et al" in auth_part or n_auth > 2,
                 "year": year, "suffix": suf, "title": title, "doi_printed": doi.group(1).rstrip(".").lower() if doi else None})

# ---- in-text citations per section
cit_re = re.compile(r"([A-ZÀ-Þ][\w'’\-À-ÿ]+(?:[ -](?:van|von|de)? ?[A-ZÀ-Þ][\w\-À-ÿ]+)?)(?: et al\.?| (?:and|&) [A-ZÀ-Þ][\w'’\-À-ÿ]+)?,? \(?((?:19|20)\d\d)([a-z]?)")
def key(name, y, s=""): return (fold(name).split()[-1] if name else "", y, s)
by_key = collections.defaultdict(list)
for r in refs:
    by_key[(last(r["first"]), r["year"])].append(r)
for r in refs: r["fec_cites"] = collections.Counter()
unmatched = collections.Counter()
for fec, a, b in SECT:
    txt = " ".join(L[a:b])
    hits = []
    for m in re.finditer(r"([A-ZÀ-Þ][\w'’\-À-ÿ]+)(?: et al\.?| (?:and|&) [A-ZÀ-Þ][\w'’\-À-ÿ]+)?,? \(?((?:19|20)\d\d)([a-z]?)((?:, ?(?:19|20)\d\d[a-z]?)*)", txt):
        hits.append((m, m.group(1), int(m.group(2)), m.group(3)))
        for extra in re.findall(r"((?:19|20)\d\d)([a-z]?)", m.group(4)):
            hits.append((m, m.group(1), int(extra[0]), extra[1]))
    for m, nm0, y, s in hits:
        nm = last(nm0)
        cands = by_key.get((nm, y), [])
        if s: cands = [c for c in cands if c["suffix"] == s] or cands
        if not cands:
            if nm not in ("in", "the", "since", "from", "between", "during", "and", "to", "by", "until", "of", "after", "before") and not nm.isdigit():
                unmatched[(nm0, y, s, fec)] += 1
            continue
        etal = "et al" in m.group(0)
        pick = [c for c in cands if c["etal"] == etal] or cands
        for c in pick: c["fec_cites"][fec] += 1
for r in refs:
    r["fecs"] = sorted(r["fec_cites"]); r["fec_cites"] = dict(r["fec_cites"])
    r["cited"] = bool(r["fecs"])
(D / "refs_parsed.json").write_text(json.dumps(refs, ensure_ascii=False, indent=1))
print(len(refs), "refs;", sum(r["cited"] for r in refs), "matched to citations")
print("per FEC", collections.Counter(f for r in refs for f in r["fecs"]))
print("uncited:", [f'{r["first"]} {r["year"]}{r["suffix"]}' for r in refs if not r["cited"]])
(D / "unmatched_citations.json").write_text(json.dumps([list(k) + [v] for k, v in unmatched.items()], ensure_ascii=False, indent=0))
print("unmatched citations:", len(unmatched))
