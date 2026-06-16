"""Per-rec UnitIso at a chosen Th, for every production rec of a day.

For each production single-rec sort (groupNNN), resolve its source gate on /bdz,
sort the first <tmax>s at Th=[th_u,th_l] (nblocks=5), then compute_isolation +
auto_curate -> UnitIso count. Lets us compare the per-rec good-unit distribution
across thresholds (e.g. production [10,5] vs general-good [10,9.5]). Resumable.

Usage: per_rec_yield_th.py <day> <gpu> <th_u> <th_l> <outroot> [tmax=600]
"""
import sys, os, json, re, io, logging
from pathlib import Path
import numpy as np

DAY, GPU = sys.argv[1], sys.argv[2]
THU, THL = float(sys.argv[3]), float(sys.argv[4])
OUTROOT = Path(sys.argv[5]); TMAX = float(sys.argv[6]) if len(sys.argv) > 6 else 600.0
os.environ["CUDA_VISIBLE_DEVICES"] = GPU
TOWER = "M1_modularV1.1"
BDZ = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
SRC = BDZ / DAY / "spikeglx_data"
TAG = f"u{THU:g}_l{THL:g}"
RES = OUTROOT / f"{DAY}_{TAG}_perrec.json"
res = json.load(open(RES)) if RES.exists() else {}
SINGLE = re.compile(r"^group(\d+)_KS4$")

def gate_bin(ops_filename):
    m = re.search(r"/(rec\w*\d+_g\d+)/", ops_filename)
    if not m:
        return None
    cands = list((SRC / m.group(1)).glob("**/*.ap.bin"))
    return cands[0] if cands else None

prod = sorted(p for gd in SRC.glob("grouped_recordings.*")
              for p in gd.glob("group*_KS4")
              if SINGLE.match(p.name) and (p / "ops.npy").exists())

for ksd in prod:
    REC = SINGLE.match(ksd.name).group(1)
    if REC in res and res[REC].get("n_iso") is not None:
        print(f"group{REC}: cached {res[REC]['n_iso']}"); continue
    o = np.load(ksd / "ops.npy", allow_pickle=True).item()
    binf = gate_bin(o.get("filename", ""))
    if binf is None:
        print(f"group{REC}: NO BIN"); res[REC] = dict(error="no_bin"); continue
    meta = binf.with_suffix(".meta")
    ks = OUTROOT / DAY / "spikeglx_data" / f"grouped_recordings.{TOWER}.1" / f"group{REC}_KS4"
    ks.mkdir(parents=True, exist_ok=True)
    print(f"\n=== group{REC}  {binf.parent.name}  Th[{THU},{THL}] tmax={TMAX:.0f}s ===", flush=True)
    try:
        if not (ks / "spike_times.npy").exists():
            from probeinterface import read_spikeglx
            pr = read_spikeglx(meta)
            pos = np.asarray(pr.contact_positions, "float32"); dev = np.asarray(pr.device_channel_indices, "int32")
            probe = {"xc": pos[:, 0], "yc": pos[:, 1], "kcoords": np.zeros(pos.shape[0], "float32"),
                     "chanMap": dev, "n_chan": 385}
            from kilosort import run_kilosort
            from kilosort.parameters import DEFAULT_SETTINGS
            s = dict(DEFAULT_SETTINGS)
            s.update(n_chan_bin=385, nblocks=5, batch_size=60000, Th_universal=THU, Th_learned=THL,
                     tmin=0.0, tmax=TMAX, data_dir=str(binf.parent))
            run_kilosort(settings=s, probe=probe, filename=str(binf), results_dir=str(ks), do_CAR=True)
        nclu = int(np.unique(np.load(ks / "spike_clusters.npy")).size)
        from mind_snag.config import MindSnagConfig
        from mind_snag.curation.compute_isolation import compute_isolation
        from mind_snag.curation.auto_curate import auto_curate
        cfg = MindSnagConfig(data_root=str(OUTROOT), ks_version=4)
        compute_isolation(cfg, DAY, [REC], TOWER, 1, grouped=False)
        buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
        lg = logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
        auto_curate(cfg, DAY, [REC], TOWER, 1, grouped=False); lg.removeHandler(h)
        iso = sum(1 for ln in buf.getvalue().splitlines() if re.search(r"Clu\s+\d+: Iso=1", ln))
        tot = sum(1 for ln in buf.getvalue().splitlines() if re.search(r"Clu\s+\d+: Iso=", ln))
        res[REC] = dict(n_iso=iso, n_curated=tot, nclu=nclu, gate=binf.parent.name)
        print(f"  group{REC}: UnitIso {iso}/{tot} (nclu {nclu})", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc(); res[REC] = dict(error=str(e))
    json.dump(res, open(RES, "w"), indent=1)
print(f"\n{DAY} {TAG} done -> {RES}", flush=True)
