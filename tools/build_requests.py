"""Write one request file per selected decision: a header and numbered paragraphs.

    python3 tools/build_requests.py <workdir>

Reads <workdir>/selected.jsonl and streams the opinions dump. Each decision's lead or
combined opinion goes to <workdir>/req/<cluster>.txt with its facts in <workdir>/req/<cluster>.json.
A text over 48,000 bytes keeps its first 36,000 and last 12,000 (whole paragraphs); one
under 1,500 bytes is left out.
"""
import hashlib, html, json, os, re, sys
from bulk import rows

work = sys.argv[1]
sel = {}
with open(work + "/selected.jsonl") as f:
    for l in f:
        d = json.loads(l)
        sel[str(d["courtlistener_cluster_id"])] = d
os.makedirs(work + "/req", exist_ok=True)

TYPES = ("020lead", "010combined", "015unamimous", "025plurality")
BLOCK = re.compile(r"</?(?:p|div|blockquote|author|h[1-6]|li|opinion|footnote|pre|br\s*/?)\b[^>]*>", re.I)
PAGE = re.compile(r"<(span|page-number)[^>]*(?:star-pagination|page-label)[^>]*>.*?</\1>|<page-number[^>]*>.*?</page-number>", re.S | re.I)


def paragraphs(ix, r):
    for col in ("html_with_citations", "xml_harvard", "html_lawbox", "html_columbia", "html", "plain_text"):
        t = r[ix[col]]
        if len(t) > 100:
            break
    pre = col == "plain_text" or "<pre" in t[:500]
    t = PAGE.sub(" ", t)
    if pre:
        t = BLOCK.sub("\n\n", t)
        parts = re.split(r"\n\s*\n", t)
    else:
        parts = BLOCK.sub("\x00", t).split("\x00")
    out = []
    for p in parts:
        p = " ".join(html.unescape(re.sub(r"<[^>]+>", "", p)).split())
        if p:
            out.append(p)
    return out


best = {}
n = 0
for ix, r in rows("opinions"):
    cid = r[ix["cluster_id"]]
    d = sel.get(cid)
    if not d or r[ix["type"]] not in TYPES:
        continue
    rank = TYPES.index(r[ix["type"]])
    if best.get(cid, 9) <= rank:
        continue
    ps = paragraphs(ix, r)
    size = [len(p.encode()) for p in ps]
    if sum(size) < 1500:
        continue
    keep, note, cut = list(range(len(ps))), "", sum(size) > 48000
    if cut:
        head, tail, used = [], [], 0
        for i, s in enumerate(size):
            if used + s > 36000:
                break
            head.append(i)
            used += s
        used = 0
        for i in range(len(ps) - 1, len(head) - 1, -1):
            if used + size[i] > 12000:
                break
            tail.append(i)
            used += size[i]
        keep = head + tail[::-1]
        first = len(head) + 1
        last = len(ps) - len(tail)
        note = "(Paragraphs %d to %d were left out.)\n" % (first, last)
        # one paragraph longer than the head allowance: send its start
        if not head:
            ps[0] = ps[0].encode()[:36000].decode("utf-8", "ignore")
            keep = [0] + tail[::-1]
            note = "(The text was shortened.)\n"
    body = "\n".join("[%d] %s" % (i + 1, ps[i]) for i in keep)
    year = d["date_filed"][:4]
    with open("%s/req/%s.txt" % (work, cid), "w") as f:
        f.write("%s, %s (%s)\n%s\n%s\n" % (d["case_name"], d["citation"] or "", year, note, body))
    meta = dict(d, courtlistener_opinion_id=int(r[ix["id"]]), paragraphs=[i + 1 for i in keep],
                input={"paragraph_count": max(keep) + 1, "text_chars": len(body), "truncated": cut,
                       "text_sha256": hashlib.sha256(body.encode()).hexdigest()},
                anchors={str(i + 1): " ".join(ps[i].split()[:8]) for i in keep})
    with open("%s/req/%s.json" % (work, cid), "w") as f:
        json.dump(meta, f)
    n += cid not in best
    best[cid] = rank
    if n % 500 == 0:
        print("requests", n, flush=True)
print("done", n, flush=True)
