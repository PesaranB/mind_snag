"""Over-split check across Th operating points (self-contained, per-sort).

For each operating point's own KS4 sort, find candidate same-neuron pairs
(template similarity > SIM, peak channels < DIST um apart) and measure the
cross-correlogram refractory dip. A deep dip (central refractory bins << flank
baseline) = the two clusters never co-fire within the refractory period = ONE
neuron split into two (over-split). A flat CCG (~1) = two independent neurons.
Normalising flagged pairs by unit count tells us whether the HIGH-YIELD points
inflate their counts with fragments relative to the de facto production [10,5].
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 30000.0
ROOT = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa")
CCG_WIN, CCG_BIN = 0.025, 0.0005
REFRAC = 0.0015
BASE_LO, BASE_HI = 0.006, 0.025
SIM, DIST = 0.5, 60.0
SPLIT_THR = 0.25          # contamination < this => over-split suspect
MIN_SPK = 50

# operating points: (label, sort dir with group003_KS4)
_GRP = "251031/spikeglx_data/grouped_recordings.M1_modularV1.1.1/group003_KS4"
POINTS = [
    ("de facto [10,5]\n(production)", ROOT / "ac_val_strictTh_sameprobe" / _GRP),
    ("default [9,8]",                 ROOT / "ac_val" / _GRP),
    ("C general [10,9.5]",            ROOT / "bombcell_runs/pt_C_u10_l9.5/group003_KS4"),
    ("B biophys [10,10]",             ROOT / "bombcell_runs/pt_B_u10_l10/group003_KS4"),
    ("A pop [7.5,8.5]\n(max yield)",  ROOT / "bombcell_runs/pt_A_u7.5_l8.5/group003_KS4"),
]

def ccg_contam(ta, tb):
    edges = np.arange(-CCG_WIN, CCG_WIN + CCG_BIN, CCG_BIN)
    hist = np.zeros(len(edges) - 1); tb = np.sort(tb)
    for t in ta:
        lo = np.searchsorted(tb, t - CCG_WIN); hi = np.searchsorted(tb, t + CCG_WIN)
        dd = tb[lo:hi] - t; dd = dd[dd != 0.0]
        if dd.size:
            hist += np.histogram(dd, edges)[0]
    c = (edges[:-1] + edges[1:]) / 2
    refr = hist[np.abs(c) <= REFRAC].mean()
    base = hist[(np.abs(c) >= BASE_LO) & (np.abs(c) <= BASE_HI)].mean()
    return (refr / base if base > 0 else np.nan), hist, c

def temporal_overlap(ta, tb):
    lo = min(ta.min(), tb.min()); hi = max(ta.max(), tb.max())
    bins = np.arange(lo, hi + 50, 50)
    ha = np.histogram(ta, bins)[0] > 0; hb = np.histogram(tb, bins)[0] > 0
    either = (ha | hb).sum()
    return ((ha & hb).sum() / either) if either else 0.0

def assess(sortdir):
    st = np.load(sortdir / "spike_times.npy").astype(float).ravel() / FS
    sc = np.load(sortdir / "spike_clusters.npy").astype(int).ravel()
    T = np.load(sortdir / "templates.npy")
    sim = np.load(sortdir / "similar_templates.npy")
    pos = np.load(sortdir / "channel_positions.npy")
    pk = (T.max(1) - T.min(1)).argmax(1)
    uclu = np.array([c for c in np.unique(sc) if (sc == c).sum() >= MIN_SPK])
    pairs = []
    for ii in range(len(uclu)):
        for jj in range(ii + 1, len(uclu)):
            a, b = int(uclu[ii]), int(uclu[jj])
            if a >= sim.shape[0] or b >= sim.shape[0]:
                continue
            s = max(sim[a, b], sim[b, a])
            if s < SIM:
                continue
            d = (np.linalg.norm(pos[pk[a]] - pos[pk[b]])
                 if pk[a] < len(pos) and pk[b] < len(pos) else 1e9)
            if d > DIST:
                continue
            ta = np.sort(st[sc == a]); tb = np.sort(st[sc == b])
            contam, _, _ = ccg_contam(ta, tb)
            ov = temporal_overlap(ta, tb)
            pairs.append((a, b, s, d, contam, ov))
    return uclu, pairs, (st, sc, sim, pos, pk)

print(f"{'operating point':28s} {'nclu':>4s} {'pairs':>5s} {'split':>5s} "
      f"{'split/unit':>10s} {'med_contam':>10s} {'drift':>5s}")
summary = []
detail = {}
for label, sortdir in POINTS:
    if not (sortdir / "spike_times.npy").exists():
        print(f"{label.splitlines()[0]:28s}  MISSING {sortdir}"); continue
    uclu, pairs, data = assess(sortdir)
    contams = np.array([p[4] for p in pairs if not np.isnan(p[4])])
    flagged = [p for p in pairs if (not np.isnan(p[4]) and p[4] < SPLIT_THR)]
    drift = [p for p in pairs if p[5] < 0.34 and p[2] > 0.6]   # high sim, low temporal overlap
    medc = np.median(contams) if contams.size else float("nan")
    lab1 = label.replace("\n", " ")
    print(f"{lab1:28s} {len(uclu):4d} {len(pairs):5d} {len(flagged):5d} "
          f"{len(flagged)/max(len(uclu),1):10.3f} {medc:10.2f} {len(drift):5d}")
    summary.append((label, len(uclu), len(pairs), len(flagged), medc, len(drift)))
    detail[label] = (pairs, data)

# figure
fig, ax = plt.subplots(1, 2, figsize=(13.5, 5))
labels = [s[0].replace("\n", " ") for s in summary]
x = np.arange(len(summary))
split_per_unit = [s[3] / max(s[1], 1) for s in summary]
bars = ax[0].bar(x, split_per_unit, color="indianred", edgecolor="k")
for xi, s in zip(x, summary):
    ax[0].text(xi, s[3] / max(s[1], 1) + 0.001, f"{s[3]}/{s[1]}", ha="center", fontsize=8)
ax[0].set_xticks(x); ax[0].set_xticklabels(labels, rotation=25, fontsize=8, ha="right")
ax[0].set_ylabel("over-split pairs per unit  (CCG dip < 0.25)")
ax[0].set_title("Over-split rate by operating point\n(rec003, candidate pairs: sim>0.5, <60um)")
ax[0].grid(alpha=0.25, axis="y")
# contamination distributions overlaid
colors = plt.cm.viridis(np.linspace(0, 0.85, len(summary)))
for c, (label, _) in zip(colors, POINTS):
    if label not in detail:
        continue
    pairs = detail[label][0]
    cc = np.array([p[4] for p in pairs if not np.isnan(p[4])])
    if cc.size:
        ax[1].hist(cc, bins=np.arange(0, 2.2, 0.15), histtype="step", lw=2,
                   color=c, label=f"{label.splitlines()[0]} (n={cc.size})")
ax[1].axvline(SPLIT_THR, color="r", ls="--", label="over-split thr 0.25")
ax[1].axvline(1.0, color="gray", ls=":", lw=1)
ax[1].set_xlabel("cross-CCG refractory contamination (1 = independent, ~0 = same cell)")
ax[1].set_ylabel("candidate pairs")
ax[1].set_title("Most candidate pairs are DISTINCT (contam ~1)")
ax[1].legend(fontsize=7)
plt.tight_layout()
out = "/cdz/pesaranlab/agents/tmp/plots/oversplit_operating_points.png"
plt.savefig(out, dpi=130)
print(f"\nsaved {out}")
json.dump([(s[0].replace("\n"," "), *s[1:]) for s in summary],
          open(ROOT / "drift_out/oversplit_oppoints.json", "w"), indent=1)
