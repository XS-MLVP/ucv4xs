"""Environment self-checks with known answers and single-deviation controls."""

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.env.ucagent import (
    RESPONSE_SPEC_WIDTHS,
    ReadRequest,
    SfenceEvent,
    TransactionError,
    UnsettledTransactionError,
    WriteEntry,
    expected_cold_read,
    expected_sector_leaf_read,
    minimal_read_request,
    minimal_sector_write_entry,
)


SELFTEST_COV = CoverGroupDef(
    "env_selftest",
    (
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description="[SELFTEST] auxiliary environment self-check coverage",
        ),
    ),
    description="Auxiliary capture=False coverage group for env self-checks",
)


def sector_entry():
    return WriteEntry(
        way=0,
        s2xlate=0,
        s1_tag=0x2468,
        s1_asid=3,
        s1_vmid=0,
        s1_n=0,
        s1_pbmt=0,
        s1_perm_r=1,
        s1_perm_a=1,
        s1_level=0,
        s1_v=1,
        s1_ppn=0x34560 >> 3,
        s1_ppn_low=(0, 0, 5, 0, 0, 0, 0, 0),
        s1_valididx=(0, 0, 1, 0, 0, 0, 0, 0),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_port_metadata_and_widths(uca_tlbfa_dtlb_store_env):
    """Every bound pin has the expected direction and specification width."""
    env = uca_tlbfa_dtlb_store_env
    assert env.ports.width_mismatches() == {}
    widths = env.ports.actual_widths()
    env.local_check(
        "SELFTEST-WIDTH",
        expected=(36, 38, 6),
        actual=(
            widths["io_r_resp_0_bits_ppn_0"],
            widths["io_r_req_0_bits_vpn"],
            widths["io_w_bits_wayIdx"],
        ),
    )
    with pytest.raises(ScoreboardMismatch, match="SELFTEST-WIDTH"):
        env.local_check(
            "SELFTEST-WIDTH",
            expected=(36, 38, 6),
            actual=(
                widths["io_r_resp_0_bits_ppn_0"] ^ 1,
                widths["io_r_req_0_bits_vpn"],
                widths["io_w_bits_wayIdx"],
            ),
        )


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_cold_sample_and_history(uca_tlbfa_dtlb_store_env):
    """Reset then concurrent cold queries return misses and mark which ports had requests."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    result = await env.step(
        req0=ReadRequest(vpn=0x1234), req1=ReadRequest(vpn=0x5678)
    )
    assert result.req_valid == (True, True)
    actual = (result.responses[0].hit, result.responses[1].hit)
    env.local_check("SELFTEST-COLD", expected=(0, 0), actual=actual)
    with pytest.raises(ScoreboardMismatch, match="SELFTEST-COLD"):
        env.local_check("SELFTEST-COLD", expected=(0, 0), actual=(1, 0))

    bubble = await env.step()
    assert bubble.req_valid == (False, False)
    assert bubble.responses[0].valid is False
    assert bubble.responses[1].valid is False


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_sector_positive_and_single_deviation(uca_tlbfa_dtlb_store_env):
    """Known CK-SECTOR answer passes, and payload/port-attribution deviations fail."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    await env.step(write=sector_entry())
    result = await env.step(
        req0=ReadRequest(vpn=0x12342), req1=ReadRequest(vpn=0x12343)
    )
    assert result.req_valid == (True, True)
    env.local_check(
        "SELFTEST-HIT",
        expected=1,
        actual=result.responses[0].hit,
    )
    env.local_check(
        "SELFTEST-PPN",
        expected=0x34565,
        actual=result.responses[0].ppn,
    )
    env.local_check(
        "SELFTEST-PAIR",
        expected=(1, 0),
        actual=(result.responses[0].hit, result.responses[1].hit),
    )
    with pytest.raises(ScoreboardMismatch, match="SELFTEST-PAIR"):
        env.local_check(
            "SELFTEST-PAIR",
            expected=(1, 0),
            actual=(result.responses[1].hit, result.responses[0].hit),
        )
    with pytest.raises(ScoreboardMismatch, match="SELFTEST-PPN"):
        env.local_check(
            "SELFTEST-PPN",
            expected=0x34565,
            actual=(result.responses[0].ppn ^ (1 << 35)),
        )

    bubble = await env.step()
    assert bubble.req_valid == (False, False)
    assert bubble.responses[0].valid is False


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_selftest_coverage_reports_hits():
    """Auxiliary capture=False coverage records both sampled buckets locally."""
    group = SELFTEST_COV.instantiate("env_selftest.capture", capture=False)
    group.sample({"hit": 0})
    partial = group.point_coverage("hit")
    assert 0.0 < partial < 100.0
    group.sample({"hit": 1})
    assert group.point_coverage("hit") == 100.0
    assert group.covered is True
    assert not group.uncovered()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_api_validation(uca_tlbfa_dtlb_store_env):
    """Unknown/missing fields and out-of-range values are rejected at the API boundary."""
    env = uca_tlbfa_dtlb_store_env
    ok = ReadRequest.from_mapping(
        {"vpn": 0x1234, "s2xlate": 0, "from_hw_prefetch": 0}
    )
    assert ok == ReadRequest(vpn=0x1234)
    with pytest.raises(ValueError, match="unknown ReadRequest fields"):
        ReadRequest.from_mapping(
            {"vpn": 0x1234, "s2xlate": 0, "from_hw_prefetch": 0, "bogus": 1}
        )
    with pytest.raises(ValueError, match="missing required ReadRequest fields"):
        ReadRequest.from_mapping({"vpn": 0x1234})
    with pytest.raises(ValueError, match="does not fit in 38 bits"):
        ReadRequest(vpn=1 << 38)
    with pytest.raises(ValueError, match="outside the legal 0..47 range"):
        WriteEntry(way=48)
    with pytest.raises(ValueError, match="exactly 8 entries"):
        WriteEntry(way=0, s1_valididx=(1,) * 7)
    with pytest.raises(ValueError, match="does not fit in 50 bits"):
        SfenceEvent(addr=1 << 50)
    with pytest.raises(ValueError, match="unknown CSR context fields"):
        env.set_context(bogus=1)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_issue_validation(uca_tlbfa_dtlb_store_env):
    """Issuing validates port, field presence and ranges before any DUT edge."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    with pytest.raises(ValueError, match="port must be 0 or 1"):
        env.issue_read(2, minimal_read_request())
    with pytest.raises(ValueError, match="missing required WriteEntry fields"):
        env.issue_write({"way": 0})
    with pytest.raises(ValueError, match="unknown WriteEntry fields"):
        env.issue_write({"way": 0, "bogus": 1})
    with pytest.raises(ValueError, match="outside the legal 0..47 range"):
        env.issue_write(minimal_sector_write_entry(way=48))
    handle = env.issue_read(0, minimal_read_request(0x1234))
    assert handle.state == "issued" and not handle.accepted
    with pytest.raises(TransactionError, match="already pending"):
        env.issue_read(0, minimal_read_request(0x1235))
    with pytest.raises(UnsettledTransactionError, match="unsettled transactions"):
        await env.finish(observe_cycles=0)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_lifecycle_and_widths(uca_tlbfa_dtlb_store_env):
    """Issue, accept, response and finish are distinct; response records widths."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    handle = env.issue_read(0, minimal_read_request(0x1234))
    assert handle.state == "issued"
    assert not handle.accepted and not handle.responded and not handle.delivered
    accepted = await env.accept(handle)
    assert accepted is handle and handle.state == "responded"
    assert handle.accepted and handle.responded and not handle.delivered
    with pytest.raises(UnsettledTransactionError, match="unsettled transactions"):
        await env.finish(observe_cycles=0)
    response = env.response(handle)
    assert handle.delivered and handle.state == "delivered"
    assert response.sampled_width("hit") == 1
    assert response.sampled_width("ppn") == RESPONSE_SPEC_WIDTHS["ppn"] == 36
    env.check_response(
        "SELFTEST-API-COLD",
        expected=expected_cold_read(),
        response=response,
        local=True,
    )
    with pytest.raises(ScoreboardMismatch, match="SELFTEST-API-COLD"):
        env.check_response(
            "SELFTEST-API-COLD",
            expected={"hit": 1, "multi_hit": 0},
            response=response,
            local=True,
        )
    with pytest.raises(ValueError, match="unknown expected response fields"):
        env.check_response(
            "SELFTEST-API-COLD", expected={"bogus": 0}, response=response
        )
    report = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert (report.issued, report.accepted, report.responded, report.delivered) == (
        1,
        1,
        1,
        1,
    )
    assert report.width_mismatches == {}


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_minimal_sector_oracle(uca_tlbfa_dtlb_store_env):
    """The canonical CK-SECTOR write/read path matches the independent rule."""
    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    write = env.issue_write(minimal_sector_write_entry(way=0))
    await env.accept(write)
    assert write.state == "accepted"
    for vpn in range(0x12340, 0x12348):
        port = vpn & 1
        handle = env.issue_read(port, minimal_read_request(vpn))
        response = await env.receive(handle)
        env.check_response(
            f"SELFTEST-API-SECTOR-{vpn:#x}",
            expected=expected_sector_leaf_read(vpn),
            response=response,
            local=True,
        )
    report = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert report.outstanding == 0
    assert report.accepted == 1 + 8
