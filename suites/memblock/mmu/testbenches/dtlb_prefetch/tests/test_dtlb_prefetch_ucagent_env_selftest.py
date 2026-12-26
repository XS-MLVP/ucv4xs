"""Environment self-checks for TLB_3.

These cases verify the test environment itself: port binding metadata and
ownership, the single driver/sampling path, and the comparison chain using a
small independent direct-translation oracle.  They do not replace the later
DUT functional scenarios and are excluded from formal DUT coverage.
"""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent import (
    INPUT_PORT_SPECS,
    OUTPUT_PORT_SPECS,
    PortBindingError,
    TLB3Bundle,
)
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.checker import check_protect_alignment, check_query_acceptance
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import (
    Config,
    CycleSnapshot,
    Fence,
    ProtectLane,
    Query,
    ResultLane,
    TransactionValidationError,
    WalkLane,
    expected_direct_result,
    normalize_queries,
)


def _fake_pin(width: int, io_type: int, name: str):
    return SimpleNamespace(mWidth=width, mIOType=io_type, mName=name)


def _fake_dut():
    import xspcomm as _xsp

    dut = SimpleNamespace()
    for name, width in INPUT_PORT_SPECS.items():
        setattr(dut, name, _fake_pin(width, int(_xsp.IOType_Input), name))
    for name, width in OUTPUT_PORT_SPECS.items():
        setattr(dut, name, _fake_pin(width, int(_xsp.IOType_Output), name))
    return dut


def _direct_expected_paddr(vaddr: int) -> int:
    return vaddr & ((1 << 48) - 1)


def compare_direct_snapshot(ut_check, queries, snapshot, *, dmode=0):
    """Independent direct-translation oracle comparison for one response cycle.

    Translation is disabled when dmode is not machine and satp_mode is not 8/9
    (the environment holds all-zero configuration in these checks).  Therefore
    a valid query returns the low 48 address bits, zero PBMT, no miss and no
    exception, with protect valid/addr aligned and walk inactive.
    """
    by_lane = {q.lane: q for q in queries}
    for lane in (0, 1, 2):
        query = by_lane.get(lane)
        result = snapshot.result(lane)
        protect = snapshot.protect(lane)
        walk = snapshot.walk(lane)
        expected_valid = 1 if query is not None else 0
        ut_check(
            "M-PIPE-LANE-VALID",
            expected={"lane": lane, "valid": expected_valid},
            actual={"lane": lane, "valid": result.valid},
        )
        ut_check(
            "M-PIPE-PROTECT-VALID",
            expected={"lane": lane, "valid": expected_valid},
            actual={"lane": lane, "valid": protect.valid},
        )
        ut_check(
            "M-PIPE-PROTECT-MODE",
            expected={"lane": lane, "mode": dmode},
            actual={"lane": lane, "mode": protect.mode},
        )
        if query is not None:
            expected_paddr = _direct_expected_paddr(query.vaddr)
            ut_check(
                "M-PIPE-LANE-ADDR",
                expected={"lane": lane, "paddr": expected_paddr},
                actual={"lane": lane, "paddr": result.paddr},
            )
            Scoreboard("ENV-PROTECT-ADDR").check(
                expected=expected_paddr, actual=protect.addr
            )
            Scoreboard("ENV-DIRECT-RESULT").check(
                expected={"pbmt": 0, "miss": 0, "gpf_ld": 0, "pf_ld": 0, "af_ld": 0},
                actual={
                    "pbmt": result.pbmt,
                    "miss": result.miss,
                    "gpf_ld": result.gpf_ld,
                    "pf_ld": result.pf_ld,
                    "af_ld": result.af_ld,
                },
            )
        Scoreboard("ENV-WALK-IDLE").check(
            expected={"valid": 0}, actual={"valid": walk.valid}
        )


# ---------------------------------------------------------------------------
# Binding metadata and ownership negative controls (no DUT required)
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_missing_port():
    dut = _fake_dut()
    del dut.io_requestor_0_req_valid
    with pytest.raises(PortBindingError, match="missing"):
        TLB3Bundle(dut, owner="env")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_wrong_direction():
    dut = _fake_dut()
    import xspcomm as _xsp

    dut.io_requestor_0_req_valid.mIOType = int(_xsp.IOType_Output)
    with pytest.raises(PortBindingError, match="direction"):
        TLB3Bundle(dut, owner="env")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_missing_metadata():
    dut = _fake_dut()
    del dut.io_pmp_0_valid.mName
    with pytest.raises(PortBindingError, match="metadata"):
        TLB3Bundle(dut, owner="env")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_ownership_and_widths(uca_dtlb_prefetch_env, uca_dtlb_prefetch_native_dut):
    env = uca_dtlb_prefetch_env
    native_dut = uca_dtlb_prefetch_native_dut
    with pytest.raises(PortBindingError, match="already bound"):
        TLB3Bundle(native_dut, owner="second")
    with pytest.raises(PortBindingError, match="drive conflict"):
        env.bundle.claim("rogue-driver", ["reset"])
    assert env.width_mismatches() == []
    assert env.bundle.direction_of("io_requestor_0_req_valid") == "input"
    assert env.bundle.direction_of("io_requestor_0_resp_valid") == "output"


# ---------------------------------------------------------------------------
# Real DUT round-trip and positive/negative comparison controls
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_direct_roundtrip_and_negative_controls(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    await env.reset(Config())
    queries = (
        Query(lane=0, vaddr=0x0000_0000_1234_5678),
        Query(lane=2, vaddr=0x0003_FFFF_FFFF_FABC, from_hw_prefetch=1),
    )
    positive = await env.step(queries=queries)
    compare_direct_snapshot(ut_check, queries, positive)

    # Empty cycle after the valid cycle must deassert all response valid bits.
    empty = await env.step()
    compare_direct_snapshot(ut_check, (), empty)

    # Contract-allowed variation: payload of invalid lanes is not required to
    # be zero, so the same comparison path must accept garbage there.
    garbage_results = list(positive.results)
    garbage_results[1] = replace(
        garbage_results[1],
        paddr=0xDEAD_BEEF_1234,
        pbmt=3,
        miss=1,
        gpf_ld=1,
        pf_ld=1,
        af_ld=1,
    )
    garbage_protects = list(positive.protects)
    garbage_protects[1] = replace(garbage_protects[1], addr=0xFFFF_0000_FFFF)
    garbage_walks = list(positive.walks)
    garbage_walks[1] = replace(garbage_walks[1], vpn=0x3F_FFFF_FFFF)
    allowed_variant = replace(
        positive,
        results=tuple(garbage_results),
        protects=tuple(garbage_protects),
        walks=tuple(garbage_walks),
    )
    compare_direct_snapshot(ut_check, queries, allowed_variant)

    # Missing response at the promised first-response window must fail at the
    # valid comparison point (timing/attribution negative control).
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-LANE-VALID"):
        compare_direct_snapshot(ut_check, queries, empty)

    # Derive negative snapshots from the positive one and require the same
    # comparison path to reject each single-field deviation.
    lane0 = positive.result(0)
    lane2 = positive.result(2)
    bad_result = list(positive.results)
    bad_result[0] = replace(lane0, paddr=lane0.paddr ^ 0x1000)
    wrong_paddr = replace(positive, results=tuple(bad_result))
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-LANE-ADDR"):
        compare_direct_snapshot(ut_check, queries, wrong_paddr)

    # Full-width address control: flip the highest readable physical bit in a
    # specification-width snapshot and require the same field comparison to
    # reject it (no assumption that the DUT itself is trimmed).
    bad_high = list(positive.results)
    bad_high[0] = replace(lane0, paddr=lane0.paddr ^ (1 << 47))
    wrong_high = replace(positive, results=tuple(bad_high))
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-LANE-ADDR"):
        compare_direct_snapshot(ut_check, queries, wrong_high)

    bad_valid = list(positive.results)
    bad_valid[0] = replace(lane0, valid=0)
    wrong_valid = replace(positive, results=tuple(bad_valid))
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-LANE-VALID"):
        compare_direct_snapshot(ut_check, queries, wrong_valid)

    swapped = list(positive.results)
    swapped[0], swapped[2] = lane2, lane0
    wrong_lane = replace(positive, results=tuple(swapped))
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-LANE-ADDR"):
        compare_direct_snapshot(ut_check, queries, wrong_lane)

    bad_protect = list(positive.protects)
    bad_protect[0] = replace(bad_protect[0], addr=bad_protect[0].addr ^ 0x80)
    wrong_protect = replace(positive, protects=tuple(bad_protect))
    with pytest.raises(ScoreboardMismatch, match="ENV-PROTECT-ADDR"):
        compare_direct_snapshot(ut_check, queries, wrong_protect)

    bad_mode = list(positive.protects)
    bad_mode[0] = replace(bad_mode[0], mode=1)
    wrong_mode = replace(positive, protects=tuple(bad_mode))
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-PROTECT-MODE"):
        compare_direct_snapshot(ut_check, queries, wrong_mode)

    bad_walk = list(positive.walks)
    bad_walk[0] = replace(bad_walk[0], valid=1)
    wrong_walk = replace(positive, walks=tuple(bad_walk))
    with pytest.raises(ScoreboardMismatch, match="ENV-WALK-IDLE"):
        compare_direct_snapshot(ut_check, queries, wrong_walk)

    # Environment-level protocol checker: positive snapshot passes, derived
    # protocol violations fail at the promised comparison point.
    check_query_acceptance(positive, queries)
    check_protect_alignment(positive)
    with pytest.raises(ScoreboardMismatch, match="ENV-LANE-0-VALID"):
        check_query_acceptance(wrong_valid, queries)
    with pytest.raises(ScoreboardMismatch, match="ENV-PROTECT-ADDR"):
        check_protect_alignment(wrong_protect)

    # Completion obligation: balanced ledger passes finish(); an artificially
    # unsettled acceptance is rejected without sending or inventing responses.
    await env.finish(observe_cycles=1)
    env.agent.ledger["accepted"][0] += 1
    try:
        with pytest.raises(AssertionError, match="unsettled response obligations"):
            await env.finish(observe_cycles=1)
    finally:
        env.agent.ledger["accepted"][0] -= 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_unknown_missing_ranges():
    with pytest.raises(TransactionValidationError, match="unknown field"):
        Query.from_mapping(
            {"lane": 0, "vaddr": 0, "from_hw_prefetch": 0, "bogus": 0}
        )
    with pytest.raises(TransactionValidationError, match="missing required"):
        Query.from_mapping({"lane": 0, "vaddr": 0})
    with pytest.raises(TransactionValidationError, match="outside unsigned 50-bit"):
        Query(lane=0, vaddr=1 << 50)
    with pytest.raises(TransactionValidationError, match="unknown field"):
        Config.from_mapping({"io_csr_priv_dmode": 0, "bogus": 1})
    with pytest.raises(TransactionValidationError, match="missing required"):
        Fence.from_mapping({"io_sfence_valid": 0})
    with pytest.raises(TransactionValidationError, match="duplicate query"):
        normalize_queries((Query(lane=1, vaddr=0), Query(lane=1, vaddr=4)))
    expected = expected_direct_result(Query(lane=2, vaddr=0x3_FFFF_FFFF_FFFF))
    assert expected.paddr == 0xFFFF_FFFF_FFFF
    assert expected.spec_widths["paddr"] == 48
    assert expected.paddr != 0x3_FFFF_FFFF_FFFF


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_transaction_api_offer_accept_response_finish(uca_dtlb_prefetch_env):
    env = uca_dtlb_prefetch_env
    await env.reset(Config())
    assert env.agent.ledger["offered"] == [0, 0, 0]
    offer = env.offer_query(2, 0x0000_0000_1234_5678, from_hw_prefetch=1)
    assert env.agent.ledger["offered"] == [0, 0, 1]
    assert env.agent.ledger["accepted"] == [0, 0, 0]
    assert env.agent.pending_offers == (offer,)
    batch = await env.accept(offer)
    assert env.agent.ledger["accepted"] == [0, 0, 1]
    assert env.agent.ledger["completed"] == [0, 0, 0]
    response = env.response(batch)
    assert isinstance(response, tuple) and len(response) == 1
    record = response[0]
    expected = expected_direct_result(
        Query(lane=2, vaddr=0x1234_5678, from_hw_prefetch=1)
    )
    assert record.lane == 2
    assert record.result.valid == expected.valid
    assert record.result.paddr == expected.paddr
    assert record.result.pbmt == expected.pbmt
    assert record.result.miss == expected.miss
    assert record.protect.valid == expected.protect_valid
    assert record.protect.addr == expected.protect_paddr
    assert record.protect.mode == expected.protect_mode
    assert record.sampled_width("io_requestor_2_resp_bits_paddr_0") == 48
    assert record.sampled_width("io_requestor_2_resp_valid") == 1
    assert env.agent.ledger["completed"] == [0, 0, 1]
    assert env.response(batch) == response
    await env.finish(observe_cycles=1)

    dangling = env.offer_query(0, 0x1000)
    try:
        with pytest.raises(AssertionError, match="never accepted"):
            await env.finish(observe_cycles=1)
    finally:
        await env.reset(Config())
        assert dangling not in env.agent.pending_offers
    assert env.agent.ledger["withdrawn"][0] == 1
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_multilane_continuous_sequence(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    await env.reset(Config())
    sequence = (
        (
            Query(lane=0, vaddr=0x0000_0000_0000_1000),
            Query(lane=1, vaddr=0x0000_0000_0000_2004),
            Query(lane=2, vaddr=0x0000_0000_0000_3FFC),
        ),
        (
            Query(lane=0, vaddr=0x0000_0000_0000_4008),
            Query(lane=1, vaddr=0x0000_0000_0000_5ABC),
        ),
        (),
        (Query(lane=2, vaddr=0x0000_0000_0000_6DEF, from_hw_prefetch=1),),
    )
    for queries in sequence:
        snapshot = await env.step(queries=queries)
        compare_direct_snapshot(ut_check, queries, snapshot)
    await env.finish(observe_cycles=2)
