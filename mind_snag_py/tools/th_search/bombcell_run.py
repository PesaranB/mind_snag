import sys, json, numpy as np
import bombcell as bc
from collections import Counter
ksdir=sys.argv[1]; save=sys.argv[2]; tag=sys.argv[3]
STAGE="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/th_search/rawdata"
binf=f"{STAGE}/rec003_g4_t0.imec0.ap.bin"; meta=f"{STAGE}/rec003_g4_t0.imec0.ap.meta"
import os; os.makedirs(save, exist_ok=True)
p=bc.get_default_parameters(ksdir, raw_file=binf, meta_file=meta, kilosort_version=4, gain_to_uV=2.34375)
p['ephys_sample_rate']=30000; p['nChannels']=385
p['savePlots']=False; p['plotsSaveDir']=save
out=bc.run_bombcell(ksdir, save, p, save_figures=False, return_figures=False)
print(f"[{tag}] run_bombcell returned tuple of len {len(out) if isinstance(out,tuple) else 'NA'}")
# find the unit_type_string array among outputs
uts=None; ut=None
for o in (out if isinstance(out,tuple) else [out]):
    if isinstance(o,np.ndarray) and o.dtype.kind in ('U','O') and o.size>1: uts=o
    if isinstance(o,np.ndarray) and o.dtype.kind in ('i','f') and o.size>1 and ut is None: ut=o
if uts is not None:
    c=Counter([str(x) for x in uts])
    print(f"[{tag}] bombcell unit_type_string counts: {dict(c)}")
    json.dump({str(i):str(x) for i,x in enumerate(uts)}, open(f"{save}/bc_unittype_{tag}.json","w"))
else:
    print(f"[{tag}] types in return:", [type(o).__name__ for o in (out if isinstance(out,tuple) else [out])])
