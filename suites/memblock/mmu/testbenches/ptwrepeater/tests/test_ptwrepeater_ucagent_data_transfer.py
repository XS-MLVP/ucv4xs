"""Scenario entry templates: data transfer on request and response directions.

Templates only register the planned legal stimulus, independent expectation and
completion obligation for unimplemented scenarios. The placeholder failure is not
DUT functional evidence; batch implementation removes it.

S-REQ-SINGLE and S-RESP-SINGLE are already implemented in test_basic_api.py.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import RESPONSE_FIELDS, Response
from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.scenario_data import make_request, make_response


def _field_response(value_fn) -> Response:
    return Response.from_mapping(
        {name: value_fn(name, width, index) for index, (name, width) in enumerate(RESPONSE_FIELDS)}
    )


def _walking_one(name: str, width: int, index: int) -> int:
    if name.startswith("s1_ppn_low_"):
        idx = int(name.rsplit("_", 1)[1])
        return 1 << (idx % 3)
    return 1 << (sum(ord(c) for c in name) % width)


def _adjacent(name: str, width: int, index: int) -> int:
    if name.startswith("s1_ppn_low_"):
        idx = int(name.rsplit("_", 1)[1])
        return (idx * 3 + 1) & 0x7
    if name.startswith("s1_valididx_"):
        idx = int(name.rsplit("_", 1)[1])
        return idx & 1
    if name.startswith("s1_pteidx_"):
        idx = int(name.rsplit("_", 1)[1])
        return (idx + 1) & 1
    if width == 1:
        return index & 1
    value = 0
    for bit in range(width):
        if bit % 2 == 0:
            value |= 1 << bit
    return value


@pytest.mark.scenario("S-REQ-BACKPRESSURE")
@pytest.mark.asyncio
async def test_s_req_backpressure(uca_ptwrepeater_env):
    """Output backpressure holds the 40-bit payload stable and delivers once."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-REQ-BACKPRESSURE"
    a = make_request(0x2A5A5A5A5A, 2)
    b = make_request(0x1B3C3C3C3C, 3)

    acc = await env.step(qi=a, qo_ready=0)
    assert acc.qi_fire and not acc.qo_fire
    for streak in (1, 2, 3):
        edge = await env.step(qi=b, qo_ready=0)
        env.check_pre_state(edge, mid)
        env.check_post_state(edge, mid)
        env.check_fires(edge, mid)
        env.check_qo_held(mid, edge, a)
        assert edge.pre.state() == {
            "qi_ready": 0,
            "qo_valid": 1,
            "ri_ready": 1,
            "ro_valid": 0,
        }
        assert not edge.qi_fire and not edge.qo_fire
        env.record_stability_edge(edge, direction="request", streak=streak)
        env.record_wait_edge(edge, request_streak=streak)

    release = await env.step(qi=b, qo_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_qo_held(mid, release, a)
    env.compare_qo_delivery(mid, release, a)
    env.record_wait_edge(release, request_streak=4, release_direction="request")
    assert release.qo_fire and not release.qi_fire
    assert release.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    accept_b = await env.step(qi=b, qo_ready=0)
    env.check_fires(accept_b, mid)
    assert accept_b.index == release.index + 1
    assert accept_b.qi_fire and not accept_b.qo_fire
    deliver_b = await env.step(qi=None, qo_ready=1)
    env.check_fires(deliver_b, mid)
    env.compare_qo_delivery(mid, deliver_b, b)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.delivered_requests == 2
    assert report.cancelled_requests == 0 and report.width_gaps == {}


@pytest.mark.scenario("S-REQ-SEQUENCE")
@pytest.mark.asyncio
async def test_s_req_sequence(uca_ptwrepeater_env):
    """Multiple distinct requests deliver once each in acceptance order."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-REQ-ORDER"
    requests = [
        make_request(0x1111111111, 0),
        make_request(0x2222222222, 1),
        make_request(0x3333333333, 2),
        make_request(0x0AAAAAAAAA, 3),
        make_request(0x2FEDCBA987, 1),
    ]
    waits = (0, 1, 3, 0, 2)
    for req, wait_cycles in zip(requests, waits):
        acc = await env.step(qi=req, qo_ready=0)
        assert acc.qi_fire and not acc.qo_fire
        for _ in range(wait_cycles):
            wait = await env.step(qo_ready=0)
            env.check_pre_state(wait, mid)
            env.check_post_state(wait, mid)
            env.check_fires(wait, mid)
            env.check_qo_held(mid, wait, req)
            assert wait.pre.qo_valid == 1 and wait.pre.qi_ready == 0
            assert not any(wait.qi_fire_map().values())
        deliver = await env.step(qo_ready=1)
        env.check_pre_state(deliver, mid)
        env.check_post_state(deliver, mid)
        env.check_fires(deliver, mid)
        assert deliver.qo_fire and not deliver.qi_fire
        env.compare_qo_delivery(mid, deliver, req)
        assert deliver.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
        assert env.delivered_requests[-1][1].request == req
    assert len(env.delivered_requests) == len(requests)
    report = await env.finish("", observe_cycles=3)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == len(requests)
    assert report.delivered_requests == len(requests)
    assert report.cancelled_requests == 0
    assert report.accepted_responses == 0 and report.delivered_responses == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-REQ-MODES")
@pytest.mark.asyncio
async def test_s_req_modes(uca_ptwrepeater_env):
    """All four s2xlate values with boundary VPN patterns transfer bit-exact."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-REQ-MODES"
    all1 = (1 << 38) - 1
    alternating = sum(1 << i for i in range(0, 38, 2))
    pattern_types = ("all_zero", "all_one", "walking_one", "adjacent")
    seen_modes = set()
    seen_types = set()
    idx = 0
    for mode in range(4):
        for ptype in pattern_types:
            if ptype == "all_zero":
                vpn = 0
            elif ptype == "all_one":
                vpn = all1
            elif ptype == "walking_one":
                vpn = 1 << ((mode * 7 + 1) % 38)
            else:
                vpn = alternating ^ ((mode + 1) << ((mode * 3) + 1))
            req = make_request(vpn, mode)
            seen_modes.add(mode)
            seen_types.add(ptype)
            acc = await env.step(qi=req, qo_ready=0)
            assert acc.qi_fire and not acc.qo_fire
            if idx % 2 == 1:
                for _ in range(2):
                    wait = await env.step(qo_ready=0)
                    env.check_pre_state(wait, mid)
                    env.check_post_state(wait, mid)
                    env.check_fires(wait, mid)
                    env.check_qo_held(mid, wait, req)
                    assert wait.pre.qo_valid == 1 and wait.pre.qi_ready == 0
                    assert not any(wait.qi_fire_map().values())
                deliver = await env.step(qo_ready=1)
            else:
                deliver = await env.step(qo_ready=1)
            env.check_pre_state(deliver, mid)
            env.check_post_state(deliver, mid)
            env.check_fires(deliver, mid)
            assert deliver.qo_fire and not deliver.qi_fire
            env.compare_qo_delivery(mid, deliver, req)
            assert deliver.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 1,
                "ro_valid": 0,
            }
            idx += 1
    assert seen_modes == {0, 1, 2, 3}
    assert seen_types == set(pattern_types)
    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 16 and report.delivered_requests == 16
    assert report.cancelled_requests == 0
    assert report.accepted_responses == 0 and report.delivered_responses == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-RESP-BACKPRESSURE")
@pytest.mark.asyncio
async def test_s_resp_backpressure(uca_ptwrepeater_env):
    """Output backpressure holds all 268 response bits stable and delivers once."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-RESP-BACKPRESSURE"
    a = make_response(201)
    b = make_response(202)

    acc = await env.step(ri=a, ro_ready=0)
    assert acc.ri_fire and not acc.ro_fire
    for streak in (1, 2, 3):
        edge = await env.step(ri=b, ro_ready=0)
        env.check_pre_state(edge, mid)
        env.check_post_state(edge, mid)
        env.check_fires(edge, mid)
        env.check_ro_held(mid, edge, a)
        assert edge.pre.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 0,
            "ro_valid": 1,
        }
        assert edge.pre.ri_ready == 1 - edge.pre.ro_valid
        assert not edge.ri_fire and not edge.ro_fire
        env.record_stability_edge(edge, direction="response", streak=streak)
        env.record_wait_edge(edge, response_streak=streak)

    release = await env.step(ri=b, ro_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_ro_held(mid, release, a)
    env.compare_ro_delivery(mid, release, a)
    env.record_wait_edge(release, response_streak=4, release_direction="response")
    assert release.ro_fire and not release.ri_fire
    assert release.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    accept_b = await env.step(ri=b, ro_ready=0)
    env.check_fires(accept_b, mid)
    assert accept_b.index == release.index + 1
    assert accept_b.ri_fire and not accept_b.ro_fire
    deliver_b = await env.step(ri=None, ro_ready=1)
    env.check_fires(deliver_b, mid)
    env.compare_ro_delivery(mid, deliver_b, b)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 2 and report.delivered_responses == 2
    assert report.cancelled_responses == 0 and report.width_gaps == {}


@pytest.mark.scenario("S-RESP-FIELDS")
@pytest.mark.asyncio
async def test_s_resp_fields(uca_ptwrepeater_env):
    """All 268 response bits match same-name same-index across boundary patterns."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-RESP-FIELDS"
    all_zero = Response.from_mapping({name: 0 for name, _ in RESPONSE_FIELDS})
    all_one = Response.from_mapping(
        {name: (1 << width) - 1 for name, width in RESPONSE_FIELDS}
    )
    walking = _field_response(_walking_one)
    adjacent = _field_response(_adjacent)
    responses = (all_zero, all_one, walking, adjacent)
    for idx, resp in enumerate(responses):
        acc = await env.step(ri=resp, ro_ready=0)
        assert acc.ri_fire and not acc.ro_fire
        if idx % 2 == 1:
            for _ in range(2):
                wait = await env.step(ro_ready=0)
                env.check_pre_state(wait, mid)
                env.check_post_state(wait, mid)
                env.check_fires(wait, mid)
                env.check_ro_held(mid, wait, resp)
                assert wait.pre.ro_valid == 1 and wait.pre.ri_ready == 0
                assert not any(wait.qi_fire_map().values())
            deliver = await env.step(ro_ready=1)
        else:
            deliver = await env.step(ro_ready=1)
        env.check_pre_state(deliver, mid)
        env.check_post_state(deliver, mid)
        env.check_fires(deliver, mid)
        assert deliver.ro_fire and not deliver.ri_fire
        env.compare_ro_delivery(mid, deliver, resp)
        assert env.delivered_responses[-1][1].response == resp
        assert deliver.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == len(responses)
    assert report.delivered_responses == len(responses)
    assert report.cancelled_responses == 0
    assert report.accepted_requests == 0 and report.delivered_requests == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-RESP-FAULTS")
@pytest.mark.asyncio
async def test_s_resp_faults(uca_ptwrepeater_env):
    """Fault bits travel as data with the same delivery count and timing."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-RESP-FAULTS"
    variants = [
        make_response(301),
        make_response(302, faults={"s1_pf": 1}),
        make_response(303, faults={"s1_af": 1}),
        make_response(304, faults={"s2_gpf": 1}),
        make_response(305, faults={"s2_gaf": 1}),
        make_response(
            306, faults={"s1_pf": 1, "s1_af": 1, "s2_gpf": 1, "s2_gaf": 1}
        ),
    ]

    no_wait_latencies = []
    for resp in variants:
        acc = await env.step(ri=resp, ro_ready=0)
        assert acc.ri_fire and not acc.ro_fire
        deliver = await env.step(ro_ready=1)
        env.check_pre_state(deliver, mid)
        env.check_post_state(deliver, mid)
        env.check_fires(deliver, mid)
        assert deliver.ro_fire and not deliver.ri_fire
        assert deliver.pre.ri_ready == 1 - deliver.pre.ro_valid
        env.compare_ro_delivery(mid, deliver, resp)
        no_wait_latencies.append(deliver.index - acc.index)
        assert deliver.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
    assert no_wait_latencies == [1] * len(variants)

    backpressure_latencies = []
    for resp in variants:
        acc = await env.step(ri=resp, ro_ready=0)
        assert acc.ri_fire and not acc.ro_fire
        for _ in range(2):
            wait = await env.step(ro_ready=0)
            env.check_pre_state(wait, mid)
            env.check_post_state(wait, mid)
            env.check_fires(wait, mid)
            env.check_ro_held(mid, wait, resp)
            assert wait.pre.ro_valid == 1 and wait.pre.ri_ready == 0
            assert wait.pre.ri_ready == 1 - wait.pre.ro_valid
            assert not any(wait.qi_fire_map().values())
        deliver = await env.step(ro_ready=1)
        env.check_pre_state(deliver, mid)
        env.check_post_state(deliver, mid)
        env.check_fires(deliver, mid)
        assert deliver.ro_fire and not deliver.ri_fire
        env.compare_ro_delivery(mid, deliver, resp)
        backpressure_latencies.append(deliver.index - acc.index)
    assert backpressure_latencies == [3] * len(variants)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 2 * len(variants)
    assert report.delivered_responses == 2 * len(variants)
    assert report.cancelled_responses == 0
    assert report.accepted_requests == 0 and report.delivered_requests == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-RESP-INDEP")
@pytest.mark.asyncio
async def test_s_resp_indep(uca_ptwrepeater_env):
    """A response is accepted and delivered with no request activity or pairing."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-RESP-INDEP"
    resp = make_response(401)

    accept = await env.step(ri=resp, ro_ready=1, qo_ready=0)
    env.check_pre_state(accept, mid)
    env.check_post_state(accept, mid)
    env.check_fires(accept, mid)
    assert accept.ri_fire and not accept.ro_fire
    assert accept.pre.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    assert accept.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    deliver = await env.step(ro_ready=1, qo_ready=0)
    env.check_pre_state(deliver, mid)
    env.check_post_state(deliver, mid)
    env.check_fires(deliver, mid)
    assert deliver.ro_fire and not deliver.qo_fire
    assert deliver.pre.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 0,
        "ro_valid": 1,
    }
    env.compare_ro_delivery(mid, deliver, resp)
    assert deliver.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    assert not env.accepted_requests and not env.delivered_requests

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.cancelled_responses == 0
    assert report.accepted_requests == 0 and report.delivered_requests == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-RESP-SEQUENCE")
@pytest.mark.asyncio
async def test_s_resp_sequence(uca_ptwrepeater_env):
    """Multiple distinct responses deliver once each in RI acceptance order."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-RESP-ORDER"
    responses = [
        make_response(501),
        make_response(502, faults={"s1_pf": 1}),
        make_response(503, faults={"s2_gpf": 1}),
        make_response(504, faults={"s1_af": 1}),
        make_response(
            505, faults={"s1_pf": 1, "s1_af": 1, "s2_gpf": 1, "s2_gaf": 1}
        ),
    ]
    waits = (0, 1, 3, 0, 2)
    for resp, wait_cycles in zip(responses, waits):
        acc = await env.step(ri=resp, ro_ready=0)
        assert acc.ri_fire and not acc.ro_fire
        for _ in range(wait_cycles):
            wait = await env.step(ro_ready=0)
            env.check_pre_state(wait, mid)
            env.check_post_state(wait, mid)
            env.check_fires(wait, mid)
            env.check_ro_held(mid, wait, resp)
            assert wait.pre.ro_valid == 1 and wait.pre.ri_ready == 0
            assert not any(wait.qi_fire_map().values())
        deliver = await env.step(ro_ready=1)
        env.check_pre_state(deliver, mid)
        env.check_post_state(deliver, mid)
        env.check_fires(deliver, mid)
        assert deliver.ro_fire and not deliver.ri_fire
        env.compare_ro_delivery(mid, deliver, resp)
        assert env.delivered_responses[-1][1].response == resp
        assert deliver.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
    assert len(env.delivered_responses) == len(responses)
    report = await env.finish("", observe_cycles=3)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == len(responses)
    assert report.delivered_responses == len(responses)
    assert report.cancelled_responses == 0
    assert report.accepted_requests == 0 and report.delivered_requests == 0
    assert report.width_gaps == {}
