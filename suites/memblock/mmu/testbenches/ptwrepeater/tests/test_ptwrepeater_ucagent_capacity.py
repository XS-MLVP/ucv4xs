"""Real-DUT capacity, backpressure and release scenarios (CK-FULL)."""

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.scenario_data import make_request, make_response


@pytest.mark.scenario("S-CAP-FULL-REQ")
@pytest.mark.asyncio
async def test_s_cap_full_req(uca_ptwrepeater_env):
    """Request slot full: single-edge and multi-edge blocked waits hold old item."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CAP-REQ-WAIT1"
    a = make_request(0x12345, 1)
    b = make_request(0x2ABCD, 2)

    await env.step(qi=a, qo_ready=0)
    blocked = await env.step(qi=b, qo_ready=0)
    env.check_pre_state(blocked, mid)
    env.check_post_state(blocked, mid)
    env.check_fires(blocked, mid)
    env.check_qo_held(mid, blocked, a)
    assert blocked.pre.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    assert not blocked.qi_fire and not blocked.qo_fire
    env.record_wait_edge(blocked, request_streak=1)

    release = await env.step(qi=b, qo_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_qo_held(mid, release, a)
    env.compare_qo_delivery(mid, release, a)
    env.record_wait_edge(release, request_streak=2, release_direction="request")
    assert release.qo_fire and not release.qi_fire
    assert release.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    accept_b = await env.step(qi=b, qo_ready=0)
    assert accept_b.index == release.index + 1
    assert accept_b.qi_fire and not accept_b.qo_fire
    assert accept_b.pre.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    deliver_b = await env.step(qi=None, qo_ready=1)
    env.check_fires(deliver_b, mid)
    env.compare_qo_delivery(mid, deliver_b, b)

    mid = "M-CAP-REQ-WAITM"
    a2 = make_request(0x3AAAA, 0)
    b2 = make_request(0x2BBBB, 3)
    await env.step(qi=a2, qo_ready=0)
    for streak in (1, 2, 3):
        blocked = await env.step(qi=b2, qo_ready=0)
        env.check_pre_state(blocked, mid)
        env.check_post_state(blocked, mid)
        env.check_fires(blocked, mid)
        env.check_qo_held(mid, blocked, a2)
        assert blocked.pre.qi_ready == 0 and blocked.pre.qo_valid == 1
        assert not blocked.qi_fire and not blocked.qo_fire
        env.record_wait_edge(blocked, request_streak=streak)

    release = await env.step(qi=b2, qo_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_qo_held(mid, release, a2)
    env.compare_qo_delivery(mid, release, a2)
    env.record_wait_edge(release, request_streak=4, release_direction="request")
    assert release.qo_fire and not release.qi_fire

    accept_b2 = await env.step(qi=b2, qo_ready=0)
    assert accept_b2.index == release.index + 1
    assert accept_b2.qi_fire and not accept_b2.qo_fire
    deliver_b2 = await env.step(qi=None, qo_ready=1)
    env.check_fires(deliver_b2, mid)
    env.compare_qo_delivery(mid, deliver_b2, b2)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 4 and report.delivered_requests == 4
    assert report.cancelled_requests == 0 and report.width_gaps == {}


@pytest.mark.scenario("S-CAP-FULL-RESP")
@pytest.mark.asyncio
async def test_s_cap_full_resp(uca_ptwrepeater_env):
    """Response slot full: single-edge and multi-edge blocked waits hold old item."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CAP-RESP-WAIT1"
    a = make_response(11)
    b = make_response(12)

    await env.step(ri=a, ro_ready=0)
    blocked = await env.step(ri=b, ro_ready=0)
    env.check_pre_state(blocked, mid)
    env.check_post_state(blocked, mid)
    env.check_fires(blocked, mid)
    env.check_ro_held(mid, blocked, a)
    assert blocked.pre.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 0,
        "ro_valid": 1,
    }
    assert not blocked.ri_fire and not blocked.ro_fire
    env.record_wait_edge(blocked, response_streak=1)

    release = await env.step(ri=b, ro_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_ro_held(mid, release, a)
    env.compare_ro_delivery(mid, release, a)
    env.record_wait_edge(release, response_streak=2, release_direction="response")
    assert release.ro_fire and not release.ri_fire
    assert release.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    accept_b = await env.step(ri=b, ro_ready=0)
    assert accept_b.index == release.index + 1
    assert accept_b.ri_fire and not accept_b.ro_fire
    deliver_b = await env.step(ri=None, ro_ready=1)
    env.check_fires(deliver_b, mid)
    env.compare_ro_delivery(mid, deliver_b, b)

    mid = "M-CAP-RESP-WAITM"
    a2 = make_response(13)
    b2 = make_response(14)
    await env.step(ri=a2, ro_ready=0)
    for streak in (1, 2, 3):
        blocked = await env.step(ri=b2, ro_ready=0)
        env.check_pre_state(blocked, mid)
        env.check_post_state(blocked, mid)
        env.check_fires(blocked, mid)
        env.check_ro_held(mid, blocked, a2)
        assert blocked.pre.ri_ready == 0 and blocked.pre.ro_valid == 1
        assert not blocked.ri_fire and not blocked.ro_fire
        env.record_wait_edge(blocked, response_streak=streak)

    release = await env.step(ri=b2, ro_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_ro_held(mid, release, a2)
    env.compare_ro_delivery(mid, release, a2)
    env.record_wait_edge(release, response_streak=4, release_direction="response")
    assert release.ro_fire and not release.ri_fire

    accept_b2 = await env.step(ri=b2, ro_ready=0)
    assert accept_b2.index == release.index + 1
    assert accept_b2.ri_fire and not accept_b2.ro_fire
    deliver_b2 = await env.step(ri=None, ro_ready=1)
    env.check_fires(deliver_b2, mid)
    env.compare_ro_delivery(mid, deliver_b2, b2)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 4 and report.delivered_responses == 4
    assert report.cancelled_responses == 0 and report.width_gaps == {}


@pytest.mark.scenario("S-CAP-RELEASE-REQ")
@pytest.mark.asyncio
async def test_s_cap_release_req(uca_ptwrepeater_env):
    """Request release edge does not refill; B is accepted only on the next edge."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CAP-REQ-RELEASE"
    a = make_request(0x11111, 1)
    b = make_request(0x22222, 2)

    await env.step(qi=a, qo_ready=0)
    release = await env.step(qi=b, qo_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_qo_held(mid, release, a)
    env.compare_qo_delivery(mid, release, a)
    assert release.pre.qi_ready == 0
    assert release.qo_fire and not release.qi_fire
    assert release.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    accept_b = await env.step(qi=b, qo_ready=0)
    env.check_pre_state(accept_b, mid)
    env.check_post_state(accept_b, mid)
    env.check_fires(accept_b, mid)
    assert accept_b.index == release.index + 1
    assert accept_b.pre.qo_valid == 0 and accept_b.pre.qi_ready == 1
    assert accept_b.qi_fire and not accept_b.qo_fire

    deliver_b = await env.step(qi=None, qo_ready=1)
    env.check_fires(deliver_b, mid)
    env.compare_qo_delivery(mid, deliver_b, b)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.delivered_requests == 2
    assert report.cancelled_requests == 0 and report.width_gaps == {}


@pytest.mark.scenario("S-CAP-RELEASE-RESP")
@pytest.mark.asyncio
async def test_s_cap_release_resp(uca_ptwrepeater_env):
    """Response release edge does not refill; B is accepted only on the next edge."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CAP-RESP-RELEASE"
    a = make_response(21)
    b = make_response(22)

    await env.step(ri=a, ro_ready=0)
    release = await env.step(ri=b, ro_ready=1)
    env.check_pre_state(release, mid)
    env.check_post_state(release, mid)
    env.check_fires(release, mid)
    env.check_ro_held(mid, release, a)
    env.compare_ro_delivery(mid, release, a)
    assert release.pre.ri_ready == 0
    assert release.ro_fire and not release.ri_fire
    assert release.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    accept_b = await env.step(ri=b, ro_ready=0)
    env.check_pre_state(accept_b, mid)
    env.check_post_state(accept_b, mid)
    env.check_fires(accept_b, mid)
    assert accept_b.index == release.index + 1
    assert accept_b.pre.ro_valid == 0 and accept_b.pre.ri_ready == 1
    assert accept_b.ri_fire and not accept_b.ro_fire

    deliver_b = await env.step(ri=None, ro_ready=1)
    env.check_fires(deliver_b, mid)
    env.compare_ro_delivery(mid, deliver_b, b)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 2 and report.delivered_responses == 2
    assert report.cancelled_responses == 0 and report.width_gaps == {}


@pytest.mark.scenario("S-CAP-BOTH-FULL")
@pytest.mark.asyncio
async def test_s_cap_both_full(uca_ptwrepeater_env):
    """Both slots full and released in request-first, response-first and simultaneous orders."""
    env = uca_ptwrepeater_env
    await env.reset()

    async def fill_and_block(mid, a_req, a_resp, b_req, b_resp):
        fill = await env.step(qi=a_req, ri=a_resp, qo_ready=0, ro_ready=0)
        assert fill.qi_fire and fill.ri_fire
        assert fill.post.state() == {
            "qi_ready": 0,
            "qo_valid": 1,
            "ri_ready": 0,
            "ro_valid": 1,
        }
        blocked = await env.step(qi=b_req, ri=b_resp, qo_ready=0, ro_ready=0)
        env.check_pre_state(blocked, mid)
        env.check_post_state(blocked, mid)
        env.check_fires(blocked, mid)
        env.check_qo_held(mid, blocked, a_req)
        env.check_ro_held(mid, blocked, a_resp)
        env.record_wait_edge(blocked, request_streak=1, response_streak=1)
        assert blocked.pre.qi_ready == 0 and blocked.pre.ri_ready == 0
        assert not any(blocked.qi_fire_map().values())
        return blocked

    mid = "M-CAP-BOTH-QFIRST"
    a_r, a_s = make_request(0x31111, 0), make_response(31)
    b_r, b_s = make_request(0x32222, 1), make_response(32)
    await fill_and_block(mid, a_r, a_s, b_r, b_s)

    rel_req = await env.step(qi=b_r, ri=b_s, qo_ready=1, ro_ready=0)
    env.check_pre_state(rel_req, mid)
    env.check_post_state(rel_req, mid)
    env.check_fires(rel_req, mid)
    env.check_qo_held(mid, rel_req, a_r)
    env.check_ro_held(mid, rel_req, a_s)
    env.compare_qo_delivery(mid, rel_req, a_r)
    env.record_wait_edge(rel_req, request_streak=2, response_streak=2, release_direction="request")
    assert rel_req.qo_fire and not rel_req.qi_fire and not rel_req.ri_fire and not rel_req.ro_fire
    assert rel_req.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    rec_req = await env.step(qi=b_r, ri=b_s, qo_ready=0, ro_ready=0)
    env.check_pre_state(rec_req, mid)
    env.check_post_state(rec_req, mid)
    env.check_fires(rec_req, mid)
    env.check_ro_held(mid, rec_req, a_s)
    assert rec_req.qi_fire and not rec_req.ri_fire
    assert rec_req.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    rel_resp = await env.step(ri=b_s, qo_ready=0, ro_ready=1)
    env.check_pre_state(rel_resp, mid)
    env.check_post_state(rel_resp, mid)
    env.check_fires(rel_resp, mid)
    env.check_qo_held(mid, rel_resp, b_r)
    env.check_ro_held(mid, rel_resp, a_s)
    env.compare_ro_delivery(mid, rel_resp, a_s)
    env.record_wait_edge(rel_resp, response_streak=4, release_direction="response")
    assert rel_resp.ro_fire and not rel_resp.ri_fire and not rel_resp.qo_fire
    assert rel_resp.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    rec_resp = await env.step(ri=b_s, qo_ready=0, ro_ready=0)
    env.check_pre_state(rec_resp, mid)
    env.check_post_state(rec_resp, mid)
    env.check_fires(rec_resp, mid)
    env.check_qo_held(mid, rec_resp, b_r)
    assert rec_resp.ri_fire and not rec_resp.qi_fire
    assert rec_resp.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    del_req = await env.step(qo_ready=1, ro_ready=0)
    env.check_pre_state(del_req, mid)
    env.check_post_state(del_req, mid)
    env.check_fires(del_req, mid)
    env.check_ro_held(mid, del_req, b_s)
    env.compare_qo_delivery(mid, del_req, b_r)
    del_resp = await env.step(ro_ready=1)
    env.check_pre_state(del_resp, mid)
    env.check_post_state(del_resp, mid)
    env.check_fires(del_resp, mid)
    env.compare_ro_delivery(mid, del_resp, b_s)
    assert env.outstanding() == {"request": False, "response": False}

    mid = "M-CAP-BOTH-RFIRST"
    a_r, a_s = make_request(0x33111, 2), make_response(33)
    b_r, b_s = make_request(0x34222, 3), make_response(34)
    await fill_and_block(mid, a_r, a_s, b_r, b_s)

    rel_resp = await env.step(qi=b_r, ri=b_s, qo_ready=0, ro_ready=1)
    env.check_pre_state(rel_resp, mid)
    env.check_post_state(rel_resp, mid)
    env.check_fires(rel_resp, mid)
    env.check_qo_held(mid, rel_resp, a_r)
    env.check_ro_held(mid, rel_resp, a_s)
    env.compare_ro_delivery(mid, rel_resp, a_s)
    env.record_wait_edge(rel_resp, request_streak=2, response_streak=2, release_direction="response")
    assert rel_resp.ro_fire and not rel_resp.qi_fire and not rel_resp.ri_fire
    assert rel_resp.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    rec_resp = await env.step(qi=b_r, ri=b_s, qo_ready=0, ro_ready=0)
    env.check_pre_state(rec_resp, mid)
    env.check_post_state(rec_resp, mid)
    env.check_fires(rec_resp, mid)
    env.check_qo_held(mid, rec_resp, a_r)
    assert rec_resp.ri_fire and not rec_resp.qi_fire
    assert rec_resp.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    rel_req = await env.step(qi=b_r, qo_ready=1, ro_ready=0)
    env.check_pre_state(rel_req, mid)
    env.check_post_state(rel_req, mid)
    env.check_fires(rel_req, mid)
    env.check_qo_held(mid, rel_req, a_r)
    env.check_ro_held(mid, rel_req, b_s)
    env.compare_qo_delivery(mid, rel_req, a_r)
    env.record_wait_edge(rel_req, request_streak=4, release_direction="request")
    assert rel_req.qo_fire and not rel_req.qi_fire and not rel_req.ro_fire
    assert rel_req.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    rec_req = await env.step(qi=b_r, qo_ready=0, ro_ready=0)
    env.check_pre_state(rec_req, mid)
    env.check_post_state(rec_req, mid)
    env.check_fires(rec_req, mid)
    env.check_ro_held(mid, rec_req, b_s)
    assert rec_req.qi_fire and not rec_req.ri_fire
    assert rec_req.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    del_resp = await env.step(qo_ready=0, ro_ready=1)
    env.check_pre_state(del_resp, mid)
    env.check_post_state(del_resp, mid)
    env.check_fires(del_resp, mid)
    env.check_qo_held(mid, del_resp, b_r)
    env.compare_ro_delivery(mid, del_resp, b_s)
    del_req = await env.step(qo_ready=1)
    env.check_pre_state(del_req, mid)
    env.check_post_state(del_req, mid)
    env.check_fires(del_req, mid)
    env.compare_qo_delivery(mid, del_req, b_r)
    assert env.outstanding() == {"request": False, "response": False}

    mid = "M-CAP-BOTH-SIMUL"
    a_r, a_s = make_request(0x35111, 1), make_response(35)
    b_r, b_s = make_request(0x36222, 2), make_response(36)
    await fill_and_block(mid, a_r, a_s, b_r, b_s)

    rel_both = await env.step(qi=b_r, ri=b_s, qo_ready=1, ro_ready=1)
    env.check_pre_state(rel_both, mid)
    env.check_post_state(rel_both, mid)
    env.check_fires(rel_both, mid)
    env.check_qo_held(mid, rel_both, a_r)
    env.check_ro_held(mid, rel_both, a_s)
    env.compare_qo_delivery(mid, rel_both, a_r)
    env.compare_ro_delivery(mid, rel_both, a_s)
    env.record_wait_edge(rel_both, request_streak=2, response_streak=2, release_direction="both")
    assert rel_both.qo_fire and rel_both.ro_fire
    assert not rel_both.qi_fire and not rel_both.ri_fire
    assert rel_both.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    rec_both = await env.step(qi=b_r, ri=b_s, qo_ready=0, ro_ready=0)
    env.check_pre_state(rec_both, mid)
    env.check_post_state(rec_both, mid)
    env.check_fires(rec_both, mid)
    assert rec_both.qi_fire and rec_both.ri_fire
    assert not rec_both.qo_fire and not rec_both.ro_fire
    assert rec_both.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    del_both = await env.step(qo_ready=1, ro_ready=1)
    env.check_pre_state(del_both, mid)
    env.check_post_state(del_both, mid)
    env.check_fires(del_both, mid)
    env.compare_qo_delivery(mid, del_both, b_r)
    env.compare_ro_delivery(mid, del_both, b_s)
    assert del_both.qo_fire and del_both.ro_fire
    assert del_both.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 6 and report.delivered_requests == 6
    assert report.accepted_responses == 6 and report.delivered_responses == 6
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CAP-INDEP-SAMEEDGE")
@pytest.mark.asyncio
async def test_s_cap_indep_sameedge(uca_ptwrepeater_env):
    """Both directions accept and deliver on the same edges without coupling."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CAP-INDEP-SAMEEDGE"
    req = make_request(0x3A5A5, 2)
    resp = make_response(41)

    accept = await env.step(qi=req, ri=resp, qo_ready=0, ro_ready=0)
    env.check_pre_state(accept, mid)
    env.check_post_state(accept, mid)
    env.check_fires(accept, mid)
    assert accept.pre.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    assert accept.qi_fire and accept.ri_fire
    assert accept.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    deliver = await env.step(qo_ready=1, ro_ready=1)
    env.check_pre_state(deliver, mid)
    env.check_post_state(deliver, mid)
    env.check_fires(deliver, mid)
    assert deliver.pre.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }
    assert deliver.qo_fire and deliver.ro_fire
    env.compare_qo_delivery(mid, deliver, req)
    env.compare_ro_delivery(mid, deliver, resp)
    assert deliver.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CAP-NO-PASSTHROUGH")
@pytest.mark.asyncio
async def test_s_cap_no_passthrough(uca_ptwrepeater_env):
    """No combinational ready path and no same-cycle data pass-through."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid_data = "M-CAP-NO-DATA-PATH"
    mid_ready = "M-CAP-NO-READY-PATH"
    req = make_request(0x3B6B6, 1)
    resp = make_response(51)

    edge, probed = await env.step_probe_sink(
        qi=req,
        ri=resp,
        qo_ready=0,
        ro_ready=0,
        probe_qo_ready=1,
        probe_ro_ready=1,
    )
    env.check(
        mid_data,
        expected={"qo_valid": 0, "ro_valid": 0},
        actual={"qo_valid": edge.pre.qo_valid, "ro_valid": edge.pre.ro_valid},
    )
    env.check(
        mid_data,
        expected={"qo_valid": 0, "ro_valid": 0},
        actual={"qo_valid": probed.qo_valid, "ro_valid": probed.ro_valid},
    )
    env.check(
        mid_ready,
        expected={"qi_ready": 1, "ri_ready": 1},
        actual={"qi_ready": probed.qi_ready, "ri_ready": probed.ri_ready},
    )
    env.check(
        mid_ready,
        expected={"qi_ready": 1, "qo_valid": 0, "ri_ready": 1, "ro_valid": 0},
        actual=probed.state(),
    )
    assert edge.pre.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    assert edge.qi_fire and edge.ri_fire
    assert not edge.qo_fire and not edge.ro_fire
    assert edge.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }
    env.check(
        mid_data,
        expected={"qo_valid": 1, "ro_valid": 1},
        actual={"qo_valid": edge.post.qo_valid, "ro_valid": edge.post.ro_valid},
    )

    full_edge, full_probed = await env.step_probe_sink(
        qo_ready=0,
        ro_ready=0,
        probe_qo_ready=1,
        probe_ro_ready=1,
    )
    env.check(
        mid_ready,
        expected={"qi_ready": 0, "ri_ready": 0, "qo_valid": 1, "ro_valid": 1},
        actual=full_probed.state(),
    )
    env.check(
        mid_ready,
        expected={"qi_ready": 0, "ri_ready": 0, "qo_valid": 1, "ro_valid": 1},
        actual=full_edge.pre.state(),
    )
    env.check_pre_state(full_edge, mid_ready)
    env.check_post_state(full_edge, mid_ready)
    env.check_fires(full_edge, mid_ready)
    env.check_qo_held(mid_ready, full_edge, req)
    env.check_ro_held(mid_ready, full_edge, resp)
    assert not any(full_edge.qi_fire_map().values())

    drain = await env.step(qo_ready=1, ro_ready=1)
    env.check_pre_state(drain, mid_ready)
    env.check_post_state(drain, mid_ready)
    env.check_fires(drain, mid_ready)
    env.compare_qo_delivery(mid_ready, drain, req)
    env.compare_ro_delivery(mid_ready, drain, resp)
    assert drain.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 1,
        "ro_valid": 0,
    }

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CAP-EMPTY")
@pytest.mark.asyncio
async def test_s_cap_empty(uca_ptwrepeater_env):
    """Empty slots stay idle across ready variations and later accept normally."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CAP-EMPTY"
    idle = {"qi_ready": 1, "qo_valid": 0, "ri_ready": 1, "ro_valid": 0}
    for qo_ready, ro_ready in ((0, 0), (1, 0), (0, 1), (1, 1)):
        edge = await env.step(qi=None, ri=None, qo_ready=qo_ready, ro_ready=ro_ready)
        env.check_pre_state(edge, mid)
        env.check_post_state(edge, mid)
        env.check_fires(edge, mid)
        assert edge.pre.state() == idle
        assert edge.post.state() == idle
        assert not any(edge.qi_fire_map().values())

    req = make_request(0x3C7C7, 3)
    resp = make_response(61)
    accept = await env.step(qi=req, ri=resp, qo_ready=0, ro_ready=0)
    env.check_fires(accept, mid)
    assert accept.qi_fire and accept.ri_fire
    deliver = await env.step(qo_ready=1, ro_ready=1)
    env.check_fires(deliver, mid)
    assert deliver.qo_fire and deliver.ro_fire
    env.compare_qo_delivery(mid, deliver, req)
    env.compare_ro_delivery(mid, deliver, resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.width_gaps == {}
