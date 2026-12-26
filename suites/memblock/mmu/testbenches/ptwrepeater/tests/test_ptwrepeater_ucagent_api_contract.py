"""Public transaction API validation and interface self-checks."""

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import (
    RESPONSE_FIELDS,
    Request,
    Response,
    RequestSample,
    ResponseSample,
    minimal_request,
    minimal_response,
)
from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.bundle import input_values


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_validation_rejects_missing_unknown_and_out_of_range():
    with pytest.raises(TypeError):
        Request(vpn=0)
    with pytest.raises(TypeError):
        Request(vpn=0, s2xlate=0, extra=1)
    for vpn in (-1, 1 << 38, True, "0"):
        with pytest.raises(ValueError):
            Request(vpn=vpn, s2xlate=0)
    for s2xlate in (-1, 4, True, "0"):
        with pytest.raises(ValueError):
            Request(vpn=0, s2xlate=s2xlate)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_response_validation_rejects_missing_unknown_and_out_of_range():
    complete = minimal_response().as_mapping()
    missing = dict(complete)
    missing.pop("s1_pf")
    with pytest.raises(ValueError, match="missing"):
        Response.from_mapping(missing)
    extra = dict(complete)
    extra["not_a_field"] = 0
    with pytest.raises(ValueError, match="extra"):
        Response.from_mapping(extra)
    bad = dict(complete)
    bad["s2xlate"] = 4
    with pytest.raises(ValueError):
        Response.from_mapping(bad)
    swapped = list(minimal_response().fields)
    swapped[0], swapped[1] = swapped[1], swapped[0]
    with pytest.raises(ValueError):
        Response(tuple(swapped))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_sampled_widths_keep_spec_precision_and_report_gaps():
    request = minimal_request()
    assert request.expected_delivery() == {"valid": 1, "vpn": 0, "s2xlate": 0}
    request_widths = (("valid", 1), ("vpn", 38), ("s2xlate", 2))
    req_sample = RequestSample(request, 1, request_widths)
    assert req_sample.width_mismatches() == {}

    response = minimal_response()
    response_fields = dict(response.as_mapping())
    response_fields["s1_entry_ppn"] = 0x1A
    response_fields["s1_pf"] = 1
    response = Response.from_mapping(response_fields)
    widths = (("valid", 1), *((name, width) for name, width in RESPONSE_FIELDS))
    sample = ResponseSample(response, 1, widths)
    assert sample.width_mismatches() == {}
    assert sample.as_record() == response.expected_delivery()
    assert len(sample.as_record()) == 1 + len(RESPONSE_FIELDS)

    truncated = tuple(
        (name, width - 1 if name == "s1_entry_ppn" else width)
        for name, width in widths
    )
    narrow = ResponseSample(response, 1, truncated)
    assert narrow.width_mismatches() == {"s1_entry_ppn": (41, 40)}
    assert narrow.response.as_mapping()["s1_entry_ppn"] == 0x1A

    with pytest.raises(ValueError, match="missing"):
        ResponseSample(response, 1, widths[:-1])
    with pytest.raises(ValueError, match="extra"):
        ResponseSample(response, 1, widths + (("bogus", 1),))
    with pytest.raises(ValueError):
        ResponseSample(response, 1, (("valid", 0),) + widths[1:])


@pytest.mark.selftest
@pytest.mark.envcheck
def test_input_values_rejects_incomplete_and_unknown_fields():
    complete_qi = {"valid": 1, "vpn": 0, "s2xlate": 0}
    with pytest.raises(ValueError, match="missing"):
        input_values(qi={"valid": 1})
    with pytest.raises(ValueError, match="unknown"):
        input_values(qi={**complete_qi, "bogus": 0})
    complete_ri = minimal_response().as_payload()
    partial_ri = dict(complete_ri)
    partial_ri.pop("s1_pf")
    with pytest.raises(ValueError, match="missing"):
        input_values(ri=partial_ri)
    with pytest.raises(ValueError, match="unknown"):
        input_values(ri={**complete_ri, "bogus": 0})
    with pytest.raises(ValueError):
        input_values(inv={"bogus_source": 1})
    with pytest.raises(ValueError):
        input_values(reset=2)
    payload = input_values(qi=complete_qi, ri=complete_ri, qo_ready=1)
    assert payload["qi"] == complete_qi
    assert payload["ri"]["valid"] == 1
    assert payload["sink"] == {"qo_ready": 1, "ro_ready": 0}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_public_api_offer_delivery_widths_and_finish(uca_ptwrepeater_env):
    env = uca_ptwrepeater_env
    await env.reset()
    request = minimal_request()
    offer = await env.offer_request(request)
    assert offer.kind == "request"
    assert offer.accepted is True and offer.accepted_edge is not None
    assert env.offered_requests[-1] == request
    assert env.accepted_requests[-1][1] == request
    assert env.outstanding() == {"request": True, "response": False}

    req_edge = await env.receive_request("M-REQ-SINGLE")
    req_sample = req_edge.request_sample()
    assert req_sample.valid == 1 and req_sample.width_mismatches() == {}
    env.check_request_sample("M-REQ-SINGLE", request, req_sample)

    response = minimal_response()
    resp_offer = await env.offer_response(response)
    assert resp_offer.kind == "response"
    assert resp_offer.accepted is True and resp_offer.accepted_edge is not None
    assert env.accepted_responses[-1][1] == response
    assert env.outstanding() == {"request": False, "response": True}

    resp_edge = await env.receive_response("M-RESP-SINGLE")
    resp_sample = resp_edge.response_sample()
    assert resp_sample.valid == 1 and resp_sample.width_mismatches() == {}
    assert len(resp_sample.as_record()) == 1 + len(RESPONSE_FIELDS)
    env.check_response_sample("M-RESP-SINGLE", response, resp_sample)

    report = await env.finish("M-REQ-SINGLE", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.width_gaps == {}
    assert len(report.quiet_edges) == 2


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_finish_refuses_outstanding_without_draining(uca_ptwrepeater_env):
    env = uca_ptwrepeater_env
    await env.reset()
    await env.offer_request(minimal_request())
    assert env.outstanding() == {"request": True, "response": False}
    with pytest.raises(AssertionError, match="outstanding"):
        await env.finish()
    assert env.outstanding() == {"request": True, "response": False}
    await env.reset()
