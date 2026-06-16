"""Whole-day CONCAT sort (no-copy virtual concatenation) -> per-unit tracking.

Memmaps the day's productive gates and presents them to KS4 as a single array
(file_object) — no 233GB physical concat. KS4 drift-corrects ACROSS the whole day,
so clusters are tracked in one reference frame by construction. After sorting we
curate (mind_snag UnitIso) and map each spike back to its gate/wall-clock to build
a unit presence/survival matrix.

Gate set = the gates that have production single-rec sorts (the productive window),
in temporal order. Th=[10,9.5], nblocks=5.

Usage: concat_sort.py <day> <gpu> <outdir>
"""
import sys, os, json, re, time
from pathlib import Path
import numpy as np

DAY, GPU, OUT = sys.argv[1], sys.argv[2], Path(sys.argv[3])
os.environ["CUDA_VISIBLE_DEVICES"] = GPU
THU, THL = 10.0, 9.5
NCH = 385
BDZ = Path("/bdz/pesaranlab/Troopa_Thalamus_Ephys_Behave1")
SRC = BDZ / DAY / "spikeglx_data"
OUT.mkdir(parents=True, exist_ok=True)
SINGLE = re.compile(r"^group(\d+)_KS4$")


def gate_of(ops_filename):
    m = re.search(r"/(rec\w*\d+_g\d+)/", ops_filename)
    return m.group(1) if m else None


def gate_time(gate):
    metas = list((SRC / gate).glob("**/*.ap.meta"))
    if not metas:
        return None
    for ln in metas[0].read_text().splitlines():
        if ln.startswith("fileCreateTime"):
            return ln.split("=", 1)[1].strip()
    return None


# --- enumerate productive gates (those with single-rec production sorts), temporal order ---
gates = []
for ksd in SRC.glob("grouped_recordings.*/group*_KS4"):
    if not SINGLE.match(ksd.name) or not (ksd / "ops.npy").exists():
        continue
    o = np.load(ksd / "ops.npy", allow_pickle=True).item()
    g = gate_of(o.get("filename", ""))
    if g is None:
        continue
    bins = list((SRC / g).glob("**/*.ap.bin"))
    if not bins:
        continue
    gates.append((gate_time(g), g, bins[0]))
gates = [x for x in gates if x[0]]
gates.sort()
print(f"{DAY}: concatenating {len(gates)} gates {gates[0][0]} -> {gates[-1][0]}", flush=True)


class VirtualConcat:
    """Array-like view over gate memmaps: shape (sum_samples, n_chan), int16."""
    def __init__(self, bins, n_chan):
        self.maps, self.lens = [], []
        for b in bins:
            mm = np.memmap(b, dtype="int16", mode="r")
            n = mm.shape[0] // n_chan
            self.maps.append(mm.reshape(n, n_chan)); self.lens.append(n)
        self.offsets = [int(x) for x in np.concatenate([[0], np.cumsum(self.lens)])]
        self.shape = (int(self.offsets[-1]), n_chan)
        self.dtype = np.dtype("int16"); self.n_chan = n_chan

    def __len__(self):
        return self.shape[0]

    def __getitem__(self, key):
        rows, cols = (key if isinstance(key, tuple) else (key, slice(None)))
        if isinstance(rows, slice):
            N = self.shape[0]
            a = 0 if rows.start is None else int(rows.start)
            b = N if rows.stop is None else int(rows.stop)
            if a < 0: a += N
            if b < 0: b += N
            a = max(0, min(N, a)); b = max(0, min(N, b))
            out = np.empty((max(0, b - a), self.n_chan), dtype="int16")
            pos = a
            while pos < b:
                gi = int(np.searchsorted(self.offsets, pos, "right") - 1)
                gs = int(self.offsets[gi]); la = int(pos - gs)
                lb = int(min(self.lens[gi], b - gs))
                out[pos - a: pos - a + (lb - la)] = self.maps[gi][la:lb]
                pos += (lb - la)
            return out[:, cols]
        r = int(rows);
        if r < 0: r += self.shape[0]
        gi = int(np.searchsorted(self.offsets, r, "right") - 1)
        return self.maps[gi][r - int(self.offsets[gi]), cols]


vc = VirtualConcat([b for _, _, b in gates], NCH)
dur_min = vc.shape[0] / 30000 / 60
print(f"  virtual concat: {vc.shape[0]} samples = {dur_min:.0f} min, shape {vc.shape}", flush=True)
# self-test the virtual reads vs the underlying memmaps at a boundary
b0 = gates[0][2]
mm0 = np.memmap(b0, dtype="int16", mode="r").reshape(-1, NCH)
assert np.array_equal(vc[5:9, :], mm0[5:9, :]), "vc head mismatch"
assert np.array_equal(vc[vc.offsets[1]-2: vc.offsets[1]+2, :3],
                      np.vstack([mm0[-2:, :3],
                                 np.memmap(gates[1][2], dtype="int16", mode="r").reshape(-1, NCH)[:2, :3]])), "vc boundary mismatch"
print("  virtual-read self-test PASSED", flush=True)

# save concat metadata (gate boundaries + times) for spike->wall-clock mapping
json.dump(dict(day=DAY, n_chan=NCH, fs=30000,
               gates=[{"gate": g, "ct": t, "bin": str(b),
                       "samp_start": int(vc.offsets[i]), "samp_end": int(vc.offsets[i+1])}
                      for i, (t, g, b) in enumerate(gates)]),
          open(OUT / f"{DAY}_concat_meta.json", "w"), indent=1)

# --- KS4 sort over the virtual concat ---
from probeinterface import read_spikeglx
metas = sorted(gates[0][2].parent.glob("*.ap.meta"))
pr = read_spikeglx(metas[0])
pos = np.asarray(pr.contact_positions, "float32"); dev = np.asarray(pr.device_channel_indices, "int32")
probe = {"xc": pos[:, 0], "yc": pos[:, 1], "kcoords": np.zeros(pos.shape[0], "float32"),
         "chanMap": dev, "n_chan": NCH}
from kilosort import run_kilosort
from kilosort.parameters import DEFAULT_SETTINGS
s = dict(DEFAULT_SETTINGS)
s.update(n_chan_bin=NCH, nblocks=5, batch_size=60000, Th_universal=THU, Th_learned=THL)
ksdir = OUT / f"{DAY}_concat_KS4"
print(f"  starting KS4 [10,9.5] over {dur_min:.0f} min concat...", flush=True)
tic = time.time()
run_kilosort(settings=s, probe=probe, filename=str(gates[0][2]), file_object=vc,
             data_dtype="int16", results_dir=str(ksdir), do_CAR=True,
             save_extra_vars=True)
print(f"  KS4 DONE in {(time.time()-tic)/60:.0f} min -> {ksdir}", flush=True)
nclu = int(np.unique(np.load(ksdir / "spike_clusters.npy")).size)
nspk = len(np.load(ksdir / "spike_times.npy"))
print(f"  {nclu} clusters, {nspk} spikes", flush=True)
