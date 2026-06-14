"""Do KS4's (data-derived) universal templates represent NHP good-unit waveforms?
Compares learned good-unit peak-channel waveforms to wPCA/wTEMP (the universal basis).
"""
import json
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

ROOT="/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa"; FS=30000.0
def P(v): return Path(f"{ROOT}/{v}/251031/spikeglx_data/grouped_recordings.M1_modularV1.1.1/group003_KS4")

def analyze(tag, val, jpath):
    d=P(val); ops=np.load(d/"ops.npy",allow_pickle=True).item()
    wPCA=np.asarray(ops["wPCA"]); wTEMP=np.asarray(ops["wTEMP"])   # [n_pcs,61],[6,61]
    T=np.load(d/"templates.npy")                                    # [nClu,nt,nCh]
    res=json.load(open(jpath)); res=res.get("result",res)
    iso=sorted(int(k)-1 for k,v in res.items() if v==1)
    # peak-channel waveform per good unit
    W=[]
    for c in iso:
        if c>=T.shape[0]: continue
        tw=T[c]                       # [nt,nCh]
        pk=(tw.max(0)-tw.min(0)).argmax()
        w=tw[:,pk].astype(float)
        if np.ptp(w)>0: W.append(w)
    W=np.array(W)
    Wn=(W-W.mean(1,keepdims=True))    # mean-subtract
    # orthonormalize wPCA rows (defensive) then reconstruction R^2
    B,_=np.linalg.qr(wPCA.T)          # [61,n_pcs] orthonormal cols
    coef=Wn@B; recon=coef@B.T
    ss_res=((Wn-recon)**2).sum(1); ss_tot=(Wn**2).sum(1)
    r2=1-ss_res/ss_tot
    # max correlation of each learned waveform with any single universal template
    def corr(a,b): a=a-a.mean(); b=b-b.mean(); return (a@b)/(np.linalg.norm(a)*np.linalg.norm(b)+1e-12)
    maxcorr=np.array([max(abs(corr(w, wTEMP[k])) for k in range(wTEMP.shape[0])) for w in W])
    # trough-to-peak width (ms): learned units vs universal templates
    def t2p(w):
        tr=w.argmin(); pk=tr+w[tr:].argmax() if tr<len(w)-1 else tr
        return (pk-tr)/FS*1000
    t2p_learned=np.array([t2p(w) for w in W])
    t2p_univ=np.array([t2p(wTEMP[k]) for k in range(wTEMP.shape[0])])
    print(f"\n=== {tag} ({len(W)} good units; n_pcs={wPCA.shape[0]}) ===")
    print(f"  wPCA reconstruction R^2: median={np.median(r2):.3f}  10th pct={np.percentile(r2,10):.3f}  min={r2.min():.3f}")
    print(f"  frac good units with R^2>0.90: {(r2>0.90).mean():.2f}   >0.95: {(r2>0.95).mean():.2f}")
    print(f"  max single-universal-template corr: median={np.median(maxcorr):.3f}  10th={np.percentile(maxcorr,10):.3f}")
    print(f"  trough->peak width (ms): learned median={np.median(t2p_learned):.2f} [{t2p_learned.min():.2f},{t2p_learned.max():.2f}]"
          f" | universal wTEMP=[{t2p_univ.min():.2f},{t2p_univ.max():.2f}]")
    return dict(tag=tag,W=W,Wn=Wn,recon=recon,r2=r2,maxcorr=maxcorr,wTEMP=wTEMP,wPCA=wPCA,
                t2p_learned=t2p_learned,t2p_univ=t2p_univ)

A=analyze("default Th9/8","ac_val","/tmp/py_curate.json")
B=analyze("strict Th10/5","ac_val_strictTh_sameprobe","/tmp/curate_strictTh_sameprobe.json")

# figure (default sort)
fig,ax=plt.subplots(2,3,figsize=(16,8))
t=np.arange(61)/FS*1000
for k in range(A["wTEMP"].shape[0]): ax[0,0].plot(t,A["wTEMP"][k]/np.ptp(A["wTEMP"][k]),lw=2)
ax[0,0].set(title="universal templates wTEMP (data-derived)",xlabel="ms",ylabel="norm")
# sample learned good-unit waveforms
for w in A["W"][:30]: ax[0,1].plot(t,(w-w.mean())/np.ptp(w),color="gray",alpha=0.4)
ax[0,1].set(title=f"learned good-unit waveforms (n={len(A['W'])})",xlabel="ms")
# worst-reconstructed unit (most 'off-basis')
wi=A["r2"].argmin()
ax[0,2].plot(t,A["Wn"][wi],"k",lw=2,label="learned")
ax[0,2].plot(t,A["recon"][wi],"r--",lw=2,label=f"wPCA recon R²={A['r2'][wi]:.2f}")
ax[0,2].legend(); ax[0,2].set(title="worst-reconstructed good unit",xlabel="ms")
ax[1,0].hist(A["r2"],bins=np.linspace(0.5,1,26),color="steelblue",edgecolor="k")
ax[1,0].axvline(0.95,color="r",ls="--"); ax[1,0].set(title="wPCA reconstruction R² (default)",xlabel="R²",ylabel="units")
ax[1,1].hist(A["maxcorr"],bins=np.linspace(0,1,26),color="seagreen",edgecolor="k")
ax[1,1].set(title="max corr w/ a single universal template",xlabel="|corr|",ylabel="units")
ax[1,2].hist(A["t2p_learned"],bins=20,color="slategray",edgecolor="k",label="learned good units")
for x in A["t2p_univ"]: ax[1,2].axvline(x,color="orange",lw=1.5)
ax[1,2].set(title="trough→peak width: learned vs universal(orange)",xlabel="ms"); ax[1,2].legend()
plt.tight_layout()
import os; os.makedirs("/cdz/pesaranlab/agents/tmp/plots",exist_ok=True)
out="/cdz/pesaranlab/agents/tmp/plots/universal_template_adequacy.png"
plt.savefig(out,dpi=130); print(f"\nsaved {out}")
