import json, logging, io
import numpy as np
from mind_snag.config import MindSnagConfig
from mind_snag.curation.compute_isolation import compute_isolation
from mind_snag.curation.auto_curate import auto_curate

VAL="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/ac_val"
DAY="251031"; REC="003"; TOWER="M1_modularV1.1"; NP=1
cfg = MindSnagConfig(data_root=VAL, ks_version=4)
print("curation thresholds:", cfg.curation.l_ratio_threshold, cfg.curation.isi_violation_rate, cfg.curation.isolated_t_ratio)
print("iso window:", cfg.isolation.window_sec)

# Stage 3: isolation (writes SortData.h5 per cluster)
compute_isolation(cfg, DAY, [REC], TOWER, NP, grouped=False)

# Stage 5: auto-curation — capture the per-clu diagnostic log lines
buf = io.StringIO()
h = logging.StreamHandler(buf); h.setLevel(logging.INFO)
lg = logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
res = auto_curate(cfg, DAY, [REC], TOWER, NP, grouped=False)

# parse "Clu  X: Iso=.. LR_pass=..%  ISI_VR=.. Resp=.."
import re
diag={}
for line in buf.getvalue().splitlines():
    m=re.search(r"Clu\s+(\d+): Iso=(\d).*LR_pass=([\d.]+)%.*ISI_VR=([\d.nan]+).*Resp=(\d)", line)
    if m:
        diag[int(m.group(1))]={"iso":int(m.group(2)),"lr_pass":float(m.group(3)),
                               "isi_vr":(float(m.group(4)) if m.group(4)!='nan' else None),"resp":int(m.group(5))}
out={"result":{str(k):v for k,v in res.items()}, "diag":{str(k):v for k,v in diag.items()},
     "n_iso":int(sum(res.values())), "n_clu":len(res)}
json.dump(out, open("/tmp/py_curate.json","w"), indent=1)
print(f"PY: {out['n_iso']}/{out['n_clu']} clusters isolated (UnitIso=1)")
