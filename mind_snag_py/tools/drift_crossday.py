#!/usr/bin/env python
"""Cross-day drift sweep over Betty's production KS4 sorts (Troopa NP, read-only).

For every single-rec groupNNN_KS4/ops.npy under each day's
spikeglx_data/grouped_recordings.M1_modularV1.1/, extract the KS4 datashift
drift trace and summarise rigid drift. Recs are ordered by number (== time,
verified via .ap.meta fileCreateTime). Tests the implication that drift is a
post-insertion settling transient concentrated in each session's first rec(s).
"""
import re, json
from pathlib import Path
import numpy as np

ROOT = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
OUT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/drift_out")
OUT.mkdir(exist_ok=True)
SINGLE = re.compile(r"^group(\d+)_KS4$")   # single-rec only (no underscores between nums)

def n_clusters(ks_dir: Path):
    sc = ks_dir / "spike_clusters.npy"
    if sc.exists():
        try:
            return int(np.unique(np.load(sc)).size)
        except Exception:
            return None
    return None

rows = []
for day_dir in sorted(ROOT.glob("2[0-9]*")):
    if "junk" in day_dir.name:
        continue
    gdirs = sorted((day_dir / "spikeglx_data").glob("grouped_recordings.*"))
    for gd in gdirs:
        for ksd in sorted(gd.glob("group*_KS4")):
            m = SINGLE.match(ksd.name)
            if not m:
                continue
            rec = int(m.group(1))
            ops_p = ksd / "ops.npy"
            if not ops_p.exists():
                continue
            try:
                o = np.load(ops_p, allow_pickle=True).item()
            except Exception as e:
                print("skip", ksd, e); continue
            ds = np.asarray(o.get("dshift"))
            if ds is None or ds.ndim != 2:
                continue
            fs = float(o.get("fs", 30000)); bs = float(o.get("batch_size", 60000))
            med = np.median(ds, axis=1)
            dur = ds.shape[0] * bs / fs
            rows.append(dict(
                day=day_dir.name, rec=rec, dur_s=round(dur, 1),
                rigid_p2p=round(float(med.max() - med.min()), 1),
                rms_step=round(float(np.sqrt(np.mean(np.diff(med) ** 2))), 2),
                blockspread=round(float(np.median(ds.max(1) - ds.min(1))), 1),
                n_clusters=n_clusters(ksd),
            ))

# order recs within day by rec number (== temporal)
rows.sort(key=lambda r: (r["day"], r["rec"]))
json.dump(rows, open(OUT / "drift_crossday.json", "w"), indent=1)

# per-day: rank recs by time, flag first rec
from collections import defaultdict
byday = defaultdict(list)
for r in rows:
    byday[r["day"]].append(r)

print(f"\n{'day':10s} {'rec':>4s} {'pos':>3s} {'dur':>5s} {'p2p_um':>7s} "
      f"{'rms/2s':>6s} {'spread':>6s} {'nclu':>5s}")
first_p2p, later_p2p = [], []
for day in sorted(byday):
    recs = byday[day]
    for i, r in enumerate(recs):
        tag = "1st" if i == 0 else ""
        (first_p2p if i == 0 else later_p2p).append(r["rigid_p2p"])
        print(f"{day:10s} {r['rec']:4d} {i+1:3d} {r['dur_s']:5.0f} "
              f"{r['rigid_p2p']:7.1f} {r['rms_step']:6.2f} {r['blockspread']:6.1f} "
              f"{str(r['n_clusters']):>5s} {tag}")

print("\n=== implication test: first-rec-of-day vs later recs (rigid p2p, um) ===")
fp = np.array(first_p2p); lp = np.array(later_p2p)
print(f"first-rec  n={fp.size}  median={np.median(fp):.0f}  mean={fp.mean():.0f}  "
      f"range[{fp.min():.0f},{fp.max():.0f}]")
print(f"later-recs n={lp.size}  median={np.median(lp):.0f}  mean={lp.mean():.0f}  "
      f"range[{lp.min():.0f},{lp.max():.0f}]")
# per-day: is the max-drift rec the first one?
firstmax = sum(1 for day in byday if byday[day]
               and byday[day][0]["rigid_p2p"] == max(r["rigid_p2p"] for r in byday[day]))
ndays = len([d for d in byday if len(byday[d]) > 1])
print(f"days where the FIRST rec has the LARGEST drift: "
      f"{firstmax}/{len([d for d in byday if byday[d]])} "
      f"(of {ndays} multi-rec days)")
print(f"\ntotal: {len(rows)} per-rec sorts across {len(byday)} days  "
      f"-> {OUT/'drift_crossday.json'}")
