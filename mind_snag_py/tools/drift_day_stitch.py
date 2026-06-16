"""Stitch per-gate drift into one whole-day reference frame + plot vs time-of-day.

Per gate we have: within-gate drift trace (dshift, 2s, rel. to gate start) and a
spike-depth fingerprint. To get CUMULATIVE drift across the day we estimate the
between-gate vertical offset by cross-correlating consecutive gates' depth
fingerprints, then accumulate. Low-spike gates (unreliable fingerprint) don't
anchor the stitch — their offset is carried (interpolated) and they're flagged.
X-axis = real time-of-day (fileCreateTime); gate boundaries + gaps marked.

Usage: drift_day_stitch.py <day>
"""
import sys, json
from datetime import datetime
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

DAY = sys.argv[1]
OUT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/pergate_drift")
PLOT = Path("/cdz/pesaranlab/agents/tmp/plots")
# A gate is RELIABLE only if it has enough spikes for a trustworthy drift estimate
# AND a stable depth fingerprint. Low-spike gates produce huge artifactual "drift"
# (same failure mode as the dead rec) -> we neither trust their within-gate trace
# nor let them anchor the stitch; their absolute offset is carried.
MIN_SPK_FP = 50000
MAX_GATE_JUMP_UM = 60      # plausible between-gate drift across a few-min gap

man = json.load(open(OUT / f"{DAY}_manifest.json"))
gates = []
for g in man:
    d = np.load(OUT / f"{DAY}_g{g['gate']:02d}.npz", allow_pickle=True)
    gates.append(dict(
        gi=g["gate"], name=g["name"],
        t0=datetime.fromisoformat(str(d["ct"])),
        dur=float(d["dur"]),
        dshift=np.asarray(d["dshift"]), yblk=np.asarray(d["yblk"]),
        fp=np.asarray(d["fp_hist"], float), edges=np.asarray(d["fp_edges"], float),
        nspk=int(d["n_spk"]), fs=float(d["fs"]), batch=float(d["batch"]),
        rigid=np.median(np.asarray(d["dshift"]), axis=1)))
gates.sort(key=lambda g: g["t0"])
t_day0 = gates[0]["t0"]

def xcorr_offset(fa, fb, bin_um=10, max_um=MAX_GATE_JUMP_UM):
    """Vertical offset (um) that best aligns fb onto fa (positive = fb shifted up)."""
    n = int(max_um / bin_um)
    fa = (fa - fa.mean()) / (fa.std() + 1e-9)
    fb = (fb - fb.mean()) / (fb.std() + 1e-9)
    best, bo = -1e9, 0
    for k in range(-n, n + 1):
        s = np.dot(fa, np.roll(fb, k))
        if s > best:
            best, bo = s, k
    return bo * bin_um, best / len(fa)

# accumulate between-gate offsets (absolute frame), anchored only on RELIABLE gates.
rel = [g["nspk"] >= MIN_SPK_FP for g in gates]
abs_off = [0.0]
# anchor frame at the first reliable gate (offset 0 there)
first_rel = rel.index(True) if any(rel) else 0
for i in range(1, len(gates)):
    a, b = gates[i-1], gates[i]
    if rel[i-1] and rel[i]:
        off, _ = xcorr_offset(a["fp"], b["fp"])
        end_a = a["rigid"][-1] - a["rigid"][0]          # within-gate motion of a (trusted)
        abs_off.append(abs_off[i-1] + end_a + off)
    else:
        abs_off.append(abs_off[i-1])                    # carry: untrusted gate, no info
# re-zero so the first reliable gate sits at 0
base = abs_off[first_rel]
abs_off = [o - base for o in abs_off]

# build day-long trace on a wall-clock axis (minutes from day start)
seg_t, seg_d, bounds = [], [], []
for i, g in enumerate(gates):
    t_start_min = (g["t0"] - t_day0).total_seconds() / 60.0
    n = g["dshift"].shape[0]
    tt = t_start_min + np.arange(n) * g["batch"] / g["fs"] / 60.0
    dd = (g["rigid"] - g["rigid"][0]) + abs_off[i]   # within-gate motion + absolute gate offset
    seg_t.append(tt); seg_d.append(dd)
    bounds.append((t_start_min, t_start_min + g["dur"]/60.0, g["nspk"] < MIN_SPK_FP, g["gi"]))

# figure
fig, ax = plt.subplots(2, 1, figsize=(13, 8), sharex=True,
                       gridspec_kw={"height_ratios": [3, 1]})
for i, (tt, dd) in enumerate(zip(seg_t, seg_d)):
    bad = gates[i]["nspk"] < MIN_SPK_FP
    ax[0].plot(tt, dd, lw=1.6, color="0.6" if bad else "C0",
               ls=":" if bad else "-", zorder=1 if bad else 2)
# gate boundary markers + gap shading
for k in range(len(bounds)):
    s, e, bad, gi = bounds[k]
    ax[0].axvspan(s, e, color="orange" if bad else "steelblue", alpha=0.05)
    if k > 0:
        prev_e = bounds[k-1][1]
        if s - prev_e > 1.0:   # gap > 1 min
            ax[0].axvspan(prev_e, s, color="red", alpha=0.10)
ax[0].set_ylabel("cumulative vertical drift (um, day reference frame)")
ax[0].set_title(f"Whole-day probe drift dynamics — Troopa {DAY} (M1_modularV1.1)\n"
                f"per-gate KS4 datashift, stitched via depth-fingerprint; "
                f"red=gaps, grey dotted=low-spike gate (unreliable)")
ax[0].grid(alpha=0.25)
ax[0].axhline(0, color="k", lw=0.5)

# bottom: per-600s drift rate (RELIABLE gates only)
relt = [seg_t[i] for i in range(len(gates)) if rel[i]]
reld = [seg_d[i] for i in range(len(gates)) if rel[i]]
allt = np.concatenate(relt); alld = np.concatenate(reld)
order = np.argsort(allt); allt, alld = allt[order], alld[order]
binw = 10.0  # min (=600s)
bins = np.arange(0, allt.max() + binw, binw)
rate = []
for lo in bins[:-1]:
    m = (allt >= lo) & (allt < lo + binw)
    if m.sum() > 2:
        rate.append((lo + binw/2, (alld[m].max() - alld[m].min())))
    else:
        rate.append((lo + binw/2, np.nan))
rate = np.array(rate)
ax[1].bar(rate[:, 0], rate[:, 1], width=binw*0.9, color="indianred")
ax[1].set_ylabel("drift p2p\nper 600s (um)")
ax[1].set_xlabel(f"time of day (min from {gates[0]['t0'].strftime('%H:%M')})")
ax[1].grid(alpha=0.25, axis="y")
plt.tight_layout()
out = PLOT / f"troopa_{DAY}_drift_dynamics_day.png"
plt.savefig(out, dpi=130)

tot = alld.max() - alld.min()
n_rel = sum(rel)
rel_gates = [gates[i] for i in range(len(gates)) if rel[i]]
print(f"{DAY}: {len(gates)} gates ({n_rel} reliable >={MIN_SPK_FP} spk), "
      f"span {gates[0]['t0'].strftime('%H:%M')}-{gates[-1]['t0'].strftime('%H:%M')}")
print(f"  RELIABLE-gate window: {rel_gates[0]['t0'].strftime('%H:%M')}-{rel_gates[-1]['t0'].strftime('%H:%M')}")
print(f"  cumulative drift across reliable gates: range {tot:.0f} um, net {alld[-1]-alld[0]:.0f} um")
print(f"  max within-gate drift among reliable: "
      f"{max((np.median(g['dshift'],1).ptp()) for g in rel_gates):.0f} um")
print(f"  unreliable (low-spike) gates excluded: {len(gates)-n_rel}")
print(f"  saved {out}")
json.dump(dict(day=DAY, n_gates=len(gates), cum_range_um=round(float(tot),1),
               net_um=round(float(alld[-1]-alld[0]),1),
               gate_offsets=[round(float(o),1) for o in abs_off]),
          open(OUT/f"{DAY}_stitch.json","w"), indent=1)
