"""Port binding layer for the StoreQueue DUT.

This module is the only place that maps logical StoreQueue channels to the
physical top-level pins of the generated `StoreQueue` DUT.  Every pin listed
in the input/output manifest is bound with `toffee.Field`, so binding checks
the Picker port identity and width against the declared contract.

The declaration follows the channel structure from
`ut_project/docs/spec/design/StoreQueue.md` and the actual generated ports
(183 inputs including clock/reset, 338 outputs).  Inputs and outputs are bound
into separate bundles; an input pin is never placed in the output bundle and
every physical pin is owned by exactly one bundle.  Missing metadata, a
direction mismatch, or a duplicate owner raises `PortBindingError` instead of
silently defaulting a field to zero.

Widths below are the port widths required by the design specification.  They
are declared on `Field` so an implementation with a different width is
reported at bind time.  Port-width equivalence with the specification is also
checked independently by the port contract test; this module never infers a
width from the current build.
"""

from __future__ import annotations

import keyword
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Mapping

from toffee import (
    Bundle,
    ClockCycles,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)


class PortBindingError(RuntimeError):
    """StoreQueue DUT port metadata does not satisfy the declared binding."""


# (logical_path, physical_pin_name, expected_width)
INPUT_FIELDS: tuple[tuple[str, str, int], ...] = (
    ("control.clock", "clock", 1),
    ("control.reset", "reset", 1),
    ("redirect.valid", "io_redirect_valid", 1),
    ("redirect.bits.level", "io_redirect_bits_level", 1),
    ("redirect.bits.robIdx.flag", "io_redirect_bits_robIdx_flag", 1),
    ("redirect.bits.robIdx.value", "io_redirect_bits_robIdx_value", 8),
    ("redirect.bits.robIdx.isFormer", "io_redirect_bits_robIdx_isFormer", 1),
    ("enq.lane0.valid", "io_enq_req_0_valid", 1),
    ("enq.lane0.bits.needAlloc", "io_enq_req_0_bits_needAlloc", 1),
    ("enq.lane0.bits.uop.robIdx.flag", "io_enq_req_0_bits_uop_robIdx_flag", 1),
    ("enq.lane0.bits.uop.robIdx.value", "io_enq_req_0_bits_uop_robIdx_value", 8),
    ("enq.lane0.bits.uop.robIdx.isFormer", "io_enq_req_0_bits_uop_robIdx_isFormer", 1),
    ("enq.lane0.bits.uop.numLsElem", "io_enq_req_0_bits_uop_numLsElem", 5),
    ("enq.lane0.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_0_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane0.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_0_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane0.bits.reqEndPtr.sqIdx.value", "io_enq_req_0_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane1.valid", "io_enq_req_1_valid", 1),
    ("enq.lane1.bits.needAlloc", "io_enq_req_1_bits_needAlloc", 1),
    ("enq.lane1.bits.uop.robIdx.flag", "io_enq_req_1_bits_uop_robIdx_flag", 1),
    ("enq.lane1.bits.uop.robIdx.value", "io_enq_req_1_bits_uop_robIdx_value", 8),
    ("enq.lane1.bits.uop.robIdx.isFormer", "io_enq_req_1_bits_uop_robIdx_isFormer", 1),
    ("enq.lane1.bits.uop.numLsElem", "io_enq_req_1_bits_uop_numLsElem", 5),
    ("enq.lane1.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_1_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane1.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_1_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane1.bits.reqEndPtr.sqIdx.value", "io_enq_req_1_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane2.valid", "io_enq_req_2_valid", 1),
    ("enq.lane2.bits.needAlloc", "io_enq_req_2_bits_needAlloc", 1),
    ("enq.lane2.bits.uop.robIdx.flag", "io_enq_req_2_bits_uop_robIdx_flag", 1),
    ("enq.lane2.bits.uop.robIdx.value", "io_enq_req_2_bits_uop_robIdx_value", 8),
    ("enq.lane2.bits.uop.robIdx.isFormer", "io_enq_req_2_bits_uop_robIdx_isFormer", 1),
    ("enq.lane2.bits.uop.numLsElem", "io_enq_req_2_bits_uop_numLsElem", 5),
    ("enq.lane2.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_2_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane2.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_2_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane2.bits.reqEndPtr.sqIdx.value", "io_enq_req_2_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane3.valid", "io_enq_req_3_valid", 1),
    ("enq.lane3.bits.needAlloc", "io_enq_req_3_bits_needAlloc", 1),
    ("enq.lane3.bits.uop.robIdx.flag", "io_enq_req_3_bits_uop_robIdx_flag", 1),
    ("enq.lane3.bits.uop.robIdx.value", "io_enq_req_3_bits_uop_robIdx_value", 8),
    ("enq.lane3.bits.uop.robIdx.isFormer", "io_enq_req_3_bits_uop_robIdx_isFormer", 1),
    ("enq.lane3.bits.uop.numLsElem", "io_enq_req_3_bits_uop_numLsElem", 5),
    ("enq.lane3.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_3_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane3.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_3_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane3.bits.reqEndPtr.sqIdx.value", "io_enq_req_3_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane4.valid", "io_enq_req_4_valid", 1),
    ("enq.lane4.bits.needAlloc", "io_enq_req_4_bits_needAlloc", 1),
    ("enq.lane4.bits.uop.robIdx.flag", "io_enq_req_4_bits_uop_robIdx_flag", 1),
    ("enq.lane4.bits.uop.robIdx.value", "io_enq_req_4_bits_uop_robIdx_value", 8),
    ("enq.lane4.bits.uop.robIdx.isFormer", "io_enq_req_4_bits_uop_robIdx_isFormer", 1),
    ("enq.lane4.bits.uop.numLsElem", "io_enq_req_4_bits_uop_numLsElem", 5),
    ("enq.lane4.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_4_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane4.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_4_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane4.bits.reqEndPtr.sqIdx.value", "io_enq_req_4_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane5.valid", "io_enq_req_5_valid", 1),
    ("enq.lane5.bits.needAlloc", "io_enq_req_5_bits_needAlloc", 1),
    ("enq.lane5.bits.uop.robIdx.flag", "io_enq_req_5_bits_uop_robIdx_flag", 1),
    ("enq.lane5.bits.uop.robIdx.value", "io_enq_req_5_bits_uop_robIdx_value", 8),
    ("enq.lane5.bits.uop.robIdx.isFormer", "io_enq_req_5_bits_uop_robIdx_isFormer", 1),
    ("enq.lane5.bits.uop.numLsElem", "io_enq_req_5_bits_uop_numLsElem", 5),
    ("enq.lane5.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_5_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane5.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_5_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane5.bits.reqEndPtr.sqIdx.value", "io_enq_req_5_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane6.valid", "io_enq_req_6_valid", 1),
    ("enq.lane6.bits.needAlloc", "io_enq_req_6_bits_needAlloc", 1),
    ("enq.lane6.bits.uop.robIdx.flag", "io_enq_req_6_bits_uop_robIdx_flag", 1),
    ("enq.lane6.bits.uop.robIdx.value", "io_enq_req_6_bits_uop_robIdx_value", 8),
    ("enq.lane6.bits.uop.robIdx.isFormer", "io_enq_req_6_bits_uop_robIdx_isFormer", 1),
    ("enq.lane6.bits.uop.numLsElem", "io_enq_req_6_bits_uop_numLsElem", 5),
    ("enq.lane6.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_6_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane6.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_6_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane6.bits.reqEndPtr.sqIdx.value", "io_enq_req_6_bits_reqEndPtr_sqIdx_value", 6),
    ("enq.lane7.valid", "io_enq_req_7_valid", 1),
    ("enq.lane7.bits.needAlloc", "io_enq_req_7_bits_needAlloc", 1),
    ("enq.lane7.bits.uop.robIdx.flag", "io_enq_req_7_bits_uop_robIdx_flag", 1),
    ("enq.lane7.bits.uop.robIdx.value", "io_enq_req_7_bits_uop_robIdx_value", 8),
    ("enq.lane7.bits.uop.robIdx.isFormer", "io_enq_req_7_bits_uop_robIdx_isFormer", 1),
    ("enq.lane7.bits.uop.numLsElem", "io_enq_req_7_bits_uop_numLsElem", 5),
    ("enq.lane7.bits.reqEndPtr.sqIdx.first_flag", "io_enq_req_7_bits_reqEndPtr_sqIdx_first_flag", 1),
    ("enq.lane7.bits.reqEndPtr.sqIdx.second_flag", "io_enq_req_7_bits_reqEndPtr_sqIdx_second_flag", 1),
    ("enq.lane7.bits.reqEndPtr.sqIdx.value", "io_enq_req_7_bits_reqEndPtr_sqIdx_value", 6),
    ("fromRob.robHeadPtr.flag", "io_fromRob_robHeadPtr_flag", 1),
    ("fromRob.robHeadPtr.value", "io_fromRob_robHeadPtr_value", 8),
    ("fromRob.robHeadPtr.isFormer", "io_fromRob_robHeadPtr_isFormer", 1),
    ("storeDataIn.port0.valid", "io_storeDataIn_0_valid", 1),
    ("storeDataIn.port0.bits.fuOpType", "io_storeDataIn_0_bits_fuOpType", 12),
    ("storeDataIn.port0.bits.data", "io_storeDataIn_0_bits_data", 128),
    ("storeDataIn.port0.bits.sqIdx.value", "io_storeDataIn_0_bits_sqIdx_value", 6),
    ("storeDataIn.port1.valid", "io_storeDataIn_1_valid", 1),
    ("storeDataIn.port1.bits.fuOpType", "io_storeDataIn_1_bits_fuOpType", 12),
    ("storeDataIn.port1.bits.data", "io_storeDataIn_1_bits_data", 128),
    ("storeDataIn.port1.bits.sqIdx.value", "io_storeDataIn_1_bits_sqIdx_value", 6),
    ("storeAddrIn.port0.valid", "io_fromStoreUnit_storeAddrIn_0_valid", 1),
    ("storeAddrIn.port0.bits.uop.sqIdx.value", "io_fromStoreUnit_storeAddrIn_0_bits_uop_sqIdx_value", 6),
    ("storeAddrIn.port0.bits.uop.fuOpType", "io_fromStoreUnit_storeAddrIn_0_bits_uop_fuOpType", 12),
    ("storeAddrIn.port0.bits.tlbMiss", "io_fromStoreUnit_storeAddrIn_0_bits_tlbMiss", 1),
    ("storeAddrIn.port0.bits.vaddr", "io_fromStoreUnit_storeAddrIn_0_bits_vaddr", 50),
    ("storeAddrIn.port0.bits.paddr", "io_fromStoreUnit_storeAddrIn_0_bits_paddr", 48),
    ("storeAddrIn.port0.bits.size", "io_fromStoreUnit_storeAddrIn_0_bits_size", 3),
    ("storeAddrIn.port0.bits.isHyper", "io_fromStoreUnit_storeAddrIn_0_bits_isHyper", 1),
    ("storeAddrIn.port0.bits.isUnalign", "io_fromStoreUnit_storeAddrIn_0_bits_isUnalign", 1),
    ("storeAddrIn.port0.bits.cross16Byte", "io_fromStoreUnit_storeAddrIn_0_bits_cross16Byte", 1),
    ("storeAddrIn.port0.bits.isLastRequest", "io_fromStoreUnit_storeAddrIn_0_bits_isLastRequest", 1),
    ("storeAddrIn.port1.valid", "io_fromStoreUnit_storeAddrIn_1_valid", 1),
    ("storeAddrIn.port1.bits.uop.sqIdx.value", "io_fromStoreUnit_storeAddrIn_1_bits_uop_sqIdx_value", 6),
    ("storeAddrIn.port1.bits.uop.fuOpType", "io_fromStoreUnit_storeAddrIn_1_bits_uop_fuOpType", 12),
    ("storeAddrIn.port1.bits.tlbMiss", "io_fromStoreUnit_storeAddrIn_1_bits_tlbMiss", 1),
    ("storeAddrIn.port1.bits.vaddr", "io_fromStoreUnit_storeAddrIn_1_bits_vaddr", 50),
    ("storeAddrIn.port1.bits.paddr", "io_fromStoreUnit_storeAddrIn_1_bits_paddr", 48),
    ("storeAddrIn.port1.bits.size", "io_fromStoreUnit_storeAddrIn_1_bits_size", 3),
    ("storeAddrIn.port1.bits.isHyper", "io_fromStoreUnit_storeAddrIn_1_bits_isHyper", 1),
    ("storeAddrIn.port1.bits.isUnalign", "io_fromStoreUnit_storeAddrIn_1_bits_isUnalign", 1),
    ("storeAddrIn.port1.bits.cross16Byte", "io_fromStoreUnit_storeAddrIn_1_bits_cross16Byte", 1),
    ("storeAddrIn.port1.bits.isLastRequest", "io_fromStoreUnit_storeAddrIn_1_bits_isLastRequest", 1),
    ("storeAddrInRe.port0.nc", "io_fromStoreUnit_storeAddrInRe_0_nc", 1),
    ("storeAddrInRe.port0.mmio", "io_fromStoreUnit_storeAddrInRe_0_mmio", 1),
    ("storeAddrInRe.port0.memBackTypeMM", "io_fromStoreUnit_storeAddrInRe_0_memBackTypeMM", 1),
    ("storeAddrInRe.port0.hasException", "io_fromStoreUnit_storeAddrInRe_0_hasException", 1),
    ("storeAddrInRe.port0.isLastRequest", "io_fromStoreUnit_storeAddrInRe_0_isLastRequest", 1),
    ("storeAddrInRe.port1.nc", "io_fromStoreUnit_storeAddrInRe_1_nc", 1),
    ("storeAddrInRe.port1.mmio", "io_fromStoreUnit_storeAddrInRe_1_mmio", 1),
    ("storeAddrInRe.port1.memBackTypeMM", "io_fromStoreUnit_storeAddrInRe_1_memBackTypeMM", 1),
    ("storeAddrInRe.port1.hasException", "io_fromStoreUnit_storeAddrInRe_1_hasException", 1),
    ("storeAddrInRe.port1.isLastRequest", "io_fromStoreUnit_storeAddrInRe_1_isLastRequest", 1),
    ("unalignQueueReq.port0.valid", "io_fromStoreUnit_unalignQueueReq_0_valid", 1),
    ("unalignQueueReq.port0.bits.sqIdx.first_flag", "io_fromStoreUnit_unalignQueueReq_0_bits_sqIdx_first_flag", 1),
    ("unalignQueueReq.port0.bits.sqIdx.second_flag", "io_fromStoreUnit_unalignQueueReq_0_bits_sqIdx_second_flag", 1),
    ("unalignQueueReq.port0.bits.sqIdx.value", "io_fromStoreUnit_unalignQueueReq_0_bits_sqIdx_value", 6),
    ("unalignQueueReq.port0.bits.paddr", "io_fromStoreUnit_unalignQueueReq_0_bits_paddr", 48),
    ("unalignQueueReq.port1.valid", "io_fromStoreUnit_unalignQueueReq_1_valid", 1),
    ("unalignQueueReq.port1.bits.sqIdx.first_flag", "io_fromStoreUnit_unalignQueueReq_1_bits_sqIdx_first_flag", 1),
    ("unalignQueueReq.port1.bits.sqIdx.second_flag", "io_fromStoreUnit_unalignQueueReq_1_bits_sqIdx_second_flag", 1),
    ("unalignQueueReq.port1.bits.sqIdx.value", "io_fromStoreUnit_unalignQueueReq_1_bits_sqIdx_value", 6),
    ("unalignQueueReq.port1.bits.paddr", "io_fromStoreUnit_unalignQueueReq_1_bits_paddr", 48),
    ("writeToSbuffer.port0.req.ready", "io_writeToSbuffer_req_0_ready", 1),
    ("writeToSbuffer.port1.req.ready", "io_writeToSbuffer_req_1_ready", 1),
    ("sbufferCtrl.resp.empty", "io_sbufferCtrl_resp_empty", 1),
    ("toDCache.req.ready", "io_toDCache_req_ready", 1),
    ("toDCache.resp.valid", "io_toDCache_resp_valid", 1),
    ("toDCache.resp.bits.denied", "io_toDCache_resp_bits_denied", 1),
    ("toDCache.resp.bits.corrupt", "io_toDCache_resp_bits_corrupt", 1),
    ("forward.lane0.s0Req.valid", "io_forward_0_s0Req_valid", 1),
    ("forward.lane0.s0Req.bits.vaddr", "io_forward_0_s0Req_bits_vaddr", 50),
    ("forward.lane0.s0Req.bits.sqIdx.first_flag", "io_forward_0_s0Req_bits_sqIdx_first_flag", 1),
    ("forward.lane0.s0Req.bits.sqIdx.second_flag", "io_forward_0_s0Req_bits_sqIdx_second_flag", 1),
    ("forward.lane0.s0Req.bits.sqIdx.value", "io_forward_0_s0Req_bits_sqIdx_value", 6),
    ("forward.lane0.s0Req.bits.size", "io_forward_0_s0Req_bits_size", 3),
    ("forward.lane0.s0Req.bits.loadWaitBit", "io_forward_0_s0Req_bits_loadWaitBit", 1),
    ("forward.lane0.s0Req.bits.loadWaitStrict", "io_forward_0_s0Req_bits_loadWaitStrict", 1),
    ("forward.lane0.s0Req.bits.waitSqIdx.first_flag", "io_forward_0_s0Req_bits_waitSqIdx_first_flag", 1),
    ("forward.lane0.s0Req.bits.waitSqIdx.second_flag", "io_forward_0_s0Req_bits_waitSqIdx_second_flag", 1),
    ("forward.lane0.s0Req.bits.waitSqIdx.value", "io_forward_0_s0Req_bits_waitSqIdx_value", 6),
    ("forward.lane0.s1Req.paddr", "io_forward_0_s1Req_paddr", 48),
    ("forward.lane0.s1Kill", "io_forward_0_s1Kill", 1),
    ("forward.lane1.s0Req.valid", "io_forward_1_s0Req_valid", 1),
    ("forward.lane1.s0Req.bits.vaddr", "io_forward_1_s0Req_bits_vaddr", 50),
    ("forward.lane1.s0Req.bits.sqIdx.first_flag", "io_forward_1_s0Req_bits_sqIdx_first_flag", 1),
    ("forward.lane1.s0Req.bits.sqIdx.second_flag", "io_forward_1_s0Req_bits_sqIdx_second_flag", 1),
    ("forward.lane1.s0Req.bits.sqIdx.value", "io_forward_1_s0Req_bits_sqIdx_value", 6),
    ("forward.lane1.s0Req.bits.size", "io_forward_1_s0Req_bits_size", 3),
    ("forward.lane1.s0Req.bits.loadWaitBit", "io_forward_1_s0Req_bits_loadWaitBit", 1),
    ("forward.lane1.s0Req.bits.loadWaitStrict", "io_forward_1_s0Req_bits_loadWaitStrict", 1),
    ("forward.lane1.s0Req.bits.waitSqIdx.first_flag", "io_forward_1_s0Req_bits_waitSqIdx_first_flag", 1),
    ("forward.lane1.s0Req.bits.waitSqIdx.second_flag", "io_forward_1_s0Req_bits_waitSqIdx_second_flag", 1),
    ("forward.lane1.s0Req.bits.waitSqIdx.value", "io_forward_1_s0Req_bits_waitSqIdx_value", 6),
    ("forward.lane1.s1Req.paddr", "io_forward_1_s1Req_paddr", 48),
    ("forward.lane1.s1Kill", "io_forward_1_s1Kill", 1),
    ("forward.lane2.s0Req.valid", "io_forward_2_s0Req_valid", 1),
    ("forward.lane2.s0Req.bits.vaddr", "io_forward_2_s0Req_bits_vaddr", 50),
    ("forward.lane2.s0Req.bits.sqIdx.first_flag", "io_forward_2_s0Req_bits_sqIdx_first_flag", 1),
    ("forward.lane2.s0Req.bits.sqIdx.second_flag", "io_forward_2_s0Req_bits_sqIdx_second_flag", 1),
    ("forward.lane2.s0Req.bits.sqIdx.value", "io_forward_2_s0Req_bits_sqIdx_value", 6),
    ("forward.lane2.s0Req.bits.size", "io_forward_2_s0Req_bits_size", 3),
    ("forward.lane2.s0Req.bits.loadWaitBit", "io_forward_2_s0Req_bits_loadWaitBit", 1),
    ("forward.lane2.s0Req.bits.loadWaitStrict", "io_forward_2_s0Req_bits_loadWaitStrict", 1),
    ("forward.lane2.s0Req.bits.waitSqIdx.first_flag", "io_forward_2_s0Req_bits_waitSqIdx_first_flag", 1),
    ("forward.lane2.s0Req.bits.waitSqIdx.second_flag", "io_forward_2_s0Req_bits_waitSqIdx_second_flag", 1),
    ("forward.lane2.s0Req.bits.waitSqIdx.value", "io_forward_2_s0Req_bits_waitSqIdx_value", 6),
    ("forward.lane2.s1Req.paddr", "io_forward_2_s1Req_paddr", 48),
    ("forward.lane2.s1Kill", "io_forward_2_s1Kill", 1),
    ("toUncacheBuffer.req.ready", "io_toUncacheBuffer_req_ready", 1),
    ("toUncacheBuffer.idResp.valid", "io_toUncacheBuffer_idResp_valid", 1),
    ("toUncacheBuffer.idResp.bits.is2lq", "io_toUncacheBuffer_idResp_bits_is2lq", 1),
    ("toUncacheBuffer.resp.valid", "io_toUncacheBuffer_resp_valid", 1),
    ("writeBack.ready", "io_writeBack_ready", 1),
)


OUTPUT_FIELDS: tuple[tuple[str, str, int], ...] = (
    ("toLsqEnqCtrl.sqDeq.valid", "io_toLsqEnqCtrl_sqDeq_valid", 1),
    ("toLsqEnqCtrl.sqDeq.bits", "io_toLsqEnqCtrl_sqDeq_bits", 2),
    ("toLsqEnqCtrl.sqRedirectPtr.valid", "io_toLsqEnqCtrl_sqRedirectPtr_valid", 1),
    ("toLsqEnqCtrl.sqRedirectPtr.bits.first_flag", "io_toLsqEnqCtrl_sqRedirectPtr_bits_first_flag", 1),
    ("toLsqEnqCtrl.sqRedirectPtr.bits.second_flag", "io_toLsqEnqCtrl_sqRedirectPtr_bits_second_flag", 1),
    ("toLsqEnqCtrl.sqRedirectPtr.bits.value", "io_toLsqEnqCtrl_sqRedirectPtr_bits_value", 6),
    ("toLsqEnqCtrl.sqRecoverStall", "io_toLsqEnqCtrl_sqRecoverStall", 1),
    ("unalignQueueReq.port0.ready", "io_fromStoreUnit_unalignQueueReq_0_ready", 1),
    ("unalignQueueReq.port1.ready", "io_fromStoreUnit_unalignQueueReq_1_ready", 1),
    ("writeToSbuffer.port0.req.valid", "io_writeToSbuffer_req_0_valid", 1),
    ("writeToSbuffer.port0.req.bits.vaddr", "io_writeToSbuffer_req_0_bits_vaddr", 50),
    ("writeToSbuffer.port0.req.bits.data", "io_writeToSbuffer_req_0_bits_data", 128),
    ("writeToSbuffer.port0.req.bits.mask", "io_writeToSbuffer_req_0_bits_mask", 16),
    ("writeToSbuffer.port0.req.bits.addr", "io_writeToSbuffer_req_0_bits_addr", 48),
    ("writeToSbuffer.port0.req.bits.wline", "io_writeToSbuffer_req_0_bits_wline", 1),
    ("writeToSbuffer.port1.req.valid", "io_writeToSbuffer_req_1_valid", 1),
    ("writeToSbuffer.port1.req.bits.vaddr", "io_writeToSbuffer_req_1_bits_vaddr", 50),
    ("writeToSbuffer.port1.req.bits.data", "io_writeToSbuffer_req_1_bits_data", 128),
    ("writeToSbuffer.port1.req.bits.mask", "io_writeToSbuffer_req_1_bits_mask", 16),
    ("writeToSbuffer.port1.req.bits.addr", "io_writeToSbuffer_req_1_bits_addr", 48),
    ("writeToSbuffer.port1.req.bits.wline", "io_writeToSbuffer_req_1_bits_wline", 1),
    ("sbufferCtrl.req.flush", "io_sbufferCtrl_req_flush", 1),
    ("sbufferCtrl.req.forceWrite", "io_sbufferCtrl_req_forceWrite", 1),
    ("toDCache.req.valid", "io_toDCache_req_valid", 1),
    ("toDCache.req.bits.opcode", "io_toDCache_req_bits_opcode", 3),
    ("toDCache.req.bits.address", "io_toDCache_req_bits_address", 64),
    ("toDCache.resp.ready", "io_toDCache_resp_ready", 1),
    ("forward.lane0.s2Resp.valid", "io_forward_0_s2Resp_valid", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte0", "io_forward_0_s2Resp_bits_forwardMask_0", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte1", "io_forward_0_s2Resp_bits_forwardMask_1", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte2", "io_forward_0_s2Resp_bits_forwardMask_2", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte3", "io_forward_0_s2Resp_bits_forwardMask_3", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte4", "io_forward_0_s2Resp_bits_forwardMask_4", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte5", "io_forward_0_s2Resp_bits_forwardMask_5", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte6", "io_forward_0_s2Resp_bits_forwardMask_6", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte7", "io_forward_0_s2Resp_bits_forwardMask_7", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte8", "io_forward_0_s2Resp_bits_forwardMask_8", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte9", "io_forward_0_s2Resp_bits_forwardMask_9", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte10", "io_forward_0_s2Resp_bits_forwardMask_10", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte11", "io_forward_0_s2Resp_bits_forwardMask_11", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte12", "io_forward_0_s2Resp_bits_forwardMask_12", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte13", "io_forward_0_s2Resp_bits_forwardMask_13", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte14", "io_forward_0_s2Resp_bits_forwardMask_14", 1),
    ("forward.lane0.s2Resp.bits.forwardMask.byte15", "io_forward_0_s2Resp_bits_forwardMask_15", 1),
    ("forward.lane0.s2Resp.bits.forwardData.byte0", "io_forward_0_s2Resp_bits_forwardData_0", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte1", "io_forward_0_s2Resp_bits_forwardData_1", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte2", "io_forward_0_s2Resp_bits_forwardData_2", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte3", "io_forward_0_s2Resp_bits_forwardData_3", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte4", "io_forward_0_s2Resp_bits_forwardData_4", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte5", "io_forward_0_s2Resp_bits_forwardData_5", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte6", "io_forward_0_s2Resp_bits_forwardData_6", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte7", "io_forward_0_s2Resp_bits_forwardData_7", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte8", "io_forward_0_s2Resp_bits_forwardData_8", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte9", "io_forward_0_s2Resp_bits_forwardData_9", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte10", "io_forward_0_s2Resp_bits_forwardData_10", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte11", "io_forward_0_s2Resp_bits_forwardData_11", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte12", "io_forward_0_s2Resp_bits_forwardData_12", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte13", "io_forward_0_s2Resp_bits_forwardData_13", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte14", "io_forward_0_s2Resp_bits_forwardData_14", 8),
    ("forward.lane0.s2Resp.bits.forwardData.byte15", "io_forward_0_s2Resp_bits_forwardData_15", 8),
    ("forward.lane0.s2Resp.bits.forwardInvalid", "io_forward_0_s2Resp_bits_forwardInvalid", 1),
    ("forward.lane0.s2Resp.bits.matchInvalid", "io_forward_0_s2Resp_bits_matchInvalid", 1),
    ("forward.lane0.s2Resp.bits.addrInvalid.valid", "io_forward_0_s2Resp_bits_addrInvalid_valid", 1),
    ("forward.lane0.s2Resp.bits.addrInvalid.bits.first_flag", "io_forward_0_s2Resp_bits_addrInvalid_bits_first_flag", 1),
    ("forward.lane0.s2Resp.bits.addrInvalid.bits.second_flag", "io_forward_0_s2Resp_bits_addrInvalid_bits_second_flag", 1),
    ("forward.lane0.s2Resp.bits.addrInvalid.bits.value", "io_forward_0_s2Resp_bits_addrInvalid_bits_value", 6),
    ("forward.lane0.s2Resp.bits.dataInvalid.valid", "io_forward_0_s2Resp_bits_dataInvalid_valid", 1),
    ("forward.lane0.s2Resp.bits.dataInvalid.bits.first_flag", "io_forward_0_s2Resp_bits_dataInvalid_bits_first_flag", 1),
    ("forward.lane0.s2Resp.bits.dataInvalid.bits.second_flag", "io_forward_0_s2Resp_bits_dataInvalid_bits_second_flag", 1),
    ("forward.lane0.s2Resp.bits.dataInvalid.bits.value", "io_forward_0_s2Resp_bits_dataInvalid_bits_value", 6),
    ("forward.lane1.s2Resp.valid", "io_forward_1_s2Resp_valid", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte0", "io_forward_1_s2Resp_bits_forwardMask_0", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte1", "io_forward_1_s2Resp_bits_forwardMask_1", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte2", "io_forward_1_s2Resp_bits_forwardMask_2", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte3", "io_forward_1_s2Resp_bits_forwardMask_3", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte4", "io_forward_1_s2Resp_bits_forwardMask_4", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte5", "io_forward_1_s2Resp_bits_forwardMask_5", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte6", "io_forward_1_s2Resp_bits_forwardMask_6", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte7", "io_forward_1_s2Resp_bits_forwardMask_7", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte8", "io_forward_1_s2Resp_bits_forwardMask_8", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte9", "io_forward_1_s2Resp_bits_forwardMask_9", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte10", "io_forward_1_s2Resp_bits_forwardMask_10", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte11", "io_forward_1_s2Resp_bits_forwardMask_11", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte12", "io_forward_1_s2Resp_bits_forwardMask_12", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte13", "io_forward_1_s2Resp_bits_forwardMask_13", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte14", "io_forward_1_s2Resp_bits_forwardMask_14", 1),
    ("forward.lane1.s2Resp.bits.forwardMask.byte15", "io_forward_1_s2Resp_bits_forwardMask_15", 1),
    ("forward.lane1.s2Resp.bits.forwardData.byte0", "io_forward_1_s2Resp_bits_forwardData_0", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte1", "io_forward_1_s2Resp_bits_forwardData_1", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte2", "io_forward_1_s2Resp_bits_forwardData_2", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte3", "io_forward_1_s2Resp_bits_forwardData_3", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte4", "io_forward_1_s2Resp_bits_forwardData_4", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte5", "io_forward_1_s2Resp_bits_forwardData_5", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte6", "io_forward_1_s2Resp_bits_forwardData_6", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte7", "io_forward_1_s2Resp_bits_forwardData_7", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte8", "io_forward_1_s2Resp_bits_forwardData_8", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte9", "io_forward_1_s2Resp_bits_forwardData_9", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte10", "io_forward_1_s2Resp_bits_forwardData_10", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte11", "io_forward_1_s2Resp_bits_forwardData_11", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte12", "io_forward_1_s2Resp_bits_forwardData_12", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte13", "io_forward_1_s2Resp_bits_forwardData_13", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte14", "io_forward_1_s2Resp_bits_forwardData_14", 8),
    ("forward.lane1.s2Resp.bits.forwardData.byte15", "io_forward_1_s2Resp_bits_forwardData_15", 8),
    ("forward.lane1.s2Resp.bits.forwardInvalid", "io_forward_1_s2Resp_bits_forwardInvalid", 1),
    ("forward.lane1.s2Resp.bits.matchInvalid", "io_forward_1_s2Resp_bits_matchInvalid", 1),
    ("forward.lane1.s2Resp.bits.addrInvalid.valid", "io_forward_1_s2Resp_bits_addrInvalid_valid", 1),
    ("forward.lane1.s2Resp.bits.addrInvalid.bits.first_flag", "io_forward_1_s2Resp_bits_addrInvalid_bits_first_flag", 1),
    ("forward.lane1.s2Resp.bits.addrInvalid.bits.second_flag", "io_forward_1_s2Resp_bits_addrInvalid_bits_second_flag", 1),
    ("forward.lane1.s2Resp.bits.addrInvalid.bits.value", "io_forward_1_s2Resp_bits_addrInvalid_bits_value", 6),
    ("forward.lane1.s2Resp.bits.dataInvalid.valid", "io_forward_1_s2Resp_bits_dataInvalid_valid", 1),
    ("forward.lane1.s2Resp.bits.dataInvalid.bits.first_flag", "io_forward_1_s2Resp_bits_dataInvalid_bits_first_flag", 1),
    ("forward.lane1.s2Resp.bits.dataInvalid.bits.second_flag", "io_forward_1_s2Resp_bits_dataInvalid_bits_second_flag", 1),
    ("forward.lane1.s2Resp.bits.dataInvalid.bits.value", "io_forward_1_s2Resp_bits_dataInvalid_bits_value", 6),
    ("forward.lane2.s2Resp.valid", "io_forward_2_s2Resp_valid", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte0", "io_forward_2_s2Resp_bits_forwardMask_0", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte1", "io_forward_2_s2Resp_bits_forwardMask_1", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte2", "io_forward_2_s2Resp_bits_forwardMask_2", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte3", "io_forward_2_s2Resp_bits_forwardMask_3", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte4", "io_forward_2_s2Resp_bits_forwardMask_4", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte5", "io_forward_2_s2Resp_bits_forwardMask_5", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte6", "io_forward_2_s2Resp_bits_forwardMask_6", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte7", "io_forward_2_s2Resp_bits_forwardMask_7", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte8", "io_forward_2_s2Resp_bits_forwardMask_8", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte9", "io_forward_2_s2Resp_bits_forwardMask_9", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte10", "io_forward_2_s2Resp_bits_forwardMask_10", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte11", "io_forward_2_s2Resp_bits_forwardMask_11", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte12", "io_forward_2_s2Resp_bits_forwardMask_12", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte13", "io_forward_2_s2Resp_bits_forwardMask_13", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte14", "io_forward_2_s2Resp_bits_forwardMask_14", 1),
    ("forward.lane2.s2Resp.bits.forwardMask.byte15", "io_forward_2_s2Resp_bits_forwardMask_15", 1),
    ("forward.lane2.s2Resp.bits.forwardData.byte0", "io_forward_2_s2Resp_bits_forwardData_0", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte1", "io_forward_2_s2Resp_bits_forwardData_1", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte2", "io_forward_2_s2Resp_bits_forwardData_2", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte3", "io_forward_2_s2Resp_bits_forwardData_3", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte4", "io_forward_2_s2Resp_bits_forwardData_4", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte5", "io_forward_2_s2Resp_bits_forwardData_5", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte6", "io_forward_2_s2Resp_bits_forwardData_6", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte7", "io_forward_2_s2Resp_bits_forwardData_7", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte8", "io_forward_2_s2Resp_bits_forwardData_8", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte9", "io_forward_2_s2Resp_bits_forwardData_9", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte10", "io_forward_2_s2Resp_bits_forwardData_10", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte11", "io_forward_2_s2Resp_bits_forwardData_11", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte12", "io_forward_2_s2Resp_bits_forwardData_12", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte13", "io_forward_2_s2Resp_bits_forwardData_13", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte14", "io_forward_2_s2Resp_bits_forwardData_14", 8),
    ("forward.lane2.s2Resp.bits.forwardData.byte15", "io_forward_2_s2Resp_bits_forwardData_15", 8),
    ("forward.lane2.s2Resp.bits.forwardInvalid", "io_forward_2_s2Resp_bits_forwardInvalid", 1),
    ("forward.lane2.s2Resp.bits.matchInvalid", "io_forward_2_s2Resp_bits_matchInvalid", 1),
    ("forward.lane2.s2Resp.bits.addrInvalid.valid", "io_forward_2_s2Resp_bits_addrInvalid_valid", 1),
    ("forward.lane2.s2Resp.bits.addrInvalid.bits.first_flag", "io_forward_2_s2Resp_bits_addrInvalid_bits_first_flag", 1),
    ("forward.lane2.s2Resp.bits.addrInvalid.bits.second_flag", "io_forward_2_s2Resp_bits_addrInvalid_bits_second_flag", 1),
    ("forward.lane2.s2Resp.bits.addrInvalid.bits.value", "io_forward_2_s2Resp_bits_addrInvalid_bits_value", 6),
    ("forward.lane2.s2Resp.bits.dataInvalid.valid", "io_forward_2_s2Resp_bits_dataInvalid_valid", 1),
    ("forward.lane2.s2Resp.bits.dataInvalid.bits.first_flag", "io_forward_2_s2Resp_bits_dataInvalid_bits_first_flag", 1),
    ("forward.lane2.s2Resp.bits.dataInvalid.bits.second_flag", "io_forward_2_s2Resp_bits_dataInvalid_bits_second_flag", 1),
    ("forward.lane2.s2Resp.bits.dataInvalid.bits.value", "io_forward_2_s2Resp_bits_dataInvalid_bits_value", 6),
    ("toRob.mmioBusy", "io_toRob_mmioBusy", 1),
    ("toUncacheBuffer.req.valid", "io_toUncacheBuffer_req_valid", 1),
    ("toUncacheBuffer.req.bits.robIdx.flag", "io_toUncacheBuffer_req_bits_robIdx_flag", 1),
    ("toUncacheBuffer.req.bits.robIdx.value", "io_toUncacheBuffer_req_bits_robIdx_value", 8),
    ("toUncacheBuffer.req.bits.robIdx.isFormer", "io_toUncacheBuffer_req_bits_robIdx_isFormer", 1),
    ("toUncacheBuffer.req.bits.addr", "io_toUncacheBuffer_req_bits_addr", 48),
    ("toUncacheBuffer.req.bits.vaddr", "io_toUncacheBuffer_req_bits_vaddr", 50),
    ("toUncacheBuffer.req.bits.data", "io_toUncacheBuffer_req_bits_data", 64),
    ("toUncacheBuffer.req.bits.mask", "io_toUncacheBuffer_req_bits_mask", 8),
    ("toUncacheBuffer.req.bits.id", "io_toUncacheBuffer_req_bits_id", 7),
    ("toUncacheBuffer.req.bits.nc", "io_toUncacheBuffer_req_bits_nc", 1),
    ("toUncacheBuffer.req.bits.memBackTypeMM", "io_toUncacheBuffer_req_bits_memBackTypeMM", 1),
    ("writeBack.valid", "io_writeBack_valid", 1),
    ("writeBack.bits.robIdx.flag", "io_writeBack_bits_robIdx_flag", 1),
    ("writeBack.bits.robIdx.value", "io_writeBack_bits_robIdx_value", 8),
    ("writeBack.bits.robIdx.isFormer", "io_writeBack_bits_robIdx_isFormer", 1),
    ("writeBack.bits.exceptionVec_19", "io_writeBack_bits_exceptionVec_19", 1),
    ("writeBack.bits.exceptionVec_7", "io_writeBack_bits_exceptionVec_7", 1),
    ("writeBack.bits.debugInfo.isMMIO", "io_writeBack_bits_debugInfo_isMMIO", 1),
    ("writeBack.bits.debugInfo.isNCIO", "io_writeBack_bits_debugInfo_isNCIO", 1),
    ("status.sqEmpty", "io_sqEmpty", 1),
    ("status.sqFull", "io_sqFull", 1),
    ("toLoadQueue.stAddrReadySqPtr.first_flag", "io_toLoadQueue_stAddrReadySqPtr_first_flag", 1),
    ("toLoadQueue.stAddrReadySqPtr.second_flag", "io_toLoadQueue_stAddrReadySqPtr_second_flag", 1),
    ("toLoadQueue.stAddrReadySqPtr.value", "io_toLoadQueue_stAddrReadySqPtr_value", 6),
    ("toLoadQueue.stAddrReadyVec.v0", "io_toLoadQueue_stAddrReadyVec_0", 1),
    ("toLoadQueue.stAddrReadyVec.v1", "io_toLoadQueue_stAddrReadyVec_1", 1),
    ("toLoadQueue.stAddrReadyVec.v2", "io_toLoadQueue_stAddrReadyVec_2", 1),
    ("toLoadQueue.stAddrReadyVec.v3", "io_toLoadQueue_stAddrReadyVec_3", 1),
    ("toLoadQueue.stAddrReadyVec.v4", "io_toLoadQueue_stAddrReadyVec_4", 1),
    ("toLoadQueue.stAddrReadyVec.v5", "io_toLoadQueue_stAddrReadyVec_5", 1),
    ("toLoadQueue.stAddrReadyVec.v6", "io_toLoadQueue_stAddrReadyVec_6", 1),
    ("toLoadQueue.stAddrReadyVec.v7", "io_toLoadQueue_stAddrReadyVec_7", 1),
    ("toLoadQueue.stAddrReadyVec.v8", "io_toLoadQueue_stAddrReadyVec_8", 1),
    ("toLoadQueue.stAddrReadyVec.v9", "io_toLoadQueue_stAddrReadyVec_9", 1),
    ("toLoadQueue.stAddrReadyVec.v10", "io_toLoadQueue_stAddrReadyVec_10", 1),
    ("toLoadQueue.stAddrReadyVec.v11", "io_toLoadQueue_stAddrReadyVec_11", 1),
    ("toLoadQueue.stAddrReadyVec.v12", "io_toLoadQueue_stAddrReadyVec_12", 1),
    ("toLoadQueue.stAddrReadyVec.v13", "io_toLoadQueue_stAddrReadyVec_13", 1),
    ("toLoadQueue.stAddrReadyVec.v14", "io_toLoadQueue_stAddrReadyVec_14", 1),
    ("toLoadQueue.stAddrReadyVec.v15", "io_toLoadQueue_stAddrReadyVec_15", 1),
    ("toLoadQueue.stAddrReadyVec.v16", "io_toLoadQueue_stAddrReadyVec_16", 1),
    ("toLoadQueue.stAddrReadyVec.v17", "io_toLoadQueue_stAddrReadyVec_17", 1),
    ("toLoadQueue.stAddrReadyVec.v18", "io_toLoadQueue_stAddrReadyVec_18", 1),
    ("toLoadQueue.stAddrReadyVec.v19", "io_toLoadQueue_stAddrReadyVec_19", 1),
    ("toLoadQueue.stAddrReadyVec.v20", "io_toLoadQueue_stAddrReadyVec_20", 1),
    ("toLoadQueue.stAddrReadyVec.v21", "io_toLoadQueue_stAddrReadyVec_21", 1),
    ("toLoadQueue.stAddrReadyVec.v22", "io_toLoadQueue_stAddrReadyVec_22", 1),
    ("toLoadQueue.stAddrReadyVec.v23", "io_toLoadQueue_stAddrReadyVec_23", 1),
    ("toLoadQueue.stAddrReadyVec.v24", "io_toLoadQueue_stAddrReadyVec_24", 1),
    ("toLoadQueue.stAddrReadyVec.v25", "io_toLoadQueue_stAddrReadyVec_25", 1),
    ("toLoadQueue.stAddrReadyVec.v26", "io_toLoadQueue_stAddrReadyVec_26", 1),
    ("toLoadQueue.stAddrReadyVec.v27", "io_toLoadQueue_stAddrReadyVec_27", 1),
    ("toLoadQueue.stAddrReadyVec.v28", "io_toLoadQueue_stAddrReadyVec_28", 1),
    ("toLoadQueue.stAddrReadyVec.v29", "io_toLoadQueue_stAddrReadyVec_29", 1),
    ("toLoadQueue.stAddrReadyVec.v30", "io_toLoadQueue_stAddrReadyVec_30", 1),
    ("toLoadQueue.stAddrReadyVec.v31", "io_toLoadQueue_stAddrReadyVec_31", 1),
    ("toLoadQueue.stAddrReadyVec.v32", "io_toLoadQueue_stAddrReadyVec_32", 1),
    ("toLoadQueue.stAddrReadyVec.v33", "io_toLoadQueue_stAddrReadyVec_33", 1),
    ("toLoadQueue.stAddrReadyVec.v34", "io_toLoadQueue_stAddrReadyVec_34", 1),
    ("toLoadQueue.stAddrReadyVec.v35", "io_toLoadQueue_stAddrReadyVec_35", 1),
    ("toLoadQueue.stAddrReadyVec.v36", "io_toLoadQueue_stAddrReadyVec_36", 1),
    ("toLoadQueue.stAddrReadyVec.v37", "io_toLoadQueue_stAddrReadyVec_37", 1),
    ("toLoadQueue.stAddrReadyVec.v38", "io_toLoadQueue_stAddrReadyVec_38", 1),
    ("toLoadQueue.stAddrReadyVec.v39", "io_toLoadQueue_stAddrReadyVec_39", 1),
    ("toLoadQueue.stAddrReadyVec.v40", "io_toLoadQueue_stAddrReadyVec_40", 1),
    ("toLoadQueue.stAddrReadyVec.v41", "io_toLoadQueue_stAddrReadyVec_41", 1),
    ("toLoadQueue.stAddrReadyVec.v42", "io_toLoadQueue_stAddrReadyVec_42", 1),
    ("toLoadQueue.stAddrReadyVec.v43", "io_toLoadQueue_stAddrReadyVec_43", 1),
    ("toLoadQueue.stAddrReadyVec.v44", "io_toLoadQueue_stAddrReadyVec_44", 1),
    ("toLoadQueue.stAddrReadyVec.v45", "io_toLoadQueue_stAddrReadyVec_45", 1),
    ("toLoadQueue.stAddrReadyVec.v46", "io_toLoadQueue_stAddrReadyVec_46", 1),
    ("toLoadQueue.stAddrReadyVec.v47", "io_toLoadQueue_stAddrReadyVec_47", 1),
    ("toLoadQueue.stAddrReadyVec.v48", "io_toLoadQueue_stAddrReadyVec_48", 1),
    ("toLoadQueue.stAddrReadyVec.v49", "io_toLoadQueue_stAddrReadyVec_49", 1),
    ("toLoadQueue.stAddrReadyVec.v50", "io_toLoadQueue_stAddrReadyVec_50", 1),
    ("toLoadQueue.stAddrReadyVec.v51", "io_toLoadQueue_stAddrReadyVec_51", 1),
    ("toLoadQueue.stAddrReadyVec.v52", "io_toLoadQueue_stAddrReadyVec_52", 1),
    ("toLoadQueue.stAddrReadyVec.v53", "io_toLoadQueue_stAddrReadyVec_53", 1),
    ("toLoadQueue.stAddrReadyVec.v54", "io_toLoadQueue_stAddrReadyVec_54", 1),
    ("toLoadQueue.stAddrReadyVec.v55", "io_toLoadQueue_stAddrReadyVec_55", 1),
    ("toLoadQueue.stAddrReadyVec.v56", "io_toLoadQueue_stAddrReadyVec_56", 1),
    ("toLoadQueue.stAddrReadyVec.v57", "io_toLoadQueue_stAddrReadyVec_57", 1),
    ("toLoadQueue.stAddrReadyVec.v58", "io_toLoadQueue_stAddrReadyVec_58", 1),
    ("toLoadQueue.stAddrReadyVec.v59", "io_toLoadQueue_stAddrReadyVec_59", 1),
    ("toLoadQueue.stAddrReadyVec.v60", "io_toLoadQueue_stAddrReadyVec_60", 1),
    ("toLoadQueue.stAddrReadyVec.v61", "io_toLoadQueue_stAddrReadyVec_61", 1),
    ("toLoadQueue.stAddrReadyVec.v62", "io_toLoadQueue_stAddrReadyVec_62", 1),
    ("toLoadQueue.stAddrReadyVec.v63", "io_toLoadQueue_stAddrReadyVec_63", 1),
    ("toLoadQueue.stDataReadySqPtr.first_flag", "io_toLoadQueue_stDataReadySqPtr_first_flag", 1),
    ("toLoadQueue.stDataReadySqPtr.second_flag", "io_toLoadQueue_stDataReadySqPtr_second_flag", 1),
    ("toLoadQueue.stDataReadySqPtr.value", "io_toLoadQueue_stDataReadySqPtr_value", 6),
    ("toLoadQueue.stDataReadyVec.v0", "io_toLoadQueue_stDataReadyVec_0", 1),
    ("toLoadQueue.stDataReadyVec.v1", "io_toLoadQueue_stDataReadyVec_1", 1),
    ("toLoadQueue.stDataReadyVec.v2", "io_toLoadQueue_stDataReadyVec_2", 1),
    ("toLoadQueue.stDataReadyVec.v3", "io_toLoadQueue_stDataReadyVec_3", 1),
    ("toLoadQueue.stDataReadyVec.v4", "io_toLoadQueue_stDataReadyVec_4", 1),
    ("toLoadQueue.stDataReadyVec.v5", "io_toLoadQueue_stDataReadyVec_5", 1),
    ("toLoadQueue.stDataReadyVec.v6", "io_toLoadQueue_stDataReadyVec_6", 1),
    ("toLoadQueue.stDataReadyVec.v7", "io_toLoadQueue_stDataReadyVec_7", 1),
    ("toLoadQueue.stDataReadyVec.v8", "io_toLoadQueue_stDataReadyVec_8", 1),
    ("toLoadQueue.stDataReadyVec.v9", "io_toLoadQueue_stDataReadyVec_9", 1),
    ("toLoadQueue.stDataReadyVec.v10", "io_toLoadQueue_stDataReadyVec_10", 1),
    ("toLoadQueue.stDataReadyVec.v11", "io_toLoadQueue_stDataReadyVec_11", 1),
    ("toLoadQueue.stDataReadyVec.v12", "io_toLoadQueue_stDataReadyVec_12", 1),
    ("toLoadQueue.stDataReadyVec.v13", "io_toLoadQueue_stDataReadyVec_13", 1),
    ("toLoadQueue.stDataReadyVec.v14", "io_toLoadQueue_stDataReadyVec_14", 1),
    ("toLoadQueue.stDataReadyVec.v15", "io_toLoadQueue_stDataReadyVec_15", 1),
    ("toLoadQueue.stDataReadyVec.v16", "io_toLoadQueue_stDataReadyVec_16", 1),
    ("toLoadQueue.stDataReadyVec.v17", "io_toLoadQueue_stDataReadyVec_17", 1),
    ("toLoadQueue.stDataReadyVec.v18", "io_toLoadQueue_stDataReadyVec_18", 1),
    ("toLoadQueue.stDataReadyVec.v19", "io_toLoadQueue_stDataReadyVec_19", 1),
    ("toLoadQueue.stDataReadyVec.v20", "io_toLoadQueue_stDataReadyVec_20", 1),
    ("toLoadQueue.stDataReadyVec.v21", "io_toLoadQueue_stDataReadyVec_21", 1),
    ("toLoadQueue.stDataReadyVec.v22", "io_toLoadQueue_stDataReadyVec_22", 1),
    ("toLoadQueue.stDataReadyVec.v23", "io_toLoadQueue_stDataReadyVec_23", 1),
    ("toLoadQueue.stDataReadyVec.v24", "io_toLoadQueue_stDataReadyVec_24", 1),
    ("toLoadQueue.stDataReadyVec.v25", "io_toLoadQueue_stDataReadyVec_25", 1),
    ("toLoadQueue.stDataReadyVec.v26", "io_toLoadQueue_stDataReadyVec_26", 1),
    ("toLoadQueue.stDataReadyVec.v27", "io_toLoadQueue_stDataReadyVec_27", 1),
    ("toLoadQueue.stDataReadyVec.v28", "io_toLoadQueue_stDataReadyVec_28", 1),
    ("toLoadQueue.stDataReadyVec.v29", "io_toLoadQueue_stDataReadyVec_29", 1),
    ("toLoadQueue.stDataReadyVec.v30", "io_toLoadQueue_stDataReadyVec_30", 1),
    ("toLoadQueue.stDataReadyVec.v31", "io_toLoadQueue_stDataReadyVec_31", 1),
    ("toLoadQueue.stDataReadyVec.v32", "io_toLoadQueue_stDataReadyVec_32", 1),
    ("toLoadQueue.stDataReadyVec.v33", "io_toLoadQueue_stDataReadyVec_33", 1),
    ("toLoadQueue.stDataReadyVec.v34", "io_toLoadQueue_stDataReadyVec_34", 1),
    ("toLoadQueue.stDataReadyVec.v35", "io_toLoadQueue_stDataReadyVec_35", 1),
    ("toLoadQueue.stDataReadyVec.v36", "io_toLoadQueue_stDataReadyVec_36", 1),
    ("toLoadQueue.stDataReadyVec.v37", "io_toLoadQueue_stDataReadyVec_37", 1),
    ("toLoadQueue.stDataReadyVec.v38", "io_toLoadQueue_stDataReadyVec_38", 1),
    ("toLoadQueue.stDataReadyVec.v39", "io_toLoadQueue_stDataReadyVec_39", 1),
    ("toLoadQueue.stDataReadyVec.v40", "io_toLoadQueue_stDataReadyVec_40", 1),
    ("toLoadQueue.stDataReadyVec.v41", "io_toLoadQueue_stDataReadyVec_41", 1),
    ("toLoadQueue.stDataReadyVec.v42", "io_toLoadQueue_stDataReadyVec_42", 1),
    ("toLoadQueue.stDataReadyVec.v43", "io_toLoadQueue_stDataReadyVec_43", 1),
    ("toLoadQueue.stDataReadyVec.v44", "io_toLoadQueue_stDataReadyVec_44", 1),
    ("toLoadQueue.stDataReadyVec.v45", "io_toLoadQueue_stDataReadyVec_45", 1),
    ("toLoadQueue.stDataReadyVec.v46", "io_toLoadQueue_stDataReadyVec_46", 1),
    ("toLoadQueue.stDataReadyVec.v47", "io_toLoadQueue_stDataReadyVec_47", 1),
    ("toLoadQueue.stDataReadyVec.v48", "io_toLoadQueue_stDataReadyVec_48", 1),
    ("toLoadQueue.stDataReadyVec.v49", "io_toLoadQueue_stDataReadyVec_49", 1),
    ("toLoadQueue.stDataReadyVec.v50", "io_toLoadQueue_stDataReadyVec_50", 1),
    ("toLoadQueue.stDataReadyVec.v51", "io_toLoadQueue_stDataReadyVec_51", 1),
    ("toLoadQueue.stDataReadyVec.v52", "io_toLoadQueue_stDataReadyVec_52", 1),
    ("toLoadQueue.stDataReadyVec.v53", "io_toLoadQueue_stDataReadyVec_53", 1),
    ("toLoadQueue.stDataReadyVec.v54", "io_toLoadQueue_stDataReadyVec_54", 1),
    ("toLoadQueue.stDataReadyVec.v55", "io_toLoadQueue_stDataReadyVec_55", 1),
    ("toLoadQueue.stDataReadyVec.v56", "io_toLoadQueue_stDataReadyVec_56", 1),
    ("toLoadQueue.stDataReadyVec.v57", "io_toLoadQueue_stDataReadyVec_57", 1),
    ("toLoadQueue.stDataReadyVec.v58", "io_toLoadQueue_stDataReadyVec_58", 1),
    ("toLoadQueue.stDataReadyVec.v59", "io_toLoadQueue_stDataReadyVec_59", 1),
    ("toLoadQueue.stDataReadyVec.v60", "io_toLoadQueue_stDataReadyVec_60", 1),
    ("toLoadQueue.stDataReadyVec.v61", "io_toLoadQueue_stDataReadyVec_61", 1),
    ("toLoadQueue.stDataReadyVec.v62", "io_toLoadQueue_stDataReadyVec_62", 1),
    ("toLoadQueue.stDataReadyVec.v63", "io_toLoadQueue_stDataReadyVec_63", 1),
    ("exceptionInfo.valid", "io_exceptionInfo_valid", 1),
    ("exceptionInfo.bits.robIdx.flag", "io_exceptionInfo_bits_robIdx_flag", 1),
    ("exceptionInfo.bits.robIdx.value", "io_exceptionInfo_bits_robIdx_value", 8),
    ("exceptionInfo.bits.robIdx.isFormer", "io_exceptionInfo_bits_robIdx_isFormer", 1),
    ("exceptionInfo.bits.exceptionVec_19", "io_exceptionInfo_bits_exceptionVec_19", 1),
    ("exceptionInfo.bits.exceptionVec_7", "io_exceptionInfo_bits_exceptionVec_7", 1),
    ("exceptionInfo.bits.vaddr", "io_exceptionInfo_bits_vaddr", 64),
    ("exceptionInfo.bits.isHyper", "io_exceptionInfo_bits_isHyper", 1),
    ("sqDeqPtr.first_flag", "io_sqDeqPtr_first_flag", 1),
    ("sqDeqPtr.second_flag", "io_sqDeqPtr_second_flag", 1),
    ("sqDeqPtr.value", "io_sqDeqPtr_value", 6),
    ("physicalUpperSqIdx.first_flag", "io_physicalUpperSqIdx_first_flag", 1),
    ("physicalUpperSqIdx.second_flag", "io_physicalUpperSqIdx_second_flag", 1),
    ("physicalUpperSqIdx.value", "io_physicalUpperSqIdx_value", 6),
    ("perf.p0.value", "io_perf_0_value", 6),
    ("perf.p1.value", "io_perf_1_value", 6),
    ("perf.p2.value", "io_perf_2_value", 6),
    ("perf.p3.value", "io_perf_3_value", 6),
    ("perf.p4.value", "io_perf_4_value", 6),
    ("perf.p5.value", "io_perf_5_value", 6),
    ("perf.p6.value", "io_perf_6_value", 6),
    ("perf.p7.value", "io_perf_7_value", 6),
    ("perf.p8.value", "io_perf_8_value", 6),
    ("perf.p9.value", "io_perf_9_value", 6),
    ("perf.p10.value", "io_perf_10_value", 6),
    ("perf.p11.value", "io_perf_11_value", 6),
)


def _build_schema(fields: tuple[tuple[str, str, int], ...]) -> dict:
    """Turn flat (logical_path, pin, width) rows into a nested Bundle schema."""
    root: dict = {}
    for logical_path, port, width in fields:
        node = root
        parts = logical_path.split(".")
        for part in parts:
            if not part.isidentifier() or keyword.iskeyword(part):
                raise PortBindingError(
                    f"logical path segment {part!r} in {logical_path!r} is not a valid Bundle field name"
                )
        for part in parts[:-1]:
            child = node.setdefault(part, {})
            if not isinstance(child, dict):
                raise PortBindingError(
                    f"logical field {logical_path!r} collides with another field at {part!r}"
                )
            node = child
        leaf = parts[-1]
        if leaf in node:
            raise PortBindingError(
                f"duplicate logical field {logical_path!r} in port manifest"
            )
        node[leaf] = Field(port, width=width)
    return root


def _validate_manifest(dut) -> dict[str, dict[str, object]]:
    """Check pin existence, metadata, direction and unique ownership."""
    manifest: dict[str, dict[str, object]] = {}
    owners: dict[int, tuple[str, str, str]] = {}
    for direction, fields in (("in", INPUT_FIELDS), ("out", OUTPUT_FIELDS)):
        for logical_path, port, expected_width in fields:
            if not hasattr(dut, port):
                raise PortBindingError(
                    f"missing DUT port {port!r} required by {direction} field "
                    f"{logical_path!r}"
                )
            pin = getattr(dut, port)
            kind = type(pin)
            expected_io = getattr(kind, "In" if direction == "in" else "Out", None)
            if expected_io is None:
                raise PortBindingError(
                    f"port {port!r} exposes no In/Out metadata for {logical_path!r}"
                )
            actual_io = getattr(pin, "mIOType", None)
            if actual_io is None:
                raise PortBindingError(
                    f"port metadata missing mIOType for {port!r} ({logical_path!r})"
                )
            if actual_io != expected_io:
                actual_name = "in" if actual_io == getattr(kind, "In", None) else "out"
                raise PortBindingError(
                    f"direction conflict for {port!r} ({logical_path!r}): "
                    f"declared {direction}, actual {actual_name}"
                )
            mname = getattr(pin, "mName", "")
            if mname and mname != port:
                raise PortBindingError(
                    f"port identity conflict for {port!r} ({logical_path!r}): "
                    f"physical pin reports name {mname!r}"
                )
            owner = id(pin)
            if owner in owners:
                prev_direction, prev_path, prev_port = owners[owner]
                raise PortBindingError(
                    f"drive ownership conflict: {port!r} ({logical_path!r}, "
                    f"{direction}) is already owned by {prev_path!r} "
                    f"({prev_direction}, {prev_port!r})"
                )
            owners[owner] = (direction, logical_path, port)
            manifest[logical_path] = {
                "port": port,
                "width": expected_width,
                "direction": direction,
            }
    return manifest


DRIVABLE_INPUT_FIELDS: tuple[tuple[str, str, int], ...] = tuple(
    entry for entry in INPUT_FIELDS if entry[0] != "control.clock"
)
OUTPUT_WIDTHS: dict[str, int] = {
    path: width for path, _port, width in OUTPUT_FIELDS
}
INPUT_WIDTHS: dict[str, int] = {
    path: width for path, _port, width in INPUT_FIELDS
}


class StoreQueueBundles:
    """Input and output bundles bound to one real StoreQueue DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        self._manifest = _validate_manifest(dut)
        # clock is owned and advanced by the Execution/XCommClockBackend, not
        # by the data input bundle.  It is still validated in the manifest.
        self.clock_pin = dut.clock
        self.inputs = Bundle.bind(dut, _build_schema(DRIVABLE_INPUT_FIELDS))
        self.outputs = Bundle.bind(dut, _build_schema(OUTPUT_FIELDS))

    @property
    def manifest(self) -> dict[str, dict[str, object]]:
        return {path: dict(entry) for path, entry in self._manifest.items()}

    def sample_outputs(self):
        """Capture one immutable snapshot of every bound output field."""
        return self.outputs.sample()

    def input_names(self) -> tuple[str, ...]:
        return tuple(path for path, entry in self._manifest.items() if entry["direction"] == "in")

    def output_names(self) -> tuple[str, ...]:
        return tuple(path for path, entry in self._manifest.items() if entry["direction"] == "out")


def bind_storequeue_ports(dut) -> StoreQueueBundles:
    """Bind all real StoreQueue ports and return the validated channel bundles."""
    return StoreQueueBundles(dut)


__all__ = [
    "DRIVABLE_INPUT_FIELDS",
    "FORWARD_REQUEST_FIELDS",
    "FORWARD_REQUEST_KEYS",
    "INPUT_FIELDS",
    "INPUT_WIDTHS",
    "OUTPUT_FIELDS",
    "OUTPUT_WIDTHS",
    "PortBindingError",
    "ForwardResponse",
    "ResetResult",
    "StoreQueueBundles",
    "StoreQueueEnv",
    "StoreQueueSample",
    "TransactionContractError",
    "TransactionHandle",
    "TransactionResponse",
    "bind_storequeue_ports",
    "open_storequeue_env",
]


# ---------------------------------------------------------------------------
# Runtime environment: snapshot wrapper, cycle stepping, transaction driver
# ---------------------------------------------------------------------------

SNAPSHOT_FIELD_PREFIX = "outputs"


def _set_nested_value(root: dict, parts: list[str], value) -> None:
    node = root
    for part in parts[:-1]:
        child = node.setdefault(part, {})
        if not isinstance(child, dict):
            raise PortBindingError(f"nested drive path collides at {part!r}")
        node = child
    node[parts[-1]] = value


def _nested_value(obj, parts: list[str]):
    cur = obj
    for part in parts:
        if isinstance(cur, dict):
            cur = cur[part]
        else:
            try:
                cur = cur[part]
            except (KeyError, TypeError, IndexError):
                cur = getattr(cur, part)
    return cur


def _build_drive_values(values: dict[str, int]) -> dict:
    root: dict = {}
    for path, _port, _width in DRIVABLE_INPUT_FIELDS:
        if path not in values:
            raise PortBindingError(f"missing input value for logical field {path!r}")
        _set_nested_value(root, path.split("."), values[path])
    return root


class StoreQueueSample:
    """Immutable full-channel output snapshot captured on one rising edge."""

    def __init__(self, raw, *, event=None):
        self.raw = raw
        self.event = event
        # Keep the immutable BundleValue leaves so width and X/Z state survive.
        self._data = raw
        self.width_mismatches: dict[str, tuple[int, int]] = {}

    def leaf(self, logical_path: str):
        try:
            return _nested_value(self._data, logical_path.split("."))
        except (KeyError, TypeError, AttributeError) as exc:
            raise KeyError(
                f"output field {logical_path!r} is missing from the sampled snapshot"
            ) from exc

    def width(self, logical_path: str) -> int:
        leaf = self.leaf(logical_path)
        return int(leaf.width)

    def value(self, logical_path: str) -> int:
        leaf = self.leaf(logical_path)
        expected = OUTPUT_WIDTHS[logical_path]
        actual_width = int(leaf.width)
        if actual_width != expected:
            self.width_mismatches[logical_path] = (expected, actual_width)
        return leaf.as_int()

    def field_records(self, paths) -> tuple[tuple[str, int, int], ...]:
        """Return (logical_path, observed_width, integer_value) records.

        Width is compared alongside the value so a narrower output cannot pass
        just because an expected high bit happens to be zero.
        """
        records = []
        for path in paths:
            leaf = self.leaf(path)
            expected = OUTPUT_WIDTHS[path]
            actual_width = int(leaf.width)
            if actual_width != expected:
                self.width_mismatches[path] = (expected, actual_width)
            records.append((path, actual_width, leaf.as_int()))
        return tuple(records)

    def forward_mask(self, lane: int) -> int:
        value = 0
        for byte in range(16):
            bit = self.value(
                f"forward.lane{lane}.s2Resp.bits.forwardMask.byte{byte}"
            )
            value |= (bit & 1) << byte
        return value


@dataclass(frozen=True)
class ResetResult:
    """Snapshots captured while reset was held and just after its release."""

    during: tuple[StoreQueueSample, ...]
    after: tuple[StoreQueueSample, ...]


@dataclass(frozen=True)
class ForwardResponse:
    """Response record of one fixed-latency forward query transaction."""

    lane: int
    accepted_snapshot: StoreQueueSample
    response_snapshot: StoreQueueSample
    trailing_snapshot: StoreQueueSample
    s1_killed: bool


class TransactionContractError(RuntimeError):
    """A transaction request, handshake, response or finish obligation was violated."""


# Request fields accepted by the public forward transaction API.  Each field is
# validated against the width declared by the real input port manifest, so an
# unknown field, a missing field, a wrong type or an out-of-range value is
# rejected before any pin is driven.
FORWARD_REQUEST_FIELDS: dict[str, str] = {
    "vaddr": "s0Req.bits.vaddr",
    "sq_idx": "s0Req.bits.sqIdx.value",
    "sq_first": "s0Req.bits.sqIdx.first_flag",
    "sq_second": "s0Req.bits.sqIdx.second_flag",
    "size": "s0Req.bits.size",
    "load_wait_bit": "s0Req.bits.loadWaitBit",
    "load_wait_strict": "s0Req.bits.loadWaitStrict",
    "wait_sq_idx": "s0Req.bits.waitSqIdx.value",
    "wait_first": "s0Req.bits.waitSqIdx.first_flag",
    "wait_second": "s0Req.bits.waitSqIdx.second_flag",
    "paddr": "s1Req.paddr",
    "s1_kill": "s1Kill",
}
FORWARD_REQUEST_KEYS: tuple[str, ...] = ("lane",) + tuple(FORWARD_REQUEST_FIELDS)


@dataclass
class TransactionHandle:
    """State of one request between issue, acceptance, response and finish.

    `issued` means the request was validated and driven onto the DUT inputs.
    `accepted` is set only after the DUT samples the request handshake on a
    rising edge.  A response is recorded separately by `wait_response`, and
    `finish` checks the remaining obligations.  These four stages are never
    collapsed into one flag.
    """

    transaction_id: int
    channel: str
    lane: int
    request: dict[str, int]
    issued: bool = True
    accepted: bool = False
    accepted_snapshot: StoreQueueSample | None = None
    response_observed: bool = False
    response_snapshot: StoreQueueSample | None = None
    finished: bool = False


@dataclass(frozen=True)
class TransactionResponse:
    """Response record of one public transaction with sampled field widths."""

    transaction_id: int
    channel: str
    lane: int
    request: dict[str, int]
    accepted_snapshot: StoreQueueSample
    stage_snapshot: StoreQueueSample
    response_snapshot: StoreQueueSample
    killed: bool

    def field_records(self, paths):
        """Return (path, observed_width, value) records from the response edge."""
        return self.response_snapshot.field_records(paths)

    def width(self, path: str) -> int:
        return self.response_snapshot.width(path)

    def value(self, path: str) -> int:
        return self.response_snapshot.value(path)


class StoreQueueEnv:
    """Transaction environment for the real StoreQueue DUT.

    The fixture owns one Execution and one XCommClockBackend; this class never
    advances time with Step or RefreshComb.  Inputs are driven through the
    validated input bundle and every output is captured as a single immutable
    snapshot by one SamplingMonitor.  The monitor is the only consumer of the
    physical output pins: tests, comparison, and coverage consume the returned
    snapshot rather than re-reading live signals (or competing monitor recv).
    """

    def __init__(self, dut, coverage=None, ut_check=None, *, clock_name: str = "clock"):
        self.dut = dut
        self.coverage = coverage
        self.ut_check = ut_check
        self.ports = bind_storequeue_ports(dut)
        self.clock = getattr(dut, clock_name)
        self._input_values: dict[str, int] = {
            path: 0 for path, _port, _width in DRIVABLE_INPUT_FIELDS
        }
        self.monitor = None
        self.execution = None
        self.scoreboard = Scoreboard("storequeue-env-compare")
        self.edge_count = 0
        self.last_sample: StoreQueueSample | None = None
        self._needs_falling_edge = False
        self._handles: dict[int, TransactionHandle] = {}
        self._next_transaction_id = 1

    # -- fixture wiring -------------------------------------------------

    def attach_monitor(self, monitor) -> None:
        if self.monitor is not None:
            raise RuntimeError("only one output monitor may own the output stream")
        self.monitor = monitor

    def attach_execution(self, execution) -> None:
        self.execution = execution

    def capture_cycle(self, event) -> StoreQueueSample:
        """SamplingMonitor capture callback: immutable full-output snapshot."""
        raw = self.ports.sample_outputs()
        return StoreQueueSample(raw, event=event)

    # -- input and cycle control ---------------------------------------

    def _validate_input_value(self, path: str, value) -> int:
        if path == "control.clock":
            raise PortBindingError(
                "control.clock is owned by XCommClockBackend, not the data driver"
            )
        if path not in INPUT_WIDTHS:
            raise PortBindingError(
                f"unknown input field {path!r}; rejecting silent defaulting"
            )
        if type(value) is not int:
            raise TypeError(
                f"input field {path!r} expects an int, got {type(value).__name__}"
            )
        width = INPUT_WIDTHS[path]
        if not 0 <= value < (1 << width):
            raise ValueError(
                f"input field {path!r} value {value} does not fit in {width} bits"
            )
        return value

    def _drive_state(self, updates: Mapping[str, int] | None = None) -> None:
        if updates:
            for path, value in updates.items():
                self._input_values[path] = self._validate_input_value(path, value)
        values = {path: self._input_values[path] for path, _p, _w in DRIVABLE_INPUT_FIELDS}
        self.ports.inputs.drive(_build_drive_values(values))

    def idle_inputs(self, *, drive: bool = True) -> None:
        """Set every input to its explicit protocol idle level (all zero)."""
        self._input_values = {path: 0 for path, _p, _w in DRIVABLE_INPUT_FIELDS}
        if drive:
            self._drive_state()

    def _input_payload(self) -> dict:
        values = {
            path: self._input_values[path] for path, _p, _w in DRIVABLE_INPUT_FIELDS
        }
        return _build_drive_values(values)

    async def _drive_low_phase(self, updates: Mapping[str, int] | None = None) -> None:
        """Align to the low phase and drive validated input values, no edge advance."""
        if self.monitor is None:
            raise RuntimeError(
                "StoreQueueEnv monitor is not attached; request the env fixture"
            )
        if self._needs_falling_edge:
            await FallingEdge(self.clock)
            self._needs_falling_edge = False
        if updates:
            for path, value in updates.items():
                self._input_values[path] = self._validate_input_value(path, value)
        self.ports.inputs.drive(self._input_payload())

    async def _sample_rising_edge(self) -> StoreQueueSample:
        """Capture the monitor snapshot for the next rising edge."""
        if self.monitor is None:
            raise RuntimeError(
                "StoreQueueEnv monitor is not attached; request the env fixture"
            )
        transfer = await self.monitor.recv()
        self._needs_falling_edge = True
        sample = transfer.value
        if not isinstance(sample, StoreQueueSample):
            raise TypeError("SamplingMonitor returned an unexpected snapshot type")
        self.edge_count += 1
        self.last_sample = sample
        return sample

    async def step(self, updates: Mapping[str, int] | None = None) -> StoreQueueSample:
        """Drive updates in the low phase and sample the next rising edge.

        The first step starts at time zero before the first rising edge; every
        later step waits for the falling phase before writing new inputs so
        setup/hold ordering is unambiguous for the synchronous DUT.  Tests use
        the public transaction methods below instead of calling this directly.
        """
        await self._drive_low_phase(updates)
        return await self._sample_rising_edge()

    async def reset(self, *, high_cycles: int = 2, release_cycles: int = 1) -> ResetResult:
        """Assert asynchronous active-high reset and release it cleanly."""
        if high_cycles < 1 or release_cycles < 1:
            raise ValueError("reset requires at least one high and one release cycle")
        self.idle_inputs(drive=False)
        self._input_values["control.reset"] = 1
        during = tuple([await self.step() for _ in range(high_cycles)])
        after = tuple(
            [await self.step({"control.reset": 0})] if release_cycles == 1 else
            [await self.step({"control.reset": 0})] + [await self.step() for _ in range(release_cycles - 1)]
        )
        return ResetResult(during=during, after=after)

    # -- public transaction API ----------------------------------------
    #
    # Four separate stages are exposed to tests:
    #   send_request  : validate and drive the request (no acceptance claimed)
    #   wait_accepted : advance to the rising edge that samples the handshake
    #   wait_response : advance to the contract response edge and record widths
    #   finish        : settle obligations and check no extra responses
    # Timing stays inside this environment; tests never write pins or call Step.

    def validate_request(self, channel: str, request: Mapping[str, int]) -> dict[str, int]:
        """Validate channel, unknown/missing fields, types and legal ranges."""
        if channel != "forward":
            raise PortBindingError(
                f"unknown transaction channel {channel!r}; supported channels: 'forward'"
            )
        if not isinstance(request, Mapping):
            raise TypeError(
                f"request for channel {channel!r} must be a mapping, got {type(request).__name__}"
            )
        allowed = set(FORWARD_REQUEST_KEYS)
        unknown = [key for key in request if key not in allowed]
        if unknown:
            names = ", ".join(sorted(repr(key) for key in unknown))
            raise PortBindingError(
                f"unknown field(s) for channel {channel!r}: {names}"
            )
        missing = [key for key in FORWARD_REQUEST_KEYS if key not in request]
        if missing:
            names = ", ".join(repr(key) for key in missing)
            raise PortBindingError(
                f"missing required field(s) for channel {channel!r}: {names}"
            )
        lane = request["lane"]
        if type(lane) is not int:
            raise TypeError(
                f"field 'lane' expects an int, got {type(lane).__name__}"
            )
        if lane not in (0, 1, 2):
            raise ValueError(f"field 'lane' value {lane} out of range 0..2")
        normalized: dict[str, int] = {"lane": lane}
        base = f"forward.lane{lane}"
        for field, suffix in FORWARD_REQUEST_FIELDS.items():
            pin_path = f"{base}.{suffix}"
            normalized[field] = self._validate_input_value(pin_path, request[field])
        return normalized

    def _require_handle(self, handle: TransactionHandle) -> None:
        if not isinstance(handle, TransactionHandle):
            raise TypeError("expected a TransactionHandle returned by send_request")
        current = self._handles.get(handle.transaction_id)
        if current is not handle:
            raise TransactionContractError(
                f"transaction handle {handle.transaction_id} does not belong to this env"
            )

    def _acceptance_sampled(self, handle: TransactionHandle) -> bool:
        if handle.channel == "forward":
            valid = self._input_values[
                f"forward.lane{handle.lane}.s0Req.valid"
            ]
            return valid == 1
        raise PortBindingError(f"unsupported transaction channel {handle.channel!r}")

    async def send_request(
        self, channel: str, request: Mapping[str, int]
    ) -> TransactionHandle:
        """Validate and emit one request; acceptance is a separate later edge."""
        normalized = self.validate_request(channel, request)
        handle = TransactionHandle(
            transaction_id=self._next_transaction_id,
            channel=channel,
            lane=normalized["lane"],
            request=normalized,
        )
        if channel == "forward":
            base = f"forward.lane{handle.lane}"
            updates = {
                f"{base}.s0Req.valid": 1,
                f"{base}.s0Req.bits.vaddr": normalized["vaddr"],
                f"{base}.s0Req.bits.sqIdx.first_flag": normalized["sq_first"],
                f"{base}.s0Req.bits.sqIdx.second_flag": normalized["sq_second"],
                f"{base}.s0Req.bits.sqIdx.value": normalized["sq_idx"],
                f"{base}.s0Req.bits.size": normalized["size"],
                f"{base}.s0Req.bits.loadWaitBit": normalized["load_wait_bit"],
                f"{base}.s0Req.bits.loadWaitStrict": normalized["load_wait_strict"],
                f"{base}.s0Req.bits.waitSqIdx.first_flag": normalized["wait_first"],
                f"{base}.s0Req.bits.waitSqIdx.second_flag": normalized["wait_second"],
                f"{base}.s0Req.bits.waitSqIdx.value": normalized["wait_sq_idx"],
                f"{base}.s1Kill": 0,
            }
            await self._drive_low_phase(updates)
        self._next_transaction_id += 1
        self._handles[handle.transaction_id] = handle
        return handle

    async def wait_accepted(
        self, handle: TransactionHandle, *, timeout_cycles: int = 8
    ) -> StoreQueueSample:
        """Advance until the request handshake is sampled by the DUT."""
        self._require_handle(handle)
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be at least 1")
        if handle.accepted:
            raise TransactionContractError(
                f"transaction {handle.transaction_id} was already accepted"
            )
        if handle.finished:
            raise TransactionContractError(
                f"transaction {handle.transaction_id} is already finished"
            )
        for cycle in range(timeout_cycles):
            if cycle > 0:
                await self._drive_low_phase()
            snapshot = await self._sample_rising_edge()
            if self._acceptance_sampled(handle):
                handle.accepted = True
                handle.accepted_snapshot = snapshot
                return snapshot
        raise TimeoutError(
            f"transaction {handle.transaction_id} on {handle.channel} was not "
            f"accepted within {timeout_cycles} cycles"
        )

    async def wait_response(
        self, handle: TransactionHandle, *, timeout_cycles: int = 8
    ) -> TransactionResponse:
        """Read the first contract response edge and record sampled widths.

        For the forward channel the response latency is fixed at two rising
        edges after s0 acceptance (s1 stage, then s2 response).  The snapshot is
        taken at that specified edge instead of polling until valid matches the
        expected value.
        """
        self._require_handle(handle)
        if not handle.accepted or handle.accepted_snapshot is None:
            raise TransactionContractError(
                f"transaction {handle.transaction_id} must be accepted before wait_response"
            )
        if handle.response_observed:
            raise TransactionContractError(
                f"transaction {handle.transaction_id} already has a response"
            )
        if handle.finished:
            raise TransactionContractError(
                f"transaction {handle.transaction_id} is already finished"
            )
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be at least 1")
        if handle.channel == "forward":
            if timeout_cycles < 2:
                raise ValueError(
                    "timeout_cycles must cover the fixed two-cycle forward latency"
                )
            base = f"forward.lane{handle.lane}"
            stage_snapshot = await self.step({
                f"{base}.s0Req.valid": 0,
                f"{base}.s1Req.paddr": handle.request["paddr"],
                f"{base}.s1Kill": handle.request["s1_kill"],
            })
            response_snapshot = await self.step({f"{base}.s1Kill": 0})
            handle.response_observed = True
            handle.response_snapshot = response_snapshot
            return TransactionResponse(
                transaction_id=handle.transaction_id,
                channel=handle.channel,
                lane=handle.lane,
                request=dict(handle.request),
                accepted_snapshot=handle.accepted_snapshot,
                stage_snapshot=stage_snapshot,
                response_snapshot=response_snapshot,
                killed=bool(handle.request["s1_kill"]),
            )
        raise PortBindingError(f"unsupported transaction channel {handle.channel!r}")

    async def finish(
        self,
        *handles: TransactionHandle,
        timeout_cycles: int = 8,
        observe_cycles: int = 2,
    ) -> tuple[StoreQueueSample, ...]:
        """Settle obligations and check that no extra response is emitted."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be at least 1")
        if observe_cycles < 1:
            raise ValueError("observe_cycles must be at least 1")
        targets = list(handles) if handles else [
            handle for handle in self._handles.values() if not handle.finished
        ]
        for handle in targets:
            self._require_handle(handle)
            if handle.finished:
                raise TransactionContractError(
                    f"transaction {handle.transaction_id} is already finished"
                )
            if not handle.accepted:
                raise TransactionContractError(
                    f"transaction {handle.transaction_id} was not accepted before finish"
                )
            if not handle.response_observed:
                await self.wait_response(handle, timeout_cycles=timeout_cycles)
        self.idle_inputs(drive=False)
        observations: list[StoreQueueSample] = []
        for _ in range(observe_cycles):
            snapshot = await self.step()
            for handle in targets:
                if handle.channel == "forward":
                    path = f"forward.lane{handle.lane}.s2Resp.valid"
                    observed = snapshot.value(path)
                    if observed != 0:
                        raise TransactionContractError(
                            f"extra forward response on lane {handle.lane} after "
                            f"transaction {handle.transaction_id}: {path}={observed}"
                        )
            observations.append(snapshot)
        for handle in targets:
            handle.finished = True
        return tuple(observations)

    # -- comparison and coverage integration ---------------------------

    def compare(self, matrix_id: str, *, expected, actual) -> None:
        """Compare independent expected versus an immutable snapshot record."""
        if self.ut_check is None:
            raise RuntimeError("StoreQueueEnv requires the ut_check fixture for comparison")
        self.ut_check(matrix_id, expected=expected, actual=actual)

    def compare_field_records(
        self,
        matrix_id: str,
        sample: StoreQueueSample,
        expected_records: Mapping[str, tuple[int, int]],
    ) -> tuple[tuple[str, int, int], ...]:
        """Compare (width, value) per field against independent expected values.

        expected_records maps logical_path -> (expected_width, expected_value).
        Keeping width in the record means a restored or trimmed output bit is
        always compared rather than being hidden by zero expected high bits.
        """
        paths = tuple(expected_records)
        actual = sample.field_records(paths)
        expected = tuple(
            (path, int(expected_records[path][0]), int(expected_records[path][1]))
            for path in paths
        )
        self.compare(matrix_id, expected=expected, actual=actual)
        return actual

    def compare_response(
        self,
        matrix_id: str,
        response: TransactionResponse,
        expected_records: Mapping[str, tuple[int, int]],
    ) -> tuple[tuple[str, int, int], ...]:
        """Compare the response edge of a transaction against spec-width records."""
        if not isinstance(response, TransactionResponse):
            raise TypeError("compare_response expects a TransactionResponse")
        return self.compare_field_records(
            matrix_id, response.response_snapshot, expected_records
        )

    def sample_coverage(self, group_id: str, classification: Mapping[str, str]):
        """Sample one formal/diagnostic coverage group after comparison."""
        if self.coverage is None:
            raise RuntimeError("StoreQueueEnv has no coverage model attached")
        return self.coverage.sample(group_id, dict(classification))

    # -- forward transaction driver ------------------------------------

    async def forward_query(
        self,
        *,
        lane: int,
        vaddr: int,
        sq_idx: int,
        size: int,
        paddr: int,
        sq_first: int = 0,
        sq_second: int = 0,
        load_wait_bit: int = 0,
        load_wait_strict: int = 0,
        wait_sq_idx: int = 0,
        wait_first: int = 0,
        wait_second: int = 0,
        s1_kill: int = 0,
    ) -> ForwardResponse:
        """Convenience wrapper over send_request/wait_accepted/wait_response/finish."""
        request = {
            "lane": lane,
            "vaddr": vaddr,
            "sq_idx": sq_idx,
            "sq_first": sq_first,
            "sq_second": sq_second,
            "size": size,
            "paddr": paddr,
            "load_wait_bit": load_wait_bit,
            "load_wait_strict": load_wait_strict,
            "wait_sq_idx": wait_sq_idx,
            "wait_first": wait_first,
            "wait_second": wait_second,
            "s1_kill": s1_kill,
        }
        handle = await self.send_request("forward", request)
        await self.wait_accepted(handle, timeout_cycles=1)
        response = await self.wait_response(handle, timeout_cycles=2)
        observations = await self.finish(handle, timeout_cycles=2, observe_cycles=1)
        return ForwardResponse(
            lane=lane,
            accepted_snapshot=response.accepted_snapshot,
            response_snapshot=response.response_snapshot,
            trailing_snapshot=observations[-1],
            s1_killed=response.killed,
        )


@asynccontextmanager
async def open_storequeue_env(
    dut,
    ut_check=None,
    *,
    coverage=None,
    clock_name: str = "clock",
):
    """Open one Execution/backend/monitor scope for a StoreQueue env fixture.

    Ownership order is fixed: the Execution and its SamplingMonitor close
    first, the XCommClockBackend closes next, and the caller's native_dut
    fixture finally calls Finish().
    """
    try:
        from ut_project.coverage import build_coverage as _build_coverage
    except ImportError:  # pragma: no cover - direct module layout fallback
        from coverage import build_coverage as _build_coverage

    dut.InitClock(clock_name)
    backend = XCommClockBackend(dut.GetXClock())
    try:
        model = coverage if coverage is not None else _build_coverage()
        transaction_env = StoreQueueEnv(dut, model, ut_check, clock_name=clock_name)
        monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=transaction_env.capture_cycle,
            capacity=8192,
        )
        transaction_env.attach_monitor(monitor)
        async with Execution(
            backend,
            monitors=[monitor],
            default_sample=RisingEdge(dut.clock),
        ) as execution:
            transaction_env.attach_execution(execution)
            yield transaction_env
    finally:
        backend.close()
