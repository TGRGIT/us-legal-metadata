"""Choose court of appeals decisions no run holds yet, most cited first.

    python3 tools/select_decisions.py <workdir> <n>

Writes <workdir>/selected.jsonl. Published decisions of the 13 circuits cited at least
twice. Skips every cluster any run holds or lists, and duplicate copies of one decision
(same court and date with the same reporter citation or the same case name).
"""
import glob, json, re, sys
from bulk import rows

work, want = sys.argv[1], int(sys.argv[2])
COURTS = {"ca%d" % i for i in range(1, 12)} | {"cadc", "cafc"}

done = set()
for f in glob.glob("runs/*/records/*/*.jsonl") + glob.glob("runs/*/selection.jsonl") + glob.glob("exclude/*.jsonl"):
    with open(f) as fh:
        done.update(json.loads(l)["courtlistener_cluster_id"] for l in fh)

court_of = {}
for ix, r in rows("dockets"):
    if r[ix["court_id"]] in COURTS:
        court_of[r[ix["id"]]] = r[ix["court_id"]]
print("circuit dockets", len(court_of), flush=True)

cand = []
for ix, r in rows("opinion-clusters"):
    court = court_of.get(r[ix["docket_id"]])
    if not court or r[ix["precedential_status"]] != "Published":
        continue
    cited = int(r[ix["citation_count"]] or 0)
    cid = int(r[ix["id"]])
    if cited >= 2 or cid in done:
        cand.append((cid, court, r[ix["date_filed"]], r[ix["case_name"]], cited))
print("candidates", len(cand), flush=True)

ids = {c[0] for c in cand}
cites = {}
RANK = ("F.4th", "F.3d", "F.2d", "F.", "F. App'x", "U.S. App. D.C.")
for ix, r in rows("citations"):
    cid = int(r[ix["cluster_id"]] or 0)
    if cid in ids:
        rep = r[ix["reporter"]]
        cites.setdefault(cid, []).append((RANK.index(rep) if rep in RANK else 99,
                                          "%s %s %s" % (r[ix["volume"]], rep, r[ix["page"]])))


def keys(cid, court, date, name):
    k = [(court, date, c) for i, c in cites.get(cid, []) if i < 99]
    n = re.sub(r"[^a-z0-9]", "", name.lower())
    return k + [(court, date, n)] if n else k


seen = set()
for cid, court, date, name, _ in cand:
    if cid in done:
        seen.update(keys(cid, court, date, name))
n = 0
with open(work + "/selected.jsonl", "w") as out:
    for cid, court, date, name, cited in sorted(cand, key=lambda c: (-c[4], c[0])):
        k = keys(cid, court, date, name)
        if cid in done or seen.intersection(k):
            continue
        seen.update(k)
        lead = min(cites.get(cid, []), default=(0, None))[1]
        out.write(json.dumps({"courtlistener_cluster_id": cid, "court_id": court, "date_filed": date,
                              "case_name": name, "citation": lead, "cited": cited}) + "\n")
        n += 1
        if n == want:
            break
print("selected", n, flush=True)
