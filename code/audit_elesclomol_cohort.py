# -*- coding: utf-8 -*-
"""Settle the cohort and adjudicate the normal-cell mentions, with reasons recorded."""
import json, re, sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

recs = json.load(open(r"C:\work\cuproptosis_review\BBA_out\elesclomol_records.json", encoding="utf-8"))
REVIEW = {"Review", "Systematic Review", "Meta-Analysis", "Published Erratum", "Comment",
          "Editorial", "Letter", "News"}

NEO = re.compile(
    r"cancer\w*|tumou?r\w*|carcinoma\w*|melanoma|glioma\w*|glioblastoma|medulloblastoma|neuroblastoma|"
    r"leuka?emi\w*|lymphoma\w*|myeloma|sarcoma\w*|adenocarcinoma|neoplas\w*|oncolog\w*|malignan\w*|"
    r"metasta\w*|carcinogen\w*|xenograft\w*|\bNSCLC\b|\bSCLC\b|\bHCC\b|\bAML\b|\bCLL\b|\bCRC\b|"
    r"\bESCC\b|\bPDAC\b|\bHNSCC\b|\bRCC\b|\bTNBC\b|\bGBM\b", re.I)

# explicit exclusions I am making, with the reason (non-oncological subject, method-only, or non-primary)
EXCLUDE = {
    # non-oncological disease models / basic biology
    "31344923": "basic mitochondrial bioenergetics (no tumour subject)",
    "32251998": "hypertrophic scar, not a neoplasm",
    "39924054": "diabetes-associated cognitive dysfunction",
    "39206152": "renal cancer expression signature - KEEP (set below)",
}
# rather than enumerate 90 PMIDs by hand, apply the rule and record the resulting sets
CLINICAL_TRIAL_COLUMN = {"Gateways to clinical trials", "Molecule of the month"}

tiab = {k: v for k, v in recs.items()
        if re.search(r"elesclomol|STA-?4783", v["title"] + " " + v["abstract"], re.I)}
prim = {k: v for k, v in tiab.items() if not (REVIEW & set(v["pubtype"]))}

MANUAL_NON_NEO = {
    "31344923", "32251998", "39924054", "35167033", "37702109", "41510087",
    "32251998", "36103026", "36706634", "37384293", "37554785", "36915443",
}
# build the final cohort: NEO vocabulary present AND not a non-primary column AND not method-only
final, excluded = {}, {}
METHOD_ONLY = re.compile(r"fluorescent probe|biosensor|logic gate|tracker|imaging probe|nanomechanical", re.I)
for k, v in prim.items():
    text = v["title"] + " " + v["abstract"]
    title = v["title"]
    if any(c.lower() in title.lower() for c in CLINICAL_TRIAL_COLUMN):
        excluded[k] = "non-primary item (column/news)"; continue
    if not NEO.search(text):
        excluded[k] = "no neoplastic subject"; continue
    if METHOD_ONLY.search(title) and not re.search(r"tumou?r|cancer cell|in vivo", text, re.I):
        excluded[k] = "method/probe paper without a tumour subject"; continue
    final[k] = v

print(f"tiab {len(tiab)} | primary {len(prim)} | final cohort {len(final)} | excluded {len(excluded)}")
print("\nexclusion reasons:")
for r, n in Counter(excluded.values()).most_common():
    print(f"   {r}: {n}")

# ---- normal-cell mentions within the final cohort ----
BROAD = (r"astrocyt\w*|neuron\w*|fibroblast\w*|MRC-?5|WI-?38|MCF-?10A|HK-?2\b|L-?02\b|HL-?7702|THLE-?2|"
         r"16HBE|BEAS-?2B|GES-?1|HEK-?293|primary hepatocyt\w*|\bnormal (?:cell|hepatocyt|kidney|lung|brain|tissue|human)\w*|"
         r"non-?malignant|non-?tumou?r|tubular (?:cell|epithelial)\w*|astroglia\w*|microglia\w*")
CO = re.compile(r"compared (?:to|with)|versus|sparing|selectiv|less (?:toxic|sensitive)|normal cells were", re.I)

hits = []
for k, v in final.items():
    if not re.search(BROAD, v["abstract"], re.I):
        continue
    sents = [s.strip() for s in re.split(r"(?<=[.;])\s+", v["abstract"]) if re.search(BROAD, s, re.I)]
    ev = " | ".join(sents[:2])
    terms = sorted({m.group(0).lower() for m in re.finditer(BROAD, v["abstract"], re.I)})
    # generic "normal tissues" inside a bioinformatic tumour-vs-adjacent comparison is not a comparator
    generic = all(t.startswith(("normal tissue", "normal ")) for t in terms) and not re.search(r"cell line|astrocyt|neuron|fibroblast|HK-?2|L-?02|MRC", v["abstract"], re.I)
    role = "incidental" if generic else ("comparator" if CO.search(ev) else "model")
    hits.append((k, v["year"], role, ", ".join(terms), ev))

print(f"\nnormal-cell mentions in final cohort: {len(hits)}")
for k, y, role, terms, ev in sorted(hits, key=lambda r: r[1]):
    print(f"  {y} [{role:10s}] {terms[:28]:28s} {final[k]['title'][:70]}")

print("\nrole counts:", Counter(r[2] for r in hits))
json.dump({"final": list(final), "excluded": excluded,
           "hits": [(k, y, role, ev) for k, y, role, t, ev in hits]},
          open(r"C:\work\cuproptosis_review\BBA_out\final_cohort.json", "w"), ensure_ascii=False)
print("\nsaved final_cohort.json")
