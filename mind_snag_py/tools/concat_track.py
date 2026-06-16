"""Per-unit tracking from the whole-day concat sort.

The concat KS4 sort tracks each cluster across all gates in one frame. We curate
it (mind_snag UnitIso), then map every spike's concat-sample back to its gate /
wall-clock and build, per GOOD unit, its firing rate over the day. From that:
  - presence matrix (units x gates),
  - unit survival curve (of units present early, what fraction persist to gate k),
  - fraction of good units spanning the WHOLE window (present in first & last gate).
This is per-unit identity (not the population depth-fingerprint proxy).

Usage: concat_track.py <day> <concatdir>
"""
import sys, os, json, re, io, logging
from datetime import datetime
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

DAY = sys.argv[1]; CD = Path(sys.argv[2])
TOWER = "M1_modularV1.1"; FS = 30000.0
KS = CD / f"{DAY}_concat_KS4"
META = json.load(open(CD / f"{DAY}_concat_meta.json"))
gates = META["gates"]
offs = np.array([g["samp_start"] for g in gates] + [gates[-1]["samp_end"]])
gdur = np.array([(g["samp_end"] - g["samp_start"]) / FS for g in gates])   # s per gate
gt0 = [datetime.fromisoformat(g["ct"]) for g in gates]
t0 = gt0[0]
gmin = [(t - t0).total_seconds() / 60 for t in gt0]   # wall-clock min from start

# --- curate the concat sort (UnitIso) via scratch symlink layout ---
SCR = CD / "track_root"; REC = "999"
link = SCR / DAY / "spikeglx_data" / f"grouped_recordings.{TOWER}.1" / f"group{REC}_KS4"
link.parent.mkdir(parents=True, exist_ok=True)
if not link.exists():
    link.symlink_to(KS)
from mind_snag.config import MindSnagConfig
from mind_snag.curation.compute_isolation import compute_isolation
from mind_snag.curation.auto_curate import auto_curate
cfg = MindSnagConfig(data_root=str(SCR), ks_version=4)
isojson = CD / f"{DAY}_concat_iso.json"
if isojson.exists():
    iso = set(json.load(open(isojson)))
else:
    compute_isolation(cfg, DAY, [REC], TOWER, 1, grouped=False)
    buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
    lg = logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
    auto_curate(cfg, DAY, [REC], TOWER, 1, grouped=False); lg.removeHandler(h)
    iso = set(int(m.group(1)) - 1 for ln in buf.getvalue().splitlines()
              if (m := re.search(r"Clu\s+(\d+): Iso=1", ln)))
    json.dump(sorted(iso), open(isojson, "w"))
print(f"{DAY} concat: {len(iso)} UnitIso (good) clusters across {len(gates)} gates", flush=True)

# --- per good-unit firing rate over gates ---
st = np.load(KS / "spike_times.npy").astype(np.int64).ravel()
sc = np.load(KS / "spike_clusters.npy").astype(int).ravel()
gate_of_spike = np.searchsorted(offs, st, "right") - 1
iso_sorted = sorted(iso)
rate = np.zeros((len(iso_sorted), len(gates)))     # Hz per gate
for ui, u in enumerate(iso_sorted):
    g = gate_of_spike[sc == u]
    for gi in range(len(gates)):
        rate[ui, gi] = (g == gi).sum() / gdur[gi]

# present in a gate if rate > max(0.1 Hz, 10% of that unit's peak gate rate)
peak = rate.max(1, keepdims=True)
present = (rate > np.maximum(0.1, 0.1 * peak))
# order units by first-present gate then span
firstg = np.array([np.argmax(p) if p.any() else len(gates) for p in present])
order = np.argsort(firstg)
rate_o, present_o = rate[order], present[order]

n_all = int((present.sum(1) == len(gates)).sum())            # present in EVERY gate
n_firstlast = int((present[:, 0] & present[:, -1]).sum())    # present first AND last
span_frac = present.sum(1) / len(gates)

# survival: of units present in gate 0, fraction still present at gate k
base = present[:, 0]
surv = np.array([(present[base, k]).mean() for k in range(len(gates))]) if base.any() else np.zeros(len(gates))

# --- figure ---
fig, ax = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [2.2, 1]})
im = ax[0].imshow(np.log10(rate_o + 0.1), aspect="auto", cmap="magma",
                  extent=[gmin[0], gmin[-1] + gdur[-1]/60, len(iso_sorted), 0])
ax[0].set_xlabel(f"time of day (min from {t0.strftime('%H:%M')})")
ax[0].set_ylabel("good unit (ordered by first appearance)")
ax[0].set_title(f"Per-unit firing rate across the day — Troopa {DAY} concat sort\n"
                f"{len(iso_sorted)} UnitIso units, {len(gates)} gates, one reference frame [10,9.5]")
fig.colorbar(im, ax=ax[0], fraction=0.04, pad=0.02, label="log10(rate Hz)")
ax[1].plot(gmin, surv * 100, "o-", color="C0", lw=2)
ax[1].set_xlabel("time of day (min)"); ax[1].set_ylabel("% of gate-1 units still present")
ax[1].set_ylim(0, 105); ax[1].grid(alpha=0.3)
ax[1].set_title(f"Unit survival\nspan-all-gates: {n_all}/{len(iso_sorted)} "
                f"({100*n_all/len(iso_sorted):.0f}%)\nfirst&last: {n_firstlast} "
                f"({100*n_firstlast/len(iso_sorted):.0f}%)")
plt.tight_layout()
out = f"/cdz/pesaranlab/agents/tmp/plots/concat_track_{DAY}.png"; plt.savefig(out, dpi=130)

print(f"\n=== {DAY} per-unit tracking ({t0.strftime('%H:%M')}-{gt0[-1].strftime('%H:%M')}, "
      f"{(gmin[-1]+gdur[-1]/60):.0f} min) ===")
print(f"good units (UnitIso, concat):     {len(iso_sorted)}")
print(f"present in EVERY gate:            {n_all} ({100*n_all/len(iso_sorted):.0f}%)")
print(f"present first AND last gate:      {n_firstlast} ({100*n_firstlast/len(iso_sorted):.0f}%)")
print(f"median span (fraction of gates):  {np.median(span_frac):.2f}")
print(f"survival to last gate:            {surv[-1]*100:.0f}% of gate-1 units")
print(f"saved {out}")
json.dump(dict(day=DAY, n_units=len(iso_sorted), n_span_all=n_all, n_first_last=n_firstlast,
               median_span_frac=round(float(np.median(span_frac)), 3),
               survival_to_last=round(float(surv[-1]), 3),
               survival_curve=[round(float(x), 3) for x in surv]),
          open(CD / f"{DAY}_track.json", "w"), indent=1)
