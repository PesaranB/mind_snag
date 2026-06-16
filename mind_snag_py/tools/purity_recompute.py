"""Recover full per-unit purity diagnostics for the yield-ranking sorts.

The yield_rank batch kept only the binary UnitIso count. This re-runs auto_curate
(NO GPU re-sort — reads the cached SortData features) to recover, per isolated
unit:  LR_pass% (fraction of 100s windows feature-isolated) and ISI_VR
(refractory contamination). Then forms the continuous purity used in the Th
search:   p = clip(1 - ISI_VR/0.2, 0, 1) * (LR_pass/100)
and merges mean/median purity + pristine count into yield_rank_results.json.

Usage: purity_recompute.py <outroot>
"""
import sys, json, logging, io, re
from pathlib import Path
import numpy as np

OUTROOT = Path(sys.argv[1])
TOWER = "M1_modularV1.1"
RESULTS = OUTROOT / "yield_rank_results.json"
res = json.load(open(RESULTS)) if RESULTS.exists() else {}

from mind_snag.config import MindSnagConfig
from mind_snag.curation.auto_curate import auto_curate

DIAG = re.compile(
    r"Clu\s+(\d+): Iso=(\d)\s+LR_pass=([\d.]+)%\s+ISI_VR=([\d.naN]+)\s+Resp=(\d)")

def per_unit_purity(lr_pass, isi_vr):
    isi = isi_vr if isi_vr is not None else 0.0
    return max(0.0, min(1.0, 1 - isi / 0.2)) * (lr_pass / 100.0)

# ---- over-split merge correction (CCG refractory dip + merged-ISI gate) ----
FS = 30000.0
SIM, DIST, SPLIT_THR = 0.5, 60.0, 0.25
CCG_WIN, CCG_BIN, REFRAC = 0.025, 0.0005, 0.0015
BASE_LO, BASE_HI = 0.006, 0.025
ISI_REFRAC, ISI_THR = 0.001, 0.2

def _ccg_contam(ta, tb):
    edges = np.arange(-CCG_WIN, CCG_WIN + CCG_BIN, CCG_BIN)
    hist = np.zeros(len(edges) - 1); tb = np.sort(tb)
    for t in ta:
        lo = np.searchsorted(tb, t - CCG_WIN); hi = np.searchsorted(tb, t + CCG_WIN)
        dd = tb[lo:hi] - t; dd = dd[dd != 0.0]
        if dd.size: hist += np.histogram(dd, edges)[0]
    c = (edges[:-1] + edges[1:]) / 2
    refr = hist[np.abs(c) <= REFRAC].mean()
    base = hist[(np.abs(c) >= BASE_LO) & (np.abs(c) <= BASE_HI)].mean()
    return (refr / base if base > 0 else np.nan)

def _isi_vr(times):
    s = np.sort(times); n = s.size
    if n <= 1: return 0.0
    T = s[-1] - s[0]
    if T <= 0: return 0.0
    lam = n / T
    nv = int(np.sum(np.diff(s) < ISI_REFRAC))
    exp = 2.0 * ISI_REFRAC * lam * n
    return nv / exp if exp > 0 else 0.0

def merge_correct(ks_dir, iso_ids_1idx):
    """Return (n_merged_corrected, n_collapsed) for the isolated set.

    Confirmed over-split = candidate same-neuron pair (sim>0.5, peak <60um, CCG
    refractory contam <0.25) that also stays refractory-clean when merged
    (merged ISI <0.2). Collapses via union-find; each extra fragment removed.
    """
    iso0 = [c - 1 for c in iso_ids_1idx]
    try:
        st = np.load(ks_dir / "spike_times.npy").astype(float).ravel() / FS
        sc = np.load(ks_dir / "spike_clusters.npy").astype(int).ravel()
        T = np.load(ks_dir / "templates.npy"); sim = np.load(ks_dir / "similar_templates.npy")
        pos = np.load(ks_dir / "channel_positions.npy")
    except FileNotFoundError:
        return len(iso0), 0
    pk = (T.max(1) - T.min(1)).argmax(1)
    good = []
    for i in range(len(iso0)):
        for j in range(i + 1, len(iso0)):
            a, b = iso0[i], iso0[j]
            if a >= sim.shape[0] or b >= sim.shape[0]: continue
            if max(sim[a, b], sim[b, a]) < SIM: continue
            d = (np.linalg.norm(pos[pk[a]] - pos[pk[b]])
                 if pk[a] < len(pos) and pk[b] < len(pos) else 1e9)
            if d > DIST: continue
            ta = st[sc == a]; tb = st[sc == b]
            if ta.size < 50 or tb.size < 50: continue
            if _ccg_contam(np.sort(ta), np.sort(tb)) >= SPLIT_THR: continue
            if _isi_vr(np.concatenate([ta, tb])) < ISI_THR:
                good.append((a, b))
    parent = {c: c for c in iso0}
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b in good: parent[find(a)] = find(b)
    comps = {}
    for c in iso0: comps.setdefault(find(c), []).append(c)
    collapsed = sum(len(v) - 1 for v in comps.values())
    return len(iso0) - collapsed, collapsed

for day in sorted(OUTROOT.glob("2[0-9]*")):
    if not day.is_dir():
        continue
    dname = day.name
    grp = list((day / "spikeglx_data").glob(f"grouped_recordings.{TOWER}.1/group*_KS4"))
    grp = [g for g in grp if (g / "spike_times.npy").exists()]
    if not grp:
        continue
    REC = re.search(r"group(\d+)_KS4", grp[0].name).group(1)
    cfg = MindSnagConfig(data_root=str(OUTROOT), ks_version=4)
    buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
    lg = logging.getLogger("mind_snag.curation.auto_curate")
    lg.setLevel(logging.INFO); lg.addHandler(h)
    try:
        auto_curate(cfg, dname, [REC], TOWER, 1, grouped=False)
    except Exception as e:
        print(f"{dname}: recurate FAILED {e}"); lg.removeHandler(h); continue
    lg.removeHandler(h)

    diag = {}
    for ln in buf.getvalue().splitlines():
        m = DIAG.search(ln)
        if m:
            isi = None if m.group(4).lower() == "nan" else float(m.group(4))
            diag[int(m.group(1))] = dict(iso=int(m.group(2)),
                                         lr=float(m.group(3)), isi=isi)
    iso_ids = [clu for clu, d in diag.items() if d["iso"] == 1]
    iso = [diag[c] for c in iso_ids]
    purs = [per_unit_purity(d["lr"], d["isi"]) for d in iso]
    n_pristine = sum(1 for d in iso if (d["isi"] or 0) < 0.02 and d["lr"] >= 100)
    n_merged, n_collapsed = merge_correct(grp[0], iso_ids)
    entry = res.get(dname, {})
    entry.update(dict(
        rec=int(REC), n_iso=len(iso), n_iso_merged=n_merged, n_oversplit=n_collapsed,
        n_total_curated=len(diag),
        mean_purity=round(float(np.mean(purs)), 4) if purs else None,
        median_purity=round(float(np.median(purs)), 4) if purs else None,
        total_purity=round(len(iso) * float(np.mean(purs)), 2) if purs else 0.0,
        n_pristine=n_pristine,
        median_isi_vr=round(float(np.median([d["isi"] or 0 for d in iso])), 4) if iso else None,
        median_lr_pass=round(float(np.median([d["lr"] for d in iso])), 1) if iso else None,
    ))
    res[dname] = entry
    print(f"{dname}: N_iso={len(iso):3d} -> merged {n_merged:3d} (-{n_collapsed})  "
          f"mean_purity={entry['mean_purity']}  "
          f"medLRpass={entry['median_lr_pass']}%  pristine={n_pristine}", flush=True)
    json.dump(res, open(RESULTS, "w"), indent=1)

print("\n=== RANKING: merge-corrected good units + purity @ [10,9.5], first 600s richest rec ===")
ok = {d: v for d, v in res.items() if v.get("n_iso") is not None and "mean_purity" in v}
print(f"{'day':9s} {'N_raw':>5s} {'N_good':>6s} {'oversplit':>9s} {'meanP':>6s} "
      f"{'totalP':>7s} {'pristine':>8s} {'medLRpass':>9s}")
for d in sorted(ok, key=lambda d: -(ok[d].get("n_iso_merged") or ok[d]["n_iso"])):
    v = ok[d]
    nm = v.get("n_iso_merged", v["n_iso"]); ov = v.get("n_oversplit", 0)
    print(f"{d:9s} {v['n_iso']:5d} {nm:6d} {ov:9d} {v['mean_purity'] or 0:6.3f} "
          f"{v['total_purity'] or 0:7.1f} {v['n_pristine']:8d} {v.get('median_lr_pass') or 0:8.0f}%")
