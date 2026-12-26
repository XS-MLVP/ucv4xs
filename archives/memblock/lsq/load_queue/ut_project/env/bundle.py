"""Explicit port binding and validation wrapper for the LoadQueue DUT.

The metadata below is derived from the generated RTL interface
(LoadQueue/LoadQueue.sv:46-945, SHA-256
a8f6babd9ef160e336232c0432563e1ec877b7fca358a10d27da93a843e2a899) and cross
checked against docs/spec/design/LoadQueue.md section 2.1. Every one of the
898 scalar DUT ports is bound exactly once, in separate input and output
bundles, so the environment never drives an output and each input has a
single owner.

Widths recorded here are the specification widths from the interface
table; the actual width read from the native port is checked separately
through ``LoadQueuePorts.width_mismatches`` / ``check_widths(strict=True)``
so a truncated output cannot silently become the initialization premise.
Binding itself does not pin a current width and therefore accepts an
implementation restored to the spec width through the same path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from toffee import Bundle, as_xdata

__all__ = [
    "ChannelSpec",
    "LaneSpec",
    "LoadQueuePorts",
    "PortBindingError",
    "MissingPortError",
    "DirectionError",
    "OwnershipError",
    "WidthMismatch",
    "CHANNEL_SPECS",
    "bind_loadqueue",
]


class PortBindingError(RuntimeError):
    """Raised when the real DUT interface cannot be bound safely."""


class MissingPortError(PortBindingError):
    """Raised when a declared port is absent from the native DUT."""


class DirectionError(PortBindingError):
    """Raised when an actual port direction disagrees with the contract."""


class OwnershipError(PortBindingError):
    """Raised when a port is bound or driven by more than one owner."""


@dataclass(frozen=True)
class WidthMismatch:
    channel: str
    field: str
    port: str
    expected: int
    actual: int


@dataclass(frozen=True)
class LaneSpec:
    index: int | None
    fields: tuple[tuple[str, str, int], ...]


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    direction: str
    lanes: tuple[LaneSpec, ...]

    def port_names(self) -> tuple[str, ...]:
        return tuple(
            port for lane in self.lanes for _, port, _ in lane.fields
        )


CHANNEL_SPECS: tuple[ChannelSpec, ...] = (
    ChannelSpec(
        name="clock",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("clock", "clock", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="reset",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("reset", "reset", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="redirect",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_level", "io_redirect_bits_level", 1),
                    ("bits_robIdx_flag", "io_redirect_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_redirect_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_redirect_bits_robIdx_value", 8),
                    ("valid", "io_redirect_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="enq_req",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_0_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_0_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_0_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_0_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_0_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_0_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_1_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_1_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_1_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_1_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_1_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_1_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_1_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_2_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_2_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_2_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_2_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_2_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_2_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_2_valid", 1),
                ),
            ),
            LaneSpec(
                index=3,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_3_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_3_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_3_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_3_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_3_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_3_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_3_valid", 1),
                ),
            ),
            LaneSpec(
                index=4,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_4_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_4_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_4_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_4_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_4_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_4_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_4_valid", 1),
                ),
            ),
            LaneSpec(
                index=5,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_5_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_5_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_5_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_5_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_5_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_5_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_5_valid", 1),
                ),
            ),
            LaneSpec(
                index=6,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_6_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_6_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_6_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_6_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_6_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_6_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_6_valid", 1),
                ),
            ),
            LaneSpec(
                index=7,
                fields=(
                    ("bits_lqIdx_flag", "io_enq_req_7_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_enq_req_7_bits_lqIdx_value", 7),
                    ("bits_numLsElem", "io_enq_req_7_bits_numLsElem", 5),
                    ("bits_robIdx_flag", "io_enq_req_7_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_enq_req_7_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_enq_req_7_bits_robIdx_value", 8),
                    ("valid", "io_enq_req_7_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="rawNukeQuery_resp",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("req_ready", "io_ldu_rawNukeQuery_0_req_ready", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("req_ready", "io_ldu_rawNukeQuery_1_req_ready", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("req_ready", "io_ldu_rawNukeQuery_2_req_ready", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="rawNukeQuery_req",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("req_bits_dataValid", "io_ldu_rawNukeQuery_0_req_bits_dataValid", 1),
                    ("req_bits_ftqOffset", "io_ldu_rawNukeQuery_0_req_bits_ftqOffset", 5),
                    ("req_bits_ftqPtr_flag", "io_ldu_rawNukeQuery_0_req_bits_ftqPtr_flag", 1),
                    ("req_bits_ftqPtr_value", "io_ldu_rawNukeQuery_0_req_bits_ftqPtr_value", 6),
                    ("req_bits_isRVC", "io_ldu_rawNukeQuery_0_req_bits_isRVC", 1),
                    ("req_bits_mask", "io_ldu_rawNukeQuery_0_req_bits_mask", 16),
                    ("req_bits_paddr", "io_ldu_rawNukeQuery_0_req_bits_paddr", 48),
                    ("req_bits_robIdx_flag", "io_ldu_rawNukeQuery_0_req_bits_robIdx_flag", 1),
                    ("req_bits_robIdx_isFormer", "io_ldu_rawNukeQuery_0_req_bits_robIdx_isFormer", 1),
                    ("req_bits_robIdx_value", "io_ldu_rawNukeQuery_0_req_bits_robIdx_value", 8),
                    ("req_bits_sqIdx_first_flag", "io_ldu_rawNukeQuery_0_req_bits_sqIdx_first_flag", 1),
                    ("req_bits_sqIdx_second_flag", "io_ldu_rawNukeQuery_0_req_bits_sqIdx_second_flag", 1),
                    ("req_bits_sqIdx_value", "io_ldu_rawNukeQuery_0_req_bits_sqIdx_value", 6),
                    ("req_valid", "io_ldu_rawNukeQuery_0_req_valid", 1),
                    ("revokeLastCycle", "io_ldu_rawNukeQuery_0_revokeLastCycle", 1),
                    ("revokeLastLastCycle", "io_ldu_rawNukeQuery_0_revokeLastLastCycle", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("req_bits_dataValid", "io_ldu_rawNukeQuery_1_req_bits_dataValid", 1),
                    ("req_bits_ftqOffset", "io_ldu_rawNukeQuery_1_req_bits_ftqOffset", 5),
                    ("req_bits_ftqPtr_flag", "io_ldu_rawNukeQuery_1_req_bits_ftqPtr_flag", 1),
                    ("req_bits_ftqPtr_value", "io_ldu_rawNukeQuery_1_req_bits_ftqPtr_value", 6),
                    ("req_bits_isRVC", "io_ldu_rawNukeQuery_1_req_bits_isRVC", 1),
                    ("req_bits_mask", "io_ldu_rawNukeQuery_1_req_bits_mask", 16),
                    ("req_bits_paddr", "io_ldu_rawNukeQuery_1_req_bits_paddr", 48),
                    ("req_bits_robIdx_flag", "io_ldu_rawNukeQuery_1_req_bits_robIdx_flag", 1),
                    ("req_bits_robIdx_isFormer", "io_ldu_rawNukeQuery_1_req_bits_robIdx_isFormer", 1),
                    ("req_bits_robIdx_value", "io_ldu_rawNukeQuery_1_req_bits_robIdx_value", 8),
                    ("req_bits_sqIdx_first_flag", "io_ldu_rawNukeQuery_1_req_bits_sqIdx_first_flag", 1),
                    ("req_bits_sqIdx_second_flag", "io_ldu_rawNukeQuery_1_req_bits_sqIdx_second_flag", 1),
                    ("req_bits_sqIdx_value", "io_ldu_rawNukeQuery_1_req_bits_sqIdx_value", 6),
                    ("req_valid", "io_ldu_rawNukeQuery_1_req_valid", 1),
                    ("revokeLastCycle", "io_ldu_rawNukeQuery_1_revokeLastCycle", 1),
                    ("revokeLastLastCycle", "io_ldu_rawNukeQuery_1_revokeLastLastCycle", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("req_bits_dataValid", "io_ldu_rawNukeQuery_2_req_bits_dataValid", 1),
                    ("req_bits_ftqOffset", "io_ldu_rawNukeQuery_2_req_bits_ftqOffset", 5),
                    ("req_bits_ftqPtr_flag", "io_ldu_rawNukeQuery_2_req_bits_ftqPtr_flag", 1),
                    ("req_bits_ftqPtr_value", "io_ldu_rawNukeQuery_2_req_bits_ftqPtr_value", 6),
                    ("req_bits_isRVC", "io_ldu_rawNukeQuery_2_req_bits_isRVC", 1),
                    ("req_bits_mask", "io_ldu_rawNukeQuery_2_req_bits_mask", 16),
                    ("req_bits_paddr", "io_ldu_rawNukeQuery_2_req_bits_paddr", 48),
                    ("req_bits_robIdx_flag", "io_ldu_rawNukeQuery_2_req_bits_robIdx_flag", 1),
                    ("req_bits_robIdx_isFormer", "io_ldu_rawNukeQuery_2_req_bits_robIdx_isFormer", 1),
                    ("req_bits_robIdx_value", "io_ldu_rawNukeQuery_2_req_bits_robIdx_value", 8),
                    ("req_bits_sqIdx_first_flag", "io_ldu_rawNukeQuery_2_req_bits_sqIdx_first_flag", 1),
                    ("req_bits_sqIdx_second_flag", "io_ldu_rawNukeQuery_2_req_bits_sqIdx_second_flag", 1),
                    ("req_bits_sqIdx_value", "io_ldu_rawNukeQuery_2_req_bits_sqIdx_value", 6),
                    ("req_valid", "io_ldu_rawNukeQuery_2_req_valid", 1),
                    ("revokeLastCycle", "io_ldu_rawNukeQuery_2_revokeLastCycle", 1),
                    ("revokeLastLastCycle", "io_ldu_rawNukeQuery_2_revokeLastLastCycle", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="rarNukeQuery_resp",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("req_ready", "io_ldu_rarNukeQuery_0_req_ready", 1),
                    ("resp_bits_nuke", "io_ldu_rarNukeQuery_0_resp_bits_nuke", 1),
                    ("resp_valid", "io_ldu_rarNukeQuery_0_resp_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("req_ready", "io_ldu_rarNukeQuery_1_req_ready", 1),
                    ("resp_bits_nuke", "io_ldu_rarNukeQuery_1_resp_bits_nuke", 1),
                    ("resp_valid", "io_ldu_rarNukeQuery_1_resp_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("req_ready", "io_ldu_rarNukeQuery_2_req_ready", 1),
                    ("resp_bits_nuke", "io_ldu_rarNukeQuery_2_resp_bits_nuke", 1),
                    ("resp_valid", "io_ldu_rarNukeQuery_2_resp_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="rarNukeQuery_req",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("req_bits_dataValid", "io_ldu_rarNukeQuery_0_req_bits_dataValid", 1),
                    ("req_bits_lqIdx_flag", "io_ldu_rarNukeQuery_0_req_bits_lqIdx_flag", 1),
                    ("req_bits_lqIdx_value", "io_ldu_rarNukeQuery_0_req_bits_lqIdx_value", 7),
                    ("req_bits_nc", "io_ldu_rarNukeQuery_0_req_bits_nc", 1),
                    ("req_bits_paddr", "io_ldu_rarNukeQuery_0_req_bits_paddr", 48),
                    ("req_bits_robIdx_flag", "io_ldu_rarNukeQuery_0_req_bits_robIdx_flag", 1),
                    ("req_bits_robIdx_isFormer", "io_ldu_rarNukeQuery_0_req_bits_robIdx_isFormer", 1),
                    ("req_bits_robIdx_value", "io_ldu_rarNukeQuery_0_req_bits_robIdx_value", 8),
                    ("req_valid", "io_ldu_rarNukeQuery_0_req_valid", 1),
                    ("revokeLastCycle", "io_ldu_rarNukeQuery_0_revokeLastCycle", 1),
                    ("revokeLastLastCycle", "io_ldu_rarNukeQuery_0_revokeLastLastCycle", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("req_bits_dataValid", "io_ldu_rarNukeQuery_1_req_bits_dataValid", 1),
                    ("req_bits_lqIdx_flag", "io_ldu_rarNukeQuery_1_req_bits_lqIdx_flag", 1),
                    ("req_bits_lqIdx_value", "io_ldu_rarNukeQuery_1_req_bits_lqIdx_value", 7),
                    ("req_bits_nc", "io_ldu_rarNukeQuery_1_req_bits_nc", 1),
                    ("req_bits_paddr", "io_ldu_rarNukeQuery_1_req_bits_paddr", 48),
                    ("req_bits_robIdx_flag", "io_ldu_rarNukeQuery_1_req_bits_robIdx_flag", 1),
                    ("req_bits_robIdx_isFormer", "io_ldu_rarNukeQuery_1_req_bits_robIdx_isFormer", 1),
                    ("req_bits_robIdx_value", "io_ldu_rarNukeQuery_1_req_bits_robIdx_value", 8),
                    ("req_valid", "io_ldu_rarNukeQuery_1_req_valid", 1),
                    ("revokeLastCycle", "io_ldu_rarNukeQuery_1_revokeLastCycle", 1),
                    ("revokeLastLastCycle", "io_ldu_rarNukeQuery_1_revokeLastLastCycle", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("req_bits_dataValid", "io_ldu_rarNukeQuery_2_req_bits_dataValid", 1),
                    ("req_bits_lqIdx_flag", "io_ldu_rarNukeQuery_2_req_bits_lqIdx_flag", 1),
                    ("req_bits_lqIdx_value", "io_ldu_rarNukeQuery_2_req_bits_lqIdx_value", 7),
                    ("req_bits_nc", "io_ldu_rarNukeQuery_2_req_bits_nc", 1),
                    ("req_bits_paddr", "io_ldu_rarNukeQuery_2_req_bits_paddr", 48),
                    ("req_bits_robIdx_flag", "io_ldu_rarNukeQuery_2_req_bits_robIdx_flag", 1),
                    ("req_bits_robIdx_isFormer", "io_ldu_rarNukeQuery_2_req_bits_robIdx_isFormer", 1),
                    ("req_bits_robIdx_value", "io_ldu_rarNukeQuery_2_req_bits_robIdx_value", 8),
                    ("req_valid", "io_ldu_rarNukeQuery_2_req_valid", 1),
                    ("revokeLastCycle", "io_ldu_rarNukeQuery_2_revokeLastCycle", 1),
                    ("revokeLastLastCycle", "io_ldu_rarNukeQuery_2_revokeLastLastCycle", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="ldin",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_alignedType", "io_ldu_ldin_0_bits_alignedType", 3),
                    ("bits_fullva", "io_ldu_ldin_0_bits_fullva", 64),
                    ("bits_gpaddr", "io_ldu_ldin_0_bits_gpaddr", 64),
                    ("bits_handledByMSHR", "io_ldu_ldin_0_bits_handledByMSHR", 1),
                    ("bits_isForVSnonLeafPTE", "io_ldu_ldin_0_bits_isForVSnonLeafPTE", 1),
                    ("bits_isHyper", "io_ldu_ldin_0_bits_isHyper", 1),
                    ("bits_isLoadReplay", "io_ldu_ldin_0_bits_isLoadReplay", 1),
                    ("bits_isvec", "io_ldu_ldin_0_bits_isvec", 1),
                    ("bits_mask", "io_ldu_ldin_0_bits_mask", 16),
                    ("bits_memBackTypeMM", "io_ldu_ldin_0_bits_memBackTypeMM", 1),
                    ("bits_mmio", "io_ldu_ldin_0_bits_mmio", 1),
                    ("bits_nc", "io_ldu_ldin_0_bits_nc", 1),
                    ("bits_paddr", "io_ldu_ldin_0_bits_paddr", 48),
                    ("bits_rep_info_addr_inv_sq_idx_first_flag", "io_ldu_ldin_0_bits_rep_info_addr_inv_sq_idx_first_flag", 1),
                    ("bits_rep_info_addr_inv_sq_idx_second_flag", "io_ldu_ldin_0_bits_rep_info_addr_inv_sq_idx_second_flag", 1),
                    ("bits_rep_info_addr_inv_sq_idx_value", "io_ldu_ldin_0_bits_rep_info_addr_inv_sq_idx_value", 6),
                    ("bits_rep_info_cause_0", "io_ldu_ldin_0_bits_rep_info_cause_0", 1),
                    ("bits_rep_info_cause_1", "io_ldu_ldin_0_bits_rep_info_cause_1", 1),
                    ("bits_rep_info_cause_10", "io_ldu_ldin_0_bits_rep_info_cause_10", 1),
                    ("bits_rep_info_cause_11", "io_ldu_ldin_0_bits_rep_info_cause_11", 1),
                    ("bits_rep_info_cause_12", "io_ldu_ldin_0_bits_rep_info_cause_12", 1),
                    ("bits_rep_info_cause_2", "io_ldu_ldin_0_bits_rep_info_cause_2", 1),
                    ("bits_rep_info_cause_3", "io_ldu_ldin_0_bits_rep_info_cause_3", 1),
                    ("bits_rep_info_cause_4", "io_ldu_ldin_0_bits_rep_info_cause_4", 1),
                    ("bits_rep_info_cause_5", "io_ldu_ldin_0_bits_rep_info_cause_5", 1),
                    ("bits_rep_info_cause_6", "io_ldu_ldin_0_bits_rep_info_cause_6", 1),
                    ("bits_rep_info_cause_7", "io_ldu_ldin_0_bits_rep_info_cause_7", 1),
                    ("bits_rep_info_cause_8", "io_ldu_ldin_0_bits_rep_info_cause_8", 1),
                    ("bits_rep_info_cause_9", "io_ldu_ldin_0_bits_rep_info_cause_9", 1),
                    ("bits_rep_info_data_inv_sq_idx_first_flag", "io_ldu_ldin_0_bits_rep_info_data_inv_sq_idx_first_flag", 1),
                    ("bits_rep_info_data_inv_sq_idx_second_flag", "io_ldu_ldin_0_bits_rep_info_data_inv_sq_idx_second_flag", 1),
                    ("bits_rep_info_data_inv_sq_idx_value", "io_ldu_ldin_0_bits_rep_info_data_inv_sq_idx_value", 6),
                    ("bits_rep_info_last_beat", "io_ldu_ldin_0_bits_rep_info_last_beat", 1),
                    ("bits_rep_info_mshr_id", "io_ldu_ldin_0_bits_rep_info_mshr_id", 4),
                    ("bits_rep_info_need_rep", "io_ldu_ldin_0_bits_rep_info_need_rep", 1),
                    ("bits_rep_info_rep_from_unalign_head", "io_ldu_ldin_0_bits_rep_info_rep_from_unalign_head", 1),
                    ("bits_rep_info_tlb_full", "io_ldu_ldin_0_bits_rep_info_tlb_full", 1),
                    ("bits_rep_info_tlb_id", "io_ldu_ldin_0_bits_rep_info_tlb_id", 4),
                    ("bits_schedIndex", "io_ldu_ldin_0_bits_schedIndex", 6),
                    ("bits_specialModeRequest", "io_ldu_ldin_0_bits_specialModeRequest", 1),
                    ("bits_uop_exceptionVec_13", "io_ldu_ldin_0_bits_uop_exceptionVec_13", 1),
                    ("bits_uop_exceptionVec_15", "io_ldu_ldin_0_bits_uop_exceptionVec_15", 1),
                    ("bits_uop_exceptionVec_19", "io_ldu_ldin_0_bits_uop_exceptionVec_19", 1),
                    ("bits_uop_exceptionVec_21", "io_ldu_ldin_0_bits_uop_exceptionVec_21", 1),
                    ("bits_uop_exceptionVec_23", "io_ldu_ldin_0_bits_uop_exceptionVec_23", 1),
                    ("bits_uop_exceptionVec_3", "io_ldu_ldin_0_bits_uop_exceptionVec_3", 1),
                    ("bits_uop_exceptionVec_4", "io_ldu_ldin_0_bits_uop_exceptionVec_4", 1),
                    ("bits_uop_exceptionVec_5", "io_ldu_ldin_0_bits_uop_exceptionVec_5", 1),
                    ("bits_uop_exceptionVec_6", "io_ldu_ldin_0_bits_uop_exceptionVec_6", 1),
                    ("bits_uop_exceptionVec_7", "io_ldu_ldin_0_bits_uop_exceptionVec_7", 1),
                    ("bits_uop_fpWen", "io_ldu_ldin_0_bits_uop_fpWen", 1),
                    ("bits_uop_ftqOffset", "io_ldu_ldin_0_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_ldu_ldin_0_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_ldu_ldin_0_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_fuOpType", "io_ldu_ldin_0_bits_uop_fuOpType", 12),
                    ("bits_uop_isRVC", "io_ldu_ldin_0_bits_uop_isRVC", 1),
                    ("bits_uop_loadWaitBit", "io_ldu_ldin_0_bits_uop_loadWaitBit", 1),
                    ("bits_uop_loadWaitStrict", "io_ldu_ldin_0_bits_uop_loadWaitStrict", 1),
                    ("bits_uop_lqIdx_flag", "io_ldu_ldin_0_bits_uop_lqIdx_flag", 1),
                    ("bits_uop_lqIdx_value", "io_ldu_ldin_0_bits_uop_lqIdx_value", 7),
                    ("bits_uop_pdest", "io_ldu_ldin_0_bits_uop_pdest", 8),
                    ("bits_uop_rfWen", "io_ldu_ldin_0_bits_uop_rfWen", 1),
                    ("bits_uop_robIdx_flag", "io_ldu_ldin_0_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_ldu_ldin_0_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_ldu_ldin_0_bits_uop_robIdx_value", 8),
                    ("bits_uop_sqIdx_first_flag", "io_ldu_ldin_0_bits_uop_sqIdx_first_flag", 1),
                    ("bits_uop_sqIdx_second_flag", "io_ldu_ldin_0_bits_uop_sqIdx_second_flag", 1),
                    ("bits_uop_sqIdx_value", "io_ldu_ldin_0_bits_uop_sqIdx_value", 6),
                    ("bits_uop_storeSetHit", "io_ldu_ldin_0_bits_uop_storeSetHit", 1),
                    ("bits_uop_v0Wen", "io_ldu_ldin_0_bits_uop_v0Wen", 1),
                    ("bits_uop_vecWen", "io_ldu_ldin_0_bits_uop_vecWen", 1),
                    ("bits_uop_waitSqIdx_first_flag", "io_ldu_ldin_0_bits_uop_waitSqIdx_first_flag", 1),
                    ("bits_uop_waitSqIdx_second_flag", "io_ldu_ldin_0_bits_uop_waitSqIdx_second_flag", 1),
                    ("bits_uop_waitSqIdx_value", "io_ldu_ldin_0_bits_uop_waitSqIdx_value", 6),
                    ("bits_updateAddrValid", "io_ldu_ldin_0_bits_updateAddrValid", 1),
                    ("bits_vaddr", "io_ldu_ldin_0_bits_vaddr", 50),
                    ("valid", "io_ldu_ldin_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_alignedType", "io_ldu_ldin_1_bits_alignedType", 3),
                    ("bits_fullva", "io_ldu_ldin_1_bits_fullva", 64),
                    ("bits_gpaddr", "io_ldu_ldin_1_bits_gpaddr", 64),
                    ("bits_handledByMSHR", "io_ldu_ldin_1_bits_handledByMSHR", 1),
                    ("bits_isForVSnonLeafPTE", "io_ldu_ldin_1_bits_isForVSnonLeafPTE", 1),
                    ("bits_isHyper", "io_ldu_ldin_1_bits_isHyper", 1),
                    ("bits_isLoadReplay", "io_ldu_ldin_1_bits_isLoadReplay", 1),
                    ("bits_isvec", "io_ldu_ldin_1_bits_isvec", 1),
                    ("bits_mask", "io_ldu_ldin_1_bits_mask", 16),
                    ("bits_memBackTypeMM", "io_ldu_ldin_1_bits_memBackTypeMM", 1),
                    ("bits_mmio", "io_ldu_ldin_1_bits_mmio", 1),
                    ("bits_nc", "io_ldu_ldin_1_bits_nc", 1),
                    ("bits_paddr", "io_ldu_ldin_1_bits_paddr", 48),
                    ("bits_rep_info_addr_inv_sq_idx_first_flag", "io_ldu_ldin_1_bits_rep_info_addr_inv_sq_idx_first_flag", 1),
                    ("bits_rep_info_addr_inv_sq_idx_second_flag", "io_ldu_ldin_1_bits_rep_info_addr_inv_sq_idx_second_flag", 1),
                    ("bits_rep_info_addr_inv_sq_idx_value", "io_ldu_ldin_1_bits_rep_info_addr_inv_sq_idx_value", 6),
                    ("bits_rep_info_cause_0", "io_ldu_ldin_1_bits_rep_info_cause_0", 1),
                    ("bits_rep_info_cause_1", "io_ldu_ldin_1_bits_rep_info_cause_1", 1),
                    ("bits_rep_info_cause_10", "io_ldu_ldin_1_bits_rep_info_cause_10", 1),
                    ("bits_rep_info_cause_11", "io_ldu_ldin_1_bits_rep_info_cause_11", 1),
                    ("bits_rep_info_cause_12", "io_ldu_ldin_1_bits_rep_info_cause_12", 1),
                    ("bits_rep_info_cause_2", "io_ldu_ldin_1_bits_rep_info_cause_2", 1),
                    ("bits_rep_info_cause_3", "io_ldu_ldin_1_bits_rep_info_cause_3", 1),
                    ("bits_rep_info_cause_4", "io_ldu_ldin_1_bits_rep_info_cause_4", 1),
                    ("bits_rep_info_cause_5", "io_ldu_ldin_1_bits_rep_info_cause_5", 1),
                    ("bits_rep_info_cause_6", "io_ldu_ldin_1_bits_rep_info_cause_6", 1),
                    ("bits_rep_info_cause_7", "io_ldu_ldin_1_bits_rep_info_cause_7", 1),
                    ("bits_rep_info_cause_8", "io_ldu_ldin_1_bits_rep_info_cause_8", 1),
                    ("bits_rep_info_cause_9", "io_ldu_ldin_1_bits_rep_info_cause_9", 1),
                    ("bits_rep_info_data_inv_sq_idx_first_flag", "io_ldu_ldin_1_bits_rep_info_data_inv_sq_idx_first_flag", 1),
                    ("bits_rep_info_data_inv_sq_idx_second_flag", "io_ldu_ldin_1_bits_rep_info_data_inv_sq_idx_second_flag", 1),
                    ("bits_rep_info_data_inv_sq_idx_value", "io_ldu_ldin_1_bits_rep_info_data_inv_sq_idx_value", 6),
                    ("bits_rep_info_last_beat", "io_ldu_ldin_1_bits_rep_info_last_beat", 1),
                    ("bits_rep_info_mshr_id", "io_ldu_ldin_1_bits_rep_info_mshr_id", 4),
                    ("bits_rep_info_need_rep", "io_ldu_ldin_1_bits_rep_info_need_rep", 1),
                    ("bits_rep_info_rep_from_unalign_head", "io_ldu_ldin_1_bits_rep_info_rep_from_unalign_head", 1),
                    ("bits_rep_info_tlb_full", "io_ldu_ldin_1_bits_rep_info_tlb_full", 1),
                    ("bits_rep_info_tlb_id", "io_ldu_ldin_1_bits_rep_info_tlb_id", 4),
                    ("bits_schedIndex", "io_ldu_ldin_1_bits_schedIndex", 6),
                    ("bits_specialModeRequest", "io_ldu_ldin_1_bits_specialModeRequest", 1),
                    ("bits_uop_exceptionVec_13", "io_ldu_ldin_1_bits_uop_exceptionVec_13", 1),
                    ("bits_uop_exceptionVec_15", "io_ldu_ldin_1_bits_uop_exceptionVec_15", 1),
                    ("bits_uop_exceptionVec_19", "io_ldu_ldin_1_bits_uop_exceptionVec_19", 1),
                    ("bits_uop_exceptionVec_21", "io_ldu_ldin_1_bits_uop_exceptionVec_21", 1),
                    ("bits_uop_exceptionVec_23", "io_ldu_ldin_1_bits_uop_exceptionVec_23", 1),
                    ("bits_uop_exceptionVec_3", "io_ldu_ldin_1_bits_uop_exceptionVec_3", 1),
                    ("bits_uop_exceptionVec_4", "io_ldu_ldin_1_bits_uop_exceptionVec_4", 1),
                    ("bits_uop_exceptionVec_5", "io_ldu_ldin_1_bits_uop_exceptionVec_5", 1),
                    ("bits_uop_exceptionVec_6", "io_ldu_ldin_1_bits_uop_exceptionVec_6", 1),
                    ("bits_uop_exceptionVec_7", "io_ldu_ldin_1_bits_uop_exceptionVec_7", 1),
                    ("bits_uop_fpWen", "io_ldu_ldin_1_bits_uop_fpWen", 1),
                    ("bits_uop_ftqOffset", "io_ldu_ldin_1_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_ldu_ldin_1_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_ldu_ldin_1_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_fuOpType", "io_ldu_ldin_1_bits_uop_fuOpType", 12),
                    ("bits_uop_isRVC", "io_ldu_ldin_1_bits_uop_isRVC", 1),
                    ("bits_uop_loadWaitBit", "io_ldu_ldin_1_bits_uop_loadWaitBit", 1),
                    ("bits_uop_loadWaitStrict", "io_ldu_ldin_1_bits_uop_loadWaitStrict", 1),
                    ("bits_uop_lqIdx_flag", "io_ldu_ldin_1_bits_uop_lqIdx_flag", 1),
                    ("bits_uop_lqIdx_value", "io_ldu_ldin_1_bits_uop_lqIdx_value", 7),
                    ("bits_uop_pdest", "io_ldu_ldin_1_bits_uop_pdest", 8),
                    ("bits_uop_rfWen", "io_ldu_ldin_1_bits_uop_rfWen", 1),
                    ("bits_uop_robIdx_flag", "io_ldu_ldin_1_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_ldu_ldin_1_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_ldu_ldin_1_bits_uop_robIdx_value", 8),
                    ("bits_uop_sqIdx_first_flag", "io_ldu_ldin_1_bits_uop_sqIdx_first_flag", 1),
                    ("bits_uop_sqIdx_second_flag", "io_ldu_ldin_1_bits_uop_sqIdx_second_flag", 1),
                    ("bits_uop_sqIdx_value", "io_ldu_ldin_1_bits_uop_sqIdx_value", 6),
                    ("bits_uop_storeSetHit", "io_ldu_ldin_1_bits_uop_storeSetHit", 1),
                    ("bits_uop_v0Wen", "io_ldu_ldin_1_bits_uop_v0Wen", 1),
                    ("bits_uop_vecWen", "io_ldu_ldin_1_bits_uop_vecWen", 1),
                    ("bits_uop_waitSqIdx_first_flag", "io_ldu_ldin_1_bits_uop_waitSqIdx_first_flag", 1),
                    ("bits_uop_waitSqIdx_second_flag", "io_ldu_ldin_1_bits_uop_waitSqIdx_second_flag", 1),
                    ("bits_uop_waitSqIdx_value", "io_ldu_ldin_1_bits_uop_waitSqIdx_value", 6),
                    ("bits_updateAddrValid", "io_ldu_ldin_1_bits_updateAddrValid", 1),
                    ("bits_vaddr", "io_ldu_ldin_1_bits_vaddr", 50),
                    ("valid", "io_ldu_ldin_1_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_alignedType", "io_ldu_ldin_2_bits_alignedType", 3),
                    ("bits_fullva", "io_ldu_ldin_2_bits_fullva", 64),
                    ("bits_gpaddr", "io_ldu_ldin_2_bits_gpaddr", 64),
                    ("bits_handledByMSHR", "io_ldu_ldin_2_bits_handledByMSHR", 1),
                    ("bits_isForVSnonLeafPTE", "io_ldu_ldin_2_bits_isForVSnonLeafPTE", 1),
                    ("bits_isHyper", "io_ldu_ldin_2_bits_isHyper", 1),
                    ("bits_isLoadReplay", "io_ldu_ldin_2_bits_isLoadReplay", 1),
                    ("bits_isvec", "io_ldu_ldin_2_bits_isvec", 1),
                    ("bits_mask", "io_ldu_ldin_2_bits_mask", 16),
                    ("bits_memBackTypeMM", "io_ldu_ldin_2_bits_memBackTypeMM", 1),
                    ("bits_mmio", "io_ldu_ldin_2_bits_mmio", 1),
                    ("bits_nc", "io_ldu_ldin_2_bits_nc", 1),
                    ("bits_paddr", "io_ldu_ldin_2_bits_paddr", 48),
                    ("bits_rep_info_addr_inv_sq_idx_first_flag", "io_ldu_ldin_2_bits_rep_info_addr_inv_sq_idx_first_flag", 1),
                    ("bits_rep_info_addr_inv_sq_idx_second_flag", "io_ldu_ldin_2_bits_rep_info_addr_inv_sq_idx_second_flag", 1),
                    ("bits_rep_info_addr_inv_sq_idx_value", "io_ldu_ldin_2_bits_rep_info_addr_inv_sq_idx_value", 6),
                    ("bits_rep_info_cause_0", "io_ldu_ldin_2_bits_rep_info_cause_0", 1),
                    ("bits_rep_info_cause_1", "io_ldu_ldin_2_bits_rep_info_cause_1", 1),
                    ("bits_rep_info_cause_10", "io_ldu_ldin_2_bits_rep_info_cause_10", 1),
                    ("bits_rep_info_cause_11", "io_ldu_ldin_2_bits_rep_info_cause_11", 1),
                    ("bits_rep_info_cause_12", "io_ldu_ldin_2_bits_rep_info_cause_12", 1),
                    ("bits_rep_info_cause_2", "io_ldu_ldin_2_bits_rep_info_cause_2", 1),
                    ("bits_rep_info_cause_3", "io_ldu_ldin_2_bits_rep_info_cause_3", 1),
                    ("bits_rep_info_cause_4", "io_ldu_ldin_2_bits_rep_info_cause_4", 1),
                    ("bits_rep_info_cause_5", "io_ldu_ldin_2_bits_rep_info_cause_5", 1),
                    ("bits_rep_info_cause_6", "io_ldu_ldin_2_bits_rep_info_cause_6", 1),
                    ("bits_rep_info_cause_7", "io_ldu_ldin_2_bits_rep_info_cause_7", 1),
                    ("bits_rep_info_cause_8", "io_ldu_ldin_2_bits_rep_info_cause_8", 1),
                    ("bits_rep_info_cause_9", "io_ldu_ldin_2_bits_rep_info_cause_9", 1),
                    ("bits_rep_info_data_inv_sq_idx_first_flag", "io_ldu_ldin_2_bits_rep_info_data_inv_sq_idx_first_flag", 1),
                    ("bits_rep_info_data_inv_sq_idx_second_flag", "io_ldu_ldin_2_bits_rep_info_data_inv_sq_idx_second_flag", 1),
                    ("bits_rep_info_data_inv_sq_idx_value", "io_ldu_ldin_2_bits_rep_info_data_inv_sq_idx_value", 6),
                    ("bits_rep_info_last_beat", "io_ldu_ldin_2_bits_rep_info_last_beat", 1),
                    ("bits_rep_info_mshr_id", "io_ldu_ldin_2_bits_rep_info_mshr_id", 4),
                    ("bits_rep_info_need_rep", "io_ldu_ldin_2_bits_rep_info_need_rep", 1),
                    ("bits_rep_info_rep_from_unalign_head", "io_ldu_ldin_2_bits_rep_info_rep_from_unalign_head", 1),
                    ("bits_rep_info_tlb_full", "io_ldu_ldin_2_bits_rep_info_tlb_full", 1),
                    ("bits_rep_info_tlb_id", "io_ldu_ldin_2_bits_rep_info_tlb_id", 4),
                    ("bits_schedIndex", "io_ldu_ldin_2_bits_schedIndex", 6),
                    ("bits_specialModeRequest", "io_ldu_ldin_2_bits_specialModeRequest", 1),
                    ("bits_uop_exceptionVec_13", "io_ldu_ldin_2_bits_uop_exceptionVec_13", 1),
                    ("bits_uop_exceptionVec_15", "io_ldu_ldin_2_bits_uop_exceptionVec_15", 1),
                    ("bits_uop_exceptionVec_19", "io_ldu_ldin_2_bits_uop_exceptionVec_19", 1),
                    ("bits_uop_exceptionVec_21", "io_ldu_ldin_2_bits_uop_exceptionVec_21", 1),
                    ("bits_uop_exceptionVec_23", "io_ldu_ldin_2_bits_uop_exceptionVec_23", 1),
                    ("bits_uop_exceptionVec_3", "io_ldu_ldin_2_bits_uop_exceptionVec_3", 1),
                    ("bits_uop_exceptionVec_4", "io_ldu_ldin_2_bits_uop_exceptionVec_4", 1),
                    ("bits_uop_exceptionVec_5", "io_ldu_ldin_2_bits_uop_exceptionVec_5", 1),
                    ("bits_uop_exceptionVec_6", "io_ldu_ldin_2_bits_uop_exceptionVec_6", 1),
                    ("bits_uop_exceptionVec_7", "io_ldu_ldin_2_bits_uop_exceptionVec_7", 1),
                    ("bits_uop_fpWen", "io_ldu_ldin_2_bits_uop_fpWen", 1),
                    ("bits_uop_ftqOffset", "io_ldu_ldin_2_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_ldu_ldin_2_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_ldu_ldin_2_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_fuOpType", "io_ldu_ldin_2_bits_uop_fuOpType", 12),
                    ("bits_uop_isRVC", "io_ldu_ldin_2_bits_uop_isRVC", 1),
                    ("bits_uop_loadWaitBit", "io_ldu_ldin_2_bits_uop_loadWaitBit", 1),
                    ("bits_uop_loadWaitStrict", "io_ldu_ldin_2_bits_uop_loadWaitStrict", 1),
                    ("bits_uop_lqIdx_flag", "io_ldu_ldin_2_bits_uop_lqIdx_flag", 1),
                    ("bits_uop_lqIdx_value", "io_ldu_ldin_2_bits_uop_lqIdx_value", 7),
                    ("bits_uop_pdest", "io_ldu_ldin_2_bits_uop_pdest", 8),
                    ("bits_uop_rfWen", "io_ldu_ldin_2_bits_uop_rfWen", 1),
                    ("bits_uop_robIdx_flag", "io_ldu_ldin_2_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_ldu_ldin_2_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_ldu_ldin_2_bits_uop_robIdx_value", 8),
                    ("bits_uop_sqIdx_first_flag", "io_ldu_ldin_2_bits_uop_sqIdx_first_flag", 1),
                    ("bits_uop_sqIdx_second_flag", "io_ldu_ldin_2_bits_uop_sqIdx_second_flag", 1),
                    ("bits_uop_sqIdx_value", "io_ldu_ldin_2_bits_uop_sqIdx_value", 6),
                    ("bits_uop_storeSetHit", "io_ldu_ldin_2_bits_uop_storeSetHit", 1),
                    ("bits_uop_v0Wen", "io_ldu_ldin_2_bits_uop_v0Wen", 1),
                    ("bits_uop_vecWen", "io_ldu_ldin_2_bits_uop_vecWen", 1),
                    ("bits_uop_waitSqIdx_first_flag", "io_ldu_ldin_2_bits_uop_waitSqIdx_first_flag", 1),
                    ("bits_uop_waitSqIdx_second_flag", "io_ldu_ldin_2_bits_uop_waitSqIdx_second_flag", 1),
                    ("bits_uop_waitSqIdx_value", "io_ldu_ldin_2_bits_uop_waitSqIdx_value", 6),
                    ("bits_updateAddrValid", "io_ldu_ldin_2_bits_updateAddrValid", 1),
                    ("bits_vaddr", "io_ldu_ldin_2_bits_vaddr", 50),
                    ("valid", "io_ldu_ldin_2_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="storeAddrIn",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_mask", "io_sta_storeAddrIn_0_bits_mask", 16),
                    ("bits_paddr", "io_sta_storeAddrIn_0_bits_paddr", 48),
                    ("bits_tlbMiss", "io_sta_storeAddrIn_0_bits_tlbMiss", 1),
                    ("bits_uop_ftqOffset", "io_sta_storeAddrIn_0_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_sta_storeAddrIn_0_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_sta_storeAddrIn_0_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_isRVC", "io_sta_storeAddrIn_0_bits_uop_isRVC", 1),
                    ("bits_uop_robIdx_flag", "io_sta_storeAddrIn_0_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_sta_storeAddrIn_0_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_sta_storeAddrIn_0_bits_uop_robIdx_value", 8),
                    ("bits_wlineflag", "io_sta_storeAddrIn_0_bits_wlineflag", 1),
                    ("valid", "io_sta_storeAddrIn_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_mask", "io_sta_storeAddrIn_1_bits_mask", 16),
                    ("bits_paddr", "io_sta_storeAddrIn_1_bits_paddr", 48),
                    ("bits_tlbMiss", "io_sta_storeAddrIn_1_bits_tlbMiss", 1),
                    ("bits_uop_ftqOffset", "io_sta_storeAddrIn_1_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_sta_storeAddrIn_1_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_sta_storeAddrIn_1_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_isRVC", "io_sta_storeAddrIn_1_bits_uop_isRVC", 1),
                    ("bits_uop_robIdx_flag", "io_sta_storeAddrIn_1_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_sta_storeAddrIn_1_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_sta_storeAddrIn_1_bits_uop_robIdx_value", 8),
                    ("bits_wlineflag", "io_sta_storeAddrIn_1_bits_wlineflag", 1),
                    ("valid", "io_sta_storeAddrIn_1_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="storeDataIn",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_sqIdx_first_flag", "io_std_storeDataIn_0_bits_sqIdx_first_flag", 1),
                    ("bits_sqIdx_second_flag", "io_std_storeDataIn_0_bits_sqIdx_second_flag", 1),
                    ("bits_sqIdx_value", "io_std_storeDataIn_0_bits_sqIdx_value", 6),
                    ("valid", "io_std_storeDataIn_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_sqIdx_first_flag", "io_std_storeDataIn_1_bits_sqIdx_first_flag", 1),
                    ("bits_sqIdx_second_flag", "io_std_storeDataIn_1_bits_sqIdx_second_flag", 1),
                    ("bits_sqIdx_value", "io_std_storeDataIn_1_bits_sqIdx_value", 6),
                    ("valid", "io_std_storeDataIn_1_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="sq",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("physicalUpperSqIdx_first_flag", "io_sq_physicalUpperSqIdx_first_flag", 1),
                    ("physicalUpperSqIdx_second_flag", "io_sq_physicalUpperSqIdx_second_flag", 1),
                    ("physicalUpperSqIdx_value", "io_sq_physicalUpperSqIdx_value", 6),
                    ("sqDeqPtr_first_flag", "io_sq_sqDeqPtr_first_flag", 1),
                    ("sqDeqPtr_second_flag", "io_sq_sqDeqPtr_second_flag", 1),
                    ("sqDeqPtr_value", "io_sq_sqDeqPtr_value", 6),
                    ("sqEmpty", "io_sq_sqEmpty", 1),
                    ("stAddrReadySqPtr_first_flag", "io_sq_stAddrReadySqPtr_first_flag", 1),
                    ("stAddrReadySqPtr_second_flag", "io_sq_stAddrReadySqPtr_second_flag", 1),
                    ("stAddrReadySqPtr_value", "io_sq_stAddrReadySqPtr_value", 6),
                    ("stAddrReadyVec_0", "io_sq_stAddrReadyVec_0", 1),
                    ("stAddrReadyVec_1", "io_sq_stAddrReadyVec_1", 1),
                    ("stAddrReadyVec_10", "io_sq_stAddrReadyVec_10", 1),
                    ("stAddrReadyVec_11", "io_sq_stAddrReadyVec_11", 1),
                    ("stAddrReadyVec_12", "io_sq_stAddrReadyVec_12", 1),
                    ("stAddrReadyVec_13", "io_sq_stAddrReadyVec_13", 1),
                    ("stAddrReadyVec_14", "io_sq_stAddrReadyVec_14", 1),
                    ("stAddrReadyVec_15", "io_sq_stAddrReadyVec_15", 1),
                    ("stAddrReadyVec_16", "io_sq_stAddrReadyVec_16", 1),
                    ("stAddrReadyVec_17", "io_sq_stAddrReadyVec_17", 1),
                    ("stAddrReadyVec_18", "io_sq_stAddrReadyVec_18", 1),
                    ("stAddrReadyVec_19", "io_sq_stAddrReadyVec_19", 1),
                    ("stAddrReadyVec_2", "io_sq_stAddrReadyVec_2", 1),
                    ("stAddrReadyVec_20", "io_sq_stAddrReadyVec_20", 1),
                    ("stAddrReadyVec_21", "io_sq_stAddrReadyVec_21", 1),
                    ("stAddrReadyVec_22", "io_sq_stAddrReadyVec_22", 1),
                    ("stAddrReadyVec_23", "io_sq_stAddrReadyVec_23", 1),
                    ("stAddrReadyVec_24", "io_sq_stAddrReadyVec_24", 1),
                    ("stAddrReadyVec_25", "io_sq_stAddrReadyVec_25", 1),
                    ("stAddrReadyVec_26", "io_sq_stAddrReadyVec_26", 1),
                    ("stAddrReadyVec_27", "io_sq_stAddrReadyVec_27", 1),
                    ("stAddrReadyVec_28", "io_sq_stAddrReadyVec_28", 1),
                    ("stAddrReadyVec_29", "io_sq_stAddrReadyVec_29", 1),
                    ("stAddrReadyVec_3", "io_sq_stAddrReadyVec_3", 1),
                    ("stAddrReadyVec_30", "io_sq_stAddrReadyVec_30", 1),
                    ("stAddrReadyVec_31", "io_sq_stAddrReadyVec_31", 1),
                    ("stAddrReadyVec_32", "io_sq_stAddrReadyVec_32", 1),
                    ("stAddrReadyVec_33", "io_sq_stAddrReadyVec_33", 1),
                    ("stAddrReadyVec_34", "io_sq_stAddrReadyVec_34", 1),
                    ("stAddrReadyVec_35", "io_sq_stAddrReadyVec_35", 1),
                    ("stAddrReadyVec_36", "io_sq_stAddrReadyVec_36", 1),
                    ("stAddrReadyVec_37", "io_sq_stAddrReadyVec_37", 1),
                    ("stAddrReadyVec_38", "io_sq_stAddrReadyVec_38", 1),
                    ("stAddrReadyVec_39", "io_sq_stAddrReadyVec_39", 1),
                    ("stAddrReadyVec_4", "io_sq_stAddrReadyVec_4", 1),
                    ("stAddrReadyVec_40", "io_sq_stAddrReadyVec_40", 1),
                    ("stAddrReadyVec_41", "io_sq_stAddrReadyVec_41", 1),
                    ("stAddrReadyVec_42", "io_sq_stAddrReadyVec_42", 1),
                    ("stAddrReadyVec_43", "io_sq_stAddrReadyVec_43", 1),
                    ("stAddrReadyVec_44", "io_sq_stAddrReadyVec_44", 1),
                    ("stAddrReadyVec_45", "io_sq_stAddrReadyVec_45", 1),
                    ("stAddrReadyVec_46", "io_sq_stAddrReadyVec_46", 1),
                    ("stAddrReadyVec_47", "io_sq_stAddrReadyVec_47", 1),
                    ("stAddrReadyVec_48", "io_sq_stAddrReadyVec_48", 1),
                    ("stAddrReadyVec_49", "io_sq_stAddrReadyVec_49", 1),
                    ("stAddrReadyVec_5", "io_sq_stAddrReadyVec_5", 1),
                    ("stAddrReadyVec_50", "io_sq_stAddrReadyVec_50", 1),
                    ("stAddrReadyVec_51", "io_sq_stAddrReadyVec_51", 1),
                    ("stAddrReadyVec_52", "io_sq_stAddrReadyVec_52", 1),
                    ("stAddrReadyVec_53", "io_sq_stAddrReadyVec_53", 1),
                    ("stAddrReadyVec_54", "io_sq_stAddrReadyVec_54", 1),
                    ("stAddrReadyVec_55", "io_sq_stAddrReadyVec_55", 1),
                    ("stAddrReadyVec_56", "io_sq_stAddrReadyVec_56", 1),
                    ("stAddrReadyVec_57", "io_sq_stAddrReadyVec_57", 1),
                    ("stAddrReadyVec_58", "io_sq_stAddrReadyVec_58", 1),
                    ("stAddrReadyVec_59", "io_sq_stAddrReadyVec_59", 1),
                    ("stAddrReadyVec_6", "io_sq_stAddrReadyVec_6", 1),
                    ("stAddrReadyVec_60", "io_sq_stAddrReadyVec_60", 1),
                    ("stAddrReadyVec_61", "io_sq_stAddrReadyVec_61", 1),
                    ("stAddrReadyVec_62", "io_sq_stAddrReadyVec_62", 1),
                    ("stAddrReadyVec_63", "io_sq_stAddrReadyVec_63", 1),
                    ("stAddrReadyVec_7", "io_sq_stAddrReadyVec_7", 1),
                    ("stAddrReadyVec_8", "io_sq_stAddrReadyVec_8", 1),
                    ("stAddrReadyVec_9", "io_sq_stAddrReadyVec_9", 1),
                    ("stDataReadySqPtr_first_flag", "io_sq_stDataReadySqPtr_first_flag", 1),
                    ("stDataReadySqPtr_second_flag", "io_sq_stDataReadySqPtr_second_flag", 1),
                    ("stDataReadySqPtr_value", "io_sq_stDataReadySqPtr_value", 6),
                    ("stDataReadyVec_0", "io_sq_stDataReadyVec_0", 1),
                    ("stDataReadyVec_1", "io_sq_stDataReadyVec_1", 1),
                    ("stDataReadyVec_10", "io_sq_stDataReadyVec_10", 1),
                    ("stDataReadyVec_11", "io_sq_stDataReadyVec_11", 1),
                    ("stDataReadyVec_12", "io_sq_stDataReadyVec_12", 1),
                    ("stDataReadyVec_13", "io_sq_stDataReadyVec_13", 1),
                    ("stDataReadyVec_14", "io_sq_stDataReadyVec_14", 1),
                    ("stDataReadyVec_15", "io_sq_stDataReadyVec_15", 1),
                    ("stDataReadyVec_16", "io_sq_stDataReadyVec_16", 1),
                    ("stDataReadyVec_17", "io_sq_stDataReadyVec_17", 1),
                    ("stDataReadyVec_18", "io_sq_stDataReadyVec_18", 1),
                    ("stDataReadyVec_19", "io_sq_stDataReadyVec_19", 1),
                    ("stDataReadyVec_2", "io_sq_stDataReadyVec_2", 1),
                    ("stDataReadyVec_20", "io_sq_stDataReadyVec_20", 1),
                    ("stDataReadyVec_21", "io_sq_stDataReadyVec_21", 1),
                    ("stDataReadyVec_22", "io_sq_stDataReadyVec_22", 1),
                    ("stDataReadyVec_23", "io_sq_stDataReadyVec_23", 1),
                    ("stDataReadyVec_24", "io_sq_stDataReadyVec_24", 1),
                    ("stDataReadyVec_25", "io_sq_stDataReadyVec_25", 1),
                    ("stDataReadyVec_26", "io_sq_stDataReadyVec_26", 1),
                    ("stDataReadyVec_27", "io_sq_stDataReadyVec_27", 1),
                    ("stDataReadyVec_28", "io_sq_stDataReadyVec_28", 1),
                    ("stDataReadyVec_29", "io_sq_stDataReadyVec_29", 1),
                    ("stDataReadyVec_3", "io_sq_stDataReadyVec_3", 1),
                    ("stDataReadyVec_30", "io_sq_stDataReadyVec_30", 1),
                    ("stDataReadyVec_31", "io_sq_stDataReadyVec_31", 1),
                    ("stDataReadyVec_32", "io_sq_stDataReadyVec_32", 1),
                    ("stDataReadyVec_33", "io_sq_stDataReadyVec_33", 1),
                    ("stDataReadyVec_34", "io_sq_stDataReadyVec_34", 1),
                    ("stDataReadyVec_35", "io_sq_stDataReadyVec_35", 1),
                    ("stDataReadyVec_36", "io_sq_stDataReadyVec_36", 1),
                    ("stDataReadyVec_37", "io_sq_stDataReadyVec_37", 1),
                    ("stDataReadyVec_38", "io_sq_stDataReadyVec_38", 1),
                    ("stDataReadyVec_39", "io_sq_stDataReadyVec_39", 1),
                    ("stDataReadyVec_4", "io_sq_stDataReadyVec_4", 1),
                    ("stDataReadyVec_40", "io_sq_stDataReadyVec_40", 1),
                    ("stDataReadyVec_41", "io_sq_stDataReadyVec_41", 1),
                    ("stDataReadyVec_42", "io_sq_stDataReadyVec_42", 1),
                    ("stDataReadyVec_43", "io_sq_stDataReadyVec_43", 1),
                    ("stDataReadyVec_44", "io_sq_stDataReadyVec_44", 1),
                    ("stDataReadyVec_45", "io_sq_stDataReadyVec_45", 1),
                    ("stDataReadyVec_46", "io_sq_stDataReadyVec_46", 1),
                    ("stDataReadyVec_47", "io_sq_stDataReadyVec_47", 1),
                    ("stDataReadyVec_48", "io_sq_stDataReadyVec_48", 1),
                    ("stDataReadyVec_49", "io_sq_stDataReadyVec_49", 1),
                    ("stDataReadyVec_5", "io_sq_stDataReadyVec_5", 1),
                    ("stDataReadyVec_50", "io_sq_stDataReadyVec_50", 1),
                    ("stDataReadyVec_51", "io_sq_stDataReadyVec_51", 1),
                    ("stDataReadyVec_52", "io_sq_stDataReadyVec_52", 1),
                    ("stDataReadyVec_53", "io_sq_stDataReadyVec_53", 1),
                    ("stDataReadyVec_54", "io_sq_stDataReadyVec_54", 1),
                    ("stDataReadyVec_55", "io_sq_stDataReadyVec_55", 1),
                    ("stDataReadyVec_56", "io_sq_stDataReadyVec_56", 1),
                    ("stDataReadyVec_57", "io_sq_stDataReadyVec_57", 1),
                    ("stDataReadyVec_58", "io_sq_stDataReadyVec_58", 1),
                    ("stDataReadyVec_59", "io_sq_stDataReadyVec_59", 1),
                    ("stDataReadyVec_6", "io_sq_stDataReadyVec_6", 1),
                    ("stDataReadyVec_60", "io_sq_stDataReadyVec_60", 1),
                    ("stDataReadyVec_61", "io_sq_stDataReadyVec_61", 1),
                    ("stDataReadyVec_62", "io_sq_stDataReadyVec_62", 1),
                    ("stDataReadyVec_63", "io_sq_stDataReadyVec_63", 1),
                    ("stDataReadyVec_7", "io_sq_stDataReadyVec_7", 1),
                    ("stDataReadyVec_8", "io_sq_stDataReadyVec_8", 1),
                    ("stDataReadyVec_9", "io_sq_stDataReadyVec_9", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="bypass_req",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_isMMIOReplay", "io_bypass_0_s0Req_bits_isMMIOReplay", 1),
                    ("bits_isNCReplay", "io_bypass_0_s0Req_bits_isNCReplay", 1),
                    ("bits_lqIdx_flag", "io_bypass_0_s0Req_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_bypass_0_s0Req_bits_lqIdx_value", 7),
                    ("valid", "io_bypass_0_s0Req_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_isMMIOReplay", "io_bypass_1_s0Req_bits_isMMIOReplay", 1),
                    ("bits_isNCReplay", "io_bypass_1_s0Req_bits_isNCReplay", 1),
                    ("bits_lqIdx_flag", "io_bypass_1_s0Req_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_bypass_1_s0Req_bits_lqIdx_value", 7),
                    ("valid", "io_bypass_1_s0Req_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_isMMIOReplay", "io_bypass_2_s0Req_bits_isMMIOReplay", 1),
                    ("bits_isNCReplay", "io_bypass_2_s0Req_bits_isNCReplay", 1),
                    ("bits_lqIdx_flag", "io_bypass_2_s0Req_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_bypass_2_s0Req_bits_lqIdx_value", 7),
                    ("valid", "io_bypass_2_s0Req_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="bypass_s1",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_paddr", "io_bypass_0_s1Resp_bits_paddr", 48),
                    ("valid", "io_bypass_0_s1Resp_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_paddr", "io_bypass_1_s1Resp_bits_paddr", 48),
                    ("valid", "io_bypass_1_s1Resp_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_paddr", "io_bypass_2_s1Resp_bits_paddr", 48),
                    ("valid", "io_bypass_2_s1Resp_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="bypass_s2",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_data", "io_bypass_0_s2Resp_bits_data", 128),
                    ("bits_derr", "io_bypass_0_s2Resp_bits_derr", 1),
                    ("bits_nderr", "io_bypass_0_s2Resp_bits_nderr", 1),
                    ("valid", "io_bypass_0_s2Resp_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_data", "io_bypass_1_s2Resp_bits_data", 128),
                    ("bits_derr", "io_bypass_1_s2Resp_bits_derr", 1),
                    ("bits_nderr", "io_bypass_1_s2Resp_bits_nderr", 1),
                    ("valid", "io_bypass_1_s2Resp_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_data", "io_bypass_2_s2Resp_bits_data", 128),
                    ("bits_derr", "io_bypass_2_s2Resp_bits_derr", 1),
                    ("bits_nderr", "io_bypass_2_s2Resp_bits_nderr", 1),
                    ("valid", "io_bypass_2_s2Resp_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lrqAlloc",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_lqIdx_flag", "io_lrqAlloc_0_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_lrqAlloc_0_bits_lqIdx_value", 7),
                    ("bits_robIdx_flag", "io_lrqAlloc_0_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_lrqAlloc_0_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_lrqAlloc_0_bits_robIdx_value", 8),
                    ("valid", "io_lrqAlloc_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_lqIdx_flag", "io_lrqAlloc_1_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_lrqAlloc_1_bits_lqIdx_value", 7),
                    ("bits_robIdx_flag", "io_lrqAlloc_1_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_lrqAlloc_1_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_lrqAlloc_1_bits_robIdx_value", 8),
                    ("valid", "io_lrqAlloc_1_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_lqIdx_flag", "io_lrqAlloc_2_bits_lqIdx_flag", 1),
                    ("bits_lqIdx_value", "io_lrqAlloc_2_bits_lqIdx_value", 7),
                    ("bits_robIdx_flag", "io_lrqAlloc_2_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_lrqAlloc_2_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_lrqAlloc_2_bits_robIdx_value", 8),
                    ("valid", "io_lrqAlloc_2_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lrqAllocIndex",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("index", "io_lrqAllocIndex_0", 6),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("index", "io_lrqAllocIndex_1", 6),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("index", "io_lrqAllocIndex_2", 6),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lrqCreditUpdate",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("borrowAllowed", "io_lrqCreditUpdate_borrowAllowed", 1),
                    ("returned", "io_lrqCreditUpdate_returned", 2),
                    ("snapshot_bits", "io_lrqCreditUpdate_snapshot_bits", 6),
                    ("snapshot_valid", "io_lrqCreditUpdate_snapshot_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="replay_ready",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("ready", "io_replay_0_ready", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("ready", "io_replay_1_ready", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("ready", "io_replay_2_ready", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="replay",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_accessType_instrType", "io_replay_0_bits_accessType_instrType", 3),
                    ("bits_entrance", "io_replay_0_bits_entrance", 8),
                    ("bits_forwardDChannel", "io_replay_0_bits_forwardDChannel", 1),
                    ("bits_fullva", "io_replay_0_bits_fullva", 64),
                    ("bits_mask", "io_replay_0_bits_mask", 16),
                    ("bits_mshrId", "io_replay_0_bits_mshrId", 4),
                    ("bits_ncReplay", "io_replay_0_bits_ncReplay", 1),
                    ("bits_replayQueueIdx", "io_replay_0_bits_replayQueueIdx", 6),
                    ("bits_size", "io_replay_0_bits_size", 3),
                    ("bits_uncacheReplay", "io_replay_0_bits_uncacheReplay", 1),
                    ("bits_uop_exceptionVec_15", "io_replay_0_bits_uop_exceptionVec_15", 1),
                    ("bits_uop_exceptionVec_19", "io_replay_0_bits_uop_exceptionVec_19", 1),
                    ("bits_uop_exceptionVec_23", "io_replay_0_bits_uop_exceptionVec_23", 1),
                    ("bits_uop_exceptionVec_6", "io_replay_0_bits_uop_exceptionVec_6", 1),
                    ("bits_uop_exceptionVec_7", "io_replay_0_bits_uop_exceptionVec_7", 1),
                    ("bits_uop_fpWen", "io_replay_0_bits_uop_fpWen", 1),
                    ("bits_uop_ftqOffset", "io_replay_0_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_replay_0_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_replay_0_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_fuOpType", "io_replay_0_bits_uop_fuOpType", 12),
                    ("bits_uop_isRVC", "io_replay_0_bits_uop_isRVC", 1),
                    ("bits_uop_loadWaitBit", "io_replay_0_bits_uop_loadWaitBit", 1),
                    ("bits_uop_loadWaitStrict", "io_replay_0_bits_uop_loadWaitStrict", 1),
                    ("bits_uop_lqIdx_flag", "io_replay_0_bits_uop_lqIdx_flag", 1),
                    ("bits_uop_lqIdx_value", "io_replay_0_bits_uop_lqIdx_value", 7),
                    ("bits_uop_pdest", "io_replay_0_bits_uop_pdest", 8),
                    ("bits_uop_rfWen", "io_replay_0_bits_uop_rfWen", 1),
                    ("bits_uop_robIdx_flag", "io_replay_0_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_replay_0_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_replay_0_bits_uop_robIdx_value", 8),
                    ("bits_uop_sqIdx_first_flag", "io_replay_0_bits_uop_sqIdx_first_flag", 1),
                    ("bits_uop_sqIdx_second_flag", "io_replay_0_bits_uop_sqIdx_second_flag", 1),
                    ("bits_uop_sqIdx_value", "io_replay_0_bits_uop_sqIdx_value", 6),
                    ("bits_uop_storeSetHit", "io_replay_0_bits_uop_storeSetHit", 1),
                    ("bits_uop_v0Wen", "io_replay_0_bits_uop_v0Wen", 1),
                    ("bits_uop_vecWen", "io_replay_0_bits_uop_vecWen", 1),
                    ("bits_uop_waitSqIdx_first_flag", "io_replay_0_bits_uop_waitSqIdx_first_flag", 1),
                    ("bits_uop_waitSqIdx_second_flag", "io_replay_0_bits_uop_waitSqIdx_second_flag", 1),
                    ("bits_uop_waitSqIdx_value", "io_replay_0_bits_uop_waitSqIdx_value", 6),
                    ("bits_vaddr", "io_replay_0_bits_vaddr", 50),
                    ("valid", "io_replay_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_accessType_instrType", "io_replay_1_bits_accessType_instrType", 3),
                    ("bits_entrance", "io_replay_1_bits_entrance", 8),
                    ("bits_forwardDChannel", "io_replay_1_bits_forwardDChannel", 1),
                    ("bits_fullva", "io_replay_1_bits_fullva", 64),
                    ("bits_mask", "io_replay_1_bits_mask", 16),
                    ("bits_mshrId", "io_replay_1_bits_mshrId", 4),
                    ("bits_ncReplay", "io_replay_1_bits_ncReplay", 1),
                    ("bits_replayQueueIdx", "io_replay_1_bits_replayQueueIdx", 6),
                    ("bits_size", "io_replay_1_bits_size", 3),
                    ("bits_uncacheReplay", "io_replay_1_bits_uncacheReplay", 1),
                    ("bits_uop_exceptionVec_15", "io_replay_1_bits_uop_exceptionVec_15", 1),
                    ("bits_uop_exceptionVec_19", "io_replay_1_bits_uop_exceptionVec_19", 1),
                    ("bits_uop_exceptionVec_23", "io_replay_1_bits_uop_exceptionVec_23", 1),
                    ("bits_uop_exceptionVec_6", "io_replay_1_bits_uop_exceptionVec_6", 1),
                    ("bits_uop_exceptionVec_7", "io_replay_1_bits_uop_exceptionVec_7", 1),
                    ("bits_uop_fpWen", "io_replay_1_bits_uop_fpWen", 1),
                    ("bits_uop_ftqOffset", "io_replay_1_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_replay_1_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_replay_1_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_fuOpType", "io_replay_1_bits_uop_fuOpType", 12),
                    ("bits_uop_isRVC", "io_replay_1_bits_uop_isRVC", 1),
                    ("bits_uop_loadWaitBit", "io_replay_1_bits_uop_loadWaitBit", 1),
                    ("bits_uop_loadWaitStrict", "io_replay_1_bits_uop_loadWaitStrict", 1),
                    ("bits_uop_lqIdx_flag", "io_replay_1_bits_uop_lqIdx_flag", 1),
                    ("bits_uop_lqIdx_value", "io_replay_1_bits_uop_lqIdx_value", 7),
                    ("bits_uop_pdest", "io_replay_1_bits_uop_pdest", 8),
                    ("bits_uop_rfWen", "io_replay_1_bits_uop_rfWen", 1),
                    ("bits_uop_robIdx_flag", "io_replay_1_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_replay_1_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_replay_1_bits_uop_robIdx_value", 8),
                    ("bits_uop_sqIdx_first_flag", "io_replay_1_bits_uop_sqIdx_first_flag", 1),
                    ("bits_uop_sqIdx_second_flag", "io_replay_1_bits_uop_sqIdx_second_flag", 1),
                    ("bits_uop_sqIdx_value", "io_replay_1_bits_uop_sqIdx_value", 6),
                    ("bits_uop_storeSetHit", "io_replay_1_bits_uop_storeSetHit", 1),
                    ("bits_uop_v0Wen", "io_replay_1_bits_uop_v0Wen", 1),
                    ("bits_uop_vecWen", "io_replay_1_bits_uop_vecWen", 1),
                    ("bits_uop_waitSqIdx_first_flag", "io_replay_1_bits_uop_waitSqIdx_first_flag", 1),
                    ("bits_uop_waitSqIdx_second_flag", "io_replay_1_bits_uop_waitSqIdx_second_flag", 1),
                    ("bits_uop_waitSqIdx_value", "io_replay_1_bits_uop_waitSqIdx_value", 6),
                    ("bits_vaddr", "io_replay_1_bits_vaddr", 50),
                    ("valid", "io_replay_1_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_accessType_instrType", "io_replay_2_bits_accessType_instrType", 3),
                    ("bits_entrance", "io_replay_2_bits_entrance", 8),
                    ("bits_forwardDChannel", "io_replay_2_bits_forwardDChannel", 1),
                    ("bits_fullva", "io_replay_2_bits_fullva", 64),
                    ("bits_mask", "io_replay_2_bits_mask", 16),
                    ("bits_mshrId", "io_replay_2_bits_mshrId", 4),
                    ("bits_ncReplay", "io_replay_2_bits_ncReplay", 1),
                    ("bits_replayQueueIdx", "io_replay_2_bits_replayQueueIdx", 6),
                    ("bits_size", "io_replay_2_bits_size", 3),
                    ("bits_uncacheReplay", "io_replay_2_bits_uncacheReplay", 1),
                    ("bits_uop_exceptionVec_15", "io_replay_2_bits_uop_exceptionVec_15", 1),
                    ("bits_uop_exceptionVec_19", "io_replay_2_bits_uop_exceptionVec_19", 1),
                    ("bits_uop_exceptionVec_23", "io_replay_2_bits_uop_exceptionVec_23", 1),
                    ("bits_uop_exceptionVec_6", "io_replay_2_bits_uop_exceptionVec_6", 1),
                    ("bits_uop_exceptionVec_7", "io_replay_2_bits_uop_exceptionVec_7", 1),
                    ("bits_uop_fpWen", "io_replay_2_bits_uop_fpWen", 1),
                    ("bits_uop_ftqOffset", "io_replay_2_bits_uop_ftqOffset", 5),
                    ("bits_uop_ftqPtr_flag", "io_replay_2_bits_uop_ftqPtr_flag", 1),
                    ("bits_uop_ftqPtr_value", "io_replay_2_bits_uop_ftqPtr_value", 6),
                    ("bits_uop_fuOpType", "io_replay_2_bits_uop_fuOpType", 12),
                    ("bits_uop_isRVC", "io_replay_2_bits_uop_isRVC", 1),
                    ("bits_uop_loadWaitBit", "io_replay_2_bits_uop_loadWaitBit", 1),
                    ("bits_uop_loadWaitStrict", "io_replay_2_bits_uop_loadWaitStrict", 1),
                    ("bits_uop_lqIdx_flag", "io_replay_2_bits_uop_lqIdx_flag", 1),
                    ("bits_uop_lqIdx_value", "io_replay_2_bits_uop_lqIdx_value", 7),
                    ("bits_uop_pdest", "io_replay_2_bits_uop_pdest", 8),
                    ("bits_uop_rfWen", "io_replay_2_bits_uop_rfWen", 1),
                    ("bits_uop_robIdx_flag", "io_replay_2_bits_uop_robIdx_flag", 1),
                    ("bits_uop_robIdx_isFormer", "io_replay_2_bits_uop_robIdx_isFormer", 1),
                    ("bits_uop_robIdx_value", "io_replay_2_bits_uop_robIdx_value", 8),
                    ("bits_uop_sqIdx_first_flag", "io_replay_2_bits_uop_sqIdx_first_flag", 1),
                    ("bits_uop_sqIdx_second_flag", "io_replay_2_bits_uop_sqIdx_second_flag", 1),
                    ("bits_uop_sqIdx_value", "io_replay_2_bits_uop_sqIdx_value", 6),
                    ("bits_uop_storeSetHit", "io_replay_2_bits_uop_storeSetHit", 1),
                    ("bits_uop_v0Wen", "io_replay_2_bits_uop_v0Wen", 1),
                    ("bits_uop_vecWen", "io_replay_2_bits_uop_vecWen", 1),
                    ("bits_uop_waitSqIdx_first_flag", "io_replay_2_bits_uop_waitSqIdx_first_flag", 1),
                    ("bits_uop_waitSqIdx_second_flag", "io_replay_2_bits_uop_waitSqIdx_second_flag", 1),
                    ("bits_uop_waitSqIdx_value", "io_replay_2_bits_uop_waitSqIdx_value", 6),
                    ("bits_vaddr", "io_replay_2_bits_vaddr", 50),
                    ("valid", "io_replay_2_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="loadWakeup",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_mshrId", "io_loadWakeup_0_bits_mshrId", 4),
                    ("valid", "io_loadWakeup_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_mshrId", "io_loadWakeup_1_bits_mshrId", 4),
                    ("valid", "io_loadWakeup_1_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="release",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_paddr", "io_release_bits_paddr", 48),
                    ("valid", "io_release_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="nuke_rollback",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_ftqIdx_flag", "io_nuke_rollback_0_bits_ftqIdx_flag", 1),
                    ("bits_ftqIdx_value", "io_nuke_rollback_0_bits_ftqIdx_value", 6),
                    ("bits_ftqOffset", "io_nuke_rollback_0_bits_ftqOffset", 5),
                    ("bits_isRVC", "io_nuke_rollback_0_bits_isRVC", 1),
                    ("bits_robIdx_flag", "io_nuke_rollback_0_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_nuke_rollback_0_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_nuke_rollback_0_bits_robIdx_value", 8),
                    ("bits_stFtqIdx_flag", "io_nuke_rollback_0_bits_stFtqIdx_flag", 1),
                    ("bits_stFtqIdx_value", "io_nuke_rollback_0_bits_stFtqIdx_value", 6),
                    ("bits_stFtqOffset", "io_nuke_rollback_0_bits_stFtqOffset", 5),
                    ("bits_stIsRVC", "io_nuke_rollback_0_bits_stIsRVC", 1),
                    ("valid", "io_nuke_rollback_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_ftqIdx_flag", "io_nuke_rollback_1_bits_ftqIdx_flag", 1),
                    ("bits_ftqIdx_value", "io_nuke_rollback_1_bits_ftqIdx_value", 6),
                    ("bits_ftqOffset", "io_nuke_rollback_1_bits_ftqOffset", 5),
                    ("bits_isRVC", "io_nuke_rollback_1_bits_isRVC", 1),
                    ("bits_robIdx_flag", "io_nuke_rollback_1_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_nuke_rollback_1_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_nuke_rollback_1_bits_robIdx_value", 8),
                    ("bits_stFtqIdx_flag", "io_nuke_rollback_1_bits_stFtqIdx_flag", 1),
                    ("bits_stFtqIdx_value", "io_nuke_rollback_1_bits_stFtqIdx_value", 6),
                    ("bits_stFtqOffset", "io_nuke_rollback_1_bits_stFtqOffset", 5),
                    ("bits_stIsRVC", "io_nuke_rollback_1_bits_stIsRVC", 1),
                    ("valid", "io_nuke_rollback_1_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="nack_rollback",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_ftqIdx_flag", "io_nack_rollback_0_bits_ftqIdx_flag", 1),
                    ("bits_ftqIdx_value", "io_nack_rollback_0_bits_ftqIdx_value", 6),
                    ("bits_ftqOffset", "io_nack_rollback_0_bits_ftqOffset", 5),
                    ("bits_isRVC", "io_nack_rollback_0_bits_isRVC", 1),
                    ("bits_level", "io_nack_rollback_0_bits_level", 1),
                    ("bits_robIdx_flag", "io_nack_rollback_0_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_nack_rollback_0_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_nack_rollback_0_bits_robIdx_value", 8),
                    ("valid", "io_nack_rollback_0_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="rob_ctrl",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("headIsLoad", "io_rob_headIsLoad", 1),
                    ("pendingPtr_flag", "io_rob_pendingPtr_flag", 1),
                    ("pendingPtr_isFormer", "io_rob_pendingPtr_isFormer", 1),
                    ("pendingPtr_value", "io_rob_pendingPtr_value", 8),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="rob_mmioBusy",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("mmioBusy", "io_rob_mmioBusy", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="uncache_req_ready",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("ready", "io_uncache_req_ready", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="uncache_req",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_addr", "io_uncache_req_bits_addr", 48),
                    ("bits_cmd", "io_uncache_req_bits_cmd", 5),
                    ("bits_data", "io_uncache_req_bits_data", 64),
                    ("bits_id", "io_uncache_req_bits_id", 7),
                    ("bits_mask", "io_uncache_req_bits_mask", 8),
                    ("bits_memBackTypeMM", "io_uncache_req_bits_memBackTypeMM", 1),
                    ("bits_nc", "io_uncache_req_bits_nc", 1),
                    ("bits_robIdx_flag", "io_uncache_req_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_uncache_req_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_uncache_req_bits_robIdx_value", 8),
                    ("bits_vaddr", "io_uncache_req_bits_vaddr", 50),
                    ("valid", "io_uncache_req_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="uncache_idResp",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_mid", "io_uncache_idResp_bits_mid", 7),
                    ("bits_sid", "io_uncache_idResp_bits_sid", 4),
                    ("valid", "io_uncache_idResp_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="uncache_resp",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_data", "io_uncache_resp_bits_data", 64),
                    ("bits_error", "io_uncache_resp_bits_error", 1),
                    ("bits_id", "io_uncache_resp_bits_id", 4),
                    ("bits_nderr", "io_uncache_resp_bits_nderr", 1),
                    ("valid", "io_uncache_resp_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="exceptionInfo",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_exceptionVec_13", "io_exceptionInfo_bits_exceptionVec_13", 1),
                    ("bits_exceptionVec_15", "io_exceptionInfo_bits_exceptionVec_15", 1),
                    ("bits_exceptionVec_19", "io_exceptionInfo_bits_exceptionVec_19", 1),
                    ("bits_exceptionVec_21", "io_exceptionInfo_bits_exceptionVec_21", 1),
                    ("bits_exceptionVec_23", "io_exceptionInfo_bits_exceptionVec_23", 1),
                    ("bits_exceptionVec_3", "io_exceptionInfo_bits_exceptionVec_3", 1),
                    ("bits_exceptionVec_4", "io_exceptionInfo_bits_exceptionVec_4", 1),
                    ("bits_exceptionVec_5", "io_exceptionInfo_bits_exceptionVec_5", 1),
                    ("bits_exceptionVec_6", "io_exceptionInfo_bits_exceptionVec_6", 1),
                    ("bits_exceptionVec_7", "io_exceptionInfo_bits_exceptionVec_7", 1),
                    ("bits_gpaddr", "io_exceptionInfo_bits_gpaddr", 64),
                    ("bits_isForVSnonLeafPTE", "io_exceptionInfo_bits_isForVSnonLeafPTE", 1),
                    ("bits_isHyper", "io_exceptionInfo_bits_isHyper", 1),
                    ("bits_robIdx_flag", "io_exceptionInfo_bits_robIdx_flag", 1),
                    ("bits_robIdx_isFormer", "io_exceptionInfo_bits_robIdx_isFormer", 1),
                    ("bits_robIdx_value", "io_exceptionInfo_bits_robIdx_value", 8),
                    ("bits_vaddr", "io_exceptionInfo_bits_vaddr", 64),
                    ("valid", "io_exceptionInfo_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lqDeq",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits", "io_lqDeq_bits", 4),
                    ("valid", "io_lqDeq_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lqRedirect",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_flag", "io_lqRedirect_bits_flag", 1),
                    ("bits_value", "io_lqRedirect_bits_value", 7),
                    ("valid", "io_lqRedirect_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lqRecoverStall",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("recoverStall", "io_lqRecoverStall", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="l2_hint",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_isKeyword", "io_l2_hint_0_bits_isKeyword", 1),
                    ("bits_sourceId", "io_l2_hint_0_bits_sourceId", 4),
                    ("valid", "io_l2_hint_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_isKeyword", "io_l2_hint_1_bits_isKeyword", 1),
                    ("bits_sourceId", "io_l2_hint_1_bits_sourceId", 4),
                    ("valid", "io_l2_hint_1_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="tlb_hint_resp",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_id", "io_tlb_hint_resp_bits_id", 4),
                    ("bits_replay_all", "io_tlb_hint_resp_bits_replay_all", 1),
                    ("valid", "io_tlb_hint_resp_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="fast_tlb_hint",
        direction="input",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_id", "io_fast_tlb_hint_bits_id", 4),
                    ("valid", "io_fast_tlb_hint_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="wakeupToLRQ",
        direction="input",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("bits_sqIdx_first_flag", "io_wakeupToLRQ_0_bits_sqIdx_first_flag", 1),
                    ("bits_sqIdx_second_flag", "io_wakeupToLRQ_0_bits_sqIdx_second_flag", 1),
                    ("bits_sqIdx_value", "io_wakeupToLRQ_0_bits_sqIdx_value", 6),
                    ("valid", "io_wakeupToLRQ_0_valid", 1),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("bits_sqIdx_first_flag", "io_wakeupToLRQ_1_bits_sqIdx_first_flag", 1),
                    ("bits_sqIdx_second_flag", "io_wakeupToLRQ_1_bits_sqIdx_second_flag", 1),
                    ("bits_sqIdx_value", "io_wakeupToLRQ_1_bits_sqIdx_value", 6),
                    ("valid", "io_wakeupToLRQ_1_valid", 1),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("bits_sqIdx_first_flag", "io_wakeupToLRQ_2_bits_sqIdx_first_flag", 1),
                    ("bits_sqIdx_second_flag", "io_wakeupToLRQ_2_bits_sqIdx_second_flag", 1),
                    ("bits_sqIdx_value", "io_wakeupToLRQ_2_bits_sqIdx_value", 6),
                    ("valid", "io_wakeupToLRQ_2_valid", 1),
                ),
            ),
            LaneSpec(
                index=3,
                fields=(
                    ("bits_sqIdx_first_flag", "io_wakeupToLRQ_3_bits_sqIdx_first_flag", 1),
                    ("bits_sqIdx_second_flag", "io_wakeupToLRQ_3_bits_sqIdx_second_flag", 1),
                    ("bits_sqIdx_value", "io_wakeupToLRQ_3_bits_sqIdx_value", 6),
                    ("valid", "io_wakeupToLRQ_3_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="mdpTrain",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("bits_ftqIdx_value", "io_mdpTrain_bits_ftqIdx_value", 6),
                    ("bits_ftqOffset", "io_mdpTrain_bits_ftqOffset", 5),
                    ("bits_isRVC", "io_mdpTrain_bits_isRVC", 1),
                    ("bits_stFtqIdx_value", "io_mdpTrain_bits_stFtqIdx_value", 6),
                    ("bits_stFtqOffset", "io_mdpTrain_bits_stFtqOffset", 5),
                    ("bits_stIsRVC", "io_mdpTrain_bits_stIsRVC", 1),
                    ("valid", "io_mdpTrain_valid", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="lqDeqPtr",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("flag", "io_lqDeqPtr_flag", 1),
                    ("value", "io_lqDeqPtr_value", 7),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="replayAllocate",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("valid", "io_replayAllocate", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="specialMode",
        direction="output",
        lanes=(
            LaneSpec(
                index=None,
                fields=(
                    ("valid", "io_specialMode", 1),
                ),
            ),
        ),
    ),
    ChannelSpec(
        name="perf",
        direction="output",
        lanes=(
            LaneSpec(
                index=0,
                fields=(
                    ("value", "io_perf_0_value", 6),
                ),
            ),
            LaneSpec(
                index=1,
                fields=(
                    ("value", "io_perf_1_value", 6),
                ),
            ),
            LaneSpec(
                index=2,
                fields=(
                    ("value", "io_perf_2_value", 6),
                ),
            ),
            LaneSpec(
                index=3,
                fields=(
                    ("value", "io_perf_3_value", 6),
                ),
            ),
            LaneSpec(
                index=4,
                fields=(
                    ("value", "io_perf_4_value", 6),
                ),
            ),
            LaneSpec(
                index=5,
                fields=(
                    ("value", "io_perf_5_value", 6),
                ),
            ),
            LaneSpec(
                index=6,
                fields=(
                    ("value", "io_perf_6_value", 6),
                ),
            ),
            LaneSpec(
                index=7,
                fields=(
                    ("value", "io_perf_7_value", 6),
                ),
            ),
            LaneSpec(
                index=8,
                fields=(
                    ("value", "io_perf_8_value", 6),
                ),
            ),
            LaneSpec(
                index=9,
                fields=(
                    ("value", "io_perf_9_value", 6),
                ),
            ),
            LaneSpec(
                index=10,
                fields=(
                    ("value", "io_perf_10_value", 6),
                ),
            ),
            LaneSpec(
                index=11,
                fields=(
                    ("value", "io_perf_11_value", 6),
                ),
            ),
            LaneSpec(
                index=12,
                fields=(
                    ("value", "io_perf_12_value", 6),
                ),
            ),
            LaneSpec(
                index=13,
                fields=(
                    ("value", "io_perf_13_value", 6),
                ),
            ),
            LaneSpec(
                index=14,
                fields=(
                    ("value", "io_perf_14_value", 6),
                ),
            ),
            LaneSpec(
                index=15,
                fields=(
                    ("value", "io_perf_15_value", 6),
                ),
            ),
            LaneSpec(
                index=16,
                fields=(
                    ("value", "io_perf_16_value", 6),
                ),
            ),
            LaneSpec(
                index=17,
                fields=(
                    ("value", "io_perf_17_value", 6),
                ),
            ),
            LaneSpec(
                index=18,
                fields=(
                    ("value", "io_perf_18_value", 6),
                ),
            ),
            LaneSpec(
                index=19,
                fields=(
                    ("value", "io_perf_19_value", 6),
                ),
            ),
            LaneSpec(
                index=20,
                fields=(
                    ("value", "io_perf_20_value", 6),
                ),
            ),
            LaneSpec(
                index=21,
                fields=(
                    ("value", "io_perf_21_value", 6),
                ),
            ),
            LaneSpec(
                index=22,
                fields=(
                    ("value", "io_perf_22_value", 6),
                ),
            ),
            LaneSpec(
                index=23,
                fields=(
                    ("value", "io_perf_23_value", 6),
                ),
            ),
            LaneSpec(
                index=24,
                fields=(
                    ("value", "io_perf_24_value", 6),
                ),
            ),
            LaneSpec(
                index=25,
                fields=(
                    ("value", "io_perf_25_value", 6),
                ),
            ),
            LaneSpec(
                index=26,
                fields=(
                    ("value", "io_perf_26_value", 6),
                ),
            ),
        ),
    ),
)


class LoadQueuePorts:
    """Bind, validate and own all real LoadQueue ports for one DUT."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.input_channels: dict[str, Bundle | tuple[Bundle, ...]] = {}
        self.output_channels: dict[str, Bundle | tuple[Bundle, ...]] = {}
        self.port_directions: dict[str, str] = {}
        self.spec_widths: dict[str, int] = {}
        self.port_widths: dict[str, int] = {}
        self._width_mismatches: list[WidthMismatch] = []
        self._port_owner: dict[str, str] = {}
        self._channel_by_name: dict[str, ChannelSpec] = {
            spec.name: spec for spec in CHANNEL_SPECS
        }
        self._bind_channels()
        self.width_mismatches: tuple[WidthMismatch, ...] = tuple(
            self._width_mismatches
        )
        self._input_views: dict[str, Bundle] = {}
        self._output_views: dict[str, Bundle] = {}
        for name, payload in self.input_channels.items():
            self._collect_views(
                self._input_views, name, payload, self._channel_by_name[name]
            )
        for name, payload in self.output_channels.items():
            self._collect_views(
                self._output_views, name, payload, self._channel_by_name[name]
            )
        self.inputs = Bundle(**self._input_views)
        self.outputs = Bundle(**self._output_views)

    @staticmethod
    def _collect_views(target, name, payload, spec):
        if isinstance(payload, tuple):
            for bundle, lane in zip(payload, spec.lanes):
                key = name if lane.index is None else f"{name}_{lane.index}"
                target[key] = bundle
        else:
            target[name] = payload

    def _validate_port(self, channel, field, port, direction, expected_width):
        if not hasattr(self.dut, port):
            raise MissingPortError(
                f"{channel}.{field}: missing DUT port {port!r}"
            )
        signal = as_xdata(getattr(self.dut, port))
        is_in = bool(signal.IsInIO())
        is_out = bool(signal.IsOutIO())
        if direction == "input":
            if not is_in or is_out:
                raise DirectionError(
                    f"{channel}.{field}: expected input {port!r}, "
                    f"actual in={is_in} out={is_out}"
                )
        else:
            if not is_out or is_in:
                raise DirectionError(
                    f"{channel}.{field}: expected output {port!r}, "
                    f"actual in={is_in} out={is_out}"
                )
        # xspcomm encodes a 1-bit scalar port with width 0; normalize to 1.
        actual_width = max(1, int(signal.W()))
        self.port_directions[port] = direction
        self.spec_widths[port] = expected_width
        self.port_widths[port] = actual_width
        if actual_width != expected_width:
            self._width_mismatches.append(
                WidthMismatch(
                    channel, field, port, expected_width, actual_width
                )
            )

    def _bind_channels(self) -> None:
        seen: set[str] = set()
        for spec in CHANNEL_SPECS:
            for port in spec.port_names():
                if port in seen:
                    raise OwnershipError(
                        f"port {port!r} in channel {spec.name!r} bound twice"
                    )
                seen.add(port)
        for spec in CHANNEL_SPECS:
            lane_bundles: list[Bundle] = []
            for lane in spec.lanes:
                schema: dict[str, str] = {}
                for field, port, width in lane.fields:
                    self._validate_port(
                        spec.name, field, port, spec.direction, width
                    )
                    schema[field] = port
                lane_bundles.append(Bundle.bind(self.dut, schema))
            payload: Bundle | tuple[Bundle, ...]
            if len(spec.lanes) == 1 and spec.lanes[0].index is None:
                payload = lane_bundles[0]
            else:
                payload = tuple(lane_bundles)
            if spec.direction == "input":
                self.input_channels[spec.name] = payload
            else:
                self.output_channels[spec.name] = payload

    def channel(self, name: str):
        """Return the bound input or output bundle(s) for one channel."""
        if name in self.input_channels:
            return self.input_channels[name]
        if name in self.output_channels:
            return self.output_channels[name]
        raise KeyError(f"unknown channel: {name!r}")

    @property
    def input_view_names(self) -> tuple[str, ...]:
        """Names of all flattened input channel/lane views."""
        return tuple(self._input_views)

    @property
    def output_view_names(self) -> tuple[str, ...]:
        """Names of all flattened output channel/lane views."""
        return tuple(self._output_views)

    def view_schema(self, view: str) -> dict[str, int]:
        """Return field -> specification width for one input/output view."""
        for spec in CHANNEL_SPECS:
            for lane in spec.lanes:
                key = spec.name if lane.index is None else f"{spec.name}_{lane.index}"
                if key == view:
                    return {field: width for field, _, width in lane.fields}
        raise KeyError(f"unknown input/output view: {view!r}")

    def view_widths(self, view: str, *, spec: bool = False) -> dict[str, int]:
        """Return field -> width for one view.

        spec=True returns the specification-precision widths from the port
        table; spec=False returns the actual widths recorded from this native
        binding.  The two stay distinct so a truncated port cannot silently
        become the specification precision.
        """
        for channel_spec in CHANNEL_SPECS:
            for lane in channel_spec.lanes:
                key = (
                    channel_spec.name
                    if lane.index is None
                    else f"{channel_spec.name}_{lane.index}"
                )
                if key == view:
                    widths: dict[str, int] = {}
                    for field, port, width in lane.fields:
                        if spec:
                            widths[field] = width
                        else:
                            widths[field] = self.port_widths.get(port, width)
                    return widths
        raise KeyError(f"unknown input/output view: {view!r}")

    def input_bundle(self, view: str) -> Bundle:
        """Return the bound Bundle for one flattened input view name."""
        try:
            return self._input_views[view]
        except KeyError as exc:
            raise KeyError(f"unknown input view: {view!r}") from exc

    def output_bundle(self, view: str) -> Bundle:
        """Return the bound Bundle for one flattened output view name."""
        try:
            return self._output_views[view]
        except KeyError as exc:
            raise KeyError(f"unknown output view: {view!r}") from exc

    def check_widths(self, *, strict: bool = False):
        """Return recorded spec-width mismatches; raise when strict."""
        if strict and self._width_mismatches:
            detail = "; ".join(
                f"{m.channel}.{m.field}:{m.port} "
                f"expected={m.expected} actual={m.actual}"
                for m in self._width_mismatches
            )
            raise AssertionError(f"port width mismatch: {detail}")
        return self.width_mismatches

    def claim_owner(self, owner: str, ports: Iterable[str]) -> None:
        """Claim input ports for one driver; conflicting claims raise."""
        if not owner:
            raise ValueError("owner must be non-empty")
        for port in ports:
            if port not in self.port_directions:
                raise OwnershipError(
                    f"cannot claim unbound port {port!r}"
                )
            if self.port_directions[port] != "input":
                raise OwnershipError(
                    f"cannot claim output port {port!r} for driving"
                )
            current = self._port_owner.get(port)
            if current is not None and current != owner:
                raise OwnershipError(
                    f"port {port!r} already driven by {current!r}; "
                    f"cannot claim by {owner!r}"
                )
            self._port_owner[port] = owner

    def claim_channel_inputs(
        self, owner: str, channel: str, lane: int | None = None
    ) -> tuple[str, ...]:
        """Claim all input ports of one channel (optionally one lane)."""
        spec = self._channel_by_name.get(channel)
        if spec is None:
            raise KeyError(f"unknown channel: {channel!r}")
        if spec.direction != "input":
            raise OwnershipError(
                f"channel {channel!r} is an output channel, not drivable"
            )
        ports: list[str] = []
        for lane_spec in spec.lanes:
            if lane is not None and lane_spec.index != lane:
                continue
            ports.extend(port for _, port, _ in lane_spec.fields)
        if not ports:
            raise OwnershipError(
                f"channel {channel!r} has no matching lane {lane!r}"
            )
        self.claim_owner(owner, ports)
        return tuple(ports)

    def release_owner(self, owner: str) -> None:
        """Release all input-port claims held by one owner."""
        self._port_owner = {
            port: held for port, held in self._port_owner.items() if held != owner
        }

    def owner_of(self, port: str) -> str | None:
        """Return the current single driver owner of an input port."""
        return self._port_owner.get(port)


def bind_loadqueue(dut) -> LoadQueuePorts:
    """Bind and validate every LoadQueue port for one native DUT."""
    return LoadQueuePorts(dut)
