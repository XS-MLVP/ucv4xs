"""Environment and comparison-chain self-checks for PTWFilter_1.

These tests validate the real DUT wiring, reset/transaction timing, sampling
phase and independent comparison path. They are marked ``selftest`` and
``envcheck`` and are not DUT functional-scenario credit.
"""

import pytest
from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    ScoreboardMismatch,
)

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.checker import PTWFilterChecker
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import CtxInput, Reply, SubmitRequest

MATRIX_ENV_RESET = "M-ENV-RESET"
MATRIX_ENV_LEGAL = "M-ENV-LEGAL"


def _aux_group(name: str):
    group_def = CoverGroupDef(
        name,
        (
            CoverPointDef(
                "walk_valid",
                {"invalid": Bin.values(0), "valid": Bin.values(1)},
                description="[CK-ENV] selftest auxiliary walk validity bin",
            ),
        ),
    )
    return group_def.instantiate(name, capture=False)


def _matching_reply() -> Reply:
    vpn = 0x2A
    return Reply.active(
        s2xlate=0,
        s1_entry_tag=vpn >> 3,
        s1_entry_asid=0x12,
        s1_entry_vmid=0x34,
        s1_entry_n=0,
        s1_entry_pbmt=0,
        s1_entry_perm_d=1,
        s1_entry_perm_a=1,
        s1_entry_perm_g=0,
        s1_entry_perm_u=1,
        s1_entry_perm_x=1,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s1_entry_level=3,
        s1_entry_v=1,
        s1_entry_ppn=0x123456789,
        s1_addr_low=vpn & 0x7,
        s1_ppn_low_0=5,
        s1_valididx_0=1,
        s1_pteidx_0=1,
        s1_pf=0,
        s1_af=0,
        s2_entry_tag=0x1F,
        s2_entry_vmid=0x3FFF,
        s2_entry_n=0,
        s2_entry_pbmt=0,
        s2_entry_ppn=0xABC,
        s2_entry_perm_d=1,
        s2_entry_perm_a=0,
        s2_entry_perm_x=1,
        s2_entry_perm_w=0,
        s2_entry_perm_r=1,
        s2_entry_level=2,
        s2_gpf=0,
        s2_gaf=0,
    )


def test_env_port_metadata(uca_ptwfilter_dtlb_env):
    env = uca_ptwfilter_dtlb_env
    assert len(env.port_metadata) == 191
    directions = {name: direction for name, (_, direction) in env.port_metadata.items()}
    assert directions["clock"] == "In"
    assert directions["io_tlb_req_8_bits_vpn"] == "In"
    assert directions["io_tlb_resp_valid"] == "Out"
    assert directions["io_ptw_req_0_valid"] == "Out"
    assert directions["io_hint_req_2_id"] == "Out"


def test_env_driver_ownership_and_shape(uca_ptwfilter_dtlb_env):
    env = uca_ptwfilter_dtlb_env
    with pytest.raises(RuntimeError, match="already owned"):
        env.probe_duplicate_input_driver()
    with pytest.raises((ValueError, KeyError, TypeError)):
        env.probe_input_bundle_shape({"reset": 0})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_quiet(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    await env.reset()
    snapshots = await env.idle(1)
    snap = snapshots[0]
    checker.check_quiet(MATRIX_ENV_RESET, snap)
    checker.check(
        MATRIX_ENV_RESET,
        expected=(0, 0, 0),
        actual=(
            snap.hint.req_full[0],
            snap.hint.req_full[1],
            snap.hint.req_full[2],
        ),
    )
    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_RESET):
        checker.check_quiet(MATRIX_ENV_RESET, snap, walk_valid=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_submit_walk_chain(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    await env.reset()
    request = SubmitRequest(lane=0, vpn=0x2A, mode=0, get_gpa=1)
    pre = await env.apply(submits=[request])
    checker.check_walk(MATRIX_ENV_LEGAL, pre, valid=0)

    candidate = await env.apply(walk_ready=1)
    checker.check_walk(MATRIX_ENV_LEGAL, candidate, valid=1, vpn=0x2A, mode=0)
    checker.check_hint_req(
        MATRIX_ENV_LEGAL, candidate, 0, expected_id=0, expected_full=0
    )

    accepted = await env.apply()
    checker.check_walk(MATRIX_ENV_LEGAL, accepted, valid=0)

    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check_walk(MATRIX_ENV_LEGAL, candidate, valid=1, vpn=0x2B, mode=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reply_fill_chain(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    await env.reset()
    live_ctx = CtxInput(satp_asid=0x12)
    reply = _matching_reply()

    await env.apply(submits=[SubmitRequest(lane=0, vpn=0x2A, mode=0, get_gpa=1)])
    await env.apply(walk_ready=1, ctx=live_ctx)
    pre = await env.apply(reply=reply, ctx=live_ctx)
    checker.check_fill_vector(
        MATRIX_ENV_LEGAL, pre, valid=0, vector_a=0, vector_b=0, vector_c=0
    )

    hit = await env.apply(ctx=live_ctx)
    checker.check_fill_vector(
        MATRIX_ENV_LEGAL, hit, valid=1, vector_a=1, vector_b=0, vector_c=0
    )
    checker.check_fill_payload(
        MATRIX_ENV_LEGAL, hit, reply, expected_from_hw_prefetch=0
    )
    checker.check_fill_attrs(
        MATRIX_ENV_LEGAL,
        hit,
        expected_get_gpa={"a": 1, "b": None, "c": None},
        expected_prefetch=0,
    )
    checker.check_fast_hint(MATRIX_ENV_LEGAL, hit, valid=1, fast_id=0)
    checker.check_hint_resp(MATRIX_ENV_LEGAL, hit, valid=0)

    after = await env.apply()
    checker.check_quiet(MATRIX_ENV_LEGAL, after, hint_resp_valid=1)
    checker.check_hint_resp(
        MATRIX_ENV_LEGAL, after, valid=1, hint_id=0, replay_all=0
    )
    checker.check_fast_hint(MATRIX_ENV_LEGAL, after, valid=0)

    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check_fill_vector(
            MATRIX_ENV_LEGAL, hit, valid=1, vector_a=0, vector_b=0, vector_c=0
        )
    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        wrong_reply = Reply.active(
            **{**reply.to_drive_dict(), "s1_entry_ppn": reply.s1_entry_ppn ^ 1}
        )
        checker.check_fill_payload(
            MATRIX_ENV_LEGAL, hit, wrong_reply, expected_from_hw_prefetch=0
        )
    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check_hint_resp(
            MATRIX_ENV_LEGAL, after, valid=1, hint_id=1, replay_all=0
        )
    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check_fast_hint(MATRIX_ENV_LEGAL, hit, valid=1, fast_id=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_coverage_activation_and_comparison(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    positive = _aux_group("env_selftest_pos")
    await env.reset()
    await env.apply(submits=[SubmitRequest(lane=0, vpn=0x2A, mode=0, get_gpa=1)])
    candidate = await env.apply(walk_ready=1)
    positive.sample({"walk_valid": candidate.walk.valid}, details=False)
    checker.check_walk(MATRIX_ENV_LEGAL, candidate, valid=1, vpn=0x2A, mode=0)
    counts = positive.report()["points"][0]["counts"]
    assert counts["valid"] == 1 and counts["invalid"] == 0
    assert "walk_valid.valid" not in positive.uncovered()

    negative = _aux_group("env_selftest_neg")
    await env.reset()
    idle = (await env.idle(1))[0]
    negative.sample({"walk_valid": idle.walk.valid}, details=False)
    checker.check_walk(MATRIX_ENV_LEGAL, idle, valid=0)
    neg_counts = negative.report()["points"][0]["counts"]
    assert neg_counts["valid"] == 0 and neg_counts["invalid"] == 1
    assert "walk_valid.valid" in negative.uncovered()

    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check_walk(MATRIX_ENV_LEGAL, candidate, valid=1, vpn=0x2B, mode=0)
    assert positive.report()["points"][0]["counts"]["valid"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_timing_and_ownership_controls(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check(MATRIX_ENV_LEGAL, expected=(0, 1, 0), actual=(1, 0, 0))
    with pytest.raises(ScoreboardMismatch, match=MATRIX_ENV_LEGAL):
        checker.check(
            MATRIX_ENV_LEGAL,
            expected=[("slot0", 0x2A), ("slot1", 0x2B)],
            actual=[("slot1", 0x2B), ("slot0", 0x2A)],
        )
    await env.reset()
    idle = (await env.idle(1))[0]
    checker.check_walk(MATRIX_ENV_LEGAL, idle, valid=0)
