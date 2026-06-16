#!/usr/bin/env python
"""Drift-only KS4 pass: run preprocessing + datashift, save ops['dshift'].

Stops before detection/clustering -> cheap. Produces the per-batch vertical
drift trace (Nbatches x (2*nblocks-1)) that KS4 uses for motion correction.
We match the production config (nblocks=5, batch_size=60000, Th_universal=10,
n_chan_bin=385) so the drift estimate is comparable to the saved rec003/rec005
ops.npy from the th/catgt sorts.
"""
import sys, time
from pathlib import Path
import numpy as np

def drift_for(bin_path: Path, out_npz: Path, nblocks=5, batch_size=60000,
              n_chan_bin=385, th_universal=10.0, th_learned=5.0):
    import torch
    from kilosort.run_kilosort import (set_files, initialize_ops,
        compute_preprocessing, compute_drift_correction)
    from kilosort.parameters import DEFAULT_SETTINGS
    from probeinterface import read_spikeglx

    metas = sorted(bin_path.parent.glob("*.ap.meta"))
    pr = read_spikeglx(metas[0])
    pos = np.asarray(pr.contact_positions, dtype="float32")
    dev = np.asarray(pr.device_channel_indices, dtype="int32")
    probe = {"xc": pos[:, 0], "yc": pos[:, 1],
             "kcoords": np.zeros(pos.shape[0], dtype="float32"),
             "chanMap": dev, "n_chan": n_chan_bin}

    settings = dict(DEFAULT_SETTINGS)
    settings["n_chan_bin"] = n_chan_bin
    settings["batch_size"] = batch_size
    settings["nblocks"] = nblocks
    settings["Th_universal"] = th_universal
    settings["Th_learned"] = th_learned
    settings["data_dir"] = str(bin_path.parent)

    results_dir = out_npz.parent / (out_npz.stem + "_ksdrift")
    settings = {**settings}
    filename, data_dir, results_dir, probe = set_files(
        settings, str(bin_path), probe, None, None, str(results_dir), None)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tic = time.time()
    ops = initialize_ops(settings, probe, "int16", True, False, device, False)
    ops = compute_preprocessing(ops, device, tic0=tic)
    np.random.seed(1); torch.cuda.manual_seed_all(1); torch.random.manual_seed(1)
    ops, bfile, st0 = compute_drift_correction(ops, device, tic0=tic)
    bfile.close()

    dshift = np.asarray(ops["dshift"])
    yblk = np.asarray(ops.get("yblk"))
    fs = ops.get("fs", 30000)
    nb = ops.get("Nbatches", dshift.shape[0])
    np.savez(out_npz, dshift=dshift, yblk=yblk, fs=fs, Nbatches=nb,
             batch_size=batch_size, nblocks=nblocks,
             dur_s=nb * batch_size / fs)
    p2p = float(dshift.max() - dshift.min())
    print(f"{bin_path}  dshift{dshift.shape}  dur={nb*batch_size/fs:.0f}s  "
          f"p2p={p2p:.1f}um  elapsed={time.time()-tic:.0f}s", flush=True)

if __name__ == "__main__":
    bin_path = Path(sys.argv[1]); out_npz = Path(sys.argv[2])
    drift_for(bin_path, out_npz)
