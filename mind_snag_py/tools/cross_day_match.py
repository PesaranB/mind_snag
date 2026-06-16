"""Cross-day unit matching across the overnight gap (probe left in), with a global
vertical-shift allowance — lightweight UnitMatch.

Each good unit (UnitIso from the concat sort) -> (a) depth-binned peak-to-peak
amplitude FOOTPRINT (where on the probe + spatial spread) and (b) peak-channel
WAVEFORM shape. Cross-day match similarity = mean of footprint-corr (after a
global vertical shift Delta, applied as a roll of the day-2 footprint) and
waveform-corr (shift-invariant). We scan Delta to MAXIMIZE the count of
reciprocal-best matches above threshold (RANSAC-style; robust to turnover), then
report matches at the winning Delta, calibrated against a far-pair null.

Usage: cross_day_match.py <day1> <day2>
"""
import sys, json
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

D1, D2 = sys.argv[1], sys.argv[2]
CD = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/concat")
SIM_THR = 0.70          # combined-similarity threshold for a match
DMAX_ROWS = 20          # +/-20 rows = +/-400 um global-shift search


def load_day(day):
    d = CD / f"{day}_concat_KS4"
    T = np.load(d / "templates.npy")          # (n_clu, nt, n_chan)
    cp = np.load(d / "channel_positions.npy")  # (n_chan, 2)
    iso = sorted(json.load(open(CD / f"{day}_concat_iso.json")))
    yvals = np.unique(cp[:, 1])               # depth grid (rows, ~20um)
    y_idx = np.searchsorted(yvals, cp[:, 1])  # channel -> depth-row index
    units = []
    for u in iso:
        if u >= T.shape[0]:
            continue
        tmpl = T[u]                            # (nt, n_chan)
        ptp = tmpl.max(0) - tmpl.min(0)        # per-channel peak-to-peak (n_chan,)
        # depth footprint: max PtP over channels sharing each depth row
        fp = np.zeros(len(yvals))
        np.maximum.at(fp, y_idx, ptp)
        pk_ch = int(ptp.argmax())
        wf = tmpl[:, pk_ch]                    # peak-channel waveform (nt,)
        units.append(dict(clu=u, fp=fp, wf=wf, depth=float(cp[pk_ch, 1]),
                          pk_row=int(y_idx[pk_ch])))
    return units, yvals


def zc(v):
    v = v - v.mean()
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


A, yv = load_day(D1)
B, _ = load_day(D2)
# normalize footprints + waveforms for correlation
for U in (A, B):
    for u in U:
        u["fpz"] = zc(u["fp"]); u["wfz"] = zc(u["wf"])
nrow = len(yv)

# similarity(a,b,Delta) = 0.5*footprint_corr(shifted) + 0.5*waveform_corr
WF = np.array([b["wfz"] for b in B])                 # (nB, nt)
FPB = np.array([b["fpz"] for b in B])                # (nB, nrow)
FPA = np.array([a["fpz"] for a in A])                # (nA, nrow)
WFA = np.array([a["wfz"] for a in A])
wf_corr = WFA @ WF.T                                  # (nA, nB) shift-invariant


def matches_at(delta):
    FPBs = np.roll(FPB, delta, axis=1)
    # zero the wrapped-around rows so a shift doesn't alias top<->bottom
    if delta > 0: FPBs[:, :delta] = 0
    elif delta < 0: FPBs[:, delta:] = 0
    fp_corr = FPA @ FPBs.T
    sim = 0.5 * fp_corr + 0.5 * wf_corr
    # reciprocal best
    a_best = sim.argmax(1); b_best = sim.argmax(0)
    pairs = [(i, a_best[i]) for i in range(len(A))
             if b_best[a_best[i]] == i and sim[i, a_best[i]] >= SIM_THR]
    return pairs, sim


# scan global shift
counts = []
for delta in range(-DMAX_ROWS, DMAX_ROWS + 1):
    pairs, _ = matches_at(delta)
    counts.append((delta, len(pairs)))
best_delta = max(counts, key=lambda x: x[1])[0]
pairs, sim = matches_at(best_delta)
shift_um = best_delta * float(np.median(np.diff(yv)))

# null: similarity of far-apart pairs (|depth diff after shift|>400um)
da = np.array([a["depth"] for a in A]); db = np.array([b["depth"] for b in B]) + shift_um
far = np.abs(da[:, None] - db[None, :]) > 400
null = sim[far]
match_sims = np.array([sim[i, j] for i, j in pairs])

print(f"=== cross-day match {D1} -> {D2} (overnight) ===")
print(f"good units: {D1} {len(A)}, {D2} {len(B)}")
print(f"estimated overnight global shift: {shift_um:+.0f} um ({best_delta} rows)")
print(f"matched (reciprocal-best, sim>={SIM_THR}): {len(pairs)}")
print(f"  = {100*len(pairs)/len(B):.0f}% of {D2} good units, {100*len(pairs)/len(A):.0f}% of {D1}")
print(f"match similarity: median {np.median(match_sims):.2f} [{match_sims.min():.2f}-{match_sims.max():.2f}]")
print(f"null (far pairs) similarity: median {np.median(null):.2f}, 99th pct {np.percentile(null,99):.2f}")

# figure
fig, ax = plt.subplots(1, 3, figsize=(16, 5))
ds, cs = zip(*[(d * float(np.median(np.diff(yv))), c) for d, c in counts])
ax[0].plot(ds, cs, "-o", ms=3); ax[0].axvline(shift_um, color="r", ls="--", label=f"{shift_um:+.0f}um")
ax[0].set(xlabel="global shift Delta (um)", ylabel="# reciprocal matches", title="Overnight shift estimate")
ax[0].legend()
ax[1].hist(null, bins=np.arange(-0.5, 1.01, 0.05), density=True, alpha=0.5, label="null (far pairs)", color="gray")
ax[1].hist(match_sims, bins=np.arange(-0.5, 1.01, 0.05), density=True, alpha=0.7, label="matched pairs", color="C0")
ax[1].axvline(SIM_THR, color="r", ls="--"); ax[1].set(xlabel="combined similarity", ylabel="density",
            title="Matched vs null similarity"); ax[1].legend()
ma = np.array([A[i]["depth"] for i, j in pairs]); mb = np.array([B[j]["depth"] for i, j in pairs])
ax[2].scatter(ma, mb, s=20, c=match_sims, cmap="viridis")
lim = [0, 3820]; ax[2].plot(lim, [l - shift_um for l in lim], "r--", alpha=0.6, label=f"y2=y1{-shift_um:+.0f}")
ax[2].set(xlabel=f"{D1} unit depth (um)", ylabel=f"{D2} unit depth (um)",
          title="Matched-unit depth correspondence", xlim=lim, ylim=lim); ax[2].legend()
plt.tight_layout()
out = f"/cdz/pesaranlab/agents/tmp/plots/cross_day_match_{D1}_{D2}.png"; plt.savefig(out, dpi=130)
print(f"saved {out}")
json.dump(dict(day1=D1, day2=D2, n1=len(A), n2=len(B), shift_um=round(shift_um, 1),
               n_matched=len(pairs), frac_of_day2=round(len(pairs)/len(B), 3),
               match_sim_median=round(float(np.median(match_sims)), 3),
               null_99=round(float(np.percentile(null, 99)), 3),
               pairs=[[int(A[i]["clu"]), int(B[j]["clu"]), round(float(sim[i, j]), 3)] for i, j in pairs]),
          open(CD / f"match_{D1}_{D2}.json", "w"), indent=1)
