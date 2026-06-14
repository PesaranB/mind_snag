"""Configuration dataclasses and YAML serialization.

Ports mind_snag_config.m to Python nested dataclasses with YAML support.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields, asdict
from pathlib import Path
from typing import Any

import yaml


@dataclass
class CurationConfig:
    """Thresholds for auto-curation."""

    l_ratio_threshold: float = 0.2
    isi_violation_rate: float = 0.2
    isolated_t_ratio: float = 0.6


@dataclass
class PathConfig:
    """Full path templates from data_root. Use {variable} placeholders.

    Variables are provided at runtime by the pipeline. Labs define their
    own templates and variables. Defaults match the Pesaran lab layout.
    """

    raw_data: str = "{day}/spikeglx_data/{rec}/{rec}_imec{np_num}"
    group_rec: str = "{day}/spikeglx_data/grouped_recordings.{tower}.{np_num}"
    ks_output: str = "{day}/spikeglx_data/grouped_recordings.{tower}.{np_num}/group{rec_name}_KS4"
    npclu: str = "{day}/{rec}/rec{rec}.{tower}.{np_num}.{group_flag}.NPclu"
    sort_data: str = "{day}/{rec}/{ks_save_prefix}rec{rec}.{tower}.{np_num}.{clu}.{group_flag}.SortData"
    raster_data: str = "{day}/{rec}/{ks_save_prefix}rec{rec}.{tower}.{np_num}.{clu}.{group_flag}.RasterData"


@dataclass
class StitchingConfig:
    """Parameters for cross-recording neuron stitching."""

    fr_corr_threshold: float = 0.85
    wf_corr_threshold: float = 0.85
    min_recordings: int = 2
    channel_range: int = 10
    backend: str = "native"
    top_k: int = 3


@dataclass
class RasterConfig:
    """Parameters for raster/PSTH extraction."""

    time_window: tuple[int, int] = (-300, 500)
    smoothing: int = 10


@dataclass
class IsolationConfig:
    """Parameters for isolation scoring."""

    window_sec: int = 100


@dataclass
class CatgtConfig:
    """SpikeGLX CatGT pre-sort stage (opt-in; default OFF — no behaviour change).

    When ``enabled``, a Stage-0 CatGT pass conditions the raw .ap.bin (filter,
    global demux/CAR, optional artifact-fix, phase-shift) and extracts sync edges
    BEFORE Kilosort. KS4 must then NOT re-CAR (see KilosortConfig.do_CAR=False).

    Levers mirror the geffenlab as-nidq production command. ``tshift`` (multiplex
    phase-shift correction) is CatGT DEFAULT-ON — running CatGT closes the
    phase-shift gap that KS4 alone lacks; set tshift=False to emit ``-no_tshift``.
    ``runit_path`` points at the SpikeGLX CatGT-linux launcher (in-container
    default; override to an extracted copy). ``xd`` (digital, js,ip,word,bit,ms)
    and ``xa`` (analog, js,ip,word,thr1,thr2,ms) are RIG-SPECIFIC sync maps
    [js: 0=NI,1=OB,2=AP] and MUST be set for the target rig — empty means "do not
    extract that stream's sync". E.g. Troopa: imec SY xd="2,0,384,6,500" + NI
    analog sync xa="0,0,1,1.0,1.5,25" (sync on NIDQ analog ch1 @ ~1.1V); geffenlab
    (OneBox) used xd="1,0,13,6,500" / xa="1,0,0,0,0,0".
    """

    enabled: bool = False
    runit_path: str = "/opt/CatGT/CatGT-linux/runit.sh"
    tprime_path: str = "/opt/TPrime/TPrime-linux/runit.sh"
    apfilter: str = "butter,12,300,9000"
    lffilter: str = "butter,12,1,500"
    gblcar: bool = True
    gfix: str = "0.4,0.1,0.02"   # "" to disable artifact fix
    tshift: bool = True          # CatGT default-ON; False emits -no_tshift
    xd: str = ""                 # digital sync js,ip,word,bit,ms (Troopa imec SY: "2,0,384,6,500")
    xa: str = ""                 # analog sync js,ip,word,thr1,thr2,ms (Troopa NI: "0,0,1,1.0,1.5,25")
    extra_flags: str = ""        # escape hatch for additional raw CatGT flags
    dest_subdir: str = "catgt"   # output under {data_root}/{day}/{dest_subdir}/


@dataclass
class KilosortConfig:
    """KS4 settings overrides (all optional; None = use KS4 DEFAULT_SETTINGS).

    ``nblocks`` controls non-rigid drift (1 = rigid/NP default). ``do_CAR`` only
    applies to OLDER KS4 (≤4.0); KS4 4.1.x REMOVED it and raises on an unrecognized
    key, so run_kilosort4 skips it there. With CatGT enabled the chain is CatGT
    gblcar → KS4 whitening (the lab's calib harness does exactly this, no do_CAR).

    ``Th_universal`` / ``Th_learned`` are the KS4 spike-DETECTION thresholds (1st-pass
    universal templates, 2nd-pass learned templates; lower = more spikes). KS4 defaults
    are 9 / 8. These are the dominant lever on curated unit yield: an intent-driven
    search on Troopa 251031 rec003 (cortex, M1) found distinct Pareto-optimal operating
    points — ~[7.5, 8.5] for max yield, ~[10, 10] for max purity — and that the
    production [10, 5] is dominated (low Th_learned over-detects → contaminated clusters
    that fail curation). See docs/catgt_integration_plan.md §7f–§7i. Set per recording
    intent; None = KS4 default.
    """

    do_CAR: bool | None = None   # only honored by KS4 ≤4.0; skipped on 4.1.x (no such key)
    nblocks: int | None = None
    batch_size: int = 60000
    n_chan_bin: int = 385
    Th_universal: float | None = None   # KS4 1st-pass detection threshold (default 9)
    Th_learned: float | None = None     # KS4 2nd-pass detection threshold (default 8)


@dataclass
class MindSnagConfig:
    """Central configuration for the mind_snag pipeline.

    All pipeline functions take this config as their first argument,
    replacing the old MATLAB global variables.
    """

    data_root: Path = field(default_factory=lambda: Path())
    output_root: Path | None = None
    gpu: int = 0  # 0-indexed (MATLAB was 1-indexed)
    n_threads: int = 64
    ks_version: int = 4

    paths: PathConfig = field(default_factory=PathConfig)
    curation: CurationConfig = field(default_factory=CurationConfig)
    stitching: StitchingConfig = field(default_factory=StitchingConfig)
    raster: RasterConfig = field(default_factory=RasterConfig)
    isolation: IsolationConfig = field(default_factory=IsolationConfig)
    catgt: CatgtConfig = field(default_factory=CatgtConfig)
    kilosort: KilosortConfig = field(default_factory=KilosortConfig)

    def __post_init__(self) -> None:
        self.data_root = Path(self.data_root)
        if self.output_root is None:
            self.output_root = self.data_root
        else:
            self.output_root = Path(self.output_root)
        # Convert nested dicts from YAML loading to dataclass instances
        if isinstance(self.paths, dict):
            self.paths = PathConfig(**self.paths)
        if isinstance(self.curation, dict):
            self.curation = CurationConfig(**self.curation)
        if isinstance(self.stitching, dict):
            self.stitching = StitchingConfig(**self.stitching)
        if isinstance(self.raster, dict):
            raster_dict = dict(self.raster)
            if "time_window" in raster_dict:
                raster_dict["time_window"] = tuple(raster_dict["time_window"])
            self.raster = RasterConfig(**raster_dict)
        if isinstance(self.isolation, dict):
            self.isolation = IsolationConfig(**self.isolation)
        if isinstance(self.catgt, dict):
            self.catgt = CatgtConfig(**self.catgt)
        if isinstance(self.kilosort, dict):
            self.kilosort = KilosortConfig(**self.kilosort)

    @classmethod
    def from_yaml(cls, path: str | Path) -> MindSnagConfig:
        """Load configuration from a YAML file."""
        with open(path) as f:
            data = yaml.safe_load(f)
        return cls(**data)

    def to_yaml(self, path: str | Path) -> None:
        """Save configuration to a YAML file."""
        d = _config_to_dict(self)
        with open(path, "w") as f:
            yaml.dump(d, f, default_flow_style=False, sort_keys=False)

    def validate(self) -> None:
        """Validate that required paths exist."""
        if not self.data_root or not self.data_root.exists():
            raise FileNotFoundError(
                f"data_root not found: {self.data_root}. "
                "Set data_root to a valid directory."
            )


def _config_to_dict(obj: Any) -> Any:
    """Recursively convert config dataclasses to dicts for YAML."""
    if hasattr(obj, "__dataclass_fields__"):
        result = {}
        for f in fields(obj):
            val = getattr(obj, f.name)
            result[f.name] = _config_to_dict(val)
        return result
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, tuple):
        return list(obj)
    return obj
