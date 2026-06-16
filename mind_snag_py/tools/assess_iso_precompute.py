"""Precompute mind_snag UnitIso for each production rec of a day (for the assessment).

Runs the validated compute_isolation + auto_curate on each production single-rec
KS4 sort (Betty's [10,5] output on /bdz) via a scratch symlink layout, and saves
{group_rec: [isolated cluster ids, 0-indexed]} so the drift+stability assessment
can build its depth fingerprint from mind_snag-QC GOOD units (UnitIso), not KSLabel.

Usage: assess_iso_precompute.py <projectdir> <day> <gpu_unused>
"""
import sys, os, json, re, io, logging
from pathlib import Path
import numpy as np

PROJ = sys.argv[1]; DAY = sys.argv[2]
TOWER = "M1_modularV1.1"
SRC = Path("/bdz/pesaranlab") / PROJ / DAY / "spikeglx_data"
SCR = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/assess_iso")  # = data_root
SCR_GRP = SCR / DAY / "spikeglx_data" / f"grouped_recordings.{TOWER}.1"     # ks_output_dir layout
SCR_GRP.mkdir(parents=True, exist_ok=True)
OUTJSON = Path("/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/assess_iso") / f"{DAY}_iso.json"
res = json.load(open(OUTJSON)) if OUTJSON.exists() else {}

from mind_snag.config import MindSnagConfig
from mind_snag.curation.compute_isolation import compute_isolation
from mind_snag.curation.auto_curate import auto_curate

SINGLE = re.compile(r"^group(\d+)_KS4$")
ksdirs = sorted(p for gd in SRC.glob("grouped_recordings.*")
                for p in gd.glob("group*_KS4")
                if SINGLE.match(p.name) and (p / "ops.npy").exists())

for ksd in ksdirs:
    rec = SINGLE.match(ksd.name).group(1)
    REC = rec  # keep production group number as the rec label
    if REC in res:
        print(f"group{REC}: cached ({sum(res[REC]) if isinstance(res[REC],list) else len(res[REC])} iso)"); continue
    link = SCR_GRP / f"group{REC}_KS4"
    if not link.exists():
        link.symlink_to(ksd)
    cfg = MindSnagConfig(data_root=str(SCR), ks_version=4)
    try:
        compute_isolation(cfg, DAY, [REC], TOWER, 1, grouped=False)
        buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
        lg = logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
        auto_curate(cfg, DAY, [REC], TOWER, 1, grouped=False)
        lg.removeHandler(h)
        iso = []
        for ln in buf.getvalue().splitlines():
            m = re.search(r"Clu\s+(\d+): Iso=(\d)", ln)
            if m and m.group(2) == "1":
                iso.append(int(m.group(1)) - 1)   # 1-indexed -> 0-indexed cluster id
        res[REC] = sorted(iso)
        print(f"group{REC}: {len(iso)} UnitIso", flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        res[REC] = []
    json.dump(res, open(OUTJSON, "w"), indent=1)
print(f"\n{DAY} iso precompute done -> {OUTJSON}")
