"""Merge A's flagged over-split pairs and recount good units (self-contained).

A = [Th_universal 7.5, Th_learned 8.5], bombcell pt_A sort on rec003.
1. Baseline: auto_curate -> isolated good-unit set (SortData already built).
2. Among ISOLATED units, find flagged over-split pairs (template sim>0.5, peak
   channels <60um, cross-CCG refractory contamination < 0.25 = a refractory dip
   => one neuron split in two).
3. Merge each flagged isolated pair and re-test the one curation criterion a
   merge can break: the MERGED-train ISI violation rate (same formula as
   auto_curate criterion 3). A genuine same-neuron merge stays refractory-clean
   (<0.2); a false-positive flag would blow up the merged ISI.
4. Collapse confirmed pairs (union-find) and recount: N1 = N0 - sum(comp_size-1).
"""
import io, logging, re
from pathlib import Path
import numpy as np

import sys
ROOT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa")
# arg1 = operating-point dir under bombcell_runs (default pt_A); arg2 = label
PT_DIR = sys.argv[1] if len(sys.argv) > 1 else "bombcell_runs/pt_A_u7.5_l8.5"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "A [7.5,8.5]"
PT_A = ROOT / PT_DIR
KS = PT_A / "251031/spikeglx_data/grouped_recordings.M1_modularV1.1.1/group003_KS4"
TOWER = "M1_modularV1.1"
print(f"=== merge-recount: {LABEL}  ({PT_DIR}) ===")
FS = 30000.0
SIM, DIST, SPLIT_THR = 0.5, 60.0, 0.25
CCG_WIN, CCG_BIN, REFRAC = 0.025, 0.0005, 0.0015
BASE_LO, BASE_HI = 0.006, 0.025
ISI_REFRAC, ISI_THR = 0.001, 0.2

# ---- 1. baseline isolated set via auto_curate (SortData present) ----
from mind_snag.config import MindSnagConfig
from mind_snag.curation.auto_curate import auto_curate
cfg = MindSnagConfig(data_root=str(PT_A), ks_version=4)
buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
lg = logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
res = auto_curate(cfg, "251031", ["003"], TOWER, 1, grouped=False)
lg.removeHandler(h)
iso_1idx = sorted(c for c, v in res.items() if v == 1)   # 1-indexed cluster ids
iso0 = [c - 1 for c in iso_1idx]                          # 0-indexed
N0 = len(iso0)
print(f"baseline A isolated good units: N0 = {N0}")

# ---- spike data ----
st = np.load(KS / "spike_times.npy").astype(float).ravel() / FS
sc = np.load(KS / "spike_clusters.npy").astype(int).ravel()
T = np.load(KS / "templates.npy"); sim = np.load(KS / "similar_templates.npy")
pos = np.load(KS / "channel_positions.npy")
pk = (T.max(1) - T.min(1)).argmax(1)

def ccg_contam(ta, tb):
    edges = np.arange(-CCG_WIN, CCG_WIN + CCG_BIN, CCG_BIN)
    hist = np.zeros(len(edges) - 1); tb = np.sort(tb)
    for t in ta:
        lo = np.searchsorted(tb, t - CCG_WIN); hi = np.searchsorted(tb, t + CCG_WIN)
        dd = tb[lo:hi] - t; dd = dd[dd != 0.0]
        if dd.size: hist += np.histogram(dd, edges)[0]
    c = (edges[:-1] + edges[1:]) / 2
    refr = hist[np.abs(c) <= REFRAC].mean()
    base = hist[(np.abs(c) >= BASE_LO) & (np.abs(c) <= BASE_HI)].mean()
    return (refr / base if base > 0 else np.nan)

def isi_vr(times):
    s = np.sort(times); n = s.size
    if n <= 1: return 0.0
    T = s[-1] - s[0]
    if T <= 0: return 0.0
    lam = n / T
    n_viol = int(np.sum(np.diff(s) < ISI_REFRAC))
    expected = 2.0 * ISI_REFRAC * lam * n
    return n_viol / expected if expected > 0 else 0.0

# ---- 2. flagged over-split pairs AMONG ISOLATED units ----
flagged = []
for i in range(len(iso0)):
    for j in range(i + 1, len(iso0)):
        a, b = iso0[i], iso0[j]
        if a >= sim.shape[0] or b >= sim.shape[0]: continue
        s = max(sim[a, b], sim[b, a])
        if s < SIM: continue
        d = (np.linalg.norm(pos[pk[a]] - pos[pk[b]])
             if pk[a] < len(pos) and pk[b] < len(pos) else 1e9)
        if d > DIST: continue
        ta = np.sort(st[sc == a]); tb = np.sort(st[sc == b])
        if ta.size < 50 or tb.size < 50: continue
        contam = ccg_contam(ta, tb)
        if not np.isnan(contam) and contam < SPLIT_THR:
            flagged.append((a, b, s, d, contam))

print(f"\nflagged over-split pairs among isolated units: {len(flagged)}")
print(f"{'clu_a':>5s} {'clu_b':>5s} {'sim':>5s} {'dist':>5s} {'CCGcontam':>9s} "
      f"{'ISI_a':>6s} {'ISI_b':>6s} {'ISI_merged':>10s} {'merge_ok':>8s}")

# ---- 3. validate each merge via merged-train ISI ----
good_merges = []
for a, b, s, d, contam in flagged:
    ta = st[sc == a]; tb = st[sc == b]
    vr_a, vr_b = isi_vr(ta), isi_vr(tb)
    vr_m = isi_vr(np.concatenate([ta, tb]))
    ok = vr_m < ISI_THR
    print(f"{a:5d} {b:5d} {s:5.2f} {d:5.0f} {contam:9.2f} "
          f"{vr_a:6.3f} {vr_b:6.3f} {vr_m:10.3f} {'YES' if ok else 'NO':>8s}")
    if ok:
        good_merges.append((a, b))

# ---- 4. union-find over confirmed merges among isolated units; recount ----
parent = {c: c for c in iso0}
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
def union(x, y):
    parent[find(x)] = find(y)
for a, b in good_merges:
    union(a, b)
comps = {}
for c in iso0:
    comps.setdefault(find(c), []).append(c)
collapsed = sum(len(v) - 1 for v in comps.values())
N1 = N0 - collapsed
multi = {r: v for r, v in comps.items() if len(v) > 1}

print(f"\nconfirmed same-neuron merges (merged-ISI<{ISI_THR}): {len(good_merges)}")
print(f"merged components (size>1): {len(multi)}  -> {[sorted(int(x+1) for x in v) for v in multi.values()]}  (1-indexed)")
print(f"\nRECOUNT:  N0 = {N0}  ->  N1 = {N1}   (collapsed {collapsed} fragment(s))")
print(f"vs de facto [10,5] = 37 good. Yield ratio after merge: {N1/37:.2f}x")
