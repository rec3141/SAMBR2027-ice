# SAMBR 2027: Sea Ice Biota

Code, derived data and web portal mapping the literature cited in the CAFF CBMP-Marine **Sea Ice Biota Expert
Network** update for the *State of the Arctic Marine Biodiversity Report* (SAMBR) 2027. Sister portal of
[SAMBR 2027 Plankton](https://cryomics.org/SAMBR2027/) (same map/table code).

Portal: **https://cryomics.org/SAMBR2027-ice/**

## Pipeline
| Step | Script | What |
|---|---|---|
| 1 | `code/refs/parse_refs.py` | Splits the draft report's reference list and assigns each entry to the FEC sections whose text cites it (author–year matching, multi-year citations such as "Campbell et al. 2017, 2022") |
| 2 | `code/refs/resolve_refs.py` | Adds papers cited in the text but missing from the list, folds year mismatches into the listed entry, assigns DOIs (printed → earlier compiled-list seed → Crossref title match ≥ 0.9), makes citekeys |
| 3 | `code/refs/build_packets.py` | Reader packets for every reference with a full text (full texts from the Arctic Ecology ch. 11 literature store; not in this repo) |
| 4 | LLM readers (Sonnet) | Sampling sites, study type, observation span, habitat, a status/trend line, and a note when none exists |
| 5 | `code/geo/compile_geo.py` | Sites → LMEs (CAFF ABDS `lme_arctic`), FEC × LME matrices, GeoJSON, CSV/XLSX |
| 6 | `code/geo/build_annotations.py` | Notes for the portal (`web/data/annotations.json`) |
| 7 | `./deploy.sh` | rsync `web/` to cryomics.org |

The draft report, the full texts and the PDFs are not in this repository.

## Conventions
- **FECs:**
  - 01 Sea ice microbes
  - 02 Sea ice fungi
  - 03 Sea ice algae and other protists
  - 04 Sea ice meiofauna
  - 05 Sea ice macrofauna
  - 06 Cross-cutting: introduction, ice physics, the cross-FEC summaries, and uses.
- A paper counts under **every** FEC section that cites it. `fec` is the section citing it most often.
- Location precision, LME assignment and domain-scale handling follow the plankton portal (see its README).
- `fulltext`:
  - `yes`: read.
  - `no`: no full text held. These are mostly books, theses and reports, plus a few paywalled papers.
  - `unreadable`: the text we hold is a different paper.
- **Notes** come from the full-text annotations of the Arctic Ecology 2e ch. 11 review where available (`set: ch11`), otherwise they were written for this portal (`set: new`).
