"""Pooled Th-search driver: runs worker.py over a grid of (Th_universal,Th_learned)
points across a GPU pool, max len(pool) concurrent. Restartable (skips done points).
Usage: driver.py <root> <gpus csv> <points: 'u,l;u,l;...'>
"""
import sys, subprocess, time, json
from pathlib import Path
ROOT=sys.argv[1]; GPUS=sys.argv[2].split(","); PTS=[tuple(map(float,p.split(","))) for p in sys.argv[3].split(";") if p]
VENV="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/ks4022_venv/bin/python"
WORKER="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/th_search/worker.py"
Path(ROOT).mkdir(parents=True, exist_ok=True)

def done(u,l):
    return (Path(ROOT)/f"pt_u{u:g}_l{l:g}"/"result.json").exists()

todo=[p for p in PTS if not done(*p)]
print(f"[driver] {len(PTS)} points, {len(todo)} to run, GPUs={GPUS}", flush=True)
running={}  # gpu -> (proc, point)
free=list(GPUS); queue=list(todo)
logf=open(Path(ROOT)/"driver.log","a")
def log(m):
    print(m, flush=True); logf.write(m+"\n"); logf.flush()

while queue or running:
    # launch
    while free and queue:
        u,l=queue.pop(0); g=free.pop(0)
        lp=Path(ROOT)/f"pt_u{u:g}_l{l:g}_gpu.log"
        p=subprocess.Popen([VENV,WORKER,str(u),str(l),g,ROOT],
                           stdout=open(lp,"w"),stderr=subprocess.STDOUT)
        running[g]=(p,(u,l)); log(f"[launch] u={u:g} l={l:g} on GPU{g} (pid {p.pid})")
    # poll
    time.sleep(15)
    for g,(p,(u,l)) in list(running.items()):
        if p.poll() is not None:
            ok=done(u,l); log(f"[finish] u={u:g} l={l:g} GPU{g} rc={p.returncode} result={'OK' if ok else 'MISSING'}")
            del running[g]; free.append(g)
# summary
rows=[]
for p in sorted(Path(ROOT).glob("pt_*/result.json")):
    d=json.load(open(p))
    if "error" in d: log(f"  ERR {d.get('th_u')},{d.get('th_l')}: {d['error']}"); continue
    rows.append(d)
rows.sort(key=lambda d:(d["th_u"],d["th_l"]))
log("\n=== SUMMARY (th_u, th_l | nclu N_iso | A_yield B_purity C_total pristine medISI) ===")
for d in rows:
    log(f"  {d['th_u']:g},{d['th_l']:g} | {d['n_clusters']:3d} {d['n_iso']:3d} | "
        f"A={d['score_A_yield']:3d} B={d['score_B_meanpurity']:.3f} C={d['score_C_totalpurity']:6.1f} "
        f"prist={d['n_pristine']:3d} medISI={d['median_isi_iso']}")
# best per intent
if rows:
    bA=max(rows,key=lambda d:d["score_A_yield"]); bB=max(rows,key=lambda d:d["score_B_meanpurity"]); bC=max(rows,key=lambda d:d["score_C_totalpurity"])
    log(f"\nBEST A (yield):    Th=[{bA['th_u']:g},{bA['th_l']:g}] N_iso={bA['n_iso']}")
    log(f"BEST B (purity):   Th=[{bB['th_u']:g},{bB['th_l']:g}] meanP={bB['score_B_meanpurity']:.3f} N={bB['n_iso']}")
    log(f"BEST C (balanced): Th=[{bC['th_u']:g},{bC['th_l']:g}] totalP={bC['score_C_totalpurity']:.1f} N={bC['n_iso']}")
log("[driver] DONE")
