"""Direct over-split test: match default-Th (84) units to strict-Th (37) units
on the SAME raw rec003 (identical clock). Over-split hypothesis predicts each
strict unit maps to >=2 default units (temporally-exclusive fragments). The
alternative is default's extra units have no strict partner (strict missed them).
"""
import json
from pathlib import Path
import numpy as np

FS=30000.0
ROOT="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa"
COINC=0.0005  # +/- 0.5 ms coincidence window

def load(val, jpath):
    d=Path(f"{ROOT}/{val}/251031/spikeglx_data/grouped_recordings.M1_modularV1.1.1/group003_KS4")
    st=np.load(d/"spike_times.npy").astype(float).ravel()/FS
    sc=np.load(d/"spike_clusters.npy").astype(int).ravel()
    res=json.load(open(jpath)); res=res.get("result",res)
    iso0=sorted(int(k)-1 for k,v in res.items() if v==1)
    trains={c:np.sort(st[sc==c]) for c in iso0}
    return {c:t for c,t in trains.items() if t.size>=50}

def coincidence(ta, tb):
    """fraction of ta spikes within +/-COINC of a tb spike."""
    if ta.size==0 or tb.size==0: return 0.0
    idx=np.searchsorted(tb, ta)
    idx=np.clip(idx,0,tb.size-1)
    d=np.minimum(np.abs(tb[idx]-ta), np.abs(tb[np.clip(idx-1,0,tb.size-1)]-ta))
    return np.mean(d<=COINC)

# default (no-CatGT, raw) vs strict (raw) — both on raw rec003, same clock
D=load("ac_val","/tmp/py_curate.json")            # 84 default
S=load("ac_val_strictTh_sameprobe","/tmp/curate_strictTh_sameprobe.json")  # 37 strict
print(f"default units {len(D)} | strict units {len(S)}")

# For each default unit, its best strict match (by max of the two directional coincidences)
best_strict={}
for dc,dt in D.items():
    best=(None,0.0)
    for scid,stt in S.items():
        c=max(coincidence(dt,stt), coincidence(stt,dt))
        if c>best[1]: best=(scid,c)
    best_strict[dc]=best

MATCH=0.5
matched=[d for d,(s,c) in best_strict.items() if c>=MATCH]
unmatched=[d for d,(s,c) in best_strict.items() if c<MATCH]
# group default units by the strict unit they matched
from collections import defaultdict
grp=defaultdict(list)
for d,(s,c) in best_strict.items():
    if c>=MATCH: grp[s].append((d,c))
split_strict={s:ds for s,ds in grp.items() if len(ds)>=2}

print(f"\ndefault units with a strict partner (coincidence>={MATCH}): {len(matched)}/{len(D)}")
print(f"default units with NO strict partner (extra): {len(unmatched)}/{len(D)}")
print(f"strict units that are matched by >=2 default units (=> default OVER-SPLIT): {len(split_strict)}")
for s,ds in sorted(split_strict.items(),key=lambda x:-len(x[1]))[:8]:
    print(f"   strict {s} <- default {[(d,round(c,2)) for d,c in sorted(ds,key=lambda x:-x[1])]}")
n_split_default_units=sum(len(ds) for ds in split_strict.values())
print(f"\n=> default units that are over-split fragments of a shared strict unit: {n_split_default_units}")
print(f"=> default units that are genuinely extra (no strict match): {len(unmatched)}")
print(f"\nINTERPRETATION:")
print(f"  if over-split dominated: most of the {len(D)-len(S)} excess default units would be")
print(f"  fragments (high n_split). If strict-missed-them: most would be 'extra' (unmatched).")
