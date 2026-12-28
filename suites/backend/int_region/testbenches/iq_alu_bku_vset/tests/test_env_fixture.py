"""Self-checks for the IssueQueueAluBkuVset environment fixture."""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import FU_ALU, IssueUop


BASIC_UOP = IssueUop(
    fu_type=FU_ALU,
    rob_idx=0x12,
    pdest=0x34,
    fu_op_type=0x15,
    sel_imm=0x3,
    imm=0xCAFE1234,
    vtype_vsew=2,
    vtype_vlmul=1,
    src_type_0=1,
    src_type_1=1,
    rf_wen=1,
    vl_wen=0,
    psrc_0=0x21,
    psrc_1=0x22,
    psrc_vl=0x5,
    pdest_vl=0x7,
    reg_cache_idx_0=0x11,
    reg_cache_idx_1=0x12,
    dep0_0=1,
    dep0_1=2,
    dep0_2=3,
    dep1_0=3,
    dep1_1=2,
    dep1_2=1,
    channel=5,
)


def _expected_single(uop: IssueUop) -> tuple:
    return (
        uop.fu_type,
        uop.rob_idx,
        uop.pdest,
        uop.fu_op_type,
        uop.sel_imm,
        uop.imm,
        uop.psrc_0,
        uop.psrc_1,
        uop.psrc_vl,
        uop.pdest_vl,
        uop.rf_wen,
        uop.vl_wen,
        uop.channel,
    )


def _actual_single(observation) -> tuple:
    return (
        observation.deq_fu_type,
        observation.deq_rob_idx_value,
        observation.deq_pdest,
        observation.og1_fu_op_type,
        observation.og1_sel_imm,
        observation.og1_imm,
        observation.og1_psrc_0,
        observation.og1_psrc_1,
        observation.og1_psrc_vl,
        observation.deq_pdest_vl,
        observation.deq_rf_wen,
        observation.deq_vl_wen,
        observation.deq_channel,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_transaction(iq_alu_bku_vset_env):
    env = iq_alu_bku_vset_env
    reset_observations = await env.reset()
    assert reset_observations[-1].enq_ready == 1
    assert all(obs.deq_valid == 0 for obs in reset_observations)

    await env.offer(BASIC_UOP)
    response = (await env.wait_for_dequeues(1, timeout_cycles=12))[0]

    scoreboard = Scoreboard("env-single")
    scoreboard.check(
        expected=_expected_single(BASIC_UOP),
        actual=_actual_single(response),
    )
    with pytest.raises(ScoreboardMismatch, match="env-single"):
        scoreboard.check(
            expected=_expected_single(BASIC_UOP),
            actual=_actual_single(response)[:-1] + (response.deq_channel ^ 1,),
        )

    quiet = await env.finish(observe_cycles=2)


@pytest.mark.selftest
def test_transaction_boundary_validation():
    with pytest.raises(TypeError):
        IssueUop(rob_idx=0x12, pdest=0x34)  # missing fu_type
    with pytest.raises(TypeError):
        IssueUop(fu_type=FU_ALU, rob_idx=0x12, pdest=0x34, unknown_field=1)
    with pytest.raises(ValueError):
        IssueUop(fu_type=0x1, rob_idx=0x12, pdest=0x34)
    with pytest.raises(ValueError):
        IssueUop(fu_type=FU_ALU, rob_idx=0x100, pdest=0x34)
