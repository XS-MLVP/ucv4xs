"""Real-DUT basic transaction API scenarios for PTWRepeaterNB.

Each node exercises one declared verification scenario end to end: reset into a
known empty state, offer one legal transaction through the public API, check the
acceptance and the contract-defined first output response at its handshake edge,
compare the full payload against the fixed-answer independent expectation, and
bounded-finish with all obligations settled.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import Request, Response


def _distinguishable_response(faults: dict[str, int] | None = None) -> Response:
    overrides = {
        "s2xlate": 2,
        "s1_entry_tag": 0x5A5A5A5A5,
        "s1_entry_asid": 0xBEEF,
        "s1_entry_vmid": 0x1234,
        "s1_entry_n": 1,
        "s1_entry_pbmt": 3,
        "s1_entry_perm_d": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_perm_g": 1,
        "s1_entry_perm_u": 1,
        "s1_entry_perm_x": 1,
        "s1_entry_perm_w": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_level": 2,
        "s1_entry_v": 1,
        "s1_entry_ppn": 0x1ABCDEF0123,
        "s1_addr_low": 5,
        "s1_ppn_low_0": 1,
        "s1_ppn_low_1": 2,
        "s1_ppn_low_2": 3,
        "s1_ppn_low_3": 4,
        "s1_ppn_low_4": 5,
        "s1_ppn_low_5": 6,
        "s1_ppn_low_6": 7,
        "s1_ppn_low_7": 0,
        "s1_valididx_0": 1,
        "s1_valididx_3": 1,
        "s1_valididx_7": 1,
        "s1_pteidx_1": 1,
        "s1_pteidx_4": 1,
        "s1_pteidx_6": 1,
        "s1_pf": 0,
        "s1_af": 0,
        "s2_entry_tag": 0x2AB2AB2AB2,
        "s2_entry_vmid": 0x2ABC,
        "s2_entry_n": 1,
        "s2_entry_pbmt": 1,
        "s2_entry_ppn": 0x3CDEF01234,
        "s2_entry_perm_d": 1,
        "s2_entry_perm_a": 1,
        "s2_entry_perm_x": 1,
        "s2_entry_perm_w": 1,
        "s2_entry_perm_r": 1,
        "s2_entry_level": 3,
        "s2_gpf": 0,
        "s2_gaf": 0,
    }
    if faults:
        overrides.update(faults)
    return Response.from_overrides(**overrides)


@pytest.mark.api
@pytest.mark.scenario("S-REQ-SINGLE")
@pytest.mark.asyncio
async def test_api_request_single(uca_ptwrepeater_env):
    """One legal QI request is accepted once and delivered bit-exact on the next edge."""
    env = uca_ptwrepeater_env
    await env.reset()
    assert env.width_gaps() == {}

    request = Request(vpn=0x2A5A5A5A5A, s2xlate=2)
    offer = await env.offer_request(request, qo_ready=1, max_cycles=4)
    assert offer.accepted is True and offer.accepted_edge is not None
    assert offer.edge.qi_fire is True
    assert offer.edge.pre.qo_valid == 0
    assert env.accepted_requests[-1][1] == request
    assert env.outstanding() == {"request": True, "response": False}

    edge = await env.step(qo_ready=1)
    assert edge.index == offer.accepted_edge + 1
    assert edge.pre.qo_valid == 1
    assert edge.pre.qi_ready == 0
    assert edge.qo_fire is True
    sample = edge.request_sample()
    assert sample.valid == 1
    assert sample.width_mismatches() == {}
    env.check_request_sample("M-REQ-SINGLE", request, sample)
    assert env.outstanding() == {"request": False, "response": False}

    report = await env.finish("M-REQ-SINGLE", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.cancelled_requests == 0
    assert report.accepted_responses == 0 and report.delivered_responses == 0
    assert report.width_gaps == {}
    assert len(report.quiet_edges) == 2


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SINGLE")
@pytest.mark.asyncio
async def test_api_response_single(uca_ptwrepeater_env):
    """One legal RI response is accepted once and delivered bit-exact on the next edge."""
    env = uca_ptwrepeater_env
    await env.reset()
    assert env.width_gaps() == {}

    response = _distinguishable_response()
    offer = await env.offer_response(response, ro_ready=1, max_cycles=4)
    assert offer.accepted is True and offer.accepted_edge is not None
    assert offer.edge.ri_fire is True
    assert offer.edge.pre.ro_valid == 0
    assert env.accepted_responses[-1][1] == response
    assert env.outstanding() == {"request": False, "response": True}

    edge = await env.step(ro_ready=1)
    assert edge.index == offer.accepted_edge + 1
    assert edge.pre.ro_valid == 1
    assert edge.pre.ri_ready == 0
    assert edge.ro_fire is True
    sample = edge.response_sample()
    assert sample.valid == 1
    assert sample.width_mismatches() == {}
    assert len(sample.as_record()) == 1 + len(response.as_mapping())
    env.check_response_sample("M-RESP-SINGLE", response, sample)
    assert env.outstanding() == {"request": False, "response": False}

    report = await env.finish("M-RESP-SINGLE", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.cancelled_responses == 0
    assert report.accepted_requests == 0 and report.delivered_requests == 0
    assert report.width_gaps == {}
    assert len(report.quiet_edges) == 2
