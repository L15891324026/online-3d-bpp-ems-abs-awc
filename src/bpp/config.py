"""Algorithm configuration objects.

The defaults reproduce the behaviour of the original repository.  Every
experimental factor that used to be hard-coded (active bins, AWC,
pruning bounds, close rule) is exposed here so that ablation runs can be
driven from a JSON grid instead of editing the source.
"""

from dataclasses import dataclass, field
from typing import Tuple


@dataclass
class EMSConfig:
    """Configuration for the EMS-family algorithms.

    Attributes:
        max_active_bins: Maximum number of simultaneously open bins.
        use_awc: Whether the adaptive weight controller is enabled.
        use_abs: Whether the active-bins close rule is enabled.  When
            disabled, the first active bin (FIFO) is closed once the
            active set is full.
        awc_lr: Learning rate eta of the AWC.
        awc_window: Moving-average window length m of the AWC.
        awc_init: Initial weights (alpha, beta, gamma).
        awc_enabled_warmup: Number of placements before the AWC updates.
        ems_min_volume: Lower volume bound for newly generated EMSs.
        ems_min_dim: Lower minimum-side bound for newly generated EMSs.
        close_rule: Rule used when the active set is full and the current
            item fits nowhere: highest_util, lowest_util, fifo, lifo,
            random, most_fragmented.
        enforce_ems_containment: If True, a candidate placement must lie
            completely inside the selected EMS (paper Section 3.3).
            Default True is the corrected algorithm; set False only to
            reproduce the archived (inconsistent) behaviour.
        random_seed: Seed for the random close rule.
    """

    max_active_bins: int = 2
    use_awc: bool = True
    use_abs: bool = True
    awc_lr: float = 0.05
    awc_window: int = 10
    awc_init: Tuple[float, float, float] = (0.5, 0.25, 0.25)
    awc_enabled_warmup: int = 3
    # AWC-v2 switches: rank signal for the controller, standard momentum,
    # weight projection, and per-bin vs global state.
    awc_rank_normalization: bool = False
    awc_scope: str = "per_bin"
    awc_momentum: float = 0.0
    awc_eps: float = 0.0
    awc_w_min: float = 0.0
    awc_w_max: float = 1.0
    # AWC-v3 blend: output = (1-blend) * anchor + blend * awc.
    # blend=0 keeps pure AWC; blend=1 reduces to the fixed anchor.
    awc_blend: float = 0.0
    awc_anchor: Tuple[float, float, float] = (0.1, 0.1, 0.8)
    ems_min_volume: int = 1000
    ems_min_dim: int = 10
    close_rule: str = "highest_util"
    enforce_ems_containment: bool = True
    random_seed: int = 0

    def validate(self) -> None:
        if self.max_active_bins < 1:
            raise ValueError("max_active_bins must be >= 1")
        if not 0.0 < self.awc_lr <= 1.0:
            raise ValueError("awc_lr must be in (0, 1]")
        if self.awc_window < 1:
            raise ValueError("awc_window must be >= 1")
        if len(self.awc_init) != 3 or abs(sum(self.awc_init) - 1.0) > 1e-9:
            raise ValueError("awc_init must be three weights summing to 1")
        if any(weight <= 0 for weight in self.awc_init):
            raise ValueError("awc_init weights must be positive")
        if self.close_rule not in {
            "highest_util",
            "lowest_util",
            "fifo",
            "lifo",
            "random",
            "most_fragmented",
        }:
            raise ValueError(f"unknown close_rule: {self.close_rule}")
        if self.awc_scope not in {"per_bin", "global"}:
            raise ValueError("awc_scope must be 'per_bin' or 'global'")
        if not 0.0 <= self.awc_momentum < 1.0:
            raise ValueError("awc_momentum must be in [0, 1)")
        if not 0.0 <= self.awc_w_min <= self.awc_w_max <= 1.0:
            raise ValueError("require 0 <= awc_w_min <= awc_w_max <= 1")
        if not 0.0 <= self.awc_blend <= 1.0:
            raise ValueError("awc_blend must be in [0, 1]")
        if len(self.awc_anchor) != 3 or abs(sum(self.awc_anchor) - 1.0) > 1e-9:
            raise ValueError("awc_anchor must be three weights summing to 1")
        if self.ems_min_volume < 0 or self.ems_min_dim < 0:
            raise ValueError("pruning bounds must be non-negative")


@dataclass
class AWCConfig:
    """Standalone AWC configuration used by the improved controller."""

    enabled: bool = True
    lr: float = 0.05
    window: int = 10
    init: Tuple[float, float, float] = (0.5, 0.25, 0.25)
    warmup: int = 3
    eps: float = 1e-8
    w_min: float = 0.0
    w_max: float = 1.0
    scope: str = "per_bin"  # per_bin | global
    momentum: float = 0.0
    rank_normalization: bool = False