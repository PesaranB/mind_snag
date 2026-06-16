"""Whole-day drift + population-stability ASSESSMENT — runs on top of existing sorts.

A post-hoc QC layer: consumes the per-rec KS4 sort outputs the pipeline ALREADY
produces (no re-sorting), so placement in the pipeline is flexible. Per day it:
  - reuses each rec's ops.npy `dshift` (within-rec drift, KS4 datashift),
  - builds a spike-DEPTH fingerprint from spike_positions.npy restricted to a
    selectable population (default: KSLabel 'good' clusters; also 'all' or 'iso'),
  - orders recs by acquisition time, stitches drift into one day reference frame
    (fingerprint cross-correlation between consecutive recs, reliable recs only),
  - reports drift dynamics (settling window, steady-state) + population-stability
    (consecutive-rec and first-vs-last depth-profile correlation).

Population-stability correlation is the max-over-±MAXJUMP Pearson r between two
recs' good-unit depth histograms (1=identical activity-by-depth, ~0=changed).

Usage: drift_stability_assess.py <projectdir> <day> [population=good|all|iso]
"""
import sys, json, re
from datetime import datetime
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

PROJ = sys.argv[1] if len(sys.argv) > 1 else "Troopa_Thalamus_Ephys_Behave1"
DAY = sys.argv[2] if len(sys.argv) > 2 else "251031"
POP = sys.argv[3] if len(sys.argv) > 3 else "good"
# Optional: point at an alternate sort root (e.g. our [10,9.5] sorts in per_rec_th)
# instead of Betty's /bdz production sorts. arg5 = iso-ids json for pop=iso.
SORTROOT = Path(sys.argv[4]) if len(sys.argv) > 4 else None
ISO_JSON = Path(sys.argv[5]) if len(sys.argv) > 5 else None
DATAROOT = Path("/bdz/pesaranlab") / PROJ
PLOT = Path("/cdz/pesaranlab/agents/tmp/plots")
BIN_UM, MAXJUMP_UM = 10, 60
# reliable-rec gate on the selected population (iso has far fewer total spikes)
MIN_SPK = 5000 if (len(sys.argv) > 3 and sys.argv[3] == "iso") else 20000
SINGLE = re.compile(r"^group(\d+)_KS4$")


def gate_time(ops_filename):
    """fileCreateTime of the gate this sort came from (resolved on /bdz)."""
    m = re.search(r"/(rec\w*\d+_g\d+)/", ops_filename)
    if not m:
        return None
    gate = m.group(1)
    metas = list((DATAROOT / DAY / "spikeglx_data" / gate).glob("**/*.ap.meta"))
    if not metas:
        return None
    for ln in metas[0].read_text().splitlines():
        if ln.startswith("fileCreateTime"):
            return datetime.fromisoformat(ln.split("=", 1)[1].strip())
    return None


def good_clusters(ksdir):
    f = ksdir / "cluster_KSLabel.tsv"
    good = set()
    if f.exists():
        for ln in f.read_text().splitlines()[1:]:
            p = ln.split("\t")
            if len(p) >= 2 and p[1].strip() == "good":
                good.add(int(p[0]))
    return good


# mind_snag UnitIso table keyed by group rec (0-indexed cluster ids)
_ISO = {}
_iso_path = ISO_JSON or Path(f"/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/assess_iso/{DAY}_iso.json")
if POP == "iso":
    if not _iso_path.exists():
        sys.exit(f"pop=iso requires {_iso_path}")
    _ISO = json.load(open(_iso_path))


def rec_fingerprint(ksdir, depth_edges):
    """(depth histogram of selected-population spikes, n_selected_spikes).

    POP='all' (every spike), 'good' (KSLabel good), 'iso' (mind_snag UnitIso —
    auto_curate verdict, the lab's real good-unit QC)."""
    sp = ksdir / "spike_positions.npy"
    sc = ksdir / "spike_clusters.npy"
    if not sp.exists() or not sc.exists():
        return None, 0
    pos = np.load(sp)
    depth = pos[:, 1] if pos.ndim == 2 else pos
    clu = np.load(sc).ravel()
    if POP == "all":
        sel = np.ones(len(clu), bool)
    elif POP == "good":
        g = good_clusters(ksdir)
        sel = np.isin(clu, list(g)) if g else np.zeros(len(clu), bool)
    else:  # iso: mind_snag UnitIso clusters (0-indexed) for this group rec
        rec = SINGLE.match(ksdir.name).group(1)
        g = set(_ISO.get(rec, []))
        sel = np.isin(clu, list(g)) if g else np.zeros(len(clu), bool)
    d = depth[sel]
    return np.histogram(d, depth_edges)[0].astype(float), int(sel.sum())


def xcorr(fa, fb):
    n = int(MAXJUMP_UM / BIN_UM)
    fa = (fa - fa.mean()) / (fa.std() + 1e-9); fb = (fb - fb.mean()) / (fb.std() + 1e-9)
    best, bo = -1e9, 0
    for k in range(-n, n + 1):
        s = np.dot(fa, np.roll(fb, k))
        if s > best: best, bo = s, k
    return best / len(fa), bo * BIN_UM


# ---- enumerate single-rec sorts (production /bdz, or alternate SORTROOT) ----
if SORTROOT is not None:
    grp = SORTROOT / DAY / "spikeglx_data"
else:
    grp = DATAROOT / DAY / "spikeglx_data"
ksdirs = []
for gd in grp.glob("grouped_recordings.*"):
    for ksd in gd.glob("group*_KS4"):
        if SINGLE.match(ksd.name) and (ksd / "ops.npy").exists():
            ksdirs.append(ksd)
edges = None
recs = []
for ksd in ksdirs:
    o = np.load(ksd / "ops.npy", allow_pickle=True).item()
    if edges is None:
        cp = np.load(ksd / "channel_positions.npy")
        edges = np.arange(cp[:, 1].min(), cp[:, 1].max() + BIN_UM, BIN_UM)
    fp, nsel = rec_fingerprint(ksd, edges)
    ds = np.asarray(o["dshift"]); med = np.median(ds, 1)
    t0 = gate_time(o.get("filename", ""))
    if t0 is None or fp is None:
        continue
    recs.append(dict(name=ksd.name, t0=t0, dshift=ds, rigid=med, fp=fp, nsel=nsel,
                     dur=ds.shape[0] * float(o.get("batch_size", 60000)) / float(o.get("fs", 30000))))
recs.sort(key=lambda r: r["t0"])
t0day = recs[0]["t0"]
rel = [r["nsel"] >= MIN_SPK for r in recs]

# ---- stitch drift (reliable recs anchor) ----
abs_off = [0.0]
for i in range(1, len(recs)):
    if rel[i-1] and rel[i]:
        off, _ = xcorr(recs[i-1]["fp"], recs[i]["fp"])
        end_a = recs[i-1]["rigid"][-1] - recs[i-1]["rigid"][0]
        abs_off.append(abs_off[i-1] + end_a + off)
    else:
        abs_off.append(abs_off[i-1])
fr = rel.index(True) if any(rel) else 0
abs_off = [o - abs_off[fr] for o in abs_off]

# ---- population-stability correlations (good-unit fingerprint) ----
relrecs = [r for i, r in enumerate(recs) if rel[i]]
cons = [xcorr(relrecs[i-1]["fp"], relrecs[i]["fp"])[0] for i in range(1, len(relrecs))]
fl = xcorr(relrecs[0]["fp"], relrecs[-1]["fp"])[0] if len(relrecs) > 1 else None

# ---- figure ----
fig, ax = plt.subplots(2, 1, figsize=(13, 8), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
for i, r in enumerate(recs):
    tmin = (r["t0"] - t0day).total_seconds() / 60
    tt = tmin + np.arange(r["dshift"].shape[0]) * 2.0 / 60
    dd = (r["rigid"] - r["rigid"][0]) + abs_off[i]
    ax[0].plot(tt, dd, lw=1.5, color="0.6" if not rel[i] else "C0", ls=":" if not rel[i] else "-")
ax[0].axhline(0, color="k", lw=0.5); ax[0].grid(alpha=0.25)
ax[0].set_ylabel("cumulative drift (um, day frame)")
ax[0].set_title(f"Drift + good-unit population-stability assessment — {PROJ} {DAY}\n"
                f"reuses production sorts (no re-sort); fingerprint pop='{POP}'; "
                f"consec r={np.median(cons):.2f}, first-vs-last r={fl:.2f}" if fl is not None else "")
allt, alld = [], []
for i, r in enumerate(recs):
    if not rel[i]: continue
    tmin = (r["t0"] - t0day).total_seconds() / 60
    tt = tmin + np.arange(r["dshift"].shape[0]) * 2.0 / 60
    allt.append(tt); alld.append((r["rigid"] - r["rigid"][0]) + abs_off[i])
allt = np.concatenate(allt); alld = np.concatenate(alld)
o = np.argsort(allt); allt, alld = allt[o], alld[o]
bins = np.arange(0, allt.max() + 10, 10)
rate = [(lo+5, (alld[(allt>=lo)&(allt<lo+10)].ptp() if ((allt>=lo)&(allt<lo+10)).sum()>2 else np.nan)) for lo in bins[:-1]]
rate = np.array(rate)
ax[1].bar(rate[:,0], rate[:,1], width=9, color="indianred")
ax[1].set_ylabel("drift p2p\nper 600s (um)"); ax[1].set_xlabel(f"time of day (min from {t0day.strftime('%H:%M')})")
ax[1].grid(alpha=0.25, axis="y")
plt.tight_layout()
out = PLOT / f"assess_{DAY}_{POP}.png"; plt.savefig(out, dpi=130)

print(f"=== {PROJ} {DAY}  (pop={POP}) ===")
print(f"recs: {len(recs)} ({sum(rel)} reliable, >={MIN_SPK} {POP} spikes)")
print(f"span {recs[0]['t0'].strftime('%H:%M')}-{recs[-1]['t0'].strftime('%H:%M')}")
print(f"drift: cumulative range {alld.max()-alld.min():.0f}um, net {alld[-1]-alld[0]:.0f}um; "
      f"max within-rec {max(r['rigid'].ptp() for r in relrecs):.0f}um")
print(f"population stability ({POP} units): consecutive r median {np.median(cons):.3f} (min {min(cons):.3f}); "
      f"first-vs-last r {fl:.3f}")
print(f"saved {out}")
json.dump(dict(day=DAY, pop=POP, n_recs=len(recs), n_reliable=sum(rel),
               cum_range_um=round(float(alld.max()-alld.min()),1),
               net_um=round(float(alld[-1]-alld[0]),1),
               consec_r_median=round(float(np.median(cons)),3),
               first_last_r=round(float(fl),3) if fl is not None else None),
          open(PLOT.parent/f"assess_{DAY}_{POP}.json","w"), indent=1)
