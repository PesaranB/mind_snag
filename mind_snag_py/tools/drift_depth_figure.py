#!/usr/bin/env python
"""Depth-resolved drift for the settling recs (rec001, rec002), Troopa 251031.

dshift is (Nbatches, n_blocks); yblk gives each block's depth center (um from
probe tip-ward origin). Overlaying the per-block traces shows whether the
post-insertion settling is RIGID (all depths track together) or DIFFERENTIAL
(tip vs base move by different amounts -> non-rigid drift).
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm
from pathlib import Path

ROOT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa")
PLOTDIR = Path("/cdz/pesaranlab/agents/tmp/plots")
RECS = {"rec001": ("10:51", ROOT / "drift_out/rec001_drift.npz"),
        "rec002": ("11:04", ROOT / "drift_out/rec002_drift.npz")}

fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
for ax, (name, (clock, path)) in zip(axes, RECS.items()):
    d = np.load(path)
    ds = np.asarray(d["dshift"])            # (Nbatches, nblk)
    yblk = np.asarray(d["yblk"]).ravel()
    fs = float(d["fs"]); bs = float(d["batch_size"])
    t = np.arange(ds.shape[0]) * bs / fs
    nblk = ds.shape[1]
    # align each block to its own t0 so we compare *shape* of settling per depth
    ds0 = ds - ds[0:1, :]
    norm = plt.Normalize(yblk.min(), yblk.max())
    cmap = cm.plasma
    for b in range(nblk):
        ax.plot(t, ds0[:, b], color=cmap(norm(yblk[b])), lw=1.4)
    rigid = np.median(ds0, axis=1)
    ax.plot(t, rigid, color="k", lw=2.4, ls="--", label="median (rigid)")
    # differential metric: max spread across depth at each time, then its peak
    spread = (ds0.max(axis=1) - ds0.min(axis=1))
    ax.set_title(f"{name} @ {clock}   rigid p2p {rigid.max()-rigid.min():.0f}um\n"
                 f"max tip-vs-base spread {spread.max():.0f}um")
    ax.set_xlabel("time in recording (s)")
    ax.axhline(0, color="gray", lw=0.5)
    ax.legend(fontsize=8, loc="best")
    ax.grid(alpha=0.25)
    sm = cm.ScalarMappable(norm=norm, cmap=cmap); sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.046, pad=0.02)
    cb.set_label("drift-block depth y (um)", fontsize=8)
axes[0].set_ylabel("vertical drift (um, each block rel. to its t0)")
fig.suptitle("Depth-resolved post-insertion settling — Troopa 251031 NP (M1_modularV1.1)\n"
             "9 drift blocks colored by depth; dashed = rigid (median over depth)",
             fontsize=11)
plt.tight_layout(rect=[0, 0, 1, 0.93])
out = PLOTDIR / "troopa_251031_drift_depth_resolved.png"
plt.savefig(out, dpi=130)
print(f"saved {out}")

# numeric summary: correlation of each block trace with the rigid median
for name, (clock, path) in RECS.items():
    d = np.load(path); ds = np.asarray(d["dshift"]); ds0 = ds - ds[0:1, :]
    rigid = np.median(ds0, axis=1)
    yblk = np.asarray(d["yblk"]).ravel()
    corrs = [np.corrcoef(ds0[:, b], rigid)[0, 1] for b in range(ds.shape[1])]
    resid = [(ds0[:, b] - rigid).std() for b in range(ds.shape[1])]
    print(f"\n{name}: per-block corr-with-rigid and residual-std (um)")
    for b in range(ds.shape[1]):
        print(f"  block y={yblk[b]:6.0f}um  corr={corrs[b]:+.3f}  resid_std={resid[b]:5.1f}")
