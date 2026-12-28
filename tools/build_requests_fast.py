"""Run tools/build_requests.py with a faster reader for the opinions dump: rows are cut at
their first two columns with a byte regex and only rows naming a selected cluster are parsed."""
import sys,re,csv,json,subprocess,threading,runpy,time
sys.path.insert(0,'tools')
import bulk
work=sys.argv[1]
sel={json.loads(l)["courtlistener_cluster_id"] for l in open(work+"/selected.jsonl")}
want={str(c).encode() for c in sel}
START=re.compile(rb'\n(?="\d+","\d{4}-\d\d-\d\d \d\d:)')
def rows(name):
    p=subprocess.Popen(["lbzip2","-dc"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    threading.Thread(target=bulk._feed,args=("%s/%s-%s.csv.bz2"%(bulk.BASE,name,bulk.SNAPSHOT),p.stdin),daemon=True).start()
    headl=p.stdout.readline(); head=next(csv.reader([headl.decode()],escapechar="\\",doublequote=False))
    ix={h:i for i,h in enumerate(head)}
    print("cols",head,flush=True)
    seen=0;odd=0;t0=time.time();buf=b"";gb=0
    LAST=re.compile(rb'"(\d+)"\s*$')
    def parse(raw):
        r=next(csv.reader(raw.decode("utf-8","replace").splitlines(True),escapechar="\\",doublequote=False))
        return r if len(r)==len(head) else None
    def emit(raw):
        nonlocal seen,odd
        seen+=1
        m=LAST.search(raw,max(0,len(raw)-40))
        if m and m.group(1) in want:
            r=parse(raw)
            if r is None: odd+=1
            else: return r
    while True:
        b=p.stdout.read(1<<24)
        if not b: break
        gb+=len(b)
        buf+=b
        parts=START.split(buf)
        buf=parts.pop()
        for x in parts:
            r=emit(x)
            if r: yield ix,r
        if gb%(1<<33)<(1<<24): print("GB",gb>>30,"rows",seen,"odd",odd,"s",int(time.time()-t0),flush=True)
    r=emit(buf)
    if r: yield ix,r
    if p.wait(): raise RuntimeError("decompression failed")
    print("rows",seen,"odd",odd,"GB",gb>>30,flush=True)
bulk.rows=rows
sys.argv=["build_requests.py",work]
runpy.run_path("tools/build_requests.py",run_name="__main__")
