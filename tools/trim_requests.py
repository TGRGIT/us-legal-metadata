"""Cut tokens a headnote does not need from request files, keeping every paragraph's number.

    python3 tools/trim_requests.py <workdir> [--dry]

From <workdir>/req to <workdir>/req-trim: drops reporter citations ("123 F.3d 456, 460 (9th Cir. 1999)";
case names, statutes and rules stay), counsel listings near the top, and everything from a separate
opinion's heading on. Then a text still over 48,000 bytes keeps whole paragraphs from its first 36,000
and last 12,000. The .json gets the new text's size, hash and paragraph list.
"""
import glob, hashlib, json, os, re, sys

work, dry = sys.argv[1], "--dry" in sys.argv
CAP, HEAD, TAIL = 48000, 36000, 12000
REP = (r"(?:U\. ?S\.|S\. ?Ct\.|L\. ?Ed\.(?: ?2d)?|F\. ?(?:2d|3d|4th)|F\.|F\. ?Supp\.(?: ?(?:2d|3d))?|F\. ?App['’]x\.?|"
       r"Fed\. ?Appx\.?|F\. ?R\. ?D\.|B\. ?R\.|(?:A|P|So|N\. ?E|N\. ?W|S\. ?E|S\. ?W)\.(?: ?(?:2d|3d))?|Cal\. ?Rptr\.(?: ?(?:2d|3d))?|"
       r"N\. ?Y\. ?S\.(?: ?2d)?|U\. ?S\. ?App\. ?D\. ?C\.|Fed\. ?Cas\.|Ct\. ?Cl\.|WL|U\.S\.P\.Q\.(?: ?2d)?|T\. ?C\.)")
ONE = r"\d{1,4} " + REP + r" ?(?:at )?[\d_—-]+(?:[-–]\d+)?(?:, (?:at )?\d+(?:[-–]\d+)?(?: ?(?:n|nn)\. ?\d+(?:[-–]\d+)?)?(?!\d* " + REP + r"))*"
CITE = re.compile(r",? ?" + ONE + r"(?:[,;] ?" + ONE + r")*(?: ?\((?:[^()]{0,40}\b)?(?:1[789]|20)\d\d\))?")
SEP = re.compile(r"^(?:Judge |Chief Judge )?[A-Z][\w.'’ ,-]{2,80}(?:Circuit|District|Chief|Senior|Associate)[\w ,]{0,40}(?:Judges?|Justice)[^.]{0,60}\b(?:dissenting|concurring)\b", re.I)
COUNSEL = re.compile(r"\bfor (?:the )?(?:plaintiffs?|defendants?|petitioners?|respondents?|appell(?:ant|ee)s?|intervenors?|amic(?:us|i)|United States)\b", re.I)

os.makedirs(work + "/req-trim", exist_ok=True)
a = b = n = cut = seps = 0
for f in glob.glob(work + "/req/*.json"):
    cid = os.path.basename(f)[:-5]
    out = "%s/req-trim/%s" % (work, cid)
    if os.path.exists(out + ".json") and not dry:
        continue
    try:
        m = json.load(open(f))
    except ValueError:
        continue  # still being written
    lines = open(f[:-5] + ".txt").read().rstrip("\n").split("\n")
    top = [l for l in lines[:3] if not re.match(r"\[\d+\] ", l)]
    ps = [re.match(r"\[(\d+)\] (.*)", l).groups() for l in lines[len(top):] if re.match(r"\[\d+\] ", l)]
    a += sum(len(t) for _, t in ps)
    total, used, keep = sum(len(t) for _, t in ps), 0, []
    for i, (k, t) in enumerate(ps):
        if used > 3000 and len(t) < 250 and SEP.match(t):
            seps += 1
            break
        used += len(t)
        if used < 0.25 * total and len(t) < 700 and COUNSEL.search(t) and re.search(r"\bfor\b[^.]{0,60}\.?$|, for |with (?:him|her|them|whom)|on (?:the )?briefs?", t):
            continue
        t = CITE.sub("", t)
        if t.strip(" .,;()"):
            keep.append((k, t))
    size = [len(t.encode()) for _, t in keep]
    note = top[1] if len(top) > 1 else ""
    trunc = m["input"]["truncated"]
    if sum(size) > CAP:
        u, h = 0, 0
        while h < len(size) and u + size[h] <= HEAD:
            u += size[h]; h += 1
        u, e = 0, len(size)
        while e > h and u + size[e - 1] <= TAIL:
            e -= 1; u += size[e]
        if h and e > h:
            keep, trunc = keep[:h] + keep[e:], True
            cut += 1
    ks = [int(k) for k, _ in keep]
    if trunc:
        gap = max(((y - x, x + 1, y - 1) for x, y in zip(ks, ks[1:])), default=(0,))
        note = "(Paragraphs %d to %d were left out.)" % gap[1:] if gap[0] > 1 else note
    body = "\n".join("[%s] %s" % x for x in keep)
    b += len(body)
    n += 1
    if dry or not keep:
        continue
    with open(out + ".txt", "w") as o:
        o.write("%s\n%s%s\n" % (top[0], note + "\n" if note.strip() else "", body))
    m["paragraphs"] = ks
    m["input"].update(text_chars=len(body), truncated=trunc, text_sha256=hashlib.sha256(body.encode()).hexdigest())
    json.dump(m, open(out + ".json", "w"))
print("trimmed", n, "chars", a, "->", b, "(%.0f%%)" % (100 * b / max(a, 1)), "shortened", cut, "separate opinions cut", seps)
