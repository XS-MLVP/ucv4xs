"""Environment self-checks for TlbStorageWrapper_1.

These nodes verify the interaction and comparison chain (driver, monitor,
independent expected comparison, coverage sampling and legal-domain
rejection).  They are marked selftest/envcheck and do not count as DUT
functional verification credit.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.wrapper_dtlb_load.env.ucagent import (
    EXPECTED_EMPTY_TABLE_MISS,
    EXPECTED_SECTOR_HIT,
    MINIMAL_WRITE_ENTRY,
    SINGLE_STAGE_RESPONSE_FIELDS,
    TWO_STAGE_RESPONSE_FIELDS,
    OutstandingTransactionError,
    compare_fields,
    compare_read,
    empty_table_expectation,
    minimal_read_request,
)


# CK-SECTOR positive vector from TlbStorageWrapper_1/component_spec.md:
# s2xlate=0, ASID=3, tag=0x2468, valididx bit 2, ppn_low[2]=5,
# entry ppn = 0x34560 >> 3, V/R/A=1.  Query VPN 0x12342 -> hit, PPN 0x34565.
SECTOR_WRITE = {
    "s2xlate": 0,
    "s1_entry_tag": 0x2468,
    "s1_entry_asid": 3,
    "s1_entry_level": 0,
    "s1_entry_v": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_ppn": 0x34560 >> 3,
    "s1_valididx_2": 1,
    "s1_ppn_low_2": 5,
}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_compare_read_accepts_compliant_and_rejects_single_field_error(ut_check):
    """Comparator positive control plus single-field negative controls."""
    # Positive control: hand-computed CK-SECTOR expectation.
    compare_read(
        ut_check,
        "M-SECTOR-HIT-PPN",
        expected_hit=1,
        actual_hit=1,
        expected_ppn0=0x34565,
        actual_ppn0=0x34565,
    )
    # Negative control 1: same hit, PPN differs by one field.
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-HIT-PPN"):
        compare_read(
            ut_check,
            "M-SECTOR-HIT-PPN",
            expected_hit=1,
            actual_hit=1,
            expected_ppn0=0x34565,
            actual_ppn0=0x34564,
        )
    # Negative control 2: hit differs while the expected PPN is unchanged.
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-HIT-PPN"):
        compare_read(
            ut_check,
            "M-SECTOR-HIT-PPN",
            expected_hit=1,
            actual_hit=0,
            expected_ppn0=0x34565,
            actual_ppn0=0x34565,
        )
    # Positive/negative control for a miss-only comparison.
    compare_read(ut_check, "M-COLD-PERPORT", expected_hit=0, actual_hit=0)
    with pytest.raises(ScoreboardMismatch, match="M-COLD-PERPORT"):
        compare_read(ut_check, "M-COLD-PERPORT", expected_hit=0, actual_hit=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_empty_table_read_chain(uca_wrapper_dtlb_load_env, ut_check):
    """Real DUT: reset then query the empty table (independent expected miss)."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    beat = await env.read({0: {"vpn": 0x12342, "s2xlate": 0, "fromHwPrefetch": 0}})
    assert beat.request_mask == 0b0001
    assert beat.active_ports() == [0]
    env.check_read("M-COLD-PERPORT", beat, 0, expected_hit=0)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_negative_control_from_observed_snapshot(uca_wrapper_dtlb_load_env, ut_check):
    """Derive a single-field negative control from the observed snapshot."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    beat = await env.read({0: {"vpn": 0x12342}})
    actual_hit = beat.hit(0)
    # Positive: the observed empty-table response matches the independent
    # empty-table expectation.
    compare_read(
        ut_check,
        "M-COLD-PERPORT",
        expected_hit=0,
        actual_hit=actual_hit,
    )
    # Negative: flip exactly the hit field of the same observation.
    with pytest.raises(ScoreboardMismatch, match="M-COLD-PERPORT"):
        compare_read(
            ut_check,
            "M-COLD-PERPORT",
            expected_hit=0,
            actual_hit=1 - actual_hit,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_write_then_read_sector_chain(uca_wrapper_dtlb_load_env, ut_check):
    """Real DUT: write one 4 KiB leaf entry then query its valid subpage."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(SECTOR_WRITE)
    beat = await env.read({0: {"vpn": 0x12342}})
    env.check_read(
        "M-SECTOR-HIT-PPN",
        beat,
        0,
        expected_hit=1,
        expected_ppn0=0x34565,
    )
    # Spec widths of every exported response field match the port table.
    assert env.width_mismatches(beat.snapshot) == {}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_binding_reports_port3_fields_without_requiring_gap(uca_wrapper_dtlb_load_env):
    """Port 3 fields are bound if exported, else recorded clipped (R-07).

    The self-check never requires the real DUT to have the observation gap:
    every specification field is either bound or explicitly recorded as
    clipped, and no field is silently defaulted to zero.
    """
    env = uca_wrapper_dtlb_load_env
    full = set(SINGLE_STAGE_RESPONSE_FIELDS) | set(TWO_STAGE_RESPONSE_FIELDS)
    for port in range(3):
        assert set(env.response_fields[port]) == full
    port3 = set(env.response_fields[3])
    clipped = set(env.clipped_response_fields.get(3, ()))
    assert port3.isdisjoint(clipped)
    assert port3 | clipped == full
    assert set(SINGLE_STAGE_RESPONSE_FIELDS) <= port3


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_rejects_illegal_stimulus(uca_wrapper_dtlb_load_env):
    """Unknown fields, missing vpn, out-of-range values and illegal pairs raise."""
    env = uca_wrapper_dtlb_load_env
    with pytest.raises(ValueError, match="unknown read request fields"):
        await env.read({0: {"vpn": 0x12342, "bogus": 1}})
    with pytest.raises(ValueError, match="unknown write fields"):
        await env.write({"s1_entry_tag": 0x2468, "bogus": 1})
    with pytest.raises(ValueError, match="requires vpn"):
        await env.read({0: {"s2xlate": 0}})
    with pytest.raises(ValueError, match="out of"):
        await env.write({"s1_entry_tag": 1 << 35})
    with pytest.raises(ValueError, match="write and sfence"):
        await env.step(
            write={"s1_entry_tag": 0x2468},
            sfence={"rs1": 1, "rs2": 1},
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_compare_fields_attribution_and_order_controls(ut_check):
    """Same-total attribution error is rejected; mapping order is allowed."""
    expected = {
        "port0_hit": 1,
        "port0_ppn_0": 0x34565,
        "port1_hit": 0,
        "port1_ppn_0": 0x0,
    }
    # Contract-allowed variation: same fields/values in another order.
    actual_allowed = {
        "port1_ppn_0": 0x0,
        "port0_ppn_0": 0x34565,
        "port1_hit": 0,
        "port0_hit": 1,
    }
    compare_fields(
        ut_check, "M-SECTOR-DIFFPAGE", expected=expected, actual=actual_allowed
    )
    # Same total values but swapped port attribution must fail.
    actual_swapped = {
        "port0_hit": 0,
        "port0_ppn_0": 0x0,
        "port1_hit": 1,
        "port1_ppn_0": 0x34565,
    }
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-DIFFPAGE"):
        compare_fields(
            ut_check, "M-SECTOR-DIFFPAGE", expected=expected, actual=actual_swapped
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_controlled_spec_width_snapshot_restored_bit(ut_check):
    """Controlled spec-width snapshot: restored port-3 bits compare and flip.

    Uses the same comparison path as real responses.  The controlled sample
    is synthetic (never counted as DUT coverage) and does not require the
    real RTL to expose or omit any field.
    """
    expected = {name: 0 for name in TWO_STAGE_RESPONSE_FIELDS}
    expected["ppn_1"] = (1 << 35) | 0x12345  # specification width 36 bits
    expected["s2xlate_0"] = 0b10
    expected["perm_1_v"] = 1
    expected["g_perm_1_r"] = 1
    compare_fields(
        ut_check,
        "M-S2XLATE-P3",
        expected=expected,
        actual=dict(expected),
    )
    # Flip only the highest restored PPN bit of the same controlled snapshot.
    flipped = dict(expected)
    flipped["ppn_1"] = expected["ppn_1"] ^ (1 << 35)
    with pytest.raises(ScoreboardMismatch, match="M-S2XLATE-P3"):
        compare_fields(
            ut_check,
            "M-S2XLATE-P3",
            expected=expected,
            actual=flipped,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_api_four_events_and_finish_obligations(uca_wrapper_dtlb_load_env, ut_check):
    """Issue/accept/response/finish are distinct and finish rejects leftovers."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    handle = await env.issue_request(reads=minimal_read_request())
    assert handle.state == "issued"
    assert handle.request_mask == 0b0001
    assert handle.active_ports == (0,)
    with pytest.raises(RuntimeError, match="already issued"):
        await env.issue_request(reads=minimal_read_request())
    with pytest.raises(OutstandingTransactionError, match="issued-not-accepted=1"):
        await env.finish()
    acceptance = await env.wait_accept(handle)
    assert handle.state == "accepted"
    assert acceptance.active_ports == (0,)
    assert acceptance.request_mask == 0b0001
    with pytest.raises(OutstandingTransactionError, match="accepted-not-responded=1"):
        await env.finish()
    response = await env.wait_response(handle)
    assert handle.state == "responded"
    with pytest.raises(RuntimeError, match="already consumed"):
        await env.wait_response(handle)
    result = env.check_response(
        "M-COLD-PERPORT", response, empty_table_expectation([0])
    )
    assert result["compared"] == [(0, "hit")]
    assert result["unverified"] == []
    report = await env.finish()
    assert report.issued == report.accepted == report.responded
    assert report.outstanding_issued == 0
    assert report.outstanding_accepted == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_api_response_widths_spec_precision_and_clipped_fields(uca_wrapper_dtlb_load_env, ut_check):
    """Response records sampled widths; expected keeps spec width; clipped is unverified."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(MINIMAL_WRITE_ENTRY)
    handle = await env.issue_request(reads=minimal_read_request(port=3))
    await env.wait_accept(handle)
    response = await env.wait_response(handle)
    assert response.ports == (3,)
    assert response.width(3, "ppn_0") == 36
    assert response.width(3, "hit") == 1
    assert response.width_mismatches() == {}
    result = env.check_response(
        "M-SECTOR-HIT-PPN",
        response,
        {3: {"hit": EXPECTED_SECTOR_HIT["hit"], "ppn_0": EXPECTED_SECTOR_HIT["ppn_0"]}},
    )
    assert result["compared"] == [(3, "hit"), (3, "ppn_0")]
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-HIT-PPN"):
        env.check_response(
            "M-SECTOR-HIT-PPN", response, {3: {"hit": 1, "ppn_0": 0x34564}}
        )
    with pytest.raises(ValueError, match="out of 36-bit range"):
        env.check_response("M-SECTOR-HIT-PPN", response, {3: {"ppn_0": 1 << 36}})
    clipped = env.check_response(
        "M-S2XLATE-P3", response, {3: {"hit": 1, "ppn_1": 0x12345}}
    )
    assert clipped["compared"] == [(3, "hit")]
    assert clipped["unverified"] == [(3, "ppn_1")]
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_api_bubble_has_no_consumable_response(uca_wrapper_dtlb_load_env, ut_check):
    """A bubble beat is accepted but exposes no response for any port."""
    env = uca_wrapper_dtlb_load_env
    await env.reset()
    handle = await env.issue_request(reads=None)
    acceptance = await env.wait_accept(handle)
    assert acceptance.request_mask == 0
    assert acceptance.active_ports == ()
    response = await env.wait_response(handle)
    assert response.ports == ()
    with pytest.raises(ValueError, match="bubble output is not a response"):
        response.hit(0)
    with pytest.raises(ValueError, match="no valid request"):
        env.check_response("M-COLD-BUBBLE", response, {0: {"hit": 0}})
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_api_minimal_expectation_helpers():
    """Minimal legal transaction helpers validate port and VPN domain."""
    request = minimal_read_request(port=2, vpn=0x12342)
    assert request == {2: {"vpn": 0x12342, "s2xlate": 0, "fromHwPrefetch": 0}}
    assert empty_table_expectation([0, 1, 2, 3]) == {
        0: EXPECTED_EMPTY_TABLE_MISS,
        1: EXPECTED_EMPTY_TABLE_MISS,
        2: EXPECTED_EMPTY_TABLE_MISS,
        3: EXPECTED_EMPTY_TABLE_MISS,
    }
    assert EXPECTED_SECTOR_HIT == {"hit": 1, "ppn_0": 0x34565}
    with pytest.raises(ValueError, match="invalid read port"):
        minimal_read_request(port=4)
    with pytest.raises(ValueError, match="out of 38-bit range"):
        minimal_read_request(vpn=1 << 38)
    with pytest.raises(ValueError, match="invalid read port"):
        empty_table_expectation([0, 5])
