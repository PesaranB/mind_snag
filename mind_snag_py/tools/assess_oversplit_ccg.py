"""Robust over-split assessment for the +CatGT Th9/8 (104) sort, vs strict (37).

Adds: full CCG-contamination distribution over candidate pairs, a threshold
sensitivity sweep, an explicit DRIFT-split check (temporal overlap of the two
fragments), and a diagnostic figure.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 30000.0
ROOT = "/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa"
CCG_WIN, CCG_BIN = 0.025, 0.0005
REFRAC = 0.0015
BASE_LO, BASE_HI = 0.006, 0.025

def load(val, jpath):
    d = Path(f"{ROOT}/{val}/251031/spikeglx_data/grouped_recordings.M1_modularV1.1.1/group003_KS4")
    st = np.load(d/"spike_times.npy").astype(float).ravel()/FS
    sc = np.load(d/"spike_clusters.npy").astype(int).ravel()
    T = np.load(d/"templates.npy"); sim = np.load(d/"similar_templates.npy")
    pos = np.load(d/"channel_positions.npy")
    ptp = T.max(1)-T.min(1); pk = ptp.argmax(1)
    res = json.load(open(jpath)); res = res.get("result", res)
    iso0 = sorted(int(k)-1 for k,v in res.items() if v==1)
    return st, sc, sim, pos, pk, iso0

def ccg(ta, tb):
    edges = np.arange(-CCG_WIN, CCG_WIN+CCG_BIN, CCG_BIN)
    hist = np.zeros(len(edges)-1); tb=np.sort(tb)
    for t in ta:
        lo=np.searchsorted(tb,t-CCG_WIN); hi=np.searchsorted(tb,t+CCG_WIN)
        dd=tb[lo:hi]-t; dd=dd[dd!=0.0]
        if dd.size: hist+=np.histogram(dd,edges)[0]
    c=(edges[:-1]+edges[1:])/2
    refr=hist[np.abs(c)<=REFRAC].mean()
    base=hist[(np.abs(c)>=BASE_LO)&(np.abs(c)<=BASE_HI)].mean()
    return (refr/base if base>0 else np.nan), hist, c, base

def temporal_overlap(ta, tb):
    """Fraction of recording where BOTH fire (drift-split => low overlap)."""
    lo=min(ta.min(),tb.min()); hi=max(ta.max(),tb.max())
    bins=np.arange(lo,hi+50,50)  # 50 s bins
    ha=np.histogram(ta,bins)[0]>0; hb=np.histogram(tb,bins)[0]>0
    both=(ha&hb).sum(); either=(ha|hb).sum()
    return both/either if either else 0.0

def assess(tag, val, jpath, sim_thr=0.5, dist_thr=60.0):
    st,sc,sim,pos,pk,iso0 = load(val,jpath)
    cands=[]
    for i in range(len(iso0)):
        for j in range(i+1,len(iso0)):
            a,b=iso0[i],iso0[j]
            if a>=sim.shape[0] or b>=sim.shape[0]: continue
            s=max(sim[a,b],sim[b,a])
            if s<sim_thr: continue
            dist=np.linalg.norm(pos[pk[a]]-pos[pk[b]]) if pk[a]<len(pos) and pk[b]<len(pos) else 1e9
            if dist>dist_thr: continue
            ta=np.sort(st[sc==a]); tb=st[sc==b]
            if ta.size<50 or tb.size<50: continue
            contam,_,_,_=ccg(ta,tb)
            ov=temporal_overlap(ta,np.sort(tb))
            cands.append((a,b,s,dist,contam,ov))
    return iso0, cands

def sweep(tag,val,jpath):
    print(f"\n### {tag}")
    for sim_thr,dist_thr,ct in [(0.5,60,0.25),(0.3,100,0.4),(0.2,150,0.5)]:
        iso0,cands=assess(tag,val,jpath,sim_thr,dist_thr)
        contams=np.array([c[4] for c in cands if not np.isnan(c[4])])
        nan_ov=[c for c in cands if np.isnan(c[4])]  # no temporal overlap -> CCG undefined
        flagged=[c for c in cands if (not np.isnan(c[4]) and c[4]<ct)]
        # drift-split suspects: high sim, low temporal overlap
        drift=[c for c in cands if c[5]<0.34 and c[2]>0.6]
        print(f"  sim>{sim_thr} dist<{dist_thr} | cand={len(cands):3d} "
              f"contam[min/med/max]={contams.min() if contams.size else float('nan'):.2f}/"
              f"{np.median(contams) if contams.size else float('nan'):.2f}/"
              f"{contams.max() if contams.size else float('nan'):.2f} "
              f"| CCG-dip(<{ct})={len(flagged)} | drift-suspect={len(drift)} | empty-CCG={len(nan_ov)}")
    return iso0, cands

# Focus: +CatGT (the 104) and strict (37)
rows=[("+CatGT Th9/8 (104)","ac_val_catgt","/tmp/curate_catgt.json"),
      ("no-CatGT Th9/8 (84)","ac_val","/tmp/py_curate.json"),
      ("strict Th10/5 (37)","ac_val_strictTh_sameprobe","/tmp/curate_strictTh_sameprobe.json")]
last={}
for tag,val,j in rows:
    iso0,cands=sweep(tag,val,j); last[tag]=(val,j,cands)

# figure: contamination distribution (+CatGT) + example CCGs
val,j,cands=last["+CatGT Th9/8 (104)"]
st,sc,sim,pos,pk,iso0=load(val,j)
fig,ax=plt.subplots(1,3,figsize=(15,4))
contams=np.array([c[4] for c in cands if not np.isnan(c[4])])
ax[0].hist(contams,bins=np.arange(0,2.2,0.1),color="steelblue",edgecolor="k")
ax[0].axvline(0.25,color="r",ls="--",label="over-split thr 0.25")
ax[0].set(xlabel="cross-CCG refractory contamination",ylabel="candidate pairs",
          title=f"+CatGT: {len(cands)} candidate same-neuron pairs\n(>0.5 sim, <60um)")
ax[0].legend()
# most-dipped pair (likely split) and a flat pair (distinct)
order=sorted([c for c in cands if not np.isnan(c[4])],key=lambda x:x[4])
for k,(a,b,s,dist,contam,ov) in enumerate([order[0],order[len(order)//2]]):
    ta=np.sort(st[sc==a]); tb=st[sc==b]
    _,hist,cc,_=ccg(ta,tb)
    ax[k+1].bar(cc*1000,hist,width=0.45,color="gray")
    ax[k+1].axvspan(-1.5,1.5,color="r",alpha=0.15)
    ax[k+1].set(xlabel="lag (ms)",ylabel="count",
        title=f"clu {a}-{b}: sim={s:.2f} d={dist:.0f}um\ncontam={contam:.2f} overlap={ov:.2f} "
              +("(SPLIT?)" if contam<0.25 else "(distinct)"))
plt.tight_layout()
import os; os.makedirs("/cdz/pesaranlab/agents/tmp/plots",exist_ok=True)
out="/cdz/pesaranlab/agents/tmp/plots/oversplit_catgt_ccg.png"
plt.savefig(out,dpi=130); print(f"\nsaved {out}")
