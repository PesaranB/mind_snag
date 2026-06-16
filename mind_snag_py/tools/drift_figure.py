#!/usr/bin/env python
"""Aggregate per-recording KS4 drift traces (251031) into one result figure.

Sources:
  - rec001/002/004 : drift-only npz from drift_extract.py (drift_out/)
  - rec003/005     : dshift from saved full-sort ops.npy (catgt_test, raw_v022)
All use nblocks=5 (=> 9 drift blocks), batch_size=60000 (2 s), Th_universal=10.
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

ROOT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa")
PLOTDIR = Path("/cdz/pesaranlab/agents/tmp/plots"); PLOTDIR.mkdir(parents=True, exist_ok=True)

# Recordings are in numeric == temporal order (verified via .ap.meta fileCreateTime).
# clock time + total-spike support (for the dead/quiet-rec flag) annotated below.
SRC = {
    "rec001": ("npz", ROOT / "drift_out/rec001_drift.npz"),
    "rec002": ("npz", ROOT / "drift_out/rec002_drift.npz"),
    "rec003": ("ops", ROOT / "catgt_test/251031/ks4_rec003_raw_v022/ops.npy"),
    "rec004": ("npz", ROOT / "drift_out/rec004_drift.npz"),
    "rec005": ("ops", ROOT / "catgt_test/251031/ks4_rec005_raw_v022/ops.npy"),
}
CLOCK = {"rec001": "10:51", "rec002": "11:04", "rec003": "13:06",
         "rec004": "15:32", "rec005": "15:38"}
NSPK = {"rec001": None, "rec002": None, "rec003": 1402374, "rec004": None, "rec005": 69357}
# rec005: ~20x sparser than rec003 + drift rms ~400 um/2s (impossible motion) => estimate unreliable
UNRELIABLE = {"rec005"}

def load(kind, path):
    if kind == "npz":
        d = np.load(path)
        return np.asarray(d["dshift"]), float(d["fs"]), float(d["batch_size"])
    o = np.load(path, allow_pickle=True).item()
    return np.asarray(o["dshift"]), float(o.get("fs", 30000)), float(o.get("batch_size", 60000))

recs = {}
for name, (kind, path) in SRC.items():
    if not Path(path).exists():
        print(f"MISSING {name}: {path}"); continue
    ds, fs, bs = load(kind, path)
    recs[name] = dict(dshift=ds, fs=fs, bs=bs)

# ---- summary table ----
print(f"\n{'rec':8s} {'dur_s':>7s} {'nbatch':>7s} {'p2p_um':>8s} {'std_um':>7s} {'rms_step':>9s}")
summ = {}
for name in sorted(recs):
    ds = recs[name]["dshift"]; fs = recs[name]["fs"]; bs = recs[name]["bs"]
    med = np.median(ds, axis=1)                      # median drift across depth blocks
    dur = ds.shape[0] * bs / fs
    p2p = float(med.max() - med.min())
    sd = float(med.std())
    rms_step = float(np.sqrt(np.mean(np.diff(med) ** 2)))   # batch-to-batch jitter
    blockspread = float(np.median(ds.max(axis=1) - ds.min(axis=1)))  # depth-dependent (non-rigid) drift
    summ[name] = dict(dur=dur, p2p=p2p, sd=sd, rms=rms_step, med=med,
                      blockspread=blockspread, t=np.arange(ds.shape[0]) * bs / fs)
    print(f"{name:8s} {dur:7.0f} {ds.shape[0]:7d} {p2p:8.1f} {sd:7.2f} {rms_step:9.3f}")

# ---- figure ----
fig, ax = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [2, 1]})
colors = plt.cm.viridis(np.linspace(0, 0.85, len(summ)))
for c, name in zip(colors, sorted(summ)):
    s = summ[name]
    bad = name in UNRELIABLE
    lab = (f"{name} @{CLOCK[name]}  p2p {s['p2p']:.0f}um, {s['dur']:.0f}s"
           + ("  [quiet rec: unreliable]" if bad else ""))
    ax[0].plot(s["t"], s["med"] - s["med"][0], color=c, lw=1.6,
               ls=":" if bad else "-", alpha=0.55 if bad else 1.0, label=lab)
ax[0].set_xlabel("time in recording (s)")
ax[0].set_ylabel("vertical drift, median over depth blocks (um, rel. to t0)")
ax[0].set_title("KS4 datashift drift trace per recording — Troopa 251031 (M1_modularV1.1)\n"
                "nblocks=5, batch=2s, Th_universal=10")
ax[0].axhline(0, color="k", lw=0.5, alpha=0.4)
ax[0].legend(fontsize=8, loc="best")
ax[0].grid(alpha=0.25)

names = sorted(summ)
p2ps = [summ[n]["p2p"] for n in names]
spreads = [summ[n]["blockspread"] for n in names]
x = np.arange(len(names))
hatch = ["//" if n in UNRELIABLE else "" for n in names]
b1 = ax[1].bar(x - 0.2, p2ps, 0.4, label="p2p (rigid)", color="steelblue")
b2 = ax[1].bar(x + 0.2, spreads, 0.4, label="depth spread (non-rigid)", color="indianred")
for bb in (b1, b2):
    for r, h in zip(bb, hatch):
        if h:
            r.set_hatch(h); r.set_alpha(0.5)
ax[1].axhline(20, color="gray", ls="--", lw=0.8, alpha=0.7)
ax[1].text(len(names)-0.5, 21, "20 um", color="gray", fontsize=7, ha="right")
ax[1].set_xticks(x); ax[1].set_xticklabels(names, rotation=30)
ax[1].set_ylabel("drift (um)")
ax[1].set_title("Drift magnitude per recording\n(hatched = quiet rec, est. unreliable)")
ax[1].legend(fontsize=8)
ax[1].grid(alpha=0.25, axis="y")
plt.tight_layout()
out = PLOTDIR / "troopa_251031_drift_across_recordings.png"
plt.savefig(out, dpi=130)
print(f"\nsaved {out}")
