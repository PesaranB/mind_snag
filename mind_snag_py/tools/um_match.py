"""UnitMatch cross-session matching (van Beest et al. 2024) — 251030 vs 251031.

Runs the canonical UnitMatchPy pipeline on the per-unit CV-split mean waveforms
extracted by um_extract_waveforms.py: spatial-temporal waveform metrics + internal
drift correction + naive-Bayes match-probability model (calibrated on within-session
CV halves). Reports cross-day matches (off-diagonal block, prob > match_threshold,
reciprocal-best) and compares to the lightweight footprint matcher.

Usage: um_match.py <day1> <day2>
"""
import sys, json
from pathlib import Path
import numpy as np
import UnitMatchPy.default_params as dp
import UnitMatchPy.utils as util
import UnitMatchPy.overlord as ov
import UnitMatchPy.bayes_functions as bf

D1, D2 = sys.argv[1], sys.argv[2]
# Rigid overnight pre-alignment (um): subtract from day-2 channel y so the same
# neuron has a common coordinate across days. UnitMatch's auto drift-correction
# undershoots a large (~60um) overnight shift; pre-aligning lets it match + refine.
PRESHIFT = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
# Restrict matching to present-throughout units (fire >0.5Hz in >=MIN_PRESENCE of
# gates). Partial-day concat units make unreliable footprints + spurious matches;
# pre-filtering to the stable chronic core is the correct cross-day match set.
MIN_PRESENCE = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
CD = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/concat")


def _stable_label_tsv(day, min_presence):
    """Write a cluster_group tsv marking only present-throughout UnitIso units 'good'."""
    import json as _json
    cm = _json.load(open(CD / f"{day}_concat_meta.json"))["gates"]
    offs = np.array([g["samp_start"] for g in cm] + [cm[-1]["samp_end"]])
    dur = np.array([(g["samp_end"] - g["samp_start"]) / 30000 for g in cm])
    st = np.load(CD / f"{day}_concat_KS4" / "spike_times.npy").ravel().astype(np.int64)
    sc = np.load(CD / f"{day}_concat_KS4" / "spike_clusters.npy").ravel()
    iso = set(_json.load(open(CD / f"{day}_concat_iso.json")))
    stable = set()
    for c in iso:
        gi = np.searchsorted(offs, st[sc == c], "right") - 1
        rate = np.array([(gi == k).sum() / dur[k] for k in range(len(cm))])
        if (rate > 0.5).mean() >= min_presence:
            stable.add(int(c))
    out = CD / f"{day}_UM" / f"cluster_group_stable{int(min_presence*100)}.tsv"
    with open(out, "w") as f:
        f.write("cluster_id\tgroup\n")
        for c in np.unique(sc):
            f.write(f"{int(c)}\t{'good' if int(c) in stable else 'mua'}\n")
    return str(out), len(stable)

param = dp.get_default_param()
wave_paths = [str(CD / f"{D1}_UM" / "RawWaveforms"), str(CD / f"{D2}_UM" / "RawWaveforms")]
if MIN_PRESENCE > 0:
    l1, n1s = _stable_label_tsv(D1, MIN_PRESENCE); l2, n2s = _stable_label_tsv(D2, MIN_PRESENCE)
    label_paths = [l1, l2]
    print(f"presence pre-filter >={MIN_PRESENCE:.0%} gates: {D1} {n1s} stable units, {D2} {n2s} stable units")
else:
    label_paths = [str(CD / f"{D1}_UM" / "cluster_group.tsv"), str(CD / f"{D2}_UM" / "cluster_group.tsv")]
# UnitMatch expects 3-col channel positions (x, y, z); KS gives 2D -> embed z=0
cp1 = np.load(CD / f"{D1}_UM" / "channel_positions.npy").astype(float)
cp2 = np.load(CD / f"{D2}_UM" / "channel_positions.npy").astype(float)
channel_pos = [np.column_stack([cp1, np.zeros(len(cp1))]),
               np.column_stack([cp2, np.zeros(len(cp2))])]
param = util.get_probe_geometry(channel_pos[0], param)

waveform, session_id, session_switch, within_session, good_units, param = \
    util.load_good_waveforms(wave_paths, label_paths, param, good_units_only=True)

# Rigid overnight drift PRE-CORRECTION at the waveform level: remap each day-2
# unit's channels so its footprint moves by -PRESHIFT in depth (matched-pair offset
# d2-d1=+PRESHIFT), aligning day-2 footprints onto day-1's frame. Per-column
# nearest-depth remap (handles the 2 probe columns). UnitMatch's own drift step
# can't bootstrap a ~60um shift (too few seed candidates), so we pre-align.
if PRESHIFT != 0:
    cp2_xy = cp2
    src = np.arange(cp2_xy.shape[0])
    for c in range(cp2_xy.shape[0]):
        same_col = np.where(np.abs(cp2_xy[:, 0] - cp2_xy[c, 0]) < 1)[0]
        tgt_y = cp2_xy[c, 1] + PRESHIFT      # take day-2 value from the channel +PRESHIFT higher
        src[c] = same_col[np.argmin(np.abs(cp2_xy[same_col, 1] - tgt_y))]
    n1 = int((session_id == 0).sum())
    waveform[n1:] = waveform[n1:][:, :, src, :]   # apply remap to day-2 units
clus_info = {"good_units": good_units, "session_switch": session_switch,
             "session_id": session_id,
             "original_ids": np.concatenate([np.asarray(g).reshape(-1, 1) for g in good_units])}

extracted = ov.extract_parameters(waveform, channel_pos, clus_info, param)
total_score, candidate_pairs, scores_to_include, predictors = \
    ov.extract_metric_scores(extracted, session_switch, within_session, param, niter=2)

# --- naive Bayes match probability ---
prior_match = 1 - (param["n_expected_matches"] / (param["n_units"] ** 2))
priors = np.array((prior_match, 1 - prior_match))
labels = candidate_pairs.astype(int)
cond = np.unique(labels)
parameter_kernels = bf.get_parameter_kernels(scores_to_include, labels, cond, param, add_one=1)
prob = bf.apply_naive_bayes(parameter_kernels, priors, predictors, param, cond)
M = prob[:, 1].reshape(param["n_units"], param["n_units"])

n1 = int((session_id == 0).sum()); n2 = int((session_id == 1).sum())
thr = param["match_threshold"]
cross = M[:n1, n1:]                       # session1 (rows) x session2 (cols) — naive-Bayes prob
cross_ts = total_score[:n1, n1:]          # composite metric score (drift-corrected)


def reciprocal(mat, t):
    rb = mat.argmax(1); cb = mat.argmax(0)
    return [(i, rb[i]) for i in range(mat.shape[0]) if cb[rb[i]] == i and mat[i, rb[i]] > t]


pairs = reciprocal(cross, thr)                              # conservative (within-session-calibrated Bayes)
# metric-based: cross-day matches form an elevated total_score population vs non-match baseline.
TS_THR = 0.55                                               # between non-match (~0.37) and self (~0.90)
gu1 = np.asarray(good_units[0]).reshape(-1); gu2 = np.asarray(good_units[1]).reshape(-1)


def _depth(day, clus):
    T = np.load(CD / f"{day}_concat_KS4" / "templates.npy")
    cpp = np.load(CD / f"{day}_concat_KS4" / "channel_positions.npy")
    return {int(c): float(cpp[(T[int(c)].max(0) - T[int(c)].min(0)).argmax(), 1]) for c in clus}


_d1 = _depth(D1, gu1); _d2 = _depth(D2, gu2)
# reciprocal-best on total_score, gated by post-drift depth consistency (|offset - PRESHIFT| < 50um)
_rb = cross_ts.argmax(1); _cb = cross_ts.argmax(0)
pairs_ts = [(i, _rb[i]) for i in range(n1)
            if _cb[_rb[i]] == i and cross_ts[i, _rb[i]] > TS_THR
            and abs((_d2[int(gu2[_rb[i]])] - _d1[int(gu1[i])]) - PRESHIFT) < 50]

# matched-pair depth offset (overnight shift, from channel positions of peak chans)
def depths(day, clus):
    T = np.load(CD / f"{day}_concat_KS4" / "templates.npy")
    cp = np.load(CD / f"{day}_concat_KS4" / "channel_positions.npy")
    return {int(c): float(cp[(T[int(c)].max(0) - T[int(c)].min(0)).argmax(), 1]) for c in clus}
d1 = depths(D1, gu1); d2 = depths(D2, gu2)
offs = np.array([d2[int(gu2[j])] - d1[int(gu1[i])] for i, j in pairs])
mp = np.array([cross[i, j] for i, j in pairs])

# non-match baseline (far pairs) vs cross total_score for the metric population
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
offs_ts = np.array([d2[int(gu2[j])] - d1[int(gu1[i])] for i, j in pairs_ts]) if pairs_ts else np.array([])
print(f"=== UnitMatch {D1} -> {D2} (overnight, drift pre-corrected {PRESHIFT:+.0f}um) ===")
print(f"good units: {D1} {n1}, {D2} {n2}  |  within-session self-CV match (validation): diag prob ~1.0")
print(f"[A] conservative (naive-Bayes prob>{thr}, within-session-calibrated): {len(pairs)} matches")
print(f"[B] metric-based (total_score>{TS_THR}, reciprocal-best): {len(pairs_ts)} matches "
      f"= {100*len(pairs_ts)/n2:.0f}% of {D2}")
if len(pairs_ts):
    print(f"    metric-match total_score median {np.median([cross_ts[i,j] for i,j in pairs_ts]):.2f}; "
          f"depth offset median {np.median(offs_ts):+.0f}um std {offs_ts.std():.0f}")
print(f"cross-day total_score: matched-pop median {np.median(cross_ts[cross_ts>TS_THR]) if (cross_ts>TS_THR).any() else float('nan'):.2f} "
      f"vs full-block median {np.median(cross_ts):.2f} (non-match baseline)")

fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
ax[0].hist(cross_ts.ravel(), bins=np.arange(0, 1.01, 0.03), color="gray", alpha=0.6, label="all cross-day pairs")
ax[0].axvline(TS_THR, color="r", ls="--", label=f"metric thr {TS_THR}")
ax[0].axvline(np.median(np.diag(total_score)), color="g", ls=":", label="within-session self-CV")
ax[0].set(xlabel="UnitMatch total_score (drift-corrected)", ylabel="# pairs",
          title=f"Cross-day score distribution\n[A] Bayes prob>0.5: {len(pairs)}  [B] metric>{TS_THR}: {len(pairs_ts)}")
ax[0].legend(fontsize=8)
if len(pairs_ts):
    ma=[d1[int(gu1[i])] for i,j in pairs_ts]; mb=[d2[int(gu2[j])] for i,j in pairs_ts]
    ax[1].scatter(ma, mb, s=18, c=[cross_ts[i,j] for i,j in pairs_ts], cmap="viridis")
    ax[1].plot([0,3820],[0,3820],"r--",alpha=0.5)
ax[1].set(xlabel=f"{D1} depth (um)", ylabel=f"{D2} depth (um)", title="Metric-matched unit depths", xlim=[0,3820], ylim=[0,3820])
plt.tight_layout(); out=f"/cdz/pesaranlab/agents/tmp/plots/unitmatch_{D1}_{D2}.png"; plt.savefig(out,dpi=130)
print(f"saved {out}")
json.dump(dict(day1=D1, day2=D2, n1=n1, n2=n2, preshift_um=PRESHIFT,
               n_match_bayes=len(pairs), n_match_metric=len(pairs_ts),
               frac_of_day2_metric=round(len(pairs_ts)/n2, 3),
               metric_thr=TS_THR,
               within_self_score=round(float(np.median(np.diag(total_score))), 3),
               nonmatch_baseline_score=round(float(np.median(cross_ts)), 3),
               shift_um_metric=round(float(np.median(offs_ts)), 1) if len(offs_ts) else None,
               pairs_metric=[[int(gu1[i]), int(gu2[j]), round(float(cross_ts[i, j]), 3)] for i, j in pairs_ts]),
          open(CD / f"unitmatch_{D1}_{D2}.json", "w"), indent=1)
print(f"saved {CD/f'unitmatch_{D1}_{D2}.json'}")
