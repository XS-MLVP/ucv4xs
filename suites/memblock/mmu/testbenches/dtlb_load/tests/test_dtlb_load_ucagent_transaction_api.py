"""Transaction API contract self-checks for TLB_1.

These verify validation at the transaction boundary and the four-phase
issue/accepted/response/finish semantics.  They are marked ``selftest`` and do
not count as DUT functional scenario credit.
"""

import pytest

from suites.memblock.mmu.testbenches.dtlb_load.env.ucagent.transactions import LaneResponse, QueryRequest


@pytest.mark.selftest
def test_query_request_validation():
    req = QueryRequest.from_mapping({
        "lane": 0,
        "vaddr": 0x1234,
        "fullva": 0x1234,
        "cmd": 0,
    })
    assert req.expected_resp_valid == 1
    fields = req.to_port_fields()
    assert fields["io_requestor_0_req_valid"] == 1
    assert fields["io_requestor_0_req_kill"] == 0
    assert "io_requestor_0_req_bits_frm_mabuf" not in fields

    with pytest.raises(ValueError, match="unknown"):
        QueryRequest.from_mapping({
            "lane": 0, "vaddr": 0, "fullva": 0, "cmd": 0, "bogus": 1,
        })
    with pytest.raises(ValueError, match="missing"):
        QueryRequest.from_mapping({"lane": 0, "vaddr": 0, "fullva": 0})
    with pytest.raises(ValueError, match="fit width"):
        QueryRequest.from_mapping({
            "lane": 0, "vaddr": 1 << 50, "fullva": 0, "cmd": 0,
        })
    with pytest.raises(ValueError, match="lane"):
        QueryRequest.from_mapping({
            "lane": 4, "vaddr": 0, "fullva": 0, "cmd": 0,
        })
    with pytest.raises(ValueError, match="not a lane 3 port"):
        QueryRequest.from_mapping({
            "lane": 3, "vaddr": 0, "fullva": 0, "cmd": 0, "req_kill": 1,
        })
    with pytest.raises(ValueError, match="not a lane 0 port"):
        QueryRequest.from_mapping({
            "lane": 0, "vaddr": 0, "fullva": 0, "cmd": 0, "frm_mabuf": 1,
        })

    lane3 = QueryRequest.from_mapping({
        "lane": 3, "vaddr": 0, "fullva": 0, "cmd": 0, "frm_mabuf": 1,
    })
    lane3_fields = lane3.to_port_fields()
    assert lane3_fields["io_requestor_3_req_bits_frm_mabuf"] == 1
    assert "io_requestor_3_req_kill" not in lane3_fields

    killed = QueryRequest(lane=1, vaddr=0, fullva=0, cmd=0, kill=1)
    assert killed.expected_resp_valid == 0


@pytest.mark.selftest
def test_lane_response_expected_precision():
    response = LaneResponse(
        lane=0,
        resp_valid=1,
        values={"resp_valid": 1, "resp_bits_paddr_0": 0x1234},
        widths={"resp_valid": 1, "resp_bits_paddr_0": 32},
        spec_widths={"resp_valid": 1, "resp_bits_paddr_0": 48},
        cycle_index=0,
        tick=0,
    )
    assert response.width_mismatches == {"resp_bits_paddr_0": (48, 32)}
    assert response.normalized_expected({
        "resp_valid": 1,
        "io_requestor_0_resp_bits_paddr_0": 0xFFFF_FFFF_FFFF,
    }) == {"resp_valid": 1, "resp_bits_paddr_0": 0xFFFF_FFFF_FFFF}

    with pytest.raises(ValueError, match="no public Result field"):
        response.normalized_expected({"bogus": 1})
    with pytest.raises(ValueError, match="fit width"):
        response.normalized_expected({"resp_bits_paddr_0": 1 << 48})


@pytest.mark.selftest
@pytest.mark.asyncio
async def test_offer_response_finish_on_real_dut(uca_dtlb_load_env):
    """Issue a minimal legal query, read n+1 response, and settle."""
    env = uca_dtlb_load_env
    reset = await env.reset()
    assert reset["startup_satisfied"] is True

    offer = await env.offer({
        "lane": 0,
        "vaddr": 0x1234,
        "fullva": 0x1234,
        "cmd": 0,
    })
    assert offer.issued is True
    assert offer.accepted is True
    assert offer.cancelled is False

    index_before = env.index
    response = env.response(offer)
    assert env.index == index_before
    assert response.cycle_index == offer.cycle_index
    assert env.expected_response_for(offer) == {"resp_valid": 1}
    result = env.compare_response(
        response, env.expected_response_for(offer), unit="API-MIN-VALID"
    )
    assert result["compared"] == ["resp_valid"]
    assert "resp_bits_paddr_0" in result["missing"]
    env.check_response_widths(response)

    cancelled = await env.offer({
        "lane": 1,
        "vaddr": 0,
        "fullva": 0,
        "cmd": 0,
        "kill": 1,
    })
    assert cancelled.issued is True
    assert cancelled.accepted is False
    assert cancelled.cancelled is True
    cancelled_response = env.response(cancelled)
    assert cancelled_response.resp_valid == 0
    env.compare_response(
        cancelled_response,
        {"resp_valid": 0},
        unit="API-MIN-CANCEL",
    )

    status = await env.finish(observe_cycles=1)
    assert status["settled"] is True
