"""Real-DUT blocked-producer stability scenarios (CK-STABLE / R-PROTO-STABLE)."""

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import RESPONSE_FIELDS
from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.scenario_data import make_request, make_response


def _request_input(edge) -> dict:
    qi = edge.inputs["qi"]
    return {"valid": qi["valid"], "vpn": qi["vpn"], "s2xlate": qi["s2xlate"]}


def _response_input(edge) -> dict:
    ri = edge.inputs["ri"]
    return {"valid": ri["valid"], **{name: ri[name] for name, _ in RESPONSE_FIELDS}}


@pytest.mark.scenario("S-STABLE-REQ")
@pytest.mark.asyncio
async def test_s_stable_req(uca_ptwrepeater_env):
    """Blocked request input holds valid and 40-bit payload for one and many edges."""
    env = uca_ptwrepeater_env
    await env.reset()
    a1 = make_request(0x1111111111, 1)
    b1 = make_request(0x2222222222, 2)
    mid1 = "M-STABLE-REQ-1CYC"
    fill = await env.step(qi=a1, qo_ready=0)
    assert fill.qi_fire

    blocked = await env.step(qi=b1, qo_ready=1)
    assert blocked.pre.qi_ready == 0
    env.check(
        mid1,
        expected={"valid": 1, **b1.payload_fields()},
        actual=_request_input(blocked),
    )
    env.check_pre_state(blocked, mid1)
    env.check_post_state(blocked, mid1)
    env.check_fires(blocked, mid1)
    env.check_qo_held(mid1, blocked, a1)
    env.record_stability_edge(blocked, direction="request", streak=1)
    assert blocked.qo_fire and not blocked.qi_fire

    handshake = await env.step(qi=b1, qo_ready=0)
    assert handshake.index == blocked.index + 1
    assert handshake.pre.qi_ready == 1
    env.check(
        mid1,
        expected={"valid": 1, **b1.payload_fields()},
        actual=_request_input(handshake),
    )
    env.check_fires(handshake, mid1)
    assert handshake.qi_fire and not handshake.qo_fire
    deliver = await env.step(qi=None, qo_ready=1)
    assert deliver.qo_fire
    env.compare_qo_delivery(mid1, deliver, b1)

    a2 = make_request(0x3333333333, 3)
    b2 = make_request(0x0FEDCBA987, 0)
    mid2 = "M-STABLE-REQ-MULTI"
    fill2 = await env.step(qi=a2, qo_ready=0)
    assert fill2.qi_fire
    previous = {"valid": 1, **b2.payload_fields()}
    for streak in (1, 2, 3):
        edge = await env.step(qi=b2, qo_ready=0)
        assert edge.pre.qi_ready == 0
        current = _request_input(edge)
        env.check(mid2, expected=previous, actual=current)
        env.check(
            mid2,
            expected={"valid": 1, **b2.payload_fields()},
            actual=current,
        )
        env.check_pre_state(edge, mid2)
        env.check_post_state(edge, mid2)
        env.check_fires(edge, mid2)
        env.check_qo_held(mid2, edge, a2)
        env.record_stability_edge(edge, direction="request", streak=streak)
        assert not edge.qi_fire and not edge.qo_fire
        previous = current

    release = await env.step(qi=b2, qo_ready=1)
    assert release.pre.qi_ready == 0
    env.check(
        mid2,
        expected=previous,
        actual=_request_input(release),
    )
    env.check_pre_state(release, mid2)
    env.check_post_state(release, mid2)
    env.check_fires(release, mid2)
    env.check_qo_held(mid2, release, a2)
    env.compare_qo_delivery(mid2, release, a2)
    env.record_stability_edge(release, direction="request", streak=4)
    assert release.qo_fire and not release.qi_fire

    accept_b2 = await env.step(qi=b2, qo_ready=0)
    assert accept_b2.index == release.index + 1
    env.check(
        mid2,
        expected=previous,
        actual=_request_input(accept_b2),
    )
    assert accept_b2.qi_fire and not accept_b2.qo_fire
    deliver2 = await env.step(qi=None, qo_ready=1)
    assert deliver2.qo_fire
    env.compare_qo_delivery(mid2, deliver2, b2)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 4 and report.delivered_requests == 4
    assert report.cancelled_requests == 0
    assert report.accepted_responses == 0 and report.delivered_responses == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-STABLE-RESP")
@pytest.mark.asyncio
async def test_s_stable_resp(uca_ptwrepeater_env):
    """Blocked response input holds valid and 268-bit payload for one and many edges."""
    env = uca_ptwrepeater_env
    await env.reset()
    a1 = make_response(601)
    b1 = make_response(602)
    mid1 = "M-STABLE-RESP-1CYC"
    fill = await env.step(ri=a1, ro_ready=0)
    assert fill.ri_fire

    blocked = await env.step(ri=b1, ro_ready=1)
    assert blocked.pre.ri_ready == 0
    env.check(
        mid1,
        expected={"valid": 1, **b1.as_mapping()},
        actual=_response_input(blocked),
    )
    env.check_pre_state(blocked, mid1)
    env.check_post_state(blocked, mid1)
    env.check_fires(blocked, mid1)
    env.check_ro_held(mid1, blocked, a1)
    env.record_stability_edge(blocked, direction="response", streak=1)
    assert blocked.ro_fire and not blocked.ri_fire

    handshake = await env.step(ri=b1, ro_ready=0)
    assert handshake.index == blocked.index + 1
    assert handshake.pre.ri_ready == 1
    env.check(
        mid1,
        expected={"valid": 1, **b1.as_mapping()},
        actual=_response_input(handshake),
    )
    env.check_fires(handshake, mid1)
    assert handshake.ri_fire and not handshake.ro_fire
    deliver = await env.step(ri=None, ro_ready=1)
    assert deliver.ro_fire
    env.compare_ro_delivery(mid1, deliver, b1)

    a2 = make_response(603)
    b2 = make_response(604)
    mid2 = "M-STABLE-RESP-MULTI"
    fill2 = await env.step(ri=a2, ro_ready=0)
    assert fill2.ri_fire
    previous = {"valid": 1, **b2.as_mapping()}
    for streak in (1, 2, 3):
        edge = await env.step(ri=b2, ro_ready=0)
        assert edge.pre.ri_ready == 0
        current = _response_input(edge)
        env.check(mid2, expected=previous, actual=current)
        env.check(
            mid2,
            expected={"valid": 1, **b2.as_mapping()},
            actual=current,
        )
        env.check_pre_state(edge, mid2)
        env.check_post_state(edge, mid2)
        env.check_fires(edge, mid2)
        env.check_ro_held(mid2, edge, a2)
        env.record_stability_edge(edge, direction="response", streak=streak)
        assert not edge.ri_fire and not edge.ro_fire
        previous = current

    release = await env.step(ri=b2, ro_ready=1)
    assert release.pre.ri_ready == 0
    env.check(
        mid2,
        expected=previous,
        actual=_response_input(release),
    )
    env.check_pre_state(release, mid2)
    env.check_post_state(release, mid2)
    env.check_fires(release, mid2)
    env.check_ro_held(mid2, release, a2)
    env.compare_ro_delivery(mid2, release, a2)
    env.record_stability_edge(release, direction="response", streak=4)
    assert release.ro_fire and not release.ri_fire

    accept_b2 = await env.step(ri=b2, ro_ready=0)
    assert accept_b2.index == release.index + 1
    env.check(
        mid2,
        expected=previous,
        actual=_response_input(accept_b2),
    )
    assert accept_b2.ri_fire and not accept_b2.ro_fire
    deliver2 = await env.step(ri=None, ro_ready=1)
    assert deliver2.ro_fire
    env.compare_ro_delivery(mid2, deliver2, b2)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 4 and report.delivered_responses == 4
    assert report.cancelled_responses == 0
    assert report.accepted_requests == 0 and report.delivered_requests == 0
    assert report.width_gaps == {}
