"""Dump [10,9.5] UnitIso cluster ids per rec (for the stability fingerprint).

per_rec_yield_th.py saved only counts; the stability assessment needs the actual
isolated cluster ids. SortData already exists in the per_rec_th sorts (compute_
isolation ran), so re-running auto_curate is fast. Writes {group: [iso ids, 0-idx]}.

Usage: per_rec_iso_ids.py <day> <sortroot>
"""
import sys, json, re, io, logging
from pathlib import Path

DAY = sys.argv[1]
ROOT = Path(sys.argv[2])          # e.g. .../per_rec_th
TOWER = "M1_modularV1.1"
OUT = ROOT / f"{DAY}_iso_ids.json"
res = json.load(open(OUT)) if OUT.exists() else {}

from mind_snag.config import MindSnagConfig
from mind_snag.curation.auto_curate import auto_curate

SINGLE = re.compile(r"^group(\d+)_KS4$")
grp = ROOT / DAY / "spikeglx_data" / f"grouped_recordings.{TOWER}.1"
for ksd in sorted(grp.glob("group*_KS4")):
    REC = SINGLE.match(ksd.name).group(1)
    if REC in res:
        continue
    cfg = MindSnagConfig(data_root=str(ROOT), ks_version=4)
    buf = io.StringIO(); h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
    lg = logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
    try:
        auto_curate(cfg, DAY, [REC], TOWER, 1, grouped=False)
    except Exception as e:
        print(f"group{REC}: FAIL {e}"); res[REC] = []; lg.removeHandler(h); continue
    lg.removeHandler(h)
    iso = [int(m.group(1)) - 1 for ln in buf.getvalue().splitlines()
           if (m := re.search(r"Clu\s+(\d+): Iso=1", ln))]
    res[REC] = sorted(iso)
    print(f"group{REC}: {len(iso)} UnitIso ids", flush=True)
    json.dump(res, open(OUT, "w"), indent=1)
print(f"{DAY} -> {OUT}")
