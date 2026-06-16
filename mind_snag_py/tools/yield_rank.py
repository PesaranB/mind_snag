"""Day-level good-unit (UnitIso) yield ranking at the GENERAL GOOD setting [10, 9.5].

Per day: sort the richest reliable rec (most clusters in Betty's [10,5] sort,
rms<=10) over a FIXED 600 s window at Th_universal=10/Th_learned=9.5/nblocks=5,
then mind_snag compute_isolation + auto_curate -> UnitIso count. Fixed window
removes the recording-duration confound so days are comparable. Resumable.

Usage: yield_rank.py <gpu> <outroot> [tmax_s]
"""
import os, sys, json, logging, io, re
from pathlib import Path

GPU = sys.argv[1]; OUTROOT = Path(sys.argv[2])
TMAX = float(sys.argv[3]) if len(sys.argv) > 3 else 600.0
THU, THL = 10.0, 9.5
TOWER = "M1_modularV1.1"
os.environ["CUDA_VISIBLE_DEVICES"] = GPU
BDZ = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")

import numpy as np
plan = json.load(open("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/drift_out/yield_plan.json"))
OUTROOT.mkdir(parents=True, exist_ok=True)
RESULTS = OUTROOT / "yield_rank_results.json"
res = json.load(open(RESULTS)) if RESULTS.exists() else {}

def bdz_bin(day, src):
    """Resolve the /bdz raw .ap.bin from the recorded source path's gate dir."""
    m = re.search(r"/(rec\d+_g\d+)/", src) or re.search(r"(rec\d+_g\d+)_t0", src)
    gate = m.group(1)
    cands = list((BDZ / day / "spikeglx_data" / gate).glob("**/*.ap.bin"))
    if not cands:
        cands = list((BDZ / day / "spikeglx_data").glob(f"{gate}*/**/*.ap.bin"))
    return cands[0] if cands else None

for day in sorted(plan):
    if day in res:
        print(f"{day}: cached -> {res[day]}", flush=True); continue
    p = plan[day]; rec = p["rec"]; REC = f"{rec:03d}"
    binf = bdz_bin(day, p["src"])
    if binf is None:
        print(f"{day}: NO BIN for rec{REC}", flush=True)
        res[day] = dict(error="no_bin"); json.dump(res, open(RESULTS, "w"), indent=1); continue
    meta = binf.with_suffix(".meta")
    ks = OUTROOT / day / "spikeglx_data" / f"grouped_recordings.{TOWER}.1" / f"group{REC}_KS4"
    ks.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {day} rec{REC}  {binf.name}  tmax={TMAX:.0f}s ===", flush=True)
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
        # n KS clusters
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
        res[day] = dict(rec=rec, bin=binf.name, tmax=TMAX, nclu_sorted=nclu_sorted,
                        n_iso=iso, n_total_curated=total,
                        iso_frac=round(iso / total, 3) if total else None)
        print(f"  {day}: UnitIso {iso}/{total}  (KS clusters {nclu_sorted})", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        res[day] = dict(error=str(e))
    json.dump(res, open(RESULTS, "w"), indent=1)

print("\n=== RANKING (UnitIso @ [10,9.5], first 600s of richest rec) ===", flush=True)
ok = {d: v for d, v in res.items() if "n_iso" in v}
for d in sorted(ok, key=lambda d: -ok[d]["n_iso"]):
    v = ok[d]
    print(f"  {d}: {v['n_iso']:3d} good  ({v['iso_frac']:.2f} of {v['n_total_curated']} curated, "
          f"{v['nclu_sorted']} KS clu)", flush=True)
