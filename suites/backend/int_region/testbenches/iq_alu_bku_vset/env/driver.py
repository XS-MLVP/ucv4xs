"""Single-owner input driver for IssueQueueAluBkuVset."""

from __future__ import annotations

from dataclasses import dataclass

from .bundle import input_paths
from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import IssueUop


@dataclass(frozen=True)
class CycleRequest:
    """Transactional inputs for one rising edge."""

    enq0: IssueUop | None = None
    enq1: IssueUop | None = None
    flush_valid: int = 0
    flush_level: int = 0
    flush_rob_flag: int = 0
    flush_rob_value: int = 0
    flush_rob_is_former: int = 0
    busy_table: int = 0
    og0_failed: int = 0
    og0_fu_type: int = 0
    og1_final_success: int = 0
    wb_wakeup_valid: int = 0
    wb_wakeup_rf_wen: int = 0
    wb_wakeup_pdest: int = 0
    wb_wakeup_delayed_valid: int = 0
    iq_wakeup_mask: int = 0
    iq_wakeup_delayed_mask: int = 0
    iq_wakeup_rf_wen: int = 0
    iq_wakeup_pdest: int = 0
    iq_wakeup_is0lat: int = 0
    iq_wakeup_dep0: int = 0
    iq_wakeup_dep1: int = 0
    iq_wakeup_dep2: int = 0
    iq_wakeup_rc_dest: int = 0
    iq_wakeup0_rf_wen: int = 0
    iq_wakeup0_pdest: int = 0
    iq_wakeup0_is0lat: int = 0
    iq_wakeup0_dep0: int = 0
    iq_wakeup0_dep1: int = 0
    iq_wakeup0_dep2: int = 0
    iq_wakeup0_rc_dest: int = 0
    f2i_wakeup_valid: int = 0
    f2i_wakeup_rf_wen: int = 0
    f2i_wakeup_pdest: int = 0
    og0_cancel_mask: int = 0
    ld_cancel_mask: int = 0
    replace_rc_idx: int = 0
    busy_table_f2i: int = 0
    reset: int = 0


class IssueQueueDriver:
    """Drive the complete input bundle from one exclusive owner."""

    def __init__(self, dut, inputs):
        self.dut = dut
        self.inputs = inputs
        self._input_names = input_paths(dut)
        self._idle = {name: 0 for name in self._input_names}
        for name in self._input_names:
            getattr(dut, name).AsImmWrite()

    def drive(self, request: CycleRequest) -> None:
        payload = dict(self._idle)
        payload["reset"] = request.reset
        payload["io_flush_valid"] = request.flush_valid
        payload["io_flush_bits_level"] = request.flush_level
        payload["io_flush_bits_robIdx_flag"] = request.flush_rob_flag
        payload["io_flush_bits_robIdx_value"] = request.flush_rob_value
        payload["io_flush_bits_robIdx_isFormer"] = request.flush_rob_is_former
        payload["io_wbBusyTableRead_0_intWbBusyTable"] = request.busy_table
        payload["io_og0Resp_0_failed"] = request.og0_failed
        payload["io_og0Resp_0_fuType"] = request.og0_fu_type
        payload["io_og1Resp_0_finalSuccess"] = request.og1_final_success
        payload["io_wakeupFromWB_1_valid"] = request.wb_wakeup_valid
        payload["io_wakeupFromWB_1_bits_rfWen"] = request.wb_wakeup_rf_wen
        payload["io_wakeupFromWB_1_bits_pdest"] = request.wb_wakeup_pdest
        payload["io_wakeupFromWBDelayed_1_valid"] = request.wb_wakeup_delayed_valid
        payload["io_wakeupFromWBDelayed_1_bits_rfWen"] = request.wb_wakeup_rf_wen
        payload["io_wakeupFromWBDelayed_1_bits_pdest"] = request.wb_wakeup_pdest
        payload["io_wakeupFromIQ_0_bits_rfWen"] = request.iq_wakeup0_rf_wen
        payload["io_wakeupFromIQ_0_bits_pdest"] = request.iq_wakeup0_pdest
        payload["io_wakeupFromIQ_0_bits_is0Lat"] = request.iq_wakeup0_is0lat
        payload["io_wakeupFromIQ_0_bits_loadDependency_0"] = request.iq_wakeup0_dep0
        payload["io_wakeupFromIQ_0_bits_loadDependency_1"] = request.iq_wakeup0_dep1
        payload["io_wakeupFromIQ_0_bits_loadDependency_2"] = request.iq_wakeup0_dep2
        payload["io_wakeupFromIQ_0_bits_rcDest"] = request.iq_wakeup0_rc_dest
        for index in range(9):
            if request.iq_wakeup_mask & (1 << index):
                prefix = f"io_wakeupFromIQ_{index}_bits_"
                values = {
                    "rfWen": request.iq_wakeup_rf_wen,
                    "pdest": request.iq_wakeup_pdest,
                    "is0Lat": request.iq_wakeup_is0lat,
                    "loadDependency_0": request.iq_wakeup_dep0,
                    "loadDependency_1": request.iq_wakeup_dep1,
                    "loadDependency_2": request.iq_wakeup_dep2,
                    "rcDest": request.iq_wakeup_rc_dest,
                }
                for suffix, value in values.items():
                    if prefix + suffix in payload:
                        payload[prefix + suffix] = value
            if request.iq_wakeup_delayed_mask & (1 << index):
                prefix = f"io_wakeupFromIQDelayed_{index}_bits_"
                values = {
                    "rfWen": request.iq_wakeup_rf_wen,
                    "pdest": request.iq_wakeup_pdest,
                    "is0Lat": request.iq_wakeup_is0lat,
                    "loadDependency_0": request.iq_wakeup_dep0,
                    "loadDependency_1": request.iq_wakeup_dep1,
                    "loadDependency_2": request.iq_wakeup_dep2,
                    "rcDest": request.iq_wakeup_rc_dest,
                }
                for suffix, value in values.items():
                    if prefix + suffix in payload:
                        payload[prefix + suffix] = value
        payload["io_wakeupFromF2I_valid"] = request.f2i_wakeup_valid
        payload["io_wakeupFromF2I_bits_rfWen"] = request.f2i_wakeup_rf_wen
        payload["io_wakeupFromF2I_bits_pdest"] = request.f2i_wakeup_pdest
        payload["io_busyTableF2I"] = request.busy_table_f2i
        payload["io_replaceRCIdx_0"] = request.replace_rc_idx

        for index in (0, 2, 4, 6, 7, 8):
            payload[f"io_og0Cancel_{index}"] = (request.og0_cancel_mask >> index) & 1
        for index in range(3):
            payload[f"io_ldCancel_{index}_ld2Cancel"] = (request.ld_cancel_mask >> index) & 1

        if request.enq0 is not None:
            payload["io_enq_0_valid"] = 1
            payload.update(request.enq0.port_values(0))
        if request.enq1 is not None:
            payload["io_enq_1_valid"] = 1
            payload.update(request.enq1.port_values(1))

        self.inputs.drive(payload)
