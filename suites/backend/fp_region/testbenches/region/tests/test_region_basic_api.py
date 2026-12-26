"""Basic transaction API test on the real native DUT."""
from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.region.checker import check_writebacks, expected_wb
from suites.backend.fp_region.testbenches.region.transactions import FMT_F32, OP_FADD, Uop, alu_op, make_opcode


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-FALU")
async def test_basic_api_fadd_real_dut(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    a_bits = 0xFFFFFFFF3F800000
    b_bits = 0xFFFFFFFF40000000
    await env.write_fp_reg(1, a_bits, port=6)
    await env.write_fp_reg(2, b_bits, port=7)
    uop = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=10, rob_value=20)
    ev = await env.send(uop, group=0, sub=0, timeout_cycles=40)
    expected_data, expected_flags = model.fadd(FMT_F32, a_bits, b_bits)
    env.coverage.sample_exec(falu_op=0, fp_fmt=FMT_F32, frm_used=0)
    expected = [expected_wb(kind="fpWbNext", pipe=0, pdest=10, data=expected_data,
                            fflags=expected_flags, rob_value=20)]
    check_writebacks(ut_check, "M-FALU-FADD", expected, env.events)
    assert ev.rob_value == 20
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-FALU")
async def test_basic_api_requires_legal_fields(region__env):
    env = region__env
    bad = Uop(fuType=1 << 11, opcode=make_opcode(0, FMT_F32), psrc_0=300, psrc_1=2,
              pdest=10, rob_value=21)
    with pytest.raises(ValueError, match="psrc_0"):
        await env.offer(bad, group=0, sub=0)
    assert not env.events
