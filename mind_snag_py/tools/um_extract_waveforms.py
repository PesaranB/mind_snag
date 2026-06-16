"""Extract per-unit CV-split mean waveforms (UnitMatch format) — sequential gate pass.

Random snippet reads at scattered spike times over /bdz NFS are seek-bound. Instead
we load each gate ONCE sequentially into RAM, extract every sampled spike's snippet
in-memory, accumulate per unit per CV-half, then free. CV halves = first/second half
of each unit's spikes by time. Output: Unit{id}_RawSpikes.npy (82, n_chan, 2) +
cluster_group.tsv (UnitIso='good').

Usage: um_extract_waveforms.py <day> <concatdir> [max_spikes_per_half=300]
"""
import sys, json, time
from pathlib import Path
import numpy as np

DAY = sys.argv[1]; CD = Path(sys.argv[2])
NSP = int(sys.argv[3]) if len(sys.argv) > 3 else 300
SPW, PEAK, NCH, NCH_FILE = 82, 41, 384, 385
KS = CD / f"{DAY}_concat_KS4"
META = json.load(open(CD / f"{DAY}_concat_meta.json"))
gates = META["gates"]
offs = np.array([g["samp_start"] for g in gates] + [gates[-1]["samp_end"]], dtype=np.int64)

st = np.load(KS / "spike_times.npy").astype(np.int64).ravel()   # time-sorted
sc = np.load(KS / "spike_clusters.npy").astype(int).ravel()
iso = sorted(json.load(open(CD / f"{DAY}_concat_iso.json")))
row_of = {u: i for i, u in enumerate(iso)}
nU = len(iso)

# --- choose sampled spikes per unit/half, tag (time, row, half) ---
samp_t, samp_row, samp_half = [], [], []
for u in iso:
    idx = np.where(sc == u)[0]            # already time-sorted
    h = len(idx) // 2
    for half, sub in ((0, idx[:h]), (1, idx[h:])):
        if len(sub) > NSP:
            sub = sub[np.linspace(0, len(sub) - 1, NSP).astype(int)]
        samp_t.append(st[sub]); samp_row += [row_of[u]] * len(sub); samp_half += [half] * len(sub)
samp_t = np.concatenate(samp_t); samp_row = np.array(samp_row); samp_half = np.array(samp_half)
order = np.argsort(samp_t); samp_t, samp_row, samp_half = samp_t[order], samp_row[order], samp_half[order]
print(f"{DAY}: {nU} units, {len(samp_t)} sampled snippets to extract", flush=True)

acc = np.zeros((nU, SPW, NCH, 2), dtype=np.float64)
cnt = np.zeros((nU, 2), dtype=np.int64)
for gi, g in enumerate(gates):
    t0 = time.time()
    gs, ge = int(offs[gi]), int(offs[gi + 1])
    lo = np.searchsorted(samp_t, gs); hi = np.searchsorted(samp_t, ge)
    if hi <= lo:
        continue
    data = np.fromfile(g["bin"], dtype="int16").reshape(-1, NCH_FILE)[:, :NCH]  # sequential read
    for k in range(lo, hi):
        loc = int(samp_t[k] - gs); a = loc - PEAK
        if a < 0 or a + SPW > data.shape[0]:
            continue
        acc[samp_row[k], :, :, samp_half[k]] += data[a:a + SPW]
        cnt[samp_row[k], samp_half[k]] += 1
    del data
    print(f"  gate {gi} ({g['gate']}): {hi-lo} snippets, {time.time()-t0:.0f}s", flush=True)

outdir = CD / f"{DAY}_UM" / "RawWaveforms"; outdir.mkdir(parents=True, exist_ok=True)
for u, r in row_of.items():
    wf = np.zeros((SPW, NCH, 2), dtype=np.float32)
    for h in range(2):
        if cnt[r, h]:
            wf[:, :, h] = (acc[r, :, :, h] / cnt[r, h]).astype(np.float32)
    wf -= wf[:10].mean(0, keepdims=True)            # baseline subtract
    np.save(outdir / f"Unit{u}_RawSpikes.npy", wf)

isoset = set(iso)
with open(CD / f"{DAY}_UM" / "cluster_group.tsv", "w") as f:
    f.write("cluster_id\tgroup\n")
    for c in np.unique(sc):
        f.write(f"{int(c)}\t{'good' if int(c) in isoset else 'mua'}\n")
np.save(CD / f"{DAY}_UM" / "channel_positions.npy", np.load(KS / "channel_positions.npy"))
print(f"{DAY}: done, {nU} waveforms -> {outdir}", flush=True)
