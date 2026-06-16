#!/usr/bin/env python
"""Cross-day drift diagnostic — Troopa NP production sorts (15 days, 111 recs).

Two panels:
  (1) rigid drift p2p vs batch-to-batch rms_step, colored by cluster yield.
      Tests whether large 'drift' is real motion or a low-support artifact:
      a physically real drift trace is SMOOTH (small rms_step); a failed
      registration on a quiet probe jumps ~hundreds of um between 2s batches.
  (2) first-rec-of-day vs later recs (rigid p2p) — the settling-transient test.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/drift_out/drift_crossday.json")
PLOTDIR = Path("/cdz/pesaranlab/agents/tmp/plots")
rows = json.load(open(OUT))

from collections import defaultdict
byday = defaultdict(list)
for r in rows:
    byday[r["day"]].append(r)
for d in byday:
    byday[d].sort(key=lambda r: r["rec"])

p2p = np.array([r["rigid_p2p"] for r in rows])
rms = np.array([r["rms_step"] for r in rows])
nclu = np.array([r["n_clusters"] or 0 for r in rows])
is_first = np.array([byday[r["day"]][0]["rec"] == r["rec"] for r in rows])

# artifact gate: a real drift trace is smooth -> rms_step small. Flag rms>10um/2s.
ARTIFACT = rms > 10.0

fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.3))

# panel 1: p2p vs rms_step, color = nclu
sc = ax[0].scatter(rms, p2p, c=nclu, s=42, cmap="viridis",
                   norm=plt.matplotlib.colors.Normalize(0, 350),
                   edgecolor="k", linewidth=0.4)
ax[0].axvline(10, color="red", ls="--", lw=1, alpha=0.7)
ax[0].text(11, 1.5, "rms 10 um/2s\n(physical ceiling)", color="red", fontsize=8)
ax[0].set_xscale("log"); ax[0].set_yscale("log")
ax[0].set_xlabel("batch-to-batch rms step (um / 2s)  — smoothness of drift trace")
ax[0].set_ylabel("rigid drift p2p (um)")
ax[0].set_title("Big 'drift' = low-support artifact, not motion\n"
                "(111 production recs, 15 days)")
cb = fig.colorbar(sc, ax=ax[0], fraction=0.046, pad=0.02); cb.set_label("n clusters")
ax[0].grid(alpha=0.25, which="both")

# panel 2: first vs later, reliable-only (rms<=10)
rel = ~ARTIFACT
fp = p2p[is_first & rel]; lp = p2p[(~is_first) & rel]
bp = ax[1].boxplot([fp, lp], labels=[f"1st rec/day\n(n={fp.size})",
                                     f"later recs\n(n={lp.size})"],
                   showfliers=True, patch_artist=True)
for patch, c in zip(bp["boxes"], ["steelblue", "indianred"]):
    patch.set_facecolor(c); patch.set_alpha(0.6)
ax[1].set_ylabel("rigid drift p2p (um)  [reliable recs only, rms<=10]")
ax[1].set_title(f"No settling transient\nfirst med {np.median(fp):.0f} um vs later med {np.median(lp):.0f} um")
ax[1].grid(alpha=0.25, axis="y")

plt.tight_layout()
out = PLOTDIR / "troopa_np_drift_crossday.png"
plt.savefig(out, dpi=130)
print("saved", out)

# numbers
print(f"\nreliable recs (rms<=10 um/2s): {rel.sum()}/{len(rows)}")
print(f"  rigid p2p: median {np.median(p2p[rel]):.1f}  90th pct {np.percentile(p2p[rel],90):.1f}  max {p2p[rel].max():.1f} um")
print(f"artifact recs (rms>10):        {ARTIFACT.sum()}/{len(rows)}  "
      f"(median nclu {np.median(nclu[ARTIFACT]):.0f} vs reliable {np.median(nclu[rel]):.0f})")
print(f"  their 'p2p': {sorted(p2p[ARTIFACT].astype(int).tolist())}")
print(f"\nfirst-rec vs later (reliable): "
      f"median {np.median(fp):.1f} vs {np.median(lp):.1f} um  "
      f"(Mann-Whitney p)")
from scipy.stats import mannwhitneyu
u, p = mannwhitneyu(fp, lp, alternative="greater")
print(f"  first > later one-sided p = {p:.3f}  -> {'settling' if p<0.05 else 'NO settling effect'}")
