"""Real per-trial success rates from per-rec Events.mat (Troopa NP days).

Events.mat is a single struct with per-trial ARRAY fields (Success 0/1 over ALL
attempted trials, including failures/aborts) — unlike Trials.mat which keeps only
completed trials (=> its 'success' is uniformly 1). Aggregates attempted vs
successful trials per day, broken down by PyTaskType.
"""
import json, re
from collections import defaultdict
from pathlib import Path
import numpy as np
import scipy.io as sio

ROOT = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
res = json.load(open("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/yield_rank/yield_rank_results.json"))
days = [d for d in res if res[d].get("n_iso_merged") is not None]

def arr(x):
    return np.atleast_1d(np.asarray(x).ravel())

def day_success(day):
    evs = sorted((ROOT / day).glob("*/rec*.Events.mat"))
    if not evs:
        return None
    att = 0; suc = 0
    per_task = defaultdict(lambda: [0, 0])   # task -> [attempted, success]
    nrec = 0
    for ev in evs:
        try:
            m = sio.loadmat(ev, squeeze_me=True, struct_as_record=False)
            E = m.get("Events")
            if E is None or not hasattr(E, "Success"):
                continue
            s = arr(E.Success)
            # success coded 1; everything else (0, abort codes) = failure
            ok = (s == 1)
            pt = arr(E.PyTaskType) if hasattr(E, "PyTaskType") else None
            if pt is not None and pt.size == s.size:
                for t, o in zip(pt, ok):
                    per_task[str(t)][0] += 1
                    per_task[str(t)][1] += int(o)
            att += s.size; suc += int(ok.sum()); nrec += 1
        except Exception:
            continue
    if att == 0:
        return None
    return dict(attempted=att, success=suc, rate=suc / att, nrec=nrec,
                per_task={k: dict(att=v[0], suc=v[1], rate=round(v[1]/v[0], 3) if v[0] else None)
                          for k, v in per_task.items()})

rows = []
for d in days:
    si = day_success(d)
    rows.append((d, res[d]["n_iso_merged"], si))
rows.sort(key=lambda x: -x[1])

print(f"{'day':8s} {'Ngood':>5s} {'attempt':>7s} {'success':>7s} {'rate%':>6s} {'recs':>4s}  per-task success")
out = {}
for d, N, si in rows:
    if si:
        tb = ", ".join(f"{k}:{v['suc']}/{v['att']}({v['rate']*100:.0f}%)"
                       for k, v in sorted(si["per_task"].items(), key=lambda x: -x[1]['att']))
        print(f"{d:8s} {N:5d} {si['attempted']:7d} {si['success']:7d} "
              f"{si['rate']*100:6.1f} {si['nrec']:4d}  {tb[:60]}")
        out[d] = si
    else:
        print(f"{d:8s} {N:5d} {'-':>7s} {'-':>7s} {'-':>6s}   (no Events.mat)")
        out[d] = None
json.dump(out, open("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/drift_out/success_rates.json", "w"), indent=1)
print("\nsaved drift_out/success_rates.json")
