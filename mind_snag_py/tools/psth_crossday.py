"""Cross-day task-PSTH per matched neuron — center-out delayed-reach (TC9).

For each matched cross-day pair (day1_clu, day2_clu, concat-sort cluster ids), and
for each day: align that day's concat-cluster spikes to the trial Go cue, sort
trials by reach direction, render a spike raster (trials x time) + per-direction
average PSTH. One figure (PNG) per neuron with day1 | day2 side by side, plus a
combined multipage PDF. Lets us judge whether a candidate's task activity is the
same on both days.

Alignment: concat spike (samples) -> gate-local seconds (via concat_meta gate
offset) -> aligned to that gate's behavioural rec Events.Go (ms, same rec frame).
gate rec003_g(M-1) == behavioural rec 00M.

Usage: psth_crossday.py <match_json> <day1> <day2> <outdir> [n_pairs]
"""
import sys, json, glob
from pathlib import Path
import numpy as np
import scipy.io as sio
from scipy.ndimage import gaussian_filter1d
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

MATCH = sys.argv[1]; D1, D2 = sys.argv[2], sys.argv[3]; OUT = Path(sys.argv[4])
NP = int(sys.argv[5]) if len(sys.argv) > 5 else 9999
MIN_PRESENCE = float(sys.argv[6]) if len(sys.argv) > 6 else 0.8  # frac of gates a unit must fire in
RATE_THR = 0.5                                                    # Hz; gate "active" threshold
OUT.mkdir(parents=True, exist_ok=True)
PROJ = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
CD = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/concat")
FS = 30000.0
WIN = (-0.5, 1.0); BIN = 0.02; SIG = 2.0   # PSTH window/bin(s)/smooth(bins)


def _norm(g):
    # /bdz dirs use 'recNNN_gM', Windows ap_meta uses 'recoNNN_gM' (extra 'o')
    return g.replace("reco", "rec")


def gate_to_rec(day):
    m = {}
    for R in sorted(glob.glob(str(PROJ / day / "0??"))):
        f = glob.glob(R + "/*.ap_meta.mat")
        if not f:
            continue
        mm = sio.loadmat(f[0], squeeze_me=True, struct_as_record=False)
        fn = None
        for k in mm:
            if k.startswith("__"):
                continue
            for fld in dir(mm[k]):
                if "ileName" in fld:
                    fn = str(getattr(mm[k], fld))
        if fn:
            m[_norm(Path(fn).parts[-3])] = Path(R).name
    return m


def day_trials(day):
    """List of (gate_idx, go_s_reclocal, target, angle) for TC9 trials, + gate offsets."""
    cm = json.load(open(CD / f"{day}_concat_meta.json"))["gates"]
    g2r = gate_to_rec(day)
    trials = []
    for gi, g in enumerate(cm):
        rec = g2r.get(_norm(g["gate"]))
        if rec is None:
            continue
        ef = glob.glob(str(PROJ / day / rec / "*.Events.mat"))
        if not ef:
            continue
        E = sio.loadmat(ef[0], squeeze_me=True, struct_as_record=False)["Events"]
        go = np.atleast_1d(getattr(E, "Go", [])).astype(float)
        tc = np.atleast_1d(getattr(E, "TaskCode", []))
        tg = np.atleast_1d(getattr(E, "Target", []))
        tl = getattr(E, "TargetLocation", None)
        if len(tc) != len(go):
            continue
        for i in range(len(go)):
            if tc[i] != 9 or not np.isfinite(go[i]) or go[i] <= 0:
                continue
            tgt = int(tg[i]) if i < len(tg) and np.isfinite(tg[i]) else -1
            ang = np.nan
            try:
                xy = np.atleast_2d(tl)[i]
                ang = float(np.arctan2(xy[1], xy[0]))
            except Exception:
                pass
            trials.append((gi, go[i] / 1000.0, tgt, ang))
    return cm, trials


_SPK = {}
def _load(day):
    if day not in _SPK:
        KS = CD / f"{day}_concat_KS4"
        _SPK[day] = (np.load(KS / "spike_times.npy").ravel().astype(np.int64),
                     np.load(KS / "spike_clusters.npy").ravel())
    return _SPK[day]


def cluster_spikes_by_gate(day, clu):
    st, sc = _load(day)
    return st[sc == clu]


def active_gates(cm, cst):
    """Set of gate indices where the unit fires > RATE_THR Hz; + presence fraction."""
    act = set()
    for gi, g in enumerate(cm):
        n = ((cst >= g["samp_start"]) & (cst < g["samp_end"])).sum()
        dur = (g["samp_end"] - g["samp_start"]) / FS
        if dur > 0 and n / dur > RATE_THR:
            act.add(gi)
    return act, len(act) / len(cm)


def aligned(cm, trials, cst, act):
    """Per-trial relative spike times + direction, ONLY for trials in active gates."""
    by_gate = {}
    out = []
    for gi, go, tgt, ang in trials:
        if gi not in act:                 # gate out recordings where the unit is absent
            continue
        g = cm[gi]
        if gi not in by_gate:
            sel = cst[(cst >= g["samp_start"]) & (cst < g["samp_end"])]
            by_gate[gi] = (sel - g["samp_start"]) / FS
        d = by_gate[gi] - go
        out.append((d[(d >= WIN[0]) & (d <= WIN[1])], tgt, ang))
    out.sort(key=lambda x: (np.nan_to_num(x[2], nan=99), x[1]))
    return out


def panel(ax_r, ax_p, aligned_trials, title):
    dirs = sorted(set(t[1] for t in aligned_trials if t[1] > 0))
    cmap = plt.cm.hsv(np.linspace(0, 0.92, max(len(dirs), 1)))
    dcol = {d: cmap[i] for i, d in enumerate(dirs)}
    edges = np.arange(WIN[0], WIN[1] + BIN, BIN); ctr = (edges[:-1] + edges[1:]) / 2
    # raster
    for row, (rel, tgt, ang) in enumerate(aligned_trials):
        ax_r.plot(rel, np.full_like(rel, row), "|", ms=2,
                  color=dcol.get(tgt, "0.5"), mew=0.5)
    ax_r.axvline(0, color="k", lw=0.8)
    ax_r.set_xlim(WIN); ax_r.set_ylim(0, len(aligned_trials)); ax_r.invert_yaxis()
    ax_r.set_title(title, fontsize=9); ax_r.set_ylabel("trial (by dir)", fontsize=8)
    ax_r.set_xticklabels([])
    # per-direction PSTH
    for d in dirs:
        tt = [t for t in aligned_trials if t[1] == d]
        if not tt:
            continue
        h = np.zeros(len(ctr))
        for rel, _, _ in tt:
            h += np.histogram(rel, edges)[0]
        rate = gaussian_filter1d(h / len(tt) / BIN, SIG)
        ax_p.plot(ctr, rate, color=dcol[d], lw=1.3, label=f"d{d}({len(tt)})")
    ax_p.axvline(0, color="k", lw=0.8)
    ax_p.set_xlim(WIN); ax_p.set_xlabel("time from Go (s)", fontsize=8)
    ax_p.set_ylabel("rate (Hz)", fontsize=8); ax_p.legend(fontsize=5, ncol=2, loc="upper left")


# ---- precompute trials per day ----
cm1, tr1 = day_trials(D1); cm2, tr2 = day_trials(D2)
print(f"{D1}: {len(tr1)} TC9 trials; {D2}: {len(tr2)} TC9 trials", flush=True)
pairs = json.load(open(MATCH)).get("pairs", json.load(open(MATCH)).get("pairs_metric", []))
pairs = pairs[:NP]
# keep only pairs where BOTH clusters are present-throughout (stable chronic candidates)
kept = []
for p in pairs:
    c1, c2 = int(p[0]), int(p[1])
    act1, pr1 = active_gates(cm1, cluster_spikes_by_gate(D1, c1))
    act2, pr2 = active_gates(cm2, cluster_spikes_by_gate(D2, c2))
    if min(pr1, pr2) >= MIN_PRESENCE:
        kept.append((c1, c2, act1, act2, pr1, pr2))
print(f"{len(kept)}/{len(pairs)} pairs present in >={MIN_PRESENCE:.0%} of gates on BOTH days (stable)", flush=True)

pdf = PdfPages(OUT / f"psth_crossday_{D1}_{D2}.pdf")
for n, (c1, c2, act1, act2, pr1, pr2) in enumerate(kept):
    a1 = aligned(cm1, tr1, cluster_spikes_by_gate(D1, c1), act1)
    a2 = aligned(cm2, tr2, cluster_spikes_by_gate(D2, c2), act2)
    fig, ax = plt.subplots(2, 2, figsize=(11, 7), gridspec_kw={"height_ratios": [3, 2]})
    panel(ax[0, 0], ax[1, 0], a1, f"{D1}  clu {c1}  (n={len(a1)} tr, present {pr1:.0%} gates)")
    panel(ax[0, 1], ax[1, 1], a2, f"{D2}  clu {c2}  (n={len(a2)} tr, present {pr2:.0%} gates)")
    fig.suptitle(f"Stable candidate {n+1}/{len(kept)} — center-out delayed-reach, aligned to Go, by direction "
                 f"(trials gated to active gates)\n{D1} clu{c1}  <->  {D2} clu{c2}", fontsize=10)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    png = OUT / f"neuron_{n+1:02d}_{D1}c{c1}_{D2}c{c2}.png"
    fig.savefig(png, dpi=110); pdf.savefig(fig); plt.close(fig)
    print(f"  stable {n+1}: {D1} clu{c1} ({len(a1)} tr) | {D2} clu{c2} ({len(a2)} tr)", flush=True)
pdf.close()
print(f"\nsaved {len(kept)} stable per-neuron figures + {OUT}/psth_crossday_{D1}_{D2}.pdf", flush=True)
