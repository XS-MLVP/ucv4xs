"""Per-edge output monitor for TLB_3.

All 45 output ports are sampled together into one immutable
:class:`CycleSnapshot` after each rising edge.  A custom monitor is required
instead of Toffee's asynchronous ``SamplingMonitor`` because TLB_3 has no
ready/valid handshake: the single driver/monitor pair advances in lockstep on
every edge and must not consume a response stream asynchronously or drop
simultaneous lane events.
"""

from __future__ import annotations

from typing import Dict, Mapping

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import (
    CycleSnapshot,
    LANES,
    ProtectLane,
    ResultLane,
    WalkLane,
)


def build_cycle_snapshot(
    cycle: int,
    raw: Mapping[str, int],
    sampled_widths: Mapping[str, int] | None = None,
) -> CycleSnapshot:
    results = tuple(
        ResultLane(
            lane=lane,
            valid=raw[f"io_requestor_{lane}_resp_valid"],
            paddr=raw[f"io_requestor_{lane}_resp_bits_paddr_0"],
            pbmt=raw[f"io_requestor_{lane}_resp_bits_pbmt_0"],
            miss=raw[f"io_requestor_{lane}_resp_bits_miss"],
            gpf_ld=raw[f"io_requestor_{lane}_resp_bits_excp_0_gpf_ld"],
            pf_ld=raw[f"io_requestor_{lane}_resp_bits_excp_0_pf_ld"],
            af_ld=raw[f"io_requestor_{lane}_resp_bits_excp_0_af_ld"],
        )
        for lane in LANES
    )
    walks = tuple(
        WalkLane(
            lane=lane,
            valid=raw[f"io_ptw_req_{lane}_valid"],
            vpn=raw[f"io_ptw_req_{lane}_bits_vpn"],
            s2xlate=raw[f"io_ptw_req_{lane}_bits_s2xlate"],
            get_gpa=raw[f"io_ptw_req_{lane}_bits_getGpa"],
            from_hw_prefetch=raw[f"io_ptw_req_{lane}_bits_fromHwPrefetch"],
        )
        for lane in LANES
    )
    protects = tuple(
        ProtectLane(
            lane=lane,
            valid=raw[f"io_pmp_{lane}_valid"],
            addr=raw[f"io_pmp_{lane}_bits_addr"],
            mode=raw[f"io_pmpMode_{lane}"],
        )
        for lane in LANES
    )
    return CycleSnapshot(
        cycle=cycle,
        results=results,  # type: ignore[arg-type]
        walks=walks,  # type: ignore[arg-type]
        protects=protects,  # type: ignore[arg-type]
        raw=dict(raw),
        sampled_widths=dict(sampled_widths or {}),
    )


class TLB3Monitor:
    """Capture all output ports together as an immutable snapshot per edge."""

    def __init__(self, outputs, output_specs: Mapping[str, int]) -> None:
        self.outputs = outputs
        self.output_specs = dict(output_specs)
        self._samples = 0

    @property
    def samples(self) -> int:
        return self._samples

    def sample(self, cycle: int) -> CycleSnapshot:
        snapshot = self.outputs.sample()
        raw: Dict[str, int] = {}
        sampled_widths: Dict[str, int] = {}
        for name in self.output_specs:
            word = snapshot[name]
            # as_int() raises on X/Z rather than silently converting them to 0.
            raw[name] = word.as_int()
            # Record the width actually readable on this binding; expectation
            # precision stays at the specification width.
            sampled_widths[name] = int(word.width)
        self._samples += 1
        return build_cycle_snapshot(cycle, raw, sampled_widths)
