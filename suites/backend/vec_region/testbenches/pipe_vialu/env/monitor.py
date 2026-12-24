"""Single-cycle observation for the IssuePipeVialu environment.

A :class:`SamplingMonitor` captures an immutable :class:`CycleSnapshot` of every
exported output at each DUT rising edge.  The environment consumes that one
snapshot for its checker, transaction ledger and (later) coverage, so the
checker and coverage never take separate ``recv`` calls on the same stream.

The snapshot is also the only place an expected value may be compared against
the DUT: expected values are derived from the offered-request history, never
from the live snapshot.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from toffee import RisingEdge, SamplingMonitor


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable per-edge view of the real output pins plus the edge tick."""

    outputs: Mapping[str, int]
    tick: int

    def get(self, name: str, default: int = 0) -> int:
        return int(self.outputs.get(name, default))

    def as_dict(self) -> dict:
        return dict(self.outputs)

    # -- grouped accessors used by the environment -------------------------
    @property
    def ex0_valid(self) -> int:
        return self.get("out_ex0_valid")

    @property
    def is1_success(self) -> int:
        return self.get("out_is1Resp_success")

    @property
    def is0_fail(self) -> int:
        return self.get("out_is0Resp_fail")

    @property
    def vpwb_wen(self) -> int:
        return self.get("out_vpWbNext_wen")

    @property
    def wakeup_wen(self) -> int:
        return self.get("out_vpWbM3Wakeup_wen")

    def ex0_identity(self) -> tuple:
        """Return ``(robIdx flag/value/isFormer, uopIdx)`` of the ex0 uop."""

        return (
            self.get("out_ex0_bits_ctrl_robIdx_flag"),
            self.get("out_ex0_bits_ctrl_robIdx_value"),
            self.get("out_ex0_bits_ctrl_robIdx_isFormer"),
            self.get("out_ex0_bits_ctrl_uopIdx"),
        )

    def is_idle(self) -> bool:
        """True when no observable transaction is leaving the pipeline."""

        return (
            self.ex0_valid == 0
            and self.is1_success == 0
            and self.is0_fail == 0
            and self.vpwb_wen == 0
            and self.wakeup_wen == 0
        )


def build_monitor(clock, outputs) -> SamplingMonitor:
    """Build the single output sampler bound to the DUT rising edge."""

    def _capture(event) -> CycleSnapshot:
        return CycleSnapshot(
            outputs=outputs.sample().as_dict(),
            tick=int(getattr(event, "tick", -1)),
        )

    return SamplingMonitor(RisingEdge(clock), capture=_capture, capacity=4096)


def aux_selfcheck_group():
    """Instantiate the auxiliary self-check covergroup with ``capture=False``.

    It is intentionally excluded from functional coverage; a selftest may sample
    it locally without polluting the DUT functional JSON.
    """

    try:
        from suites.backend.vec_region.testbenches.pipe_vialu.coverage import instantiate_selfcheck

        return instantiate_selfcheck()
    except Exception:  # pragma: no cover - coverage is optional for env selftest
        return None


__all__ = ["CycleSnapshot", "build_monitor", "aux_selfcheck_group"]
