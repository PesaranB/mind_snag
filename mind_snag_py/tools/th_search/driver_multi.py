"""Pooled multi-recording Th-search driver.
Usage: driver_multi.py <root> <gpus csv> <jobsfile>
jobsfile lines: rec_label,bin_path,th_u,th_l
"""
import sys, subprocess, time, json
from pathlib import Path
from collections import defaultdict
ROOT=sys.argv[1]; GPUS=sys.argv[2].split(","); JOBS=[l.strip().split(",") for l in open(sys.argv[3]) if l.strip()]
VENV="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/ks4022_venv/bin/python"
W="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/th_search/worker_multi.py"
Path(ROOT).mkdir(parents=True,exist_ok=True); logf=open(Path(ROOT)/"driver.log","a")
def log(m): print(m,flush=True); logf.write(m+"\n"); logf.flush()
def done(rec,u,l): return (Path(ROOT)/f"pt_{rec}_u{float(u):g}_l{float(l):g}"/"result.json").exists()
todo=[j for j in JOBS if not done(j[0],j[2],j[3])]
log(f"[driver] {len(JOBS)} jobs, {len(todo)} to run, GPUs={GPUS}")
running={}; free=list(GPUS); q=list(todo)
while q or running:
    while free and q:
        rec,binp,u,l=q.pop(0); g=free.pop(0)
        lp=Path(ROOT)/f"pt_{rec}_u{float(u):g}_l{float(l):g}_gpu.log"
        p=subprocess.Popen([VENV,W,u,l,g,ROOT,rec,binp],stdout=open(lp,"w"),stderr=subprocess.STDOUT)
        running[g]=(p,(rec,u,l)); log(f"[launch] {rec} Th=[{u},{l}] GPU{g} pid{p.pid}")
    time.sleep(15)
    for g,(p,(rec,u,l)) in list(running.items()):
        if p.poll() is not None:
            log(f"[finish] {rec} [{u},{l}] GPU{g} rc={p.returncode} {'OK' if done(rec,u,l) else 'MISS'}")
            del running[g]; free.append(g)
# per-recording summary + Pareto + intents
byrec=defaultdict(list)
for f in Path(ROOT).glob("pt_*/result.json"):
    d=json.load(open(f))
    if "error" in d: log(f"  ERR {d.get('rec')} {d.get('th_u')},{d.get('th_l')}: {d['error']}"); continue
    d["N"]=d["n_iso"]; d["P"]=d["score_B_meanpurity"]; byrec[d["rec"]].append(d)
def lab(d): return f"[{d['th_u']:g},{d['th_l']:g}]"
for rec in sorted(byrec):
    R=byrec[rec]
    def dom(d): return any((e["N"]>=d["N"] and e["P"]>=d["P"] and (e["N"]>d["N"] or e["P"]>d["P"])) for e in R)
    pareto=sorted([d for d in R if not dom(d)],key=lambda d:-d["N"])
    A=max(R,key=lambda d:(d["N"],d["P"])); B=max(R,key=lambda d:(d["P"],d["N"]))
    Cp=[d for d in R if d["P"]>=0.91]; C=max(Cp,key=lambda d:d["N"]) if Cp else A
    betty=[d for d in R if d['th_u']==10 and d['th_l']==5]; deflt=[d for d in R if d['th_u']==9 and d['th_l']==8]
    log(f"\n=== {rec} ({len(R)} pts) ===")
    log(f"  Pareto: "+" -> ".join(f"{lab(d)}(N={d['N']},P={d['P']:.3f})" for d in sorted(pareto,key=lambda d:-d['N'])))
    log(f"  A yield {lab(A)} N={A['N']} | B purity {lab(B)} P={B['P']:.3f} N={B['N']} | C gen {lab(C)} N={C['N']} P={C['P']:.3f}")
    if betty: log(f"  Betty[10,5] N={betty[0]['N']} P={betty[0]['P']:.3f} dom={dom(betty[0])}")
    if deflt: log(f"  default[9,8] N={deflt[0]['N']} P={deflt[0]['P']:.3f} dom={dom(deflt[0])}")
log("[driver] DONE")
