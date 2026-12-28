"""Rising-edge output monitor for IssueQueueAluBkuVset."""

from __future__ import annotations

from toffee import Monitor, RisingEdge, SamplingMonitor

from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import CycleObservation


def _int(snapshot, name: str) -> int:
    value = snapshot[name]
    return int(value.as_int())


class IssueQueueMonitor(Monitor):
    """Capture one immutable full-output snapshot per rising edge."""

    def __init__(self, dut, outputs):
        super().__init__()
        self.dut = dut
        self.outputs = outputs
        self._pre_edge_ready = 0
        self._cycle = 0
        self._monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=65536,
        )
        self._context = None

    async def start(self, execution) -> None:
        if self._context is not None:
            raise RuntimeError("monitor already started")
        self._context = self._monitor.start(execution)
        await self._context.__aenter__()

    async def aclose(self) -> None:
        if self._context is not None:
            context, self._context = self._context, None
            await context.__aexit__(None, None, None)

    def set_pre_edge_ready(self, ready: int) -> None:
        self._pre_edge_ready = int(bool(ready))

    def _capture(self, event) -> CycleObservation:
        snapshot = self.outputs.sample()
        observation = CycleObservation(
            cycle=self._cycle,
            pre_edge_ready=self._pre_edge_ready,
            enq_ready=_int(snapshot, "io_enq_0_ready"),
            deq_valid=_int(snapshot, "io_deqDelay_0_valid"),
            deq_fu_type=_int(snapshot, "io_deqDelay_0_bits_fuType"),
            deq_rob_idx_flag=_int(snapshot, "io_deqDelay_0_bits_robIdx_flag"),
            deq_rob_idx_value=_int(snapshot, "io_deqDelay_0_bits_robIdx_value"),
            deq_rob_idx_is_former=_int(snapshot, "io_deqDelay_0_bits_robIdx_isFormer"),
            deq_channel=_int(snapshot, "io_deqDelay_0_bits_chanelIdx"),
            deq_rf_wen=_int(snapshot, "io_deqDelay_0_bits_rfWen"),
            deq_vl_wen=_int(snapshot, "io_deqDelay_0_bits_vlWen"),
            deq_pdest=_int(snapshot, "io_deqDelay_0_bits_pdest"),
            deq_pdest_vl=_int(snapshot, "io_deqDelay_0_bits_pdestVl"),
            deq_rc_idx_0=_int(snapshot, "io_deqDelay_0_bits_rcIdx_0"),
            deq_rc_idx_1=_int(snapshot, "io_deqDelay_0_bits_rcIdx_1"),
            deq_data_source_0=_int(snapshot, "io_deqDelay_0_bits_dataSources_0_value"),
            deq_data_source_1=_int(snapshot, "io_deqDelay_0_bits_dataSources_1_value"),
            deq_exu_source_0=_int(snapshot, "io_deqDelay_0_bits_exuSources_0_value"),
            deq_exu_source_1=_int(snapshot, "io_deqDelay_0_bits_exuSources_1_value"),
            deq_dep0=_int(snapshot, "io_deqDelay_0_bits_loadDependency_0"),
            deq_dep1=_int(snapshot, "io_deqDelay_0_bits_loadDependency_1"),
            deq_dep2=_int(snapshot, "io_deqDelay_0_bits_loadDependency_2"),
            og1_fu_op_type=_int(snapshot, "io_deqOg1Payload_0_fuOpType"),
            og1_sel_imm=_int(snapshot, "io_deqOg1Payload_0_selImm"),
            og1_imm=_int(snapshot, "io_deqOg1Payload_0_imm"),
            og1_vtype_illegal=_int(snapshot, "io_deqOg1Payload_0_vtype_illegal"),
            og1_vtype_vma=_int(snapshot, "io_deqOg1Payload_0_vtype_vma"),
            og1_vtype_vta=_int(snapshot, "io_deqOg1Payload_0_vtype_vta"),
            og1_vtype_vsew=_int(snapshot, "io_deqOg1Payload_0_vtype_vsew"),
            og1_vtype_vlmul=_int(snapshot, "io_deqOg1Payload_0_vtype_vlmul"),
            og1_psrc_0=_int(snapshot, "io_deqOg1Payload_0_psrc_0"),
            og1_psrc_1=_int(snapshot, "io_deqOg1Payload_0_psrc_1"),
            og1_psrc_vl=_int(snapshot, "io_deqOg1Payload_0_psrcVl"),
            wakeup_valid=_int(snapshot, "io_wakeupToIQ_0_valid"),
            wakeup_rf_wen=_int(snapshot, "io_wakeupToIQ_0_bits_rfWen"),
            wakeup_pdest=_int(snapshot, "io_wakeupToIQ_0_bits_pdest"),
            wakeup_is0lat=_int(snapshot, "io_wakeupToIQ_0_bits_is0Lat"),
            busy_write=_int(snapshot, "io_wbBusyTableWrite_0_intWbBusyTable"),
            valid_count=_int(snapshot, "io_validCntDeqVec_0"),
            raw_outputs=snapshot,
        )
        self._cycle += 1
        return observation

    async def recv(self) -> CycleObservation:
        transfer = await self._monitor.recv()
        return transfer.value
