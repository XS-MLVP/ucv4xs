"""Single-cycle input driver for IssueQueueAluMul."""

from toffee import DriveStable, FallingEdge

from suites.backend.int_region.testbenches.iq_alu_mul.env.bundle import input_schema
from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueRequest


class IssueQueueDriver:
    """Own the input Bundle and keep every non-asserted input explicitly idle."""

    def __init__(self, dut, inputs):
        self.dut = dut
        self.inputs = inputs
        for pin in inputs.values():
            pin.AsImmWrite()
        self.values = {name: 0 for name in input_schema()}

    def idle(self, *, reset: int | None = None) -> None:
        """Clear all one-cycle controls while optionally preserving reset."""
        reset_value = self.values.get("reset", 0) if reset is None else reset
        self.values = {name: 0 for name in input_schema()}
        self.values["reset"] = reset_value

    def set_reset(self, value: int) -> None:
        self.values["reset"] = int(bool(value))

    def set_enq(self, port: int, request: IssueRequest) -> None:
        """Place one legal request on enqueue port 0 or 1."""
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port {port}")
        p = f"enq{port}_"
        self.values[p + "valid"] = 1
        self.values[p + "srcType_0"] = request.src_type_0
        self.values[p + "srcType_1"] = request.src_type_1
        self.values[p + "fuType"] = request.fu_type
        self.values[p + "fuOpType"] = request.fu_op_type
        self.values[p + "rfWen"] = request.rf_wen
        self.values[p + "selImm"] = request.sel_imm
        self.values[p + "imm"] = request.imm
        self.values[p + "robIdx_flag"] = request.rob_flag
        self.values[p + "robIdx_value"] = request.effective_rob_value
        self.values[p + "robIdx_isFormer"] = request.rob_is_former
        self.values[p + "chanelIdx"] = request.chanel_idx
        self.values[p + "psrc_0"] = request.psrc_0
        self.values[p + "psrc_1"] = request.psrc_1
        self.values[p + "pdest"] = request.effective_pdest
        self.values[p + "srcState_0"] = request.src_state_0
        self.values[p + "srcState_1"] = request.src_state_1
        for src_idx, deps in enumerate(
            (request.src_load_dependency_0, request.src_load_dependency_1)
        ):
            for lane, dep in enumerate(deps):
                self.values[
                    f"{p}srcLoadDependency_{src_idx}_{lane}"
                ] = dep
        self.values[p + "useRegCache_0"] = request.use_reg_cache_0
        self.values[p + "useRegCache_1"] = request.use_reg_cache_1
        self.values[p + "regCacheIdx_0"] = request.reg_cache_idx_0
        self.values[p + "regCacheIdx_1"] = request.reg_cache_idx_1

    def set_wakeup_wb(self, *, pdest: int, rf_wen: int = 1, valid: int = 1) -> None:
        self.values["wakeupFromWB_valid"] = valid
        self.values["wakeupFromWB_rfWen"] = rf_wen
        self.values["wakeupFromWB_pdest"] = pdest & 0xFF

    def set_wakeup_wb_delayed(
        self, *, pdest: int, rf_wen: int = 1, valid: int = 1
    ) -> None:
        self.values["wakeupFromWBDelayed_valid"] = valid
        self.values["wakeupFromWBDelayed_rfWen"] = rf_wen
        self.values["wakeupFromWBDelayed_pdest"] = pdest & 0xFF

    def set_wakeup_iq(
        self,
        source: int,
        *,
        pdest: int,
        rf_wen: int = 1,
        rc_dest: int = 0,
        load_dependency: tuple[int, int, int] = (0, 0, 0),
        is0_lat: int = 1,
    ) -> None:
        if not 0 <= source <= 8:
            raise ValueError(f"invalid IQ wakeup source {source}")
        p = f"wakeupFromIQ{source}_"
        self.values[p + "rfWen"] = rf_wen
        self.values[p + "pdest"] = pdest & 0xFF
        self.values[p + "rcDest"] = rc_dest
        if source <= 5:
            for lane, dep in enumerate(load_dependency):
                self.values[p + f"loadDependency_{lane}"] = dep
            self.values[p + "is0Lat"] = is0_lat

    def set_wakeup_iq_delayed(
        self,
        source: int,
        *,
        pdest: int,
        rf_wen: int = 1,
        rc_dest: int = 0,
        load_dependency: tuple[int, int, int] = (0, 0, 0),
        is0_lat: int = 1,
    ) -> None:
        if not 0 <= source <= 8:
            raise ValueError(f"invalid delayed IQ wakeup source {source}")
        p = f"wakeupFromIQDelayed{source}_"
        self.values[p + "rfWen"] = rf_wen
        self.values[p + "pdest"] = pdest & 0xFF
        self.values[p + "rcDest"] = rc_dest
        if source <= 5:
            for lane, dep in enumerate(load_dependency):
                self.values[p + f"loadDependency_{lane}"] = dep
            self.values[p + "is0Lat"] = is0_lat

    def set_response(
        self,
        *,
        final_success: int = 0,
        failed: int = 0,
        fu_type: int = 0,
    ) -> None:
        self.values["og1_finalSuccess"] = final_success
        self.values["og0_failed"] = failed
        self.values["og0_fuType"] = fu_type

    def set_busy_table_read(self, value: int) -> None:
        self.values["busyTableRead"] = value & 0x7

    def set_flush(
        self,
        *,
        rob_value: int,
        flag: int = 0,
        level: int = 0,
        is_former: int = 0,
        valid: int = 1,
    ) -> None:
        self.values["flush_valid"] = valid
        self.values["flush_level"] = level
        self.values["flush_robIdx_flag"] = flag
        self.values["flush_robIdx_value"] = rob_value & 0xFF
        self.values["flush_robIdx_isFormer"] = is_former

    def set_og0_cancel(self, exu_index: int, value: int = 1) -> None:
        if exu_index not in (0, 2, 4, 6, 7, 8):
            raise ValueError(f"unsupported og0 cancel index {exu_index}")
        self.values[f"og0Cancel_{exu_index}"] = int(bool(value))

    def set_ld_cancel(self, lane: int, value: int = 1) -> None:
        if lane not in (0, 1, 2):
            raise ValueError(f"unsupported load cancel lane {lane}")
        self.values[f"ldCancel_{lane}"] = int(bool(value))

    async def apply(self) -> None:
        """Drive prepared values and commit them in the falling drive window."""
        await FallingEdge(self.dut.clock)
        self.inputs.drive(self.values)
        await DriveStable(self.dut.clock)
