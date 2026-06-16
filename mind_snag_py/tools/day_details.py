"""Per-day detail table for the Troopa NP yield ranking.

Combines: merge-corrected good-unit yield + purity (yield_rank_results.json),
total available AP recording duration (sum of all .ap.bin), and behavioural
trial details from the day-level mat/Trials.mat (n_trials, success rate,
PyTaskType breakdown, recs covered).
"""
import json
from collections import Counter
from pathlib import Path
import numpy as np
import scipy.io as sio

ROOT = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
NCH, FS = 385, 30000
res = json.load(open("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/yield_rank/yield_rank_results.json"))
days = [d for d in res if res[d].get("n_iso_merged") is not None]

def total_ap_min(day):
    tot = 0.0; n = 0
    for b in (ROOT / day).glob("**/*.ap.bin"):
        tot += b.stat().st_size / (NCH * 2 * FS); n += 1
    return tot / 60.0, n

def _val(t, f):
    return getattr(t, f) if hasattr(t, f) else None

def trials_info(day):
    f = ROOT / day / "mat" / "Trials.mat"
    if not f.exists():
        return None
    m = sio.loadmat(f, squeeze_me=True, struct_as_record=False)
    T = m.get("Trials", m.get("AllTrials"))
    if T is None:
        return None
    T = np.atleast_1d(T)
    n = len(T)
    succ = sum(1 for t in T if _val(t, "Success") in (1, 1.0, True))
    recs = set(int(_val(t, "Rec")) for t in T if _val(t, "Rec") is not None)
    ptypes = Counter(str(_val(t, "PyTaskType")) for t in T if _val(t, "PyTaskType") is not None)
    tcodes = Counter(int(_val(t, "TaskCode")) for t in T if _val(t, "TaskCode") is not None)
    return dict(n=n, succ=succ, recs=len(recs), ptypes=dict(ptypes), tcodes=dict(tcodes))

rows = []
for d in days:
    apmin, nbin = total_ap_min(d)
    ti = trials_info(d)
    rows.append((d, res[d]["n_iso_merged"], res[d]["mean_purity"], apmin, nbin, ti))
rows.sort(key=lambda x: -x[1])

print(f"{'day':8s} {'Ngood':>5s} {'P':>4s} {'AP_tot':>7s} {'nbin':>4s} "
      f"{'trials':>6s} {'succ%':>5s} {'recs':>4s}  task-type breakdown")
out = {}
for (d, N, P, apmin, nbin, ti) in rows:
    if ti:
        sr = 100.0 * ti["succ"] / ti["n"] if ti["n"] else 0
        tb = ", ".join(f"{k}:{v}" for k, v in sorted(ti["ptypes"].items(), key=lambda x: -x[1]))
        print(f"{d:8s} {N:5d} {P:4.2f} {apmin:6.0f}m {nbin:4d} "
              f"{ti['n']:6d} {sr:5.0f} {ti['recs']:4d}  {tb[:46]}")
        out[d] = dict(N=N, P=P, ap_min=round(apmin, 1), n_bin=nbin, n_trials=ti["n"],
                      success_rate=round(sr, 1), recs_with_trials=ti["recs"],
                      pytasktypes=ti["ptypes"], taskcodes=ti["tcodes"])
    else:
        print(f"{d:8s} {N:5d} {P:4.2f} {apmin:6.0f}m {nbin:4d}   (no Trials.mat)")
        out[d] = dict(N=N, P=P, ap_min=round(apmin, 1), n_bin=nbin, n_trials=None)
json.dump(out, open("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/drift_out/day_details.json", "w"), indent=1)
print("\nsaved drift_out/day_details.json")
