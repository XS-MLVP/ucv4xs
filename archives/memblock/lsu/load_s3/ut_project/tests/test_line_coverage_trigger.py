"""Targeted native-toggle closure for head uop_trigger pass-through.

Stage 18 (line_coverage_analysis_and_improvement) batch: existing tests leave
head io_pipeIn_bits_uop_trigger at zero (probe tests set trigger 0x5 only on
the concat tail; random tests deliberately keep head trigger 0).  This case
drives head trigger through values that toggle all four bits in both
directions and checks the independent pass-through contract:

* R-CONCAT-001 / R-WB-001: triggerAction = pipeIn.uop_trigger when no tail
  exception replaces it; ldout/vldout_toRob_bits_trigger carry triggerAction.
* R-REG-001: pipeOutBits_uop_trigger <= io_pipeIn_bits_uop_trigger at a
  rising edge when pipeIn_valid=1 regardless of cancel_T.

uop_exceptionVec_3 is asserted in every transaction so s3Exception is 1 under
both the documentation (which additionally ORs trigger==1) and the RTL; the
literal value 0x1 is also never driven.  The open S3-FAULT-TRIGGER-CONFLICT
is therefore not decided or used as an oracle here.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.api


@pytest.mark.scenario("S3-CONCAT-PIPEOUT")
async def test_head_uop_trigger_pass_through_all_bits(env):
    """R-CONCAT-001/R-REG-001: head trigger bits pass through comb and pipeOut."""
    await env.reset()
    base = env.minimal_legal_request("writeback")
    sequence = (
        (0xF, 0),
        (0x0, 1),
        (0xA, 0),
        (0x5, 1),
        (0x3, 0),
        (0xC, 1),
        (0xE, 0),
        (0x0, 1),
    )
    for value, vec_wen in sequence:
        request = env.request(
            base=base,
            pipe_in={
                "uop_trigger": value,
                "uop_exceptionVec_3": 1,
                "uop_vecWen": vec_wen,
            },
        )
        result = await env.submit(request)
        assert result.accepted is True
        assert result.state == "cancelled"
        assert result.pipe_out_valid == 0
        assert result.comb_output("io_ldout_toRob_valid") == (1 - vec_wen)
        assert result.comb_output("io_vldout_toRob_valid") == vec_wen
        assert result.comb_output("io_ldout_toRob_bits_trigger") == value
        assert result.comb_output("io_vldout_toRob_bits_trigger") == value
        assert result.edge_outputs["io_pipeOut_bits_uop_trigger"] == value
        assert result.edge_outputs["io_pipeOut_bits_hasException"] == 1
        assert result.edge_outputs["io_pipeOut_bits_uop_exceptionVec_3"] == 1
    await env.finish()
