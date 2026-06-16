"""Per-gate drift-only pass for whole-day drift dynamics (no giant concat).

For each substantial gate (>MIN_S) of a day, in temporal order, run KS4
preprocessing + datashift (NO clustering) reading the gate directly from /bdz.
Save: within-gate drift trace (dshift, 2s), yblk, fileCreateTime, duration, and
a spike-depth FINGERPRINT (histogram of detected-spike depths from st0) used to
stitch consecutive gates into one reference frame in the stitch step.

Usage: pergate_drift.py <day> <gpu> <outdir> [min_gate_s=90]
"""
import sys, time, json, re
from pathlib import Path
import numpy as np

DAY = sys.argv[1]; GPU = sys.argv[2]; OUT = Path(sys.argv[3])
MIN_S = float(sys.argv[4]) if len(sys.argv) > 4 else 90.0
import os; os.environ["CUDA_VISIBLE_DEVICES"] = GPU
ROOT = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
NCH, FS = 385, 30000
OUT.mkdir(parents=True, exist_ok=True)

def gate_time(meta):
    for ln in meta.read_text().splitlines():
        if ln.startswith("fileCreateTime"):
            return ln.split("=", 1)[1].strip()
    return None

# enumerate substantial gates in temporal order
gates = []
for b in (ROOT / DAY).glob("**/*.ap.bin"):
    dur = b.stat().st_size / (NCH * 2 * FS)
    if dur < MIN_S:
        continue
    meta = b.with_suffix(".meta")
    gates.append((gate_time(meta), dur, b))
gates.sort()
print(f"{DAY}: {len(gates)} substantial gates (>{MIN_S:.0f}s), "
      f"span {gates[0][0]} -> {gates[-1][0]}", flush=True)

import torch
from kilosort.run_kilosort import (set_files, initialize_ops,
    compute_preprocessing, compute_drift_correction)
from kilosort.parameters import DEFAULT_SETTINGS
from probeinterface import read_spikeglx

manifest = []
for gi, (ct, dur, binf) in enumerate(gates):
    npz = OUT / f"{DAY}_g{gi:02d}.npz"
    if npz.exists():
        d = np.load(npz, allow_pickle=True)
        manifest.append(dict(gate=gi, ct=str(d["ct"]), dur=float(d["dur"]), name=binf.parent.name))
        print(f"  g{gi:02d} cached", flush=True); continue
    metas = sorted(binf.parent.glob("*.ap.meta"))
    pr = read_spikeglx(metas[0])
    pos = np.asarray(pr.contact_positions, "float32")
    dev = np.asarray(pr.device_channel_indices, "int32")
    probe = {"xc": pos[:, 0], "yc": pos[:, 1],
             "kcoords": np.zeros(pos.shape[0], "float32"), "chanMap": dev, "n_chan": NCH}
    s = dict(DEFAULT_SETTINGS)
    s.update(n_chan_bin=NCH, nblocks=5, batch_size=60000,
             Th_universal=10.0, Th_learned=9.5, data_dir=str(binf.parent))
    rdir = OUT / f"{DAY}_g{gi:02d}_ks"
    fn, dd, rdir, probe = set_files(s, str(binf), probe, None, None, str(rdir), None)
    dev_t = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tic = time.time()
    ops = initialize_ops(s, probe, "int16", True, False, dev_t, False)
    ops = compute_preprocessing(ops, dev_t, tic0=tic)
    np.random.seed(1); torch.cuda.manual_seed_all(1); torch.random.manual_seed(1)
    ops, bfile, st0 = compute_drift_correction(ops, dev_t, tic0=tic)
    bfile.close()
    dshift = np.asarray(ops["dshift"]); yblk = np.asarray(ops.get("yblk"))
    # st0: detected spikes used for drift; col 0 = time(samples?), col 1 = depth (um along probe)
    st0 = np.asarray(st0)
    depth = st0[:, 1] if st0.ndim == 2 and st0.shape[1] >= 2 else np.array([])
    # depth fingerprint over the probe (10 um bins)
    dmin, dmax = float(pos[:, 1].min()), float(pos[:, 1].max())
    edges = np.arange(dmin, dmax + 10, 10)
    hist = np.histogram(depth, edges)[0].astype(float) if depth.size else np.zeros(len(edges) - 1)
    np.savez(npz, dshift=dshift, yblk=yblk, fp_hist=hist, fp_edges=edges,
             ct=ct, dur=dur, name=binf.parent.name, fs=FS, batch=60000,
             n_spk=int(depth.size))
    manifest.append(dict(gate=gi, ct=ct, dur=dur, name=binf.parent.name))
    print(f"  g{gi:02d} {ct} {binf.parent.name} dur={dur:.0f}s "
          f"dshift{dshift.shape} nspk={depth.size} p2p={dshift.max()-dshift.min():.0f}um "
          f"({time.time()-tic:.0f}s)", flush=True)

json.dump(manifest, open(OUT / f"{DAY}_manifest.json", "w"), indent=1)
print(f"\n{DAY} done: {len(manifest)} gates -> {OUT}", flush=True)
