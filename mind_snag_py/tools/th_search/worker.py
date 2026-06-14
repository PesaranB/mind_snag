"""One Th operating point: KS4(raw rec003, do_CAR=True, Th=[u,l]) -> isolation ->
auto_curate -> 3 intent scores. Writes result.json. Cleans heavy outputs.

Intents (from per-unit auto_curate diagnostics; isi_vr=refractory contamination,
lr_pass% = isolation quality across time windows):
  A population : N isolated units (yield)
  B biophysics : mean per-unit purity p=(1-isi_vr/0.2 clip[0,1])*(lr_pass/100)
  C general    : total purity = N * mean_purity
Usage: worker.py <th_u> <th_l> <gpu> <root>
"""
import os, sys, json, logging, io, re
th_u=float(sys.argv[1]); th_l=float(sys.argv[2]); gpu=sys.argv[3]; ROOT=sys.argv[4]
os.environ["CUDA_VISIBLE_DEVICES"]=gpu
from pathlib import Path
import numpy as np
import shutil

STAGE="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/th_search/rawdata"
binf=f"{STAGE}/rec003_g4_t0.imec0.ap.bin"; meta=Path(binf).with_suffix(".meta")
TAG=f"u{th_u:g}_l{th_l:g}"
ptroot=Path(ROOT)/f"pt_{TAG}"
ksdir=ptroot/"251031/spikeglx_data/grouped_recordings.M1_modularV1.1.1/group003_KS4"
ksdir.mkdir(parents=True, exist_ok=True)
resfile=ptroot/"result.json"
if resfile.exists():
    print(f"{TAG}: already done"); sys.exit(0)

# --- KS4 ---
from probeinterface import read_spikeglx
pr=read_spikeglx(meta); pos=np.asarray(pr.contact_positions,"float32"); dev=np.asarray(pr.device_channel_indices,"int32")
probe={"xc":pos[:,0],"yc":pos[:,1],"kcoords":np.zeros(pos.shape[0],"float32"),"chanMap":dev,"n_chan":385}
from kilosort import run_kilosort
from kilosort.parameters import DEFAULT_SETTINGS
s=dict(DEFAULT_SETTINGS)
s.update(n_chan_bin=385, nblocks=5, batch_size=60000, Th_universal=th_u, Th_learned=th_l,
         data_dir=str(Path(binf).parent))
try:
    run_kilosort(settings=s, probe=probe, filename=binf, results_dir=str(ksdir), do_CAR=True)
except Exception as e:
    json.dump({"th_u":th_u,"th_l":th_l,"error":f"ks4:{type(e).__name__}:{str(e)[:200]}"}, open(resfile,"w"))
    print(f"{TAG}: KS4 FAILED {e}"); sys.exit(1)

# --- isolation + curation ---
from mind_snag.config import MindSnagConfig
from mind_snag.curation.compute_isolation import compute_isolation
from mind_snag.curation.auto_curate import auto_curate
cfg=MindSnagConfig(data_root=str(ptroot), ks_version=4)
compute_isolation(cfg,"251031",["003"],"M1_modularV1.1",1,grouped=False)
buf=io.StringIO(); h=logging.StreamHandler(buf); h.setLevel(logging.INFO)
lg=logging.getLogger("mind_snag.curation.auto_curate"); lg.setLevel(logging.INFO); lg.addHandler(h)
auto_curate(cfg,"251031",["003"],"M1_modularV1.1",1,grouped=False)

diag={}
for ln in buf.getvalue().splitlines():
    m=re.search(r"Clu\s+(\d+): Iso=(\d).*LR_pass=([\d.]+)%.*ISI_VR=([\d.nan]+).*Resp=(\d)",ln)
    if m: diag[int(m.group(1))]={"iso":int(m.group(2)),"lr":float(m.group(3)),
        "isi":(float(m.group(4)) if m.group(4)!='nan' else None)}

# --- scores ---
iso=[d for d in diag.values() if d["iso"]==1]
def purity(d):
    isi=d["isi"] if d["isi"] is not None else 0.0
    return max(0.0,min(1.0,1-isi/0.2))*(d["lr"]/100.0)
N=len(iso); pur=[purity(d) for d in iso]
meanp=float(np.mean(pur)) if pur else 0.0
n_total=len(diag)
score_A=N
score_B=meanp
score_C=N*meanp
n_pristine=sum(1 for d in iso if (d["isi"] or 0)<0.02 and d["lr"]>=100)
json.dump({"th_u":th_u,"th_l":th_l,"n_clusters":n_total,"n_iso":N,
           "score_A_yield":score_A,"score_B_meanpurity":round(score_B,4),
           "score_C_totalpurity":round(score_C,2),"n_pristine":n_pristine,
           "median_isi_iso":float(np.median([d["isi"] or 0 for d in iso])) if iso else None,
           "diag":{str(k):v for k,v in diag.items()}}, open(resfile,"w"), indent=1)
print(f"{TAG}: nclu={n_total} N_iso={N} A={score_A} B={score_B:.3f} C={score_C:.1f} pristine={n_pristine}")

# --- cleanup heavy files (keep result.json + log + KSLabel) ---
for f in ksdir.glob("*.npy"):
    if f.name not in ("channel_positions.npy","channel_map.npy"): f.unlink(missing_ok=True)
shutil.rmtree(ptroot/"251031/003", ignore_errors=True)  # SortData h5 files
