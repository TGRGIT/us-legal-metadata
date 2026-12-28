"""Turn the writers' plain-text answers (<work>/raw/*.txt) into the JSONL ingest.py reads (<work>/ans/). Prints counts and problems."""
import sys,re,glob,json,os
work=sys.argv[1]; os.makedirs(work+"/ans",exist_ok=True)
L=re.compile(r"^(\d+)(?:-(\d+))?(?:, ?\d+(?:-\d+)?)* +(\S.*?|-)? *\| *(.+)$")
tot=badl=miss=stray=0; why=[]
for f in sorted(glob.glob(work+"/raw/*.txt")):
    n=os.path.basename(f)[:-4]; ids=set(open(f"{work}/packs/{n}.ids").read().split())
    out={};cur=None;bad=set()
    for l in open(f):
        l=l.strip()
        if not l or l.startswith("```"): continue
        m=re.match(r"^=== *(\d+)( +NO_HOLDING)?$",l)
        if m:
            cur=m.group(1) if m.group(1) in ids else None
            if cur is None: stray+=1; continue
            out[cur]={"id":int(cur),"no_holding":bool(m.group(2)),"headnotes":[]}; continue
        if cur is None: continue
        m=L.match(l)
        if not m: badl+=1; bad.add(cur); why.append(n+": "+l[:50]); continue
        a,b,s,t=m.groups()
        if s and "social-security-disability" in s: s=s.replace("credibility-in-immigration","-")  # a recurring slip
        out[cur]["headnotes"].append({"text":t.strip(),"concept_slugs":[x for x in re.split(r"[ ,]+",s or "") if x.strip("-")],"first_paragraph":int(a),"last_paragraph":int(b or a)})
    good=[v for k,v in out.items() if k not in bad]
    open(f"{work}/ans/{n}.jsonl","w").writelines(json.dumps(v)+"\n" for v in good)
    tot+=len(good); miss+=len(ids)-len(good)
print("converted",tot,"missing",miss,"bad lines",badl,"stray ids",stray,why[:5])
