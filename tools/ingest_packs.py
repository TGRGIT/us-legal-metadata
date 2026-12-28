"""Check pack writers' answers and add the good ones to a run (tools/ingest.py for JSONL made from plain text).

    python3 tools/convert_answers.py <workdir>
    python3 tools/ingest_packs.py <workdir> runs/<run_id>

Reads <workdir>/ans/*.jsonl, one {"id": cluster, "headnotes": [...], "no_holding": bool?}
a line, against <workdir>/req-trim/<id>.json. A bad line is reported and left for another try.
Updates the run's counts and README row.
"""
import collections, glob, json, os, re, subprocess, sys

work, run = sys.argv[1], sys.argv[2].rstrip("/")
slugs = set(open("taxonomies/headnotes-v2.txt").read().split())
have = {}
for f in glob.glob(run + "/records/*/*.jsonl"):
    with open(f) as fh:
        for l in fh:
            have[json.loads(l)["courtlistener_cluster_id"]] = 1
for f in glob.glob("runs/*/records/*/*.jsonl") + glob.glob("exclude/*.jsonl"):
    with open(f) as fh:
        have.update((json.loads(l)["courtlistener_cluster_id"], 1) for l in fh)
retry = []
new, bad, unknown = {}, collections.Counter(), collections.Counter()
for f in sorted(glob.glob(work + "/ans/*.jsonl")):
    for l in open(f):
        try:
            a = json.loads(l)
            cid = int(a["id"])
            if cid in have or cid in new:
                continue
            m = json.load(open("%s/req-trim/%d.json" % (work, cid)))
            ok = set(m["paragraphs"])
            hs = []
            assert 1 <= len(a["headnotes"]) <= 5, "count"
            for h in a["headnotes"]:
                s = list(dict.fromkeys(x for x in h["concept_slugs"] if x in slugs))[:3]
                unknown.update(x for x in h["concept_slugs"] if x not in slugs)
                x, y = h["first_paragraph"], h["last_paragraph"]
                # a paragraph that was only a citation is not in the trimmed text: step to the next kept one inside the range
                if x not in ok:
                    x = next((i for i in range(x + 1, x + 3) if i in ok), x)
                if y not in ok:
                    y = next((i for i in range(y - 1, y - 3, -1) if i in ok), y)
                assert x in ok and y in ok and x <= y, "paragraph"
                assert h["text"].strip() and len(h["text"].split()) <= 80, "text"
                hs.append({"text": h["text"].strip(), "concept_slugs": s, "first_paragraph": x, "last_paragraph": y,
                           "anchors": {"first": m["anchors"][str(x)], "last": m["anchors"][str(y)]}})
            new[cid] = {"courtlistener_cluster_id": cid, "court_id": m["court_id"], "date_filed": m["date_filed"],
                        "case_name": m["case_name"], "citation": m["citation"],
                        "courtlistener_opinion_id": m["courtlistener_opinion_id"],
                        "status": "no_holding" if a.get("no_holding") else "ok", "input": m["input"], "headnotes": hs}
        except Exception as e:
            bad["%s %s" % (type(e).__name__, str(e)[:30])] += 1
            retry.append(str(a["id"]) if isinstance(a, dict) else "")
with open(work + "/retry.ids", "w") as fh:
    fh.write("\n".join(x for x in retry if x))
if new:
    tmp = work + "/new.jsonl"
    with open(tmp, "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in new.values())
    subprocess.run([sys.executable, "tools/write_shards.py", run, tmp], check=True, stdout=subprocess.DEVNULL)
n, h, st = 0, 0, collections.Counter()
for f in glob.glob(run + "/records/*/*.jsonl"):
    with open(f) as fh:
        for l in fh:
            r = json.loads(l)
            n += 1
            h += len(r["headnotes"])
            st[r["status"]] += 1
m = json.load(open(run + "/run.json"))
m["counts"] = {"records": n, "headnotes": h, "by_status": dict(sorted(st.items()))}
json.dump(m, open(run + "/run.json", "w"), indent=2)
rid = os.path.basename(run)
row = "| [%s](%s/run.json) | %s | %s | %s | %s |" % (
    rid, run, format(n, ","), format(h, ","), m["status"].replace("_", " "), m["description"])
lines = [l for l in open("README.md").read().split("\n") if not l.startswith("| [%s]" % rid)]
last = max(i for i, l in enumerate(lines) if l.startswith("| [headnotes"))
lines.insert(last + 1, row)
open("README.md", "w").write("\n".join(lines))
print("added", len(new), "total", n, "rejected", dict(bad), "unknown slugs", sum(unknown.values()), unknown.most_common(5))
