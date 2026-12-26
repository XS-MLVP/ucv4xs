"""Real-DUT delayed invalidation clear and async reset scenarios (CK-DROP)."""

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.scenario_data import make_request, make_response

EMPTY_STATE = {"qi_ready": 1, "qo_valid": 0, "ri_ready": 1, "ro_valid": 0}
FULL_STATE = {"qi_ready": 0, "qo_valid": 1, "ri_ready": 0, "ro_valid": 1}


async def _fill_both(env, req, resp):
    edge = await env.step(qi=req, ri=resp, qo_ready=0, ro_ready=0)
    assert edge.qi_fire and edge.ri_fire
    assert edge.post.state() == FULL_STATE
    return edge


@pytest.mark.scenario("S-CLR-SINGLE-SRC")
@pytest.mark.asyncio
async def test_s_clr_single_src(uca_ptwrepeater_env):
    """Each of the five INV sources individually clears both slots at n+2."""
    env = uca_ptwrepeater_env
    sources = (
        ("sfence", "M-CLR-SRC-SFENCE"),
        ("satp", "M-CLR-SRC-SATP"),
        ("vsatp", "M-CLR-SRC-VSATP"),
        ("hgatp", "M-CLR-SRC-HGATP"),
        ("privvirt", "M-CLR-SRC-PRIVVIRT"),
    )
    for i, (source, mid) in enumerate(sources):
        await env.reset()
        a_req = make_request(0x60000 + i * 0x111, i % 4)
        a_resp = make_response(100 + i)
        await _fill_both(env, a_req, a_resp)

        n = await env.step(inv={source: 1})
        assert n.prediction.clear_due is False
        env.check_pre_state(n, mid)
        env.check_post_state(n, mid)
        env.check_fires(n, mid)
        env.check_qo_held(mid, n, a_req)
        env.check_ro_held(mid, n, a_resp)
        assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE

        n1 = await env.step()
        assert n1.prediction.clear_due is False
        env.check_pre_state(n1, mid)
        env.check_post_state(n1, mid)
        env.check_fires(n1, mid)
        env.check_qo_held(mid, n1, a_req)
        env.check_ro_held(mid, n1, a_resp)
        assert n1.pre.state() == FULL_STATE and n1.post.state() == FULL_STATE

        n2 = await env.step()
        assert n2.prediction.clear_due is True
        env.check_pre_state(n2, mid)
        env.check_post_state(n2, mid)
        env.check_fires(n2, mid)
        env.check_qo_held(mid, n2, a_req)
        env.check_ro_held(mid, n2, a_resp)
        assert n2.pre.state() == FULL_STATE and n2.post.state() == EMPTY_STATE
        env.record_clear_event(
            trigger_source=source, trigger_pattern="isolated", collision="no_collision"
        )

        n3 = await env.step(qo_ready=1, ro_ready=1)
        env.check_pre_state(n3, mid)
        env.check_post_state(n3, mid)
        env.check_fires(n3, mid)
        assert n3.pre.state() == EMPTY_STATE and n3.post.state() == EMPTY_STATE
        assert not any(n3.qi_fire_map().values())

        b_req = make_request(0x70000 + i * 0x111, (i + 1) % 4)
        b_resp = make_response(200 + i)
        b_fill = await env.step(qi=b_req, ri=b_resp, qo_ready=0, ro_ready=0)
        assert b_fill.qi_fire and b_fill.ri_fire
        b_del = await env.step(qo_ready=1, ro_ready=1)
        assert b_del.qo_fire and b_del.ro_fire
        env.compare_qo_delivery(mid, b_del, b_req)
        env.compare_ro_delivery(mid, b_del, b_resp)

        report = await env.finish("", observe_cycles=2)
        assert report.outstanding == {"request": False, "response": False}
        assert report.accepted_requests == 2 and report.cancelled_requests == 1
        assert report.delivered_requests == 1
        assert report.accepted_responses == 2 and report.cancelled_responses == 1
        assert report.delivered_responses == 1
        assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-MULTI-SRC")
@pytest.mark.asyncio
async def test_s_clr_multi_src(uca_ptwrepeater_env):
    """Two-source and five-source same-edge INV produce a single clear at n+2."""
    env = uca_ptwrepeater_env
    mid = "M-CLR-MULTI"

    await env.reset()
    a_req = make_request(0x61001, 0)
    a_resp = make_response(110)
    await _fill_both(env, a_req, a_resp)
    n = await env.step(inv={"sfence": 1, "satp": 1})
    assert n.prediction.clear_due is False
    env.check_pre_state(n, mid)
    env.check_post_state(n, mid)
    env.check_fires(n, mid)
    env.check_qo_held(mid, n, a_req)
    env.check_ro_held(mid, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE
    n1 = await env.step()
    assert n1.prediction.clear_due is False
    env.check_pre_state(n1, mid)
    env.check_post_state(n1, mid)
    env.check_fires(n1, mid)
    assert n1.pre.state() == FULL_STATE and n1.post.state() == FULL_STATE
    n2 = await env.step()
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    env.check_qo_held(mid, n2, a_req)
    env.check_ro_held(mid, n2, a_resp)
    assert n2.pre.state() == FULL_STATE and n2.post.state() == EMPTY_STATE
    env.record_clear_event(
        trigger_source="multi", trigger_pattern="isolated", collision="no_collision"
    )
    n3 = await env.step(qo_ready=1, ro_ready=1)
    assert n3.prediction.clear_due is False
    env.check_pre_state(n3, mid)
    env.check_post_state(n3, mid)
    env.check_fires(n3, mid)
    assert n3.pre.state() == EMPTY_STATE and n3.post.state() == EMPTY_STATE
    assert not any(n3.qi_fire_map().values())
    b_req = make_request(0x61002, 1)
    b_resp = make_response(111)
    b_fill = await env.step(qi=b_req, ri=b_resp, qo_ready=0, ro_ready=0)
    assert b_fill.qi_fire and b_fill.ri_fire
    b_del = await env.step(qo_ready=1, ro_ready=1)
    assert b_del.qo_fire and b_del.ro_fire
    env.compare_qo_delivery(mid, b_del, b_req)
    env.compare_ro_delivery(mid, b_del, b_resp)
    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 1
    assert report.delivered_requests == 1
    assert report.accepted_responses == 2 and report.cancelled_responses == 1
    assert report.delivered_responses == 1

    await env.reset()
    c_req = make_request(0x62001, 2)
    c_resp = make_response(112)
    await _fill_both(env, c_req, c_resp)
    all_sources = {
        "sfence": 1,
        "satp": 1,
        "vsatp": 1,
        "hgatp": 1,
        "privvirt": 1,
    }
    m = await env.step(inv=all_sources)
    assert m.prediction.clear_due is False
    env.check_pre_state(m, mid)
    env.check_post_state(m, mid)
    env.check_fires(m, mid)
    env.check_qo_held(mid, m, c_req)
    env.check_ro_held(mid, m, c_resp)
    assert m.pre.state() == FULL_STATE and m.post.state() == FULL_STATE
    m1 = await env.step(qo_ready=1, ro_ready=1)
    assert m1.prediction.clear_due is False
    env.check_pre_state(m1, mid)
    env.check_post_state(m1, mid)
    env.check_fires(m1, mid)
    assert m1.pre.state() == FULL_STATE and m1.post.state() == EMPTY_STATE
    assert m1.qo_fire and m1.ro_fire
    env.compare_qo_delivery(mid, m1, c_req)
    env.compare_ro_delivery(mid, m1, c_resp)
    m2 = await env.step()
    assert m2.prediction.clear_due is True
    env.check_pre_state(m2, mid)
    env.check_post_state(m2, mid)
    env.check_fires(m2, mid)
    assert m2.pre.state() == EMPTY_STATE and m2.post.state() == EMPTY_STATE
    assert not any(m2.qi_fire_map().values())
    env.record_clear_event(
        trigger_source="multi", trigger_pattern="isolated", collision="no_collision"
    )
    m3 = await env.step()
    assert m3.prediction.clear_due is False
    env.check_pre_state(m3, mid)
    env.check_post_state(m3, mid)
    env.check_fires(m3, mid)
    assert m3.pre.state() == EMPTY_STATE and m3.post.state() == EMPTY_STATE
    d_req = make_request(0x62002, 3)
    d_resp = make_response(113)
    d_fill = await env.step(qi=d_req, ri=d_resp, qo_ready=0, ro_ready=0)
    assert d_fill.qi_fire and d_fill.ri_fire
    d_del = await env.step(qo_ready=1, ro_ready=1)
    assert d_del.qo_fire and d_del.ro_fire
    env.compare_qo_delivery(mid, d_del, d_req)
    env.compare_ro_delivery(mid, d_del, d_resp)
    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 0
    assert report.delivered_requests == 2
    assert report.accepted_responses == 2 and report.cancelled_responses == 0
    assert report.delivered_responses == 2
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-CONSEC")
@pytest.mark.asyncio
async def test_s_clr_consec(uca_ptwrepeater_env):
    """Consecutive high INV edges produce consecutive clears over empty, submit and collision contexts."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CLR-CONSEC"
    a_req = make_request(0x63001, 1)
    a_resp = make_response(120)
    await _fill_both(env, a_req, a_resp)
    b_req = make_request(0x63002, 2)
    c_resp = make_response(121)
    d_req = make_request(0x63003, 3)
    d_resp = make_response(122)

    n = await env.step(inv={"sfence": 1})
    assert n.prediction.clear_due is False
    env.check_pre_state(n, mid)
    env.check_post_state(n, mid)
    env.check_fires(n, mid)
    env.check_qo_held(mid, n, a_req)
    env.check_ro_held(mid, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE

    n1 = await env.step(inv={"sfence": 1})
    assert n1.prediction.clear_due is False
    env.check_pre_state(n1, mid)
    env.check_post_state(n1, mid)
    env.check_fires(n1, mid)
    env.check_qo_held(mid, n1, a_req)
    env.check_ro_held(mid, n1, a_resp)
    assert n1.pre.state() == FULL_STATE and n1.post.state() == FULL_STATE

    n2 = await env.step(inv={"sfence": 1})
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    env.check_qo_held(mid, n2, a_req)
    env.check_ro_held(mid, n2, a_resp)
    assert n2.pre.state() == FULL_STATE and n2.post.state() == EMPTY_STATE
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="consecutive", collision="no_collision"
    )

    n3 = await env.step(qi=b_req)
    assert n3.prediction.clear_due is True
    env.check_pre_state(n3, mid)
    env.check_post_state(n3, mid)
    env.check_fires(n3, mid)
    assert n3.pre.state() == EMPTY_STATE and n3.post.state() == EMPTY_STATE
    assert n3.qi_fire is True
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="empty_submit_req",
    )

    n4 = await env.step(ri=c_resp)
    assert n4.prediction.clear_due is True
    env.check_pre_state(n4, mid)
    env.check_post_state(n4, mid)
    env.check_fires(n4, mid)
    assert n4.pre.state() == EMPTY_STATE and n4.post.state() == EMPTY_STATE
    assert n4.ri_fire is True
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="empty_submit_resp",
    )

    n5 = await env.step(qi=d_req, ri=d_resp)
    assert n5.prediction.clear_due is False
    env.check_pre_state(n5, mid)
    env.check_post_state(n5, mid)
    env.check_fires(n5, mid)
    assert n5.qi_fire and n5.ri_fire
    assert n5.post.state() == FULL_STATE
    n6 = await env.step(qo_ready=1, ro_ready=1)
    assert n6.prediction.clear_due is False
    env.check_pre_state(n6, mid)
    env.check_post_state(n6, mid)
    env.check_fires(n6, mid)
    assert n6.qo_fire and n6.ro_fire
    env.compare_qo_delivery(mid, n6, d_req)
    env.compare_ro_delivery(mid, n6, d_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 3 and report.cancelled_requests == 2
    assert report.delivered_requests == 1
    assert report.accepted_responses == 3 and report.cancelled_responses == 2
    assert report.delivered_responses == 1
    assert report.width_gaps == {}

    await env.reset()
    blocked_a_req = make_request(0x63101, 0)
    blocked_a_resp = make_response(123)
    blocked_b_req = make_request(0x63102, 1)
    blocked_b_resp = make_response(124)
    blocked_c_req = make_request(0x63103, 2)
    blocked_c_resp = make_response(125)

    p = await env.step(inv={"sfence": 1})
    assert p.prediction.clear_due is False
    env.check_pre_state(p, mid)
    env.check_post_state(p, mid)
    env.check_fires(p, mid)
    assert p.pre.state() == EMPTY_STATE and p.post.state() == EMPTY_STATE

    p1 = await env.step(
        inv={"sfence": 1},
        qi=blocked_a_req,
        ri=blocked_a_resp,
        qo_ready=0,
        ro_ready=0,
    )
    assert p1.prediction.clear_due is False
    env.check_pre_state(p1, mid)
    env.check_post_state(p1, mid)
    env.check_fires(p1, mid)
    assert p1.qi_fire and p1.ri_fire
    assert p1.pre.state() == EMPTY_STATE and p1.post.state() == FULL_STATE

    p2 = await env.step(
        inv={"sfence": 1},
        qi=blocked_b_req,
        ri=blocked_b_resp,
        qo_ready=0,
        ro_ready=0,
    )
    assert p2.prediction.clear_due is True
    env.check_pre_state(p2, mid)
    env.check_post_state(p2, mid)
    env.check_fires(p2, mid)
    env.check_qo_held(mid, p2, blocked_a_req)
    env.check_ro_held(mid, p2, blocked_a_resp)
    assert p2.pre.state() == FULL_STATE and p2.post.state() == EMPTY_STATE
    assert not p2.qi_fire and not p2.ri_fire
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="full_blocked_req",
    )
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="full_blocked_resp",
    )

    p3 = await env.step(
        inv=0,
        qi=blocked_b_req,
        ri=blocked_b_resp,
        qo_ready=0,
        ro_ready=0,
    )
    assert p3.prediction.clear_due is True
    env.check_pre_state(p3, mid)
    env.check_post_state(p3, mid)
    env.check_fires(p3, mid)
    assert p3.pre.state() == EMPTY_STATE and p3.post.state() == EMPTY_STATE
    assert p3.qi_fire and p3.ri_fire
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="empty_submit_req",
    )
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="empty_submit_resp",
    )

    p4 = await env.step(inv=0)
    assert p4.prediction.clear_due is True
    env.check_pre_state(p4, mid)
    env.check_post_state(p4, mid)
    env.check_fires(p4, mid)
    assert p4.pre.state() == EMPTY_STATE and p4.post.state() == EMPTY_STATE
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="no_collision",
    )

    p5 = await env.step(
        qi=blocked_c_req, ri=blocked_c_resp, qo_ready=0, ro_ready=0
    )
    assert p5.prediction.clear_due is False
    env.check_pre_state(p5, mid)
    env.check_post_state(p5, mid)
    env.check_fires(p5, mid)
    assert p5.qi_fire and p5.ri_fire
    assert p5.post.state() == FULL_STATE

    p6 = await env.step(qo_ready=1, ro_ready=1)
    assert p6.prediction.clear_due is False
    env.check_pre_state(p6, mid)
    env.check_post_state(p6, mid)
    env.check_fires(p6, mid)
    assert p6.qo_fire and p6.ro_fire
    env.compare_qo_delivery(mid, p6, blocked_c_req)
    env.compare_ro_delivery(mid, p6, blocked_c_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 3 and report.cancelled_requests == 2
    assert report.delivered_requests == 1
    assert report.accepted_responses == 3 and report.cancelled_responses == 2
    assert report.delivered_responses == 1
    assert report.width_gaps == {}

    await env.reset()
    exit_a_req = make_request(0x63201, 1)
    exit_a_resp = make_response(126)
    exit_c_req = make_request(0x63202, 2)
    exit_c_resp = make_response(127)

    q = await env.step(inv={"sfence": 1})
    assert q.prediction.clear_due is False
    env.check_pre_state(q, mid)
    env.check_post_state(q, mid)
    env.check_fires(q, mid)
    assert q.pre.state() == EMPTY_STATE and q.post.state() == EMPTY_STATE

    q1 = await env.step(
        inv={"sfence": 1},
        qi=exit_a_req,
        ri=exit_a_resp,
        qo_ready=0,
        ro_ready=0,
    )
    assert q1.prediction.clear_due is False
    env.check_pre_state(q1, mid)
    env.check_post_state(q1, mid)
    env.check_fires(q1, mid)
    assert q1.qi_fire and q1.ri_fire
    assert q1.post.state() == FULL_STATE

    q2 = await env.step(inv=0, qo_ready=1, ro_ready=1)
    assert q2.prediction.clear_due is True
    env.check_pre_state(q2, mid)
    env.check_post_state(q2, mid)
    env.check_fires(q2, mid)
    assert q2.pre.state() == FULL_STATE and q2.post.state() == EMPTY_STATE
    assert q2.qo_fire and q2.ro_fire
    env.compare_qo_delivery(mid, q2, exit_a_req)
    env.compare_ro_delivery(mid, q2, exit_a_resp)
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="exit_fire_req",
    )
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="exit_fire_resp",
    )

    q3 = await env.step(inv=0)
    assert q3.prediction.clear_due is True
    env.check_pre_state(q3, mid)
    env.check_post_state(q3, mid)
    env.check_fires(q3, mid)
    assert q3.pre.state() == EMPTY_STATE and q3.post.state() == EMPTY_STATE
    assert not any(q3.qi_fire_map().values())
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="consecutive",
        collision="no_collision",
    )

    q4 = await env.step(
        qi=exit_c_req, ri=exit_c_resp, qo_ready=0, ro_ready=0
    )
    assert q4.prediction.clear_due is False
    env.check_pre_state(q4, mid)
    env.check_post_state(q4, mid)
    env.check_fires(q4, mid)
    assert q4.qi_fire and q4.ri_fire
    assert q4.post.state() == FULL_STATE

    q5 = await env.step(qo_ready=1, ro_ready=1)
    assert q5.prediction.clear_due is False
    env.check_pre_state(q5, mid)
    env.check_post_state(q5, mid)
    env.check_fires(q5, mid)
    assert q5.qo_fire and q5.ro_fire
    env.compare_qo_delivery(mid, q5, exit_c_req)
    env.compare_ro_delivery(mid, q5, exit_c_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 0
    assert report.delivered_requests == 2
    assert report.accepted_responses == 2 and report.cancelled_responses == 0
    assert report.delivered_responses == 2
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-WINDOW")
@pytest.mark.asyncio
async def test_s_clr_window(uca_ptwrepeater_env):
    """Items deliver on n+1 inside the delay window; clear at n+2 never re-delivers."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CLR-WINDOW"
    a_req = make_request(0x64001, 1)
    a_resp = make_response(130)
    await _fill_both(env, a_req, a_resp)

    n = await env.step(inv={"sfence": 1})
    assert n.prediction.clear_due is False
    env.check_pre_state(n, mid)
    env.check_post_state(n, mid)
    env.check_fires(n, mid)
    env.check_qo_held(mid, n, a_req)
    env.check_ro_held(mid, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE

    n1 = await env.step(qo_ready=1, ro_ready=1)
    assert n1.prediction.clear_due is False
    env.check_pre_state(n1, mid)
    env.check_post_state(n1, mid)
    env.check_fires(n1, mid)
    assert n1.qo_fire and n1.ro_fire
    env.compare_qo_delivery(mid, n1, a_req)
    env.compare_ro_delivery(mid, n1, a_resp)
    assert n1.post.state() == EMPTY_STATE

    n2 = await env.step(qo_ready=1, ro_ready=1)
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    assert n2.pre.state() == EMPTY_STATE and n2.post.state() == EMPTY_STATE
    assert not any(n2.qi_fire_map().values())
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="isolated", collision="no_collision"
    )

    n3 = await env.step(qo_ready=1, ro_ready=1)
    assert n3.prediction.clear_due is False
    env.check_pre_state(n3, mid)
    env.check_post_state(n3, mid)
    env.check_fires(n3, mid)
    assert not any(n3.qi_fire_map().values())

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.cancelled_requests == 0
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.cancelled_responses == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-ASYNC-RESET")
@pytest.mark.asyncio
async def test_s_clr_async_reset(uca_ptwrepeater_env):
    """Reset asserted at the low phase clears both exits before the rising edge."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CLR-ASYNC-RESET"
    cleared = {"qi_ready": 1, "qo_valid": 0, "ri_ready": 1, "ro_valid": 0}
    a_req = make_request(0x4A111, 1)
    a_resp = make_response(71)
    fill = await env.step(qi=a_req, ri=a_resp, qo_ready=0, ro_ready=0)
    assert fill.qi_fire and fill.ri_fire
    assert fill.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 0,
        "ro_valid": 1,
    }

    rst = await env.step(reset=1, inv=0, qi=None, ri=None, qo_ready=0, ro_ready=0)
    env.check(mid, expected=cleared, actual=rst.pre.state())
    env.check(mid, expected=cleared, actual=rst.post.state())
    env.check_pre_state(rst, mid)
    env.check_post_state(rst, mid)
    env.check_fires(rst, mid)
    assert rst.pre.state() == cleared and rst.post.state() == cleared
    env.record_clear_event(
        trigger_source="none", trigger_pattern="async_reset", collision="no_collision"
    )

    rst2 = await env.step(reset=1, inv=0, qo_ready=1, ro_ready=1)
    env.check(mid, expected=cleared, actual=rst2.pre.state())
    env.check(mid, expected=cleared, actual=rst2.post.state())
    assert rst2.pre.state() == cleared and rst2.post.state() == cleared

    rel = await env.step(reset=0, inv=0, qo_ready=0, ro_ready=0)
    env.check(mid, expected=cleared, actual=rel.pre.state())
    env.check(mid, expected=cleared, actual=rel.post.state())
    assert rel.pre.state() == cleared and rel.post.state() == cleared

    b_req = make_request(0x4B222, 2)
    b_resp = make_response(72)
    fill2 = await env.step(qi=b_req, ri=b_resp, qo_ready=0, ro_ready=0)
    assert fill2.qi_fire and fill2.ri_fire
    deliver = await env.step(qo_ready=1, ro_ready=1)
    assert deliver.qo_fire and deliver.ro_fire
    env.compare_qo_delivery(mid, deliver, b_req)
    env.compare_ro_delivery(mid, deliver, b_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 1
    assert report.delivered_requests == 1
    assert report.accepted_responses == 2 and report.cancelled_responses == 1
    assert report.delivered_responses == 1
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-COLLIDE-EMPTY")
@pytest.mark.asyncio
async def test_s_clr_collide_empty(uca_ptwrepeater_env):
    """Clear edge with an empty-slot entrance handshake suppresses the new item."""
    env = uca_ptwrepeater_env
    await env.reset()
    empty = {"qi_ready": 1, "qo_valid": 0, "ri_ready": 1, "ro_valid": 0}

    mid = "M-CLR-EMPTY-REQ"
    a_req = make_request(0x5A111, 1)
    b_req = make_request(0x5B222, 2)
    n0 = await env.step(inv={"sfence": 1})
    assert n0.prediction.clear_due is False
    n1 = await env.step()
    assert n1.prediction.clear_due is False
    n2 = await env.step(qi=a_req)
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    env.check(mid, expected=empty, actual=n2.pre.state())
    env.check(mid, expected=empty, actual=n2.post.state())
    assert n2.pre.state() == empty and n2.post.state() == empty
    assert n2.qi_fire is True and n2.qo_fire is False
    assert env.accepted_requests[-1] == (n2.index, a_req)
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="isolated", collision="empty_submit_req"
    )

    n3 = await env.step()
    env.check_pre_state(n3, mid)
    env.check_post_state(n3, mid)
    env.check_fires(n3, mid)
    assert n3.pre.state() == empty and n3.post.state() == empty

    n4 = await env.step(qi=b_req)
    assert n4.qi_fire
    assert n4.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    n5 = await env.step(qo_ready=1)
    assert n5.qo_fire
    env.check_fires(n5, mid)
    env.compare_qo_delivery(mid, n5, b_req)

    mid = "M-CLR-EMPTY-RESP"
    a_resp = make_response(81)
    b_resp = make_response(82)
    m0 = await env.step(inv={"satp": 1})
    assert m0.prediction.clear_due is False
    m1 = await env.step()
    assert m1.prediction.clear_due is False
    m2 = await env.step(ri=a_resp)
    assert m2.prediction.clear_due is True
    env.check_pre_state(m2, mid)
    env.check_post_state(m2, mid)
    env.check_fires(m2, mid)
    env.check(mid, expected=empty, actual=m2.pre.state())
    env.check(mid, expected=empty, actual=m2.post.state())
    assert m2.pre.state() == empty and m2.post.state() == empty
    assert m2.ri_fire is True and m2.ro_fire is False
    assert env.accepted_responses[-1] == (m2.index, a_resp)
    env.record_clear_event(
        trigger_source="satp", trigger_pattern="isolated", collision="empty_submit_resp"
    )

    m3 = await env.step()
    env.check_pre_state(m3, mid)
    env.check_post_state(m3, mid)
    env.check_fires(m3, mid)
    assert m3.pre.state() == empty and m3.post.state() == empty

    m4 = await env.step(ri=b_resp)
    assert m4.ri_fire
    m5 = await env.step(ro_ready=1)
    assert m5.ro_fire
    env.check_fires(m5, mid)
    env.compare_ro_delivery(mid, m5, b_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 1
    assert report.delivered_requests == 1
    assert report.accepted_responses == 2 and report.cancelled_responses == 1
    assert report.delivered_responses == 1
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-COLLIDE-FULL")
@pytest.mark.asyncio
async def test_s_clr_collide_full(uca_ptwrepeater_env):
    """Clear at n+2 wins over full-slot blocked input; no same-edge refill."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CLR-FULL-REQ"
    a_req = make_request(0x65001, 0)
    a_resp = make_response(140)
    await _fill_both(env, a_req, a_resp)
    b_req = make_request(0x65002, 1)
    n = await env.step(inv={"sfence": 1}, qi=b_req)
    assert n.prediction.clear_due is False
    env.check_pre_state(n, mid)
    env.check_post_state(n, mid)
    env.check_fires(n, mid)
    env.check_qo_held(mid, n, a_req)
    env.check_ro_held(mid, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE
    assert n.pre.qi_ready == 0 and not n.qi_fire and not n.qo_fire
    env.record_wait_edge(n, request_streak=1)
    n1 = await env.step(qi=b_req)
    assert n1.prediction.clear_due is False
    env.check_pre_state(n1, mid)
    env.check_post_state(n1, mid)
    env.check_fires(n1, mid)
    env.check_qo_held(mid, n1, a_req)
    env.check_ro_held(mid, n1, a_resp)
    assert n1.pre.state() == FULL_STATE and n1.post.state() == FULL_STATE
    assert not n1.qi_fire and not n1.qo_fire
    env.record_wait_edge(n1, request_streak=2)
    n2 = await env.step(qi=b_req)
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    env.check_qo_held(mid, n2, a_req)
    env.check_ro_held(mid, n2, a_resp)
    assert n2.pre.state() == FULL_STATE and n2.post.state() == EMPTY_STATE
    assert n2.pre.qi_ready == 0 and not n2.qi_fire
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="isolated", collision="full_blocked_req"
    )
    n3 = await env.step(qi=b_req)
    assert n3.prediction.clear_due is False
    env.check_pre_state(n3, mid)
    env.check_post_state(n3, mid)
    env.check_fires(n3, mid)
    assert n3.pre.state() == EMPTY_STATE
    assert n3.qi_fire is True
    assert n3.post.state() == {
        "qi_ready": 0,
        "qo_valid": 1,
        "ri_ready": 1,
        "ro_valid": 0,
    }
    n4 = await env.step(qo_ready=1)
    assert n4.qo_fire
    env.check_fires(n4, mid)
    env.compare_qo_delivery(mid, n4, b_req)
    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 1
    assert report.delivered_requests == 1
    assert report.accepted_responses == 1 and report.cancelled_responses == 1
    assert report.delivered_responses == 0

    await env.reset()
    mid = "M-CLR-FULL-RESP"
    a_req = make_request(0x66001, 2)
    a_resp = make_response(141)
    await _fill_both(env, a_req, a_resp)
    b_resp = make_response(142)
    m = await env.step(inv={"satp": 1}, ri=b_resp)
    assert m.prediction.clear_due is False
    env.check_pre_state(m, mid)
    env.check_post_state(m, mid)
    env.check_fires(m, mid)
    env.check_qo_held(mid, m, a_req)
    env.check_ro_held(mid, m, a_resp)
    assert m.pre.state() == FULL_STATE and m.post.state() == FULL_STATE
    assert m.pre.ri_ready == 0 and not m.ri_fire and not m.ro_fire
    env.record_wait_edge(m, response_streak=1)
    m1 = await env.step(ri=b_resp)
    assert m1.prediction.clear_due is False
    env.check_pre_state(m1, mid)
    env.check_post_state(m1, mid)
    env.check_fires(m1, mid)
    env.check_qo_held(mid, m1, a_req)
    env.check_ro_held(mid, m1, a_resp)
    assert m1.pre.state() == FULL_STATE and m1.post.state() == FULL_STATE
    assert not m1.ri_fire and not m1.ro_fire
    env.record_wait_edge(m1, response_streak=2)
    m2 = await env.step(ri=b_resp)
    assert m2.prediction.clear_due is True
    env.check_pre_state(m2, mid)
    env.check_post_state(m2, mid)
    env.check_fires(m2, mid)
    env.check_qo_held(mid, m2, a_req)
    env.check_ro_held(mid, m2, a_resp)
    assert m2.pre.state() == FULL_STATE and m2.post.state() == EMPTY_STATE
    assert m2.pre.ri_ready == 0 and not m2.ri_fire
    env.record_clear_event(
        trigger_source="satp", trigger_pattern="isolated", collision="full_blocked_resp"
    )
    m3 = await env.step(ri=b_resp)
    assert m3.prediction.clear_due is False
    env.check_pre_state(m3, mid)
    env.check_post_state(m3, mid)
    env.check_fires(m3, mid)
    assert m3.pre.state() == EMPTY_STATE
    assert m3.ri_fire is True
    assert m3.post.state() == {
        "qi_ready": 1,
        "qo_valid": 0,
        "ri_ready": 0,
        "ro_valid": 1,
    }
    m4 = await env.step(ro_ready=1)
    assert m4.ro_fire
    env.check_fires(m4, mid)
    env.compare_ro_delivery(mid, m4, b_resp)
    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == 2 and report.cancelled_responses == 1
    assert report.delivered_responses == 1
    assert report.accepted_requests == 1 and report.cancelled_requests == 1
    assert report.delivered_requests == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-COLLIDE-EXIT")
@pytest.mark.asyncio
async def test_s_clr_collide_exit(uca_ptwrepeater_env):
    """Exit handshakes on the clear edge are delivered once and never replayed."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid_req = "M-CLR-EXIT-REQ"
    mid_resp = "M-CLR-EXIT-RESP"
    a_req = make_request(0x67001, 3)
    a_resp = make_response(150)
    await _fill_both(env, a_req, a_resp)

    n = await env.step(inv={"sfence": 1})
    assert n.prediction.clear_due is False
    for mid in (mid_req, mid_resp):
        env.check_pre_state(n, mid)
        env.check_post_state(n, mid)
        env.check_fires(n, mid)
    env.check_qo_held(mid_req, n, a_req)
    env.check_ro_held(mid_resp, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE

    n1 = await env.step()
    assert n1.prediction.clear_due is False
    for mid in (mid_req, mid_resp):
        env.check_pre_state(n1, mid)
        env.check_post_state(n1, mid)
        env.check_fires(n1, mid)
    env.check_qo_held(mid_req, n1, a_req)
    env.check_ro_held(mid_resp, n1, a_resp)
    assert n1.pre.state() == FULL_STATE and n1.post.state() == FULL_STATE

    n2 = await env.step(qo_ready=1, ro_ready=1)
    assert n2.prediction.clear_due is True
    assert n2.pre.state() == FULL_STATE and n2.post.state() == EMPTY_STATE
    assert n2.qo_fire and n2.ro_fire
    for mid in (mid_req, mid_resp):
        env.check_pre_state(n2, mid)
        env.check_post_state(n2, mid)
        env.check_fires(n2, mid)
    env.compare_qo_delivery(mid_req, n2, a_req)
    env.compare_ro_delivery(mid_resp, n2, a_resp)
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="isolated", collision="exit_fire_req"
    )
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="isolated", collision="exit_fire_resp"
    )

    n3 = await env.step(qo_ready=1, ro_ready=1)
    assert n3.prediction.clear_due is False
    for mid in (mid_req, mid_resp):
        env.check_pre_state(n3, mid)
        env.check_post_state(n3, mid)
        env.check_fires(n3, mid)
    assert n3.pre.state() == EMPTY_STATE and n3.post.state() == EMPTY_STATE
    assert not any(n3.qi_fire_map().values())
    assert len(env.delivered_requests) == 1 and len(env.delivered_responses) == 1

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 1 and report.delivered_requests == 1
    assert report.cancelled_requests == 0
    assert report.accepted_responses == 1 and report.delivered_responses == 1
    assert report.cancelled_responses == 0
    assert report.width_gaps == {}



@pytest.mark.scenario("S-CLR-RESIDUAL")
@pytest.mark.asyncio
async def test_s_clr_residual(uca_ptwrepeater_env):
    """Reset does not flush pending INV history; residual clear still fires at n+2."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CLR-RESIDUAL"
    a_req = make_request(0x68001, 0)
    a_resp = make_response(160)
    await _fill_both(env, a_req, a_resp)
    b_req = make_request(0x68002, 1)
    b_resp = make_response(161)
    c_req = make_request(0x68003, 2)
    c_resp = make_response(162)

    n = await env.step(inv={"sfence": 1})
    assert n.prediction.clear_due is False
    env.check_pre_state(n, mid)
    env.check_post_state(n, mid)
    env.check_fires(n, mid)
    env.check_qo_held(mid, n, a_req)
    env.check_ro_held(mid, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE

    n1 = await env.step(reset=1, inv=0)
    assert n1.prediction.reset_now is True
    assert n1.prediction.clear_due is False
    env.check_pre_state(n1, mid)
    env.check_post_state(n1, mid)
    env.check_fires(n1, mid)
    assert n1.pre.state() == EMPTY_STATE and n1.post.state() == EMPTY_STATE

    n2 = await env.step(reset=0, inv=0, qi=b_req, ri=b_resp)
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    assert n2.pre.state() == EMPTY_STATE and n2.post.state() == EMPTY_STATE
    assert n2.qi_fire and n2.ri_fire

    n3 = await env.step()
    assert n3.prediction.clear_due is False
    env.check_pre_state(n3, mid)
    env.check_post_state(n3, mid)
    env.check_fires(n3, mid)
    assert n3.pre.state() == EMPTY_STATE and n3.post.state() == EMPTY_STATE

    n4 = await env.step(qi=c_req, ri=c_resp, qo_ready=0, ro_ready=0)
    assert n4.prediction.clear_due is False
    env.check_pre_state(n4, mid)
    env.check_post_state(n4, mid)
    env.check_fires(n4, mid)
    assert n4.qi_fire and n4.ri_fire
    assert n4.post.state() == FULL_STATE
    n5 = await env.step(qo_ready=1, ro_ready=1)
    assert n5.qo_fire and n5.ro_fire
    env.check_fires(n5, mid)
    env.compare_qo_delivery(mid, n5, c_req)
    env.compare_ro_delivery(mid, n5, c_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 3 and report.cancelled_requests == 2
    assert report.delivered_requests == 1
    assert report.accepted_responses == 3 and report.cancelled_responses == 2
    assert report.delivered_responses == 1
    assert report.width_gaps == {}

    await env.reset()
    m = await env.step(inv={"sfence": 1})
    assert m.prediction.clear_due is False
    m1 = await env.step(reset=1, inv=0)
    assert m1.prediction.reset_now is True and m1.prediction.clear_due is False
    m2 = await env.step(reset=0, inv=0)
    assert m2.prediction.clear_due is True
    env.check_pre_state(m2, mid)
    env.check_post_state(m2, mid)
    env.check_fires(m2, mid)
    assert m2.pre.state() == EMPTY_STATE and m2.post.state() == EMPTY_STATE
    env.record_clear_event(
        trigger_source="sfence",
        trigger_pattern="post_reset_residual",
        collision="no_collision",
    )
    m3 = await env.step()
    assert m3.prediction.clear_due is False
    env.check_pre_state(m3, mid)
    env.check_post_state(m3, mid)
    env.check_fires(m3, mid)
    assert m3.pre.state() == EMPTY_STATE and m3.post.state() == EMPTY_STATE
    report = await env.finish("", observe_cycles=2)
    assert report.accepted_requests == 0 and report.accepted_responses == 0
    assert report.width_gaps == {}


@pytest.mark.scenario("S-CLR-NOREVIVE")
@pytest.mark.asyncio
async def test_s_clr_norevive(uca_ptwrepeater_env):
    """Cancelled old items never revive; new marks are accepted and delivered once."""
    env = uca_ptwrepeater_env
    await env.reset()
    mid = "M-CLR-NOREVIVE"
    a_req = make_request(0x69001, 1)
    a_resp = make_response(170)
    await _fill_both(env, a_req, a_resp)

    n = await env.step(inv={"sfence": 1})
    assert n.prediction.clear_due is False
    env.check_pre_state(n, mid)
    env.check_post_state(n, mid)
    env.check_fires(n, mid)
    env.check_qo_held(mid, n, a_req)
    env.check_ro_held(mid, n, a_resp)
    assert n.pre.state() == FULL_STATE and n.post.state() == FULL_STATE
    n1 = await env.step()
    assert n1.prediction.clear_due is False
    env.check_pre_state(n1, mid)
    env.check_post_state(n1, mid)
    env.check_fires(n1, mid)
    env.check_qo_held(mid, n1, a_req)
    env.check_ro_held(mid, n1, a_resp)
    assert n1.pre.state() == FULL_STATE and n1.post.state() == FULL_STATE
    n2 = await env.step()
    assert n2.prediction.clear_due is True
    env.check_pre_state(n2, mid)
    env.check_post_state(n2, mid)
    env.check_fires(n2, mid)
    env.check_qo_held(mid, n2, a_req)
    env.check_ro_held(mid, n2, a_resp)
    assert n2.pre.state() == FULL_STATE and n2.post.state() == EMPTY_STATE
    env.record_clear_event(
        trigger_source="sfence", trigger_pattern="isolated", collision="no_collision"
    )

    for _ in range(3):
        e = await env.step(qo_ready=1, ro_ready=1)
        assert e.prediction.clear_due is False
        env.check_pre_state(e, mid)
        env.check_post_state(e, mid)
        env.check_fires(e, mid)
        assert e.pre.state() == EMPTY_STATE and e.post.state() == EMPTY_STATE
        assert not any(e.qi_fire_map().values())

    b_req = make_request(0x69002, 2)
    e_acc = await env.step(qi=b_req, qo_ready=0)
    assert e_acc.qi_fire and not e_acc.qo_fire
    e_del = await env.step(qo_ready=1)
    assert e_del.qo_fire
    env.check_fires(e_del, mid)
    env.compare_qo_delivery(mid, e_del, b_req)

    c_resp = make_response(171)
    e_racc = await env.step(ri=c_resp, ro_ready=0)
    assert e_racc.ri_fire and not e_racc.ro_fire
    e_rdel = await env.step(ro_ready=1)
    assert e_rdel.ro_fire
    env.check_fires(e_rdel, mid)
    env.compare_ro_delivery(mid, e_rdel, c_resp)

    report = await env.finish("", observe_cycles=2)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 and report.cancelled_requests == 1
    assert report.delivered_requests == 1
    assert report.accepted_responses == 2 and report.cancelled_responses == 1
    assert report.delivered_responses == 1
    assert report.width_gaps == {}
