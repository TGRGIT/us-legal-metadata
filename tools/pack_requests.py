"""Pack trimmed request files that no pack holds yet into packs of about <kb> KB.

    python3 tools/pack_requests.py <workdir> <kb> <count> <tag> [max_packs]

Each pack is the prompt, the decisions, and the list of ids to answer. With max_packs, only full packs are made."""
import sys,os,glob,json,random
work,kb,count,tag=sys.argv[1],float(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
os.makedirs(work+"/packs",exist_ok=True); os.makedirs(work+"/raw",exist_ok=True)
prompt=open(work+"/prompt.md").read().rstrip()
used=set()
for f in glob.glob(work+"/packs/*.ids"): used|=set(open(f).read().split())
order=[str(json.loads(l)["courtlistener_cluster_id"]) for l in open(work+"/selected.jsonl")]
av=[(c,os.path.getsize(f"{work}/req-trim/{c}.txt")) for c in order if c not in used and os.path.exists(f"{work}/req-trim/{c}.json")][:count]
# first fit in shuffled order mixes long and short
bins=[]
random.Random(7).shuffle(av)
for c,s in av:
    for b in bins:
        if b[0]+s<=kb*1000: b[0]+=s;b[1].append(c);break
    else: bins.append([s,[c]])
top=int(sys.argv[5]) if len(sys.argv)>5 else len(bins)
bins=[b for b in bins if b[0]>=kb*800 or len(sys.argv)<=5][:top]
for i,(s,ids) in enumerate(bins,1):
    n=f"{tag}-{i:03d}"
    with open(f"{work}/packs/{n}.txt","w") as o:
        o.write(prompt+"\n\n## The decisions\n\n")
        for c in ids: o.write(f"=== {c}\n"+open(f"{work}/req-trim/{c}.txt").read().rstrip("\n")+"\n")
        o.write(f"\n## End of the decisions\n\nWrite the answers for these {len(ids)} decisions, in this order: "+", ".join(ids)+"\n")
    open(f"{work}/packs/{n}.ids","w").write("\n".join(ids))
print(len(av),"waiting;",sum(len(b[1]) for b in bins),"in",len(bins),"packs, KB:",[round(b[0]/1000) for b in bins],"n:",[len(b[1]) for b in bins])
