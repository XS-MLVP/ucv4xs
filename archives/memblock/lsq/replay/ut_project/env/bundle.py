"""Port mapping and unique ownership for the LoadQueueReplay environment.

The real exported DUT exposes 560 scalar ports (414 inputs + 146 outputs).  This
module declares each exported port exactly once, grouped by channel and owner,
and binds them through a Toffee :class:`~toffee.Bundle`.  Width and direction
come from the generated native package `dut/LoadQueueReplay/__init__.py` and
are re-checked against the live DUT instance at bind time.

Failure policy (never silently zero-fill or ignore):

* a declared port missing from the DUT raises `BundlePortError`;
* a real DUT port not covered by any channel raises `BundlePortError`;
* width or direction disagreement raises `BundlePortError`;
* the same port appearing in two channels (duplicate owner) raises
  `BundlePortError`;
* a driver/clock channel containing an output port, or a monitor channel
  containing an input port, raises `BundlePortError`.

Driver channels own input ports exclusively; monitor channels own output ports.
Toffee's `SignalDriver`/`Reactor` enforces the same unique claim on the
bound signal leaves at execution time.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from toffee import Bundle, Field

__all__ = [
    "BundlePortError",
    "PortSpec",
    "ChannelSpec",
    "CHANNELS",
    "EXPECTED_TOTAL_PORTS",
    "EXPECTED_INPUT_PORTS",
    "EXPECTED_OUTPUT_PORTS",
    "DEFAULT_PORT_OWNERS",
    "BoundDUT",
    "validate_registry",
    "discover_dut_ports",
    "verify_dut_contract",
    "bind_dut_bundle",
]

EXPECTED_TOTAL_PORTS = 560
EXPECTED_INPUT_PORTS = 414
EXPECTED_OUTPUT_PORTS = 146


class BundlePortError(ValueError):
    """Raised when the declared port contract disagrees with the real DUT."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One real DUT port: physical name, direction and bit width."""

    port: str
    direction: str  # "input" or "output"
    width: int


@dataclass(frozen=True, slots=True)
class ChannelSpec:
    """A group of ports with a single owner and access role."""

    name: str
    owner: str
    role: str  # "clock", "driver" or "monitor"
    ports: tuple[PortSpec, ...]


def _in(entries: Sequence[tuple[str, int]]) -> tuple[PortSpec, ...]:
    return tuple(PortSpec(name, "input", width) for name, width in entries)


def _out(entries: Sequence[tuple[str, int]]) -> tuple[PortSpec, ...]:
    return tuple(PortSpec(name, "output", width) for name, width in entries)


# ---------------------------------------------------------------------------
# Declared channel table: every exported DUT port appears exactly once.
# ---------------------------------------------------------------------------

CHANNELS: tuple[ChannelSpec, ...] = (
    ChannelSpec(
        "clock",
        "clock_backend",
        "clock",
        _in((
            ("clock", 1),
        )),
    ),
    ChannelSpec(
        "reset",
        "reset_driver",
        "driver",
        _in((
            ("reset", 1),
        )),
    ),
    ChannelSpec(
        "redirect",
        "redirect_driver",
        "driver",
        _in((
            ("io_redirect_valid", 1), ("io_redirect_bits_level", 1), ("io_redirect_bits_robIdx_flag", 1), ("io_redirect_bits_robIdx_value", 8), ("io_redirect_bits_robIdx_isFormer", 1),
        )),
    ),
    ChannelSpec(
        "rob_head",
        "rob_head_driver",
        "driver",
        _in((
            ("io_robHeadPtr_flag", 1), ("io_robHeadPtr_value", 8), ("io_robHeadPtr_isFormer", 1), ("io_robHeadIsLoad", 1),
        )),
    ),
    ChannelSpec(
        "alloc_0",
        "alloc_driver_0",
        "driver",
        _in((
            ("io_alloc_0_valid", 1), ("io_alloc_0_bits_robIdx_flag", 1), ("io_alloc_0_bits_robIdx_value", 8), ("io_alloc_0_bits_robIdx_isFormer", 1), ("io_alloc_0_bits_lqIdx_flag", 1), ("io_alloc_0_bits_lqIdx_value", 7),
        )),
    ),
    ChannelSpec(
        "alloc_1",
        "alloc_driver_1",
        "driver",
        _in((
            ("io_alloc_1_valid", 1), ("io_alloc_1_bits_robIdx_flag", 1), ("io_alloc_1_bits_robIdx_value", 8), ("io_alloc_1_bits_robIdx_isFormer", 1), ("io_alloc_1_bits_lqIdx_flag", 1), ("io_alloc_1_bits_lqIdx_value", 7),
        )),
    ),
    ChannelSpec(
        "alloc_2",
        "alloc_driver_2",
        "driver",
        _in((
            ("io_alloc_2_valid", 1), ("io_alloc_2_bits_robIdx_flag", 1), ("io_alloc_2_bits_robIdx_value", 8), ("io_alloc_2_bits_robIdx_isFormer", 1), ("io_alloc_2_bits_lqIdx_flag", 1), ("io_alloc_2_bits_lqIdx_value", 7),
        )),
    ),
    ChannelSpec(
        "enq_0",
        "enq_driver_0",
        "driver",
        _in((
            ("io_enq_0_valid", 1), ("io_enq_0_bits_uop_exceptionVec_23", 1), ("io_enq_0_bits_uop_exceptionVec_19", 1), ("io_enq_0_bits_uop_exceptionVec_15", 1), ("io_enq_0_bits_uop_exceptionVec_7", 1), ("io_enq_0_bits_uop_exceptionVec_6", 1), ("io_enq_0_bits_uop_isRVC", 1), ("io_enq_0_bits_uop_ftqPtr_flag", 1), ("io_enq_0_bits_uop_ftqPtr_value", 6), ("io_enq_0_bits_uop_ftqOffset", 5), ("io_enq_0_bits_uop_fuOpType", 12), ("io_enq_0_bits_uop_rfWen", 1), ("io_enq_0_bits_uop_fpWen", 1), ("io_enq_0_bits_uop_vecWen", 1), ("io_enq_0_bits_uop_v0Wen", 1), ("io_enq_0_bits_uop_pdest", 8), ("io_enq_0_bits_uop_robIdx_flag", 1), ("io_enq_0_bits_uop_robIdx_value", 8), ("io_enq_0_bits_uop_robIdx_isFormer", 1), ("io_enq_0_bits_uop_storeSetHit", 1), ("io_enq_0_bits_uop_waitSqIdx_first_flag", 1), ("io_enq_0_bits_uop_waitSqIdx_second_flag", 1), ("io_enq_0_bits_uop_waitSqIdx_value", 6), ("io_enq_0_bits_uop_loadWaitBit", 1), ("io_enq_0_bits_uop_loadWaitStrict", 1), ("io_enq_0_bits_uop_lqIdx_flag", 1), ("io_enq_0_bits_uop_lqIdx_value", 7), ("io_enq_0_bits_uop_sqIdx_first_flag", 1), ("io_enq_0_bits_uop_sqIdx_second_flag", 1), ("io_enq_0_bits_uop_sqIdx_value", 6), ("io_enq_0_bits_vaddr", 50), ("io_enq_0_bits_mask", 16), ("io_enq_0_bits_nc", 1), ("io_enq_0_bits_specialModeRequest", 1), ("io_enq_0_bits_isvec", 1), ("io_enq_0_bits_alignedType", 3), ("io_enq_0_bits_isLoadReplay", 1), ("io_enq_0_bits_handledByMSHR", 1), ("io_enq_0_bits_schedIndex", 6), ("io_enq_0_bits_rep_info_mshr_id", 4), ("io_enq_0_bits_rep_info_data_inv_sq_idx_first_flag", 1), ("io_enq_0_bits_rep_info_data_inv_sq_idx_second_flag", 1), ("io_enq_0_bits_rep_info_data_inv_sq_idx_value", 6), ("io_enq_0_bits_rep_info_addr_inv_sq_idx_first_flag", 1), ("io_enq_0_bits_rep_info_addr_inv_sq_idx_second_flag", 1), ("io_enq_0_bits_rep_info_addr_inv_sq_idx_value", 6), ("io_enq_0_bits_rep_info_last_beat", 1), ("io_enq_0_bits_rep_info_need_rep", 1), ("io_enq_0_bits_rep_info_cause_0", 1), ("io_enq_0_bits_rep_info_cause_1", 1), ("io_enq_0_bits_rep_info_cause_2", 1), ("io_enq_0_bits_rep_info_cause_3", 1), ("io_enq_0_bits_rep_info_cause_4", 1), ("io_enq_0_bits_rep_info_cause_5", 1), ("io_enq_0_bits_rep_info_cause_6", 1), ("io_enq_0_bits_rep_info_cause_7", 1), ("io_enq_0_bits_rep_info_cause_8", 1), ("io_enq_0_bits_rep_info_cause_9", 1), ("io_enq_0_bits_rep_info_cause_10", 1), ("io_enq_0_bits_rep_info_cause_11", 1), ("io_enq_0_bits_rep_info_cause_12", 1), ("io_enq_0_bits_rep_info_tlb_id", 4), ("io_enq_0_bits_rep_info_tlb_full", 1), ("io_enq_0_bits_rep_info_rep_from_unalign_head", 1),
        )),
    ),
    ChannelSpec(
        "enq_1",
        "enq_driver_1",
        "driver",
        _in((
            ("io_enq_1_valid", 1), ("io_enq_1_bits_uop_exceptionVec_23", 1), ("io_enq_1_bits_uop_exceptionVec_19", 1), ("io_enq_1_bits_uop_exceptionVec_15", 1), ("io_enq_1_bits_uop_exceptionVec_7", 1), ("io_enq_1_bits_uop_exceptionVec_6", 1), ("io_enq_1_bits_uop_isRVC", 1), ("io_enq_1_bits_uop_ftqPtr_flag", 1), ("io_enq_1_bits_uop_ftqPtr_value", 6), ("io_enq_1_bits_uop_ftqOffset", 5), ("io_enq_1_bits_uop_fuOpType", 12), ("io_enq_1_bits_uop_rfWen", 1), ("io_enq_1_bits_uop_fpWen", 1), ("io_enq_1_bits_uop_vecWen", 1), ("io_enq_1_bits_uop_v0Wen", 1), ("io_enq_1_bits_uop_pdest", 8), ("io_enq_1_bits_uop_robIdx_flag", 1), ("io_enq_1_bits_uop_robIdx_value", 8), ("io_enq_1_bits_uop_robIdx_isFormer", 1), ("io_enq_1_bits_uop_storeSetHit", 1), ("io_enq_1_bits_uop_waitSqIdx_first_flag", 1), ("io_enq_1_bits_uop_waitSqIdx_second_flag", 1), ("io_enq_1_bits_uop_waitSqIdx_value", 6), ("io_enq_1_bits_uop_loadWaitBit", 1), ("io_enq_1_bits_uop_loadWaitStrict", 1), ("io_enq_1_bits_uop_lqIdx_flag", 1), ("io_enq_1_bits_uop_lqIdx_value", 7), ("io_enq_1_bits_uop_sqIdx_first_flag", 1), ("io_enq_1_bits_uop_sqIdx_second_flag", 1), ("io_enq_1_bits_uop_sqIdx_value", 6), ("io_enq_1_bits_vaddr", 50), ("io_enq_1_bits_mask", 16), ("io_enq_1_bits_nc", 1), ("io_enq_1_bits_specialModeRequest", 1), ("io_enq_1_bits_isvec", 1), ("io_enq_1_bits_alignedType", 3), ("io_enq_1_bits_isLoadReplay", 1), ("io_enq_1_bits_handledByMSHR", 1), ("io_enq_1_bits_schedIndex", 6), ("io_enq_1_bits_rep_info_mshr_id", 4), ("io_enq_1_bits_rep_info_data_inv_sq_idx_first_flag", 1), ("io_enq_1_bits_rep_info_data_inv_sq_idx_second_flag", 1), ("io_enq_1_bits_rep_info_data_inv_sq_idx_value", 6), ("io_enq_1_bits_rep_info_addr_inv_sq_idx_first_flag", 1), ("io_enq_1_bits_rep_info_addr_inv_sq_idx_second_flag", 1), ("io_enq_1_bits_rep_info_addr_inv_sq_idx_value", 6), ("io_enq_1_bits_rep_info_last_beat", 1), ("io_enq_1_bits_rep_info_need_rep", 1), ("io_enq_1_bits_rep_info_cause_0", 1), ("io_enq_1_bits_rep_info_cause_1", 1), ("io_enq_1_bits_rep_info_cause_2", 1), ("io_enq_1_bits_rep_info_cause_3", 1), ("io_enq_1_bits_rep_info_cause_4", 1), ("io_enq_1_bits_rep_info_cause_5", 1), ("io_enq_1_bits_rep_info_cause_6", 1), ("io_enq_1_bits_rep_info_cause_7", 1), ("io_enq_1_bits_rep_info_cause_8", 1), ("io_enq_1_bits_rep_info_cause_9", 1), ("io_enq_1_bits_rep_info_cause_10", 1), ("io_enq_1_bits_rep_info_cause_11", 1), ("io_enq_1_bits_rep_info_cause_12", 1), ("io_enq_1_bits_rep_info_tlb_id", 4), ("io_enq_1_bits_rep_info_tlb_full", 1), ("io_enq_1_bits_rep_info_rep_from_unalign_head", 1),
        )),
    ),
    ChannelSpec(
        "enq_2",
        "enq_driver_2",
        "driver",
        _in((
            ("io_enq_2_valid", 1), ("io_enq_2_bits_uop_exceptionVec_23", 1), ("io_enq_2_bits_uop_exceptionVec_19", 1), ("io_enq_2_bits_uop_exceptionVec_15", 1), ("io_enq_2_bits_uop_exceptionVec_7", 1), ("io_enq_2_bits_uop_exceptionVec_6", 1), ("io_enq_2_bits_uop_isRVC", 1), ("io_enq_2_bits_uop_ftqPtr_flag", 1), ("io_enq_2_bits_uop_ftqPtr_value", 6), ("io_enq_2_bits_uop_ftqOffset", 5), ("io_enq_2_bits_uop_fuOpType", 12), ("io_enq_2_bits_uop_rfWen", 1), ("io_enq_2_bits_uop_fpWen", 1), ("io_enq_2_bits_uop_vecWen", 1), ("io_enq_2_bits_uop_v0Wen", 1), ("io_enq_2_bits_uop_pdest", 8), ("io_enq_2_bits_uop_robIdx_flag", 1), ("io_enq_2_bits_uop_robIdx_value", 8), ("io_enq_2_bits_uop_robIdx_isFormer", 1), ("io_enq_2_bits_uop_storeSetHit", 1), ("io_enq_2_bits_uop_waitSqIdx_first_flag", 1), ("io_enq_2_bits_uop_waitSqIdx_second_flag", 1), ("io_enq_2_bits_uop_waitSqIdx_value", 6), ("io_enq_2_bits_uop_loadWaitBit", 1), ("io_enq_2_bits_uop_loadWaitStrict", 1), ("io_enq_2_bits_uop_lqIdx_flag", 1), ("io_enq_2_bits_uop_lqIdx_value", 7), ("io_enq_2_bits_uop_sqIdx_first_flag", 1), ("io_enq_2_bits_uop_sqIdx_second_flag", 1), ("io_enq_2_bits_uop_sqIdx_value", 6), ("io_enq_2_bits_vaddr", 50), ("io_enq_2_bits_mask", 16), ("io_enq_2_bits_nc", 1), ("io_enq_2_bits_specialModeRequest", 1), ("io_enq_2_bits_isvec", 1), ("io_enq_2_bits_alignedType", 3), ("io_enq_2_bits_isLoadReplay", 1), ("io_enq_2_bits_handledByMSHR", 1), ("io_enq_2_bits_schedIndex", 6), ("io_enq_2_bits_rep_info_mshr_id", 4), ("io_enq_2_bits_rep_info_data_inv_sq_idx_first_flag", 1), ("io_enq_2_bits_rep_info_data_inv_sq_idx_second_flag", 1), ("io_enq_2_bits_rep_info_data_inv_sq_idx_value", 6), ("io_enq_2_bits_rep_info_addr_inv_sq_idx_first_flag", 1), ("io_enq_2_bits_rep_info_addr_inv_sq_idx_second_flag", 1), ("io_enq_2_bits_rep_info_addr_inv_sq_idx_value", 6), ("io_enq_2_bits_rep_info_last_beat", 1), ("io_enq_2_bits_rep_info_need_rep", 1), ("io_enq_2_bits_rep_info_cause_0", 1), ("io_enq_2_bits_rep_info_cause_1", 1), ("io_enq_2_bits_rep_info_cause_2", 1), ("io_enq_2_bits_rep_info_cause_3", 1), ("io_enq_2_bits_rep_info_cause_4", 1), ("io_enq_2_bits_rep_info_cause_5", 1), ("io_enq_2_bits_rep_info_cause_6", 1), ("io_enq_2_bits_rep_info_cause_7", 1), ("io_enq_2_bits_rep_info_cause_8", 1), ("io_enq_2_bits_rep_info_cause_9", 1), ("io_enq_2_bits_rep_info_cause_10", 1), ("io_enq_2_bits_rep_info_cause_11", 1), ("io_enq_2_bits_rep_info_cause_12", 1), ("io_enq_2_bits_rep_info_tlb_id", 4), ("io_enq_2_bits_rep_info_tlb_full", 1), ("io_enq_2_bits_rep_info_rep_from_unalign_head", 1),
        )),
    ),
    ChannelSpec(
        "alloc_index_0",
        "alloc_index_monitor_0",
        "monitor",
        _out((
            ("io_allocIndex_0", 6),
        )),
    ),
    ChannelSpec(
        "alloc_index_1",
        "alloc_index_monitor_1",
        "monitor",
        _out((
            ("io_allocIndex_1", 6),
        )),
    ),
    ChannelSpec(
        "alloc_index_2",
        "alloc_index_monitor_2",
        "monitor",
        _out((
            ("io_allocIndex_2", 6),
        )),
    ),
    ChannelSpec(
        "store_addr_wakeup_0",
        "store_addr_wakeup_driver_0",
        "driver",
        _in((
            ("io_storeAddrWakeup_0_valid", 1), ("io_storeAddrWakeup_0_bits_sqIdx_first_flag", 1), ("io_storeAddrWakeup_0_bits_sqIdx_second_flag", 1), ("io_storeAddrWakeup_0_bits_sqIdx_value", 6),
        )),
    ),
    ChannelSpec(
        "store_addr_wakeup_1",
        "store_addr_wakeup_driver_1",
        "driver",
        _in((
            ("io_storeAddrWakeup_1_valid", 1), ("io_storeAddrWakeup_1_bits_sqIdx_first_flag", 1), ("io_storeAddrWakeup_1_bits_sqIdx_second_flag", 1), ("io_storeAddrWakeup_1_bits_sqIdx_value", 6),
        )),
    ),
    ChannelSpec(
        "store_data_wakeup_0",
        "store_data_wakeup_driver_0",
        "driver",
        _in((
            ("io_storeDataWakeup_0_valid", 1), ("io_storeDataWakeup_0_bits_sqIdx_first_flag", 1), ("io_storeDataWakeup_0_bits_sqIdx_second_flag", 1), ("io_storeDataWakeup_0_bits_sqIdx_value", 6),
        )),
    ),
    ChannelSpec(
        "store_data_wakeup_1",
        "store_data_wakeup_driver_1",
        "driver",
        _in((
            ("io_storeDataWakeup_1_valid", 1), ("io_storeDataWakeup_1_bits_sqIdx_first_flag", 1), ("io_storeDataWakeup_1_bits_sqIdx_second_flag", 1), ("io_storeDataWakeup_1_bits_sqIdx_value", 6),
        )),
    ),
    ChannelSpec(
        "store_data_write_0",
        "store_data_write_driver_0",
        "driver",
        _in((
            ("io_storeDataWrite_0_valid", 1), ("io_storeDataWrite_0_bits_first_flag", 1), ("io_storeDataWrite_0_bits_second_flag", 1), ("io_storeDataWrite_0_bits_value", 6),
        )),
    ),
    ChannelSpec(
        "store_data_write_1",
        "store_data_write_driver_1",
        "driver",
        _in((
            ("io_storeDataWrite_1_valid", 1), ("io_storeDataWrite_1_bits_first_flag", 1), ("io_storeDataWrite_1_bits_second_flag", 1), ("io_storeDataWrite_1_bits_value", 6),
        )),
    ),
    ChannelSpec(
        "load_wakeup_0",
        "load_wakeup_driver_0",
        "driver",
        _in((
            ("io_loadWakeup_0_valid", 1), ("io_loadWakeup_0_bits_mshrId", 4),
        )),
    ),
    ChannelSpec(
        "load_wakeup_1",
        "load_wakeup_driver_1",
        "driver",
        _in((
            ("io_loadWakeup_1_valid", 1), ("io_loadWakeup_1_bits_mshrId", 4),
        )),
    ),
    ChannelSpec(
        "replay_ready_0",
        "replay_ready_driver_0",
        "driver",
        _in((
            ("io_replay_0_ready", 1),
        )),
    ),
    ChannelSpec(
        "replay_ready_1",
        "replay_ready_driver_1",
        "driver",
        _in((
            ("io_replay_1_ready", 1),
        )),
    ),
    ChannelSpec(
        "replay_ready_2",
        "replay_ready_driver_2",
        "driver",
        _in((
            ("io_replay_2_ready", 1),
        )),
    ),
    ChannelSpec(
        "replay_0",
        "replay_monitor_0",
        "monitor",
        _out((
            ("io_replay_0_valid", 1), ("io_replay_0_bits_entrance", 8), ("io_replay_0_bits_accessType_instrType", 3), ("io_replay_0_bits_uop_exceptionVec_23", 1), ("io_replay_0_bits_uop_exceptionVec_19", 1), ("io_replay_0_bits_uop_exceptionVec_15", 1), ("io_replay_0_bits_uop_exceptionVec_7", 1), ("io_replay_0_bits_uop_exceptionVec_6", 1), ("io_replay_0_bits_uop_isRVC", 1), ("io_replay_0_bits_uop_ftqPtr_flag", 1), ("io_replay_0_bits_uop_ftqPtr_value", 6), ("io_replay_0_bits_uop_ftqOffset", 5), ("io_replay_0_bits_uop_fuOpType", 12), ("io_replay_0_bits_uop_rfWen", 1), ("io_replay_0_bits_uop_fpWen", 1), ("io_replay_0_bits_uop_vecWen", 1), ("io_replay_0_bits_uop_v0Wen", 1), ("io_replay_0_bits_uop_pdest", 8), ("io_replay_0_bits_uop_robIdx_flag", 1), ("io_replay_0_bits_uop_robIdx_value", 8), ("io_replay_0_bits_uop_robIdx_isFormer", 1), ("io_replay_0_bits_uop_storeSetHit", 1), ("io_replay_0_bits_uop_waitSqIdx_first_flag", 1), ("io_replay_0_bits_uop_waitSqIdx_second_flag", 1), ("io_replay_0_bits_uop_waitSqIdx_value", 6), ("io_replay_0_bits_uop_loadWaitBit", 1), ("io_replay_0_bits_uop_loadWaitStrict", 1), ("io_replay_0_bits_uop_lqIdx_flag", 1), ("io_replay_0_bits_uop_lqIdx_value", 7), ("io_replay_0_bits_uop_sqIdx_first_flag", 1), ("io_replay_0_bits_uop_sqIdx_second_flag", 1), ("io_replay_0_bits_uop_sqIdx_value", 6), ("io_replay_0_bits_vaddr", 50), ("io_replay_0_bits_fullva", 64), ("io_replay_0_bits_size", 3), ("io_replay_0_bits_mask", 16), ("io_replay_0_bits_mshrId", 4), ("io_replay_0_bits_replayQueueIdx", 6), ("io_replay_0_bits_forwardDChannel", 1), ("io_replay_0_bits_uncacheReplay", 1), ("io_replay_0_bits_ncReplay", 1),
        )),
    ),
    ChannelSpec(
        "replay_1",
        "replay_monitor_1",
        "monitor",
        _out((
            ("io_replay_1_valid", 1), ("io_replay_1_bits_entrance", 8), ("io_replay_1_bits_accessType_instrType", 3), ("io_replay_1_bits_uop_exceptionVec_23", 1), ("io_replay_1_bits_uop_exceptionVec_19", 1), ("io_replay_1_bits_uop_exceptionVec_15", 1), ("io_replay_1_bits_uop_exceptionVec_7", 1), ("io_replay_1_bits_uop_exceptionVec_6", 1), ("io_replay_1_bits_uop_isRVC", 1), ("io_replay_1_bits_uop_ftqPtr_flag", 1), ("io_replay_1_bits_uop_ftqPtr_value", 6), ("io_replay_1_bits_uop_ftqOffset", 5), ("io_replay_1_bits_uop_fuOpType", 12), ("io_replay_1_bits_uop_rfWen", 1), ("io_replay_1_bits_uop_fpWen", 1), ("io_replay_1_bits_uop_vecWen", 1), ("io_replay_1_bits_uop_v0Wen", 1), ("io_replay_1_bits_uop_pdest", 8), ("io_replay_1_bits_uop_robIdx_flag", 1), ("io_replay_1_bits_uop_robIdx_value", 8), ("io_replay_1_bits_uop_robIdx_isFormer", 1), ("io_replay_1_bits_uop_storeSetHit", 1), ("io_replay_1_bits_uop_waitSqIdx_first_flag", 1), ("io_replay_1_bits_uop_waitSqIdx_second_flag", 1), ("io_replay_1_bits_uop_waitSqIdx_value", 6), ("io_replay_1_bits_uop_loadWaitBit", 1), ("io_replay_1_bits_uop_loadWaitStrict", 1), ("io_replay_1_bits_uop_lqIdx_flag", 1), ("io_replay_1_bits_uop_lqIdx_value", 7), ("io_replay_1_bits_uop_sqIdx_first_flag", 1), ("io_replay_1_bits_uop_sqIdx_second_flag", 1), ("io_replay_1_bits_uop_sqIdx_value", 6), ("io_replay_1_bits_vaddr", 50), ("io_replay_1_bits_fullva", 64), ("io_replay_1_bits_size", 3), ("io_replay_1_bits_mask", 16), ("io_replay_1_bits_mshrId", 4), ("io_replay_1_bits_replayQueueIdx", 6), ("io_replay_1_bits_forwardDChannel", 1), ("io_replay_1_bits_uncacheReplay", 1), ("io_replay_1_bits_ncReplay", 1),
        )),
    ),
    ChannelSpec(
        "replay_2",
        "replay_monitor_2",
        "monitor",
        _out((
            ("io_replay_2_valid", 1), ("io_replay_2_bits_entrance", 8), ("io_replay_2_bits_accessType_instrType", 3), ("io_replay_2_bits_uop_exceptionVec_23", 1), ("io_replay_2_bits_uop_exceptionVec_19", 1), ("io_replay_2_bits_uop_exceptionVec_15", 1), ("io_replay_2_bits_uop_exceptionVec_7", 1), ("io_replay_2_bits_uop_exceptionVec_6", 1), ("io_replay_2_bits_uop_isRVC", 1), ("io_replay_2_bits_uop_ftqPtr_flag", 1), ("io_replay_2_bits_uop_ftqPtr_value", 6), ("io_replay_2_bits_uop_ftqOffset", 5), ("io_replay_2_bits_uop_fuOpType", 12), ("io_replay_2_bits_uop_rfWen", 1), ("io_replay_2_bits_uop_fpWen", 1), ("io_replay_2_bits_uop_vecWen", 1), ("io_replay_2_bits_uop_v0Wen", 1), ("io_replay_2_bits_uop_pdest", 8), ("io_replay_2_bits_uop_robIdx_flag", 1), ("io_replay_2_bits_uop_robIdx_value", 8), ("io_replay_2_bits_uop_robIdx_isFormer", 1), ("io_replay_2_bits_uop_storeSetHit", 1), ("io_replay_2_bits_uop_waitSqIdx_first_flag", 1), ("io_replay_2_bits_uop_waitSqIdx_second_flag", 1), ("io_replay_2_bits_uop_waitSqIdx_value", 6), ("io_replay_2_bits_uop_loadWaitBit", 1), ("io_replay_2_bits_uop_loadWaitStrict", 1), ("io_replay_2_bits_uop_lqIdx_flag", 1), ("io_replay_2_bits_uop_lqIdx_value", 7), ("io_replay_2_bits_uop_sqIdx_first_flag", 1), ("io_replay_2_bits_uop_sqIdx_second_flag", 1), ("io_replay_2_bits_uop_sqIdx_value", 6), ("io_replay_2_bits_vaddr", 50), ("io_replay_2_bits_fullva", 64), ("io_replay_2_bits_size", 3), ("io_replay_2_bits_mask", 16), ("io_replay_2_bits_mshrId", 4), ("io_replay_2_bits_replayQueueIdx", 6), ("io_replay_2_bits_forwardDChannel", 1), ("io_replay_2_bits_uncacheReplay", 1), ("io_replay_2_bits_ncReplay", 1),
        )),
    ),
    ChannelSpec(
        "st_addr_ready_sq_ptr",
        "st_addr_ready_driver",
        "driver",
        _in((
            ("io_stAddrReadySqPtr_first_flag", 1), ("io_stAddrReadySqPtr_second_flag", 1), ("io_stAddrReadySqPtr_value", 6),
        )),
    ),
    ChannelSpec(
        "st_addr_ready_vec",
        "st_addr_ready_driver",
        "driver",
        _in((
            ("io_stAddrReadyVec_0", 1), ("io_stAddrReadyVec_1", 1), ("io_stAddrReadyVec_2", 1), ("io_stAddrReadyVec_3", 1), ("io_stAddrReadyVec_4", 1), ("io_stAddrReadyVec_5", 1), ("io_stAddrReadyVec_6", 1), ("io_stAddrReadyVec_7", 1), ("io_stAddrReadyVec_8", 1), ("io_stAddrReadyVec_9", 1), ("io_stAddrReadyVec_10", 1), ("io_stAddrReadyVec_11", 1), ("io_stAddrReadyVec_12", 1), ("io_stAddrReadyVec_13", 1), ("io_stAddrReadyVec_14", 1), ("io_stAddrReadyVec_15", 1), ("io_stAddrReadyVec_16", 1), ("io_stAddrReadyVec_17", 1), ("io_stAddrReadyVec_18", 1), ("io_stAddrReadyVec_19", 1), ("io_stAddrReadyVec_20", 1), ("io_stAddrReadyVec_21", 1), ("io_stAddrReadyVec_22", 1), ("io_stAddrReadyVec_23", 1), ("io_stAddrReadyVec_24", 1), ("io_stAddrReadyVec_25", 1), ("io_stAddrReadyVec_26", 1), ("io_stAddrReadyVec_27", 1), ("io_stAddrReadyVec_28", 1), ("io_stAddrReadyVec_29", 1), ("io_stAddrReadyVec_30", 1), ("io_stAddrReadyVec_31", 1), ("io_stAddrReadyVec_32", 1), ("io_stAddrReadyVec_33", 1), ("io_stAddrReadyVec_34", 1), ("io_stAddrReadyVec_35", 1), ("io_stAddrReadyVec_36", 1), ("io_stAddrReadyVec_37", 1), ("io_stAddrReadyVec_38", 1), ("io_stAddrReadyVec_39", 1), ("io_stAddrReadyVec_40", 1), ("io_stAddrReadyVec_41", 1), ("io_stAddrReadyVec_42", 1), ("io_stAddrReadyVec_43", 1), ("io_stAddrReadyVec_44", 1), ("io_stAddrReadyVec_45", 1), ("io_stAddrReadyVec_46", 1), ("io_stAddrReadyVec_47", 1), ("io_stAddrReadyVec_48", 1), ("io_stAddrReadyVec_49", 1), ("io_stAddrReadyVec_50", 1), ("io_stAddrReadyVec_51", 1), ("io_stAddrReadyVec_52", 1), ("io_stAddrReadyVec_53", 1), ("io_stAddrReadyVec_54", 1), ("io_stAddrReadyVec_55", 1), ("io_stAddrReadyVec_56", 1), ("io_stAddrReadyVec_57", 1), ("io_stAddrReadyVec_58", 1), ("io_stAddrReadyVec_59", 1), ("io_stAddrReadyVec_60", 1), ("io_stAddrReadyVec_61", 1), ("io_stAddrReadyVec_62", 1), ("io_stAddrReadyVec_63", 1),
        )),
    ),
    ChannelSpec(
        "st_data_ready_sq_ptr",
        "st_data_ready_driver",
        "driver",
        _in((
            ("io_stDataReadySqPtr_first_flag", 1), ("io_stDataReadySqPtr_second_flag", 1), ("io_stDataReadySqPtr_value", 6),
        )),
    ),
    ChannelSpec(
        "st_data_ready_vec",
        "st_data_ready_driver",
        "driver",
        _in((
            ("io_stDataReadyVec_0", 1), ("io_stDataReadyVec_1", 1), ("io_stDataReadyVec_2", 1), ("io_stDataReadyVec_3", 1), ("io_stDataReadyVec_4", 1), ("io_stDataReadyVec_5", 1), ("io_stDataReadyVec_6", 1), ("io_stDataReadyVec_7", 1), ("io_stDataReadyVec_8", 1), ("io_stDataReadyVec_9", 1), ("io_stDataReadyVec_10", 1), ("io_stDataReadyVec_11", 1), ("io_stDataReadyVec_12", 1), ("io_stDataReadyVec_13", 1), ("io_stDataReadyVec_14", 1), ("io_stDataReadyVec_15", 1), ("io_stDataReadyVec_16", 1), ("io_stDataReadyVec_17", 1), ("io_stDataReadyVec_18", 1), ("io_stDataReadyVec_19", 1), ("io_stDataReadyVec_20", 1), ("io_stDataReadyVec_21", 1), ("io_stDataReadyVec_22", 1), ("io_stDataReadyVec_23", 1), ("io_stDataReadyVec_24", 1), ("io_stDataReadyVec_25", 1), ("io_stDataReadyVec_26", 1), ("io_stDataReadyVec_27", 1), ("io_stDataReadyVec_28", 1), ("io_stDataReadyVec_29", 1), ("io_stDataReadyVec_30", 1), ("io_stDataReadyVec_31", 1), ("io_stDataReadyVec_32", 1), ("io_stDataReadyVec_33", 1), ("io_stDataReadyVec_34", 1), ("io_stDataReadyVec_35", 1), ("io_stDataReadyVec_36", 1), ("io_stDataReadyVec_37", 1), ("io_stDataReadyVec_38", 1), ("io_stDataReadyVec_39", 1), ("io_stDataReadyVec_40", 1), ("io_stDataReadyVec_41", 1), ("io_stDataReadyVec_42", 1), ("io_stDataReadyVec_43", 1), ("io_stDataReadyVec_44", 1), ("io_stDataReadyVec_45", 1), ("io_stDataReadyVec_46", 1), ("io_stDataReadyVec_47", 1), ("io_stDataReadyVec_48", 1), ("io_stDataReadyVec_49", 1), ("io_stDataReadyVec_50", 1), ("io_stDataReadyVec_51", 1), ("io_stDataReadyVec_52", 1), ("io_stDataReadyVec_53", 1), ("io_stDataReadyVec_54", 1), ("io_stDataReadyVec_55", 1), ("io_stDataReadyVec_56", 1), ("io_stDataReadyVec_57", 1), ("io_stDataReadyVec_58", 1), ("io_stDataReadyVec_59", 1), ("io_stDataReadyVec_60", 1), ("io_stDataReadyVec_61", 1), ("io_stDataReadyVec_62", 1), ("io_stDataReadyVec_63", 1),
        )),
    ),
    ChannelSpec(
        "sq_deq_ptr",
        "sq_ptr_driver",
        "driver",
        _in((
            ("io_sqDeqPtr_first_flag", 1), ("io_sqDeqPtr_second_flag", 1), ("io_sqDeqPtr_value", 6),
        )),
    ),
    ChannelSpec(
        "physical_upper_sq_idx",
        "sq_ptr_driver",
        "driver",
        _in((
            ("io_physicalUpperSqIdx_first_flag", 1), ("io_physicalUpperSqIdx_second_flag", 1), ("io_physicalUpperSqIdx_value", 6),
        )),
    ),
    ChannelSpec(
        "mmio_wakeup",
        "wakeup_driver",
        "driver",
        _in((
            ("io_mmioWakeup_valid", 1), ("io_mmioWakeup_bits_flag", 1), ("io_mmioWakeup_bits_value", 7),
        )),
    ),
    ChannelSpec(
        "nc_wakeup",
        "wakeup_driver",
        "driver",
        _in((
            ("io_ncWakeup_valid", 1), ("io_ncWakeup_bits_flag", 1), ("io_ncWakeup_bits_value", 7),
        )),
    ),
    ChannelSpec(
        "flow_control",
        "flow_control_driver",
        "driver",
        _in((
            ("io_sqEmpty", 1), ("io_rarFull", 1), ("io_rawFull", 1),
        )),
    ),
    ChannelSpec(
        "ld_wb_ptr",
        "ld_wb_ptr_driver",
        "driver",
        _in((
            ("io_ldWbPtr_flag", 1), ("io_ldWbPtr_value", 7),
        )),
    ),
    ChannelSpec(
        "l2_hint_0",
        "l2_hint_driver_0",
        "driver",
        _in((
            ("io_l2_hint_0_valid", 1), ("io_l2_hint_0_bits_sourceId", 4), ("io_l2_hint_0_bits_isKeyword", 1),
        )),
    ),
    ChannelSpec(
        "l2_hint_1",
        "l2_hint_driver_1",
        "driver",
        _in((
            ("io_l2_hint_1_valid", 1), ("io_l2_hint_1_bits_sourceId", 4), ("io_l2_hint_1_bits_isKeyword", 1),
        )),
    ),
    ChannelSpec(
        "tlb_hint_resp",
        "tlb_hint_driver",
        "driver",
        _in((
            ("io_tlb_hint_resp_valid", 1), ("io_tlb_hint_resp_bits_id", 4), ("io_tlb_hint_resp_bits_replay_all", 1),
        )),
    ),
    ChannelSpec(
        "fast_tlb_hint",
        "tlb_hint_driver",
        "driver",
        _in((
            ("io_fast_tlb_hint_valid", 1), ("io_fast_tlb_hint_bits_id", 4),
        )),
    ),
    ChannelSpec(
        "credit_update",
        "credit_update_monitor",
        "monitor",
        _out((
            ("io_creditUpdate_returned", 2), ("io_creditUpdate_snapshot_valid", 1), ("io_creditUpdate_snapshot_bits", 6), ("io_creditUpdate_borrowAllowed", 1),
        )),
    ),
    ChannelSpec(
        "status",
        "status_monitor",
        "monitor",
        _out((
            ("io_lqFull", 1), ("io_replayAllocate", 1), ("io_specialMode", 1),
        )),
    ),
    ChannelSpec(
        "perf",
        "perf_monitor",
        "monitor",
        _out((
            ("io_perf_0_value", 6), ("io_perf_1_value", 6), ("io_perf_2_value", 6), ("io_perf_3_value", 6), ("io_perf_4_value", 6), ("io_perf_5_value", 6), ("io_perf_6_value", 6), ("io_perf_7_value", 6), ("io_perf_8_value", 6), ("io_perf_9_value", 6), ("io_perf_10_value", 6), ("io_perf_11_value", 6), ("io_perf_12_value", 6),
        )),
    ),
)


def _index_channels(
    channels: Sequence[ChannelSpec],
) -> Mapping[str, tuple[ChannelSpec, PortSpec]]:
    """Build the port -> (channel, spec) ownership index, rejecting conflicts."""
    channel_names: set[str] = set()
    owners: dict[str, tuple[ChannelSpec, PortSpec]] = {}
    for channel in channels:
        if not isinstance(channel.name, str) or not channel.name:
            raise BundlePortError("channel name must be a non-empty string")
        if channel.name in channel_names:
            raise BundlePortError(f"duplicate channel name: {channel.name!r}")
        channel_names.add(channel.name)
        if channel.role not in ("clock", "driver", "monitor"):
            raise BundlePortError(
                f"channel {channel.name!r} has invalid role {channel.role!r}"
            )
        if not channel.ports:
            raise BundlePortError(f"channel {channel.name!r} has no ports")
        for spec in channel.ports:
            if spec.direction not in ("input", "output"):
                raise BundlePortError(
                    f"port {spec.port!r} has invalid direction {spec.direction!r}"
                )
            if not isinstance(spec.width, int) or spec.width <= 0:
                raise BundlePortError(
                    f"port {spec.port!r} has invalid width {spec.width!r}"
                )
            if channel.role in ("clock", "driver") and spec.direction != "input":
                raise BundlePortError(
                    f"channel {channel.name!r} ({channel.role}) cannot own output port "
                    f"{spec.port!r}"
                )
            if channel.role == "monitor" and spec.direction != "output":
                raise BundlePortError(
                    f"monitor channel {channel.name!r} cannot own input port "
                    f"{spec.port!r}"
                )
            if spec.port in owners:
                previous_channel, _ = owners[spec.port]
                raise BundlePortError(
                    f"duplicate ownership for port {spec.port!r}: "
                    f"{previous_channel.name!r} and {channel.name!r}"
                )
            owners[spec.port] = (channel, spec)
    return MappingProxyType(owners)


def validate_registry(
    channels: Sequence[ChannelSpec] = CHANNELS,
    *,
    check_totals: bool = True,
) -> dict[str, int]:
    """Validate unique ownership and (optionally) the exported port totals."""
    owners = _index_channels(channels)
    inputs = sum(1 for _, spec in owners.values() if spec.direction == "input")
    outputs = sum(1 for _, spec in owners.values() if spec.direction == "output")
    summary = {
        "channels": len(channels),
        "ports": len(owners),
        "inputs": inputs,
        "outputs": outputs,
    }
    if check_totals:
        expected = {
            "ports": EXPECTED_TOTAL_PORTS,
            "inputs": EXPECTED_INPUT_PORTS,
            "outputs": EXPECTED_OUTPUT_PORTS,
        }
        for key, want in expected.items():
            if summary[key] != want:
                raise BundlePortError(
                    f"registry {key} mismatch: expected={want}, declared={summary[key]}"
                )
    return summary


DEFAULT_PORT_OWNERS: Mapping[str, tuple[ChannelSpec, PortSpec]] = _index_channels(
    CHANNELS
)
_REGISTRY_SUMMARY = validate_registry(CHANNELS)


def driver_port_specs() -> tuple[PortSpec, ...]:
    """Input ports owned by the cycle driver (all inputs except clock/reset)."""
    specs: list[PortSpec] = []
    for channel in CHANNELS:
        if channel.role != "driver" or channel.name == "reset":
            continue
        for spec in channel.ports:
            if spec.direction != "input":
                raise BundlePortError(
                    f"driver channel {channel.name!r} owns non-input {spec.port!r}"
                )
            specs.append(spec)
    return tuple(specs)


def reset_port_spec() -> PortSpec:
    for channel in CHANNELS:
        if channel.name == "reset":
            (spec,) = channel.ports
            return spec
    raise BundlePortError("reset channel is not declared")


def input_monitor_specs() -> tuple[PortSpec, ...]:
    """All input ports (including clock/reset) captured in cycle snapshots."""
    return tuple(
        spec
        for channel in CHANNELS
        for spec in channel.ports
        if spec.direction == "input"
    )


def output_monitor_specs() -> tuple[PortSpec, ...]:
    return tuple(
        spec
        for channel in CHANNELS
        for spec in channel.ports
        if spec.direction == "output"
    )


def flat_schema(specs: Sequence[PortSpec]) -> dict[str, Field]:
    return {spec.port: Field(spec.port, spec.width) for spec in specs}


def _port_direction(signal: Any, name: str) -> str:
    is_out = getattr(signal, "IsOutIO", None)
    is_in = getattr(signal, "IsInIO", None)
    if not callable(is_out) or not callable(is_in):
        raise BundlePortError(
            f"DUT attribute {name!r} is not an XData port with direction metadata"
        )
    if bool(is_out()):
        return "output"
    if bool(is_in()):
        return "input"
    raise BundlePortError(f"DUT port {name!r} reports neither input nor output")


def _port_width(signal: Any, name: str) -> int:
    width_getter = getattr(signal, "W", None)
    if not callable(width_getter):
        raise BundlePortError(f"DUT port {name!r} has no W() width getter")
    width = int(width_getter())
    return 1 if width == 0 else width


def discover_dut_ports(dut: Any) -> dict[str, tuple[str, int]]:
    """Return {port_name: (direction, width)} for every live DUT XData port."""
    discovered: dict[str, tuple[str, int]] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if type(value).__name__ != "XData":
            continue
        if not callable(getattr(value, "IsOutIO", None)) or not callable(
            getattr(value, "IsInIO", None)
        ):
            continue
        discovered[name] = (_port_direction(value, name), _port_width(value, name))
    if not discovered:
        raise BundlePortError("no native XData ports discovered on DUT")
    return discovered


def verify_dut_contract(
    dut: Any,
    channels: Sequence[ChannelSpec] = CHANNELS,
) -> dict[str, tuple[str, int]]:
    """Check the declared mapping against the real exported DUT ports.

    Missing declared ports, unmapped real ports, direction mismatches and width
    mismatches are all reported together and raise `BundlePortError`.
    """
    owners = _index_channels(channels)
    actual = discover_dut_ports(dut)
    declared = set(owners)
    actual_names = set(actual)
    errors: list[str] = []
    missing_on_dut = sorted(declared - actual_names)
    unmapped_actual = sorted(actual_names - declared)
    if missing_on_dut:
        errors.append(f"declared ports missing from DUT: {missing_on_dut}")
    if unmapped_actual:
        errors.append(f"real DUT ports not mapped by Bundle: {unmapped_actual}")
    for port in sorted(declared & actual_names):
        channel, spec = owners[port]
        actual_direction, actual_width = actual[port]
        if actual_direction != spec.direction:
            errors.append(
                f"direction mismatch for {port!r} in channel {channel.name!r}: "
                f"declared={spec.direction}, actual={actual_direction}"
            )
        if actual_width != spec.width:
            errors.append(
                f"width mismatch for {port!r} in channel {channel.name!r}: "
                f"declared={spec.width}, actual={actual_width}"
            )
    if errors:
        raise BundlePortError("; ".join(errors))
    return actual


@dataclass(frozen=True)
class BoundDUT:
    """Nested Toffee Bundle bound to one live DUT, plus ownership helpers."""

    root: Bundle
    channels: Mapping[str, Bundle]
    owners: Mapping[str, tuple[ChannelSpec, PortSpec]]
    discovered: Mapping[str, tuple[str, int]]

    def channel(self, name: str) -> Bundle:
        try:
            return self.channels[name]
        except KeyError as error:
            raise BundlePortError(f"unknown channel: {name!r}") from error

    def channel_spec(self, name: str) -> ChannelSpec:
        for channel in CHANNELS:
            if channel.name == name:
                return channel
        raise BundlePortError(f"unknown channel: {name!r}")

    def channel_signals(self, name: str) -> tuple[Any, ...]:
        """Bound signal leaves for one channel, in declared port order."""
        channel = self.channel_spec(name)
        bundle = self.channel(name)
        return tuple(bundle.fields[spec.port] for spec in channel.ports)

    def port_owner(self, port: str) -> ChannelSpec:
        try:
            channel, _ = self.owners[port]
        except KeyError as error:
            raise BundlePortError(f"unknown DUT port: {port!r}") from error
        return channel


def bind_dut_bundle(dut: Any, *, path: str = "lqr") -> BoundDUT:
    """Validate the real DUT contract and bind every port via Toffee Bundle."""
    actual = verify_dut_contract(dut)
    channel_bundles: dict[str, Bundle] = {}
    for channel in CHANNELS:
        schema = {
            spec.port: Field(spec.port, spec.width) for spec in channel.ports
        }
        channel_bundles[channel.name] = Bundle.bind(
            dut, schema, path=f"{path}.{channel.name}"
        )
    root = Bundle(channel_bundles, path=path)
    return BoundDUT(
        root=root,
        channels=MappingProxyType(channel_bundles),
        owners=DEFAULT_PORT_OWNERS,
        discovered=MappingProxyType(actual),
    )
