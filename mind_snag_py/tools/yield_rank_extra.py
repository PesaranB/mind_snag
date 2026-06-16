"""Sort+curate the 4 NP days lacking production sorts, into the yield_rank tree.

Same protocol as yield_rank.py (first 600s at Th[10,9.5], nblocks=5), but takes
fully-resolved /bdz bin paths from yield_plan_extra.json (these days have no prior
sort, so 'richest rec' = longest rec; 250422's bins are outside spikeglx_data so
path reconstruction can't be assumed). REC label parsed from the gate dir name.
purity_recompute.py then folds these into the merged-corrected ranking.

Usage: yield_rank_extra.py <gpu> <outroot> [tmax_s]
"""
import os, sys, json, logging, io, re
from pathlib import Path

GPU = sys.argv[1]; OUTROOT = Path(sys.argv[2])
TMAX = float(sys.argv[3]) if len(sys.argv) > 3 else 600.0
THU, THL = 10.0, 9.5
TOWER = "M1_modularV1.1"
os.environ["CUDA_VISIBLE_DEVICES"] = GPU
import numpy as np

plan = json.load(open("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/drift_out/yield_plan_extra.json"))
RESULTS = OUTROOT / "yield_rank_results.json"
res = json.load(open(RESULTS)) if RESULTS.exists() else {}

for day in sorted(plan):
    if day in res and res[day].get("n_iso") is not None:
        print(f"{day}: cached"); continue
    binf = Path(plan[day]["src"])
    m = re.search(r"rec0*(\d+)_g\d+", binf.name) or re.search(r"rec0*(\d+)_g\d+", str(binf))
    REC = f"{int(m.group(1)):03d}"
    meta = binf.with_suffix(".meta")
    ks = OUTROOT / day / "spikeglx_data" / f"grouped_recordings.{TOWER}.1" / f"group{REC}_KS4"
    ks.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {day} rec{REC}  {binf.name}  dur={plan[day]['dur']:.0f}s  tmax={TMAX:.0f}s ===", flush=True)
    try:
        if not (ks / "spike_times.npy").exists():
            from probeinterface import read_spikeglx
            pr = read_spikeglx(meta)
            pos = np.asarray(pr.contact_positions, "float32")
            dev = np.asarray(pr.device_channel_indices, "int32")
            probe = {"xc": pos[:, 0], "yc": pos[:, 1],
                     "kcoords": np.zeros(pos.shape[0], "float32"),
                     "chanMap": dev, "n_chan": 385}
            from kilosort import run_kilosort
            from kilosort.parameters import DEFAULT_SETTINGS
            s = dict(DEFAULT_SETTINGS)
            s.update(n_chan_bin=385, nblocks=5, batch_size=60000,
                     Th_universal=THU, Th_learned=THL, tmin=0.0, tmax=TMAX,
                     data_dir=str(binf.parent))
            run_kilosort(settings=s, probe=probe, filename=str(binf),
                         results_dir=str(ks), do_CAR=True)
            print("  KS4 done", flush=True)
        nclu_sorted = int(np.unique(np.load(ks / "spike_clusters.npy")).size)
        from mind_snag.config import MindSnagConfig
        from mind_snag.curation.compute_isolation import compute_isolation
        from mind_snag.curation.auto_curate import auto_curate
        cfg = MindSnagConfig(data_root=str(OUTROOT), ks_version=4)
        compute_isolation(cfg, day, [REC], TOWER, 1, grouped=False)
        buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
        lg = logging.getLogger("mind_snag.curation.auto_curate")
        lg.setLevel(logging.INFO); lg.addHandler(h)
        auto_curate(cfg, day, [REC], TOWER, 1, grouped=False)
        lg.removeHandler(h)
        diag = {}
        for ln in buf.getvalue().splitlines():
            mm = re.search(r"Clu\s+(\d+): Iso=(\d)", ln)
            if mm: diag[mm.group(1)] = int(mm.group(2))
        iso = sum(diag.values()); total = len(diag)
        res[day] = dict(rec=int(REC), bin=binf.name, tmax=TMAX, dur=plan[day]["dur"],
                        nclu_sorted=nclu_sorted, n_iso=iso, n_total_curated=total,
                        no_prior_sort=True)
        print(f"  {day}: UnitIso {iso}/{total}  (KS clusters {nclu_sorted})", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        res[day] = dict(error=str(e), no_prior_sort=True)
    json.dump(res, open(RESULTS, "w"), indent=1)
print("\nextra days done.", flush=True)
