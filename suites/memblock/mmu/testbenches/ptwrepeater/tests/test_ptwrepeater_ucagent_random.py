"""Constrained-random real-DUT checks for PTWRepeaterNB.

Each node draws legal payloads, backpressure lengths and event orderings from
the task seed, checks every edge against the independent slot/clear model, and
compares full payloads at real output handshakes.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.coverage import classify_response_fault
from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import RESPONSE_FIELDS, Request, Response


def _random_request(rng: Random, mode: int) -> Request:
    return Request(vpn=rng.getrandbits(38), s2xlate=mode)


def _random_response(rng: Random, fault_mode: str) -> Response:
    values = {name: rng.getrandbits(width) for name, width in RESPONSE_FIELDS}
    ppn_order = list(range(8))
    rng.shuffle(ppn_order)
    for index, value in enumerate(ppn_order):
        values[f"s1_ppn_low_{index}"] = value
    valid_order = list(range(8))
    rng.shuffle(valid_order)
    for index, value in enumerate(valid_order):
        values[f"s1_valididx_{index}"] = value & 1
    pte_order = list(range(8))
    rng.shuffle(pte_order)
    for index, value in enumerate(pte_order):
        values[f"s1_pteidx_{index}"] = value & 1
    fault_names = ("s1_pf", "s1_af", "s2_gpf", "s2_gaf")
    for name in fault_names:
        values[name] = 0
    if fault_mode in fault_names:
        values[fault_mode] = 1
    elif fault_mode == "multi":
        chosen = rng.sample(fault_names, rng.randint(2, 4))
        for name in chosen:
            values[name] = 1
    return Response.from_mapping(values)


@pytest.mark.random
@pytest.mark.scenario("S-REQ-SEQUENCE")
@pytest.mark.scenario("S-REQ-MODES")
@pytest.mark.scenario("S-REQ-BACKPRESSURE")
@pytest.mark.asyncio
async def test_random_request_stream(uca_ptwrepeater_env, request):
    env = uca_ptwrepeater_env
    seed = request.config.getoption("toffee_ut_seed")
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    rng = Random(seed)
    await env.reset()
    count = 12
    modes = [0, 1, 2, 3] + [rng.randrange(4) for _ in range(count - 4)]
    rng.shuffle(modes)
    requests = [_random_request(rng, mode) for mode in modes]
    waits = [0, 1, rng.randint(2, 5)] + [
        rng.choice((0, 1, 2, 3, 4, 5)) for _ in range(count - 3)
    ]
    rng.shuffle(waits)
    print(
        f"seed={seed} modes={modes} waits={waits} "
        f"vpn={[hex(req.vpn) for req in requests]}"
    )
    order_mid = "M-REQ-ORDER"
    bp_mid = "M-REQ-BACKPRESSURE"
    modes_mid = "M-REQ-MODES"
    seen_modes = set()
    for index, (req, wait) in enumerate(zip(requests, waits)):
        nxt = requests[index + 1] if index + 1 < len(requests) else None
        acc = await env.step(qi=req, qo_ready=0)
        env.check_pre_state(acc, order_mid)
        env.check_post_state(acc, order_mid)
        env.check_fires(acc, order_mid)
        assert acc.qi_fire and not acc.qo_fire
        for streak in range(1, wait + 1):
            edge = await env.step(qi=nxt, qo_ready=0)
            env.check_pre_state(edge, bp_mid)
            env.check_post_state(edge, bp_mid)
            env.check_fires(edge, bp_mid)
            env.check_qo_held(bp_mid, edge, req)
            assert edge.pre.state() == {
                "qi_ready": 0,
                "qo_valid": 1,
                "ri_ready": 1,
                "ro_valid": 0,
            }
            assert not any(edge.qi_fire_map().values())
            env.record_wait_edge(edge, request_streak=streak)
            if nxt is not None:
                env.record_stability_edge(edge, direction="request", streak=streak)
        release = await env.step(qi=nxt, qo_ready=1)
        env.check_pre_state(release, order_mid)
        env.check_post_state(release, order_mid)
        env.check_fires(release, order_mid)
        if wait >= 1:
            env.check_qo_held(bp_mid, release, req)
            env.compare_qo_delivery(bp_mid, release, req)
            env.record_wait_edge(
                release, request_streak=wait + 1, release_direction="request"
            )
        else:
            env.compare_qo_delivery(order_mid, release, req)
        assert release.qo_fire and not release.qi_fire
        assert release.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
        if req.s2xlate not in seen_modes:
            env.check_request_sample(modes_mid, req, release.request_sample())
            seen_modes.add(req.s2xlate)
    assert seen_modes == {0, 1, 2, 3}
    report = await env.finish("", observe_cycles=3)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == count and report.delivered_requests == count
    assert report.cancelled_requests == 0 and report.width_gaps == {}


@pytest.mark.random
@pytest.mark.scenario("S-RESP-SEQUENCE")
@pytest.mark.scenario("S-RESP-FIELDS")
@pytest.mark.scenario("S-RESP-FAULTS")
@pytest.mark.scenario("S-RESP-BACKPRESSURE")
@pytest.mark.asyncio
async def test_random_response_stream(uca_ptwrepeater_env, request):
    env = uca_ptwrepeater_env
    seed = request.config.getoption("toffee_ut_seed")
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    rng = Random(seed)
    await env.reset()
    base_modes = ["none", "s1_pf", "s1_af", "s2_gpf", "s2_gaf", "multi"]
    extra = ["none", "s1_pf", "s1_af", "s2_gpf", "s2_gaf", "multi"]
    fault_modes = base_modes + [rng.choice(extra) for _ in range(4)]
    rng.shuffle(fault_modes)
    responses = [_random_response(rng, mode) for mode in fault_modes]
    waits = [0, 1, rng.randint(2, 5)] + [
        rng.choice((0, 1, 2, 3, 4, 5)) for _ in range(len(responses) - 3)
    ]
    rng.shuffle(waits)
    print(
        f"seed={seed} fault_modes={fault_modes} waits={waits} "
        f"addrs={[hex(resp.as_mapping()['s1_entry_tag']) for resp in responses]}"
    )
    order_mid = "M-RESP-ORDER"
    bp_mid = "M-RESP-BACKPRESSURE"
    fields_mid = "M-RESP-FIELDS"
    faults_mid = "M-RESP-FAULTS"
    seen_faults = set()
    for index, (resp, wait) in enumerate(zip(responses, waits)):
        nxt = responses[index + 1] if index + 1 < len(responses) else None
        acc = await env.step(ri=resp, ro_ready=0)
        env.check_pre_state(acc, order_mid)
        env.check_post_state(acc, order_mid)
        env.check_fires(acc, order_mid)
        assert acc.ri_fire and not acc.ro_fire
        for streak in range(1, wait + 1):
            edge = await env.step(ri=nxt, ro_ready=0)
            env.check_pre_state(edge, bp_mid)
            env.check_post_state(edge, bp_mid)
            env.check_fires(edge, bp_mid)
            env.check_ro_held(bp_mid, edge, resp)
            assert edge.pre.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 0,
                "ro_valid": 1,
            }
            assert not any(edge.qi_fire_map().values())
            env.record_wait_edge(edge, response_streak=streak)
            if nxt is not None:
                env.record_stability_edge(edge, direction="response", streak=streak)
        release = await env.step(ri=nxt, ro_ready=1)
        env.check_pre_state(release, order_mid)
        env.check_post_state(release, order_mid)
        env.check_fires(release, order_mid)
        if wait >= 1:
            env.check_ro_held(bp_mid, release, resp)
            env.compare_ro_delivery(bp_mid, release, resp)
            env.record_wait_edge(
                release, response_streak=wait + 1, release_direction="response"
            )
        else:
            env.compare_ro_delivery(order_mid, release, resp)
        assert release.ro_fire and not release.ri_fire
        assert release.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
        sample = release.response_sample()
        env.check_response_sample(fields_mid, resp, sample)
        fault = classify_response_fault(*resp.fault_flags())
        if fault not in seen_faults:
            env.check_response_sample(faults_mid, resp, sample)
            seen_faults.add(fault)
    assert seen_faults == {"no_fault", "s1_pf", "s1_af", "s2_gpf", "s2_gaf", "multi_fault"}
    report = await env.finish("", observe_cycles=3)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_responses == len(responses)
    assert report.delivered_responses == len(responses)
    assert report.cancelled_responses == 0 and report.width_gaps == {}


@pytest.mark.random
@pytest.mark.scenario("S-CAP-BOTH-FULL")
@pytest.mark.scenario("S-CAP-INDEP-SAMEEDGE")
@pytest.mark.scenario("S-CAP-FULL-REQ")
@pytest.mark.scenario("S-CAP-FULL-RESP")
@pytest.mark.scenario("S-CAP-RELEASE-REQ")
@pytest.mark.scenario("S-CAP-RELEASE-RESP")
@pytest.mark.asyncio
async def test_random_dual_slot_capacity(uca_ptwrepeater_env, request):
    env = uca_ptwrepeater_env
    seed = request.config.getoption("toffee_ut_seed")
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    rng = Random(seed)
    await env.reset()
    orders = ["qfirst", "rfirst", "simul"]
    rng.shuffle(orders)
    orders = orders + [rng.choice(("qfirst", "rfirst", "simul")) for _ in range(2)]
    waits = [1, rng.randint(2, 4)] + [rng.randint(1, 4) for _ in range(3)]
    rounds = list(zip(orders, waits))
    rng.shuffle(rounds)
    print(f"seed={seed} rounds={rounds}")
    indep_mid = "M-CAP-INDEP-SAMEEDGE"
    for order, hold in rounds:
        ar = _random_request(rng, rng.randrange(4))
        br = _random_request(rng, rng.randrange(4))
        a_s = _random_response(rng, "none")
        b_s = _random_response(rng, "s1_pf")
        fill = await env.step(qi=ar, ri=a_s, qo_ready=0, ro_ready=0)
        env.check_pre_state(fill, indep_mid)
        env.check_post_state(fill, indep_mid)
        env.check_fires(fill, indep_mid)
        assert fill.qi_fire and fill.ri_fire
        for streak in range(1, hold + 1):
            edge = await env.step(qi=br, ri=b_s, qo_ready=0, ro_ready=0)
            q_mid = "M-CAP-REQ-WAIT1" if streak == 1 else "M-CAP-REQ-WAITM"
            r_mid = "M-CAP-RESP-WAIT1" if streak == 1 else "M-CAP-RESP-WAITM"
            env.check_pre_state(edge, q_mid)
            env.check_post_state(edge, q_mid)
            env.check_fires(edge, q_mid)
            env.check_qo_held(q_mid, edge, ar)
            env.check_ro_held(r_mid, edge, a_s)
            assert edge.pre.state() == {
                "qi_ready": 0,
                "qo_valid": 1,
                "ri_ready": 0,
                "ro_valid": 1,
            }
            assert not any(edge.qi_fire_map().values())
            env.record_wait_edge(
                edge, request_streak=streak, response_streak=streak
            )
            env.record_stability_edge(edge, direction="request", streak=streak)
            env.record_stability_edge(edge, direction="response", streak=streak)
        if order == "qfirst":
            first = await env.step(qi=br, ri=b_s, qo_ready=1, ro_ready=0)
            env.check_pre_state(first, "M-CAP-REQ-RELEASE")
            env.check_post_state(first, "M-CAP-REQ-RELEASE")
            env.check_fires(first, "M-CAP-REQ-RELEASE")
            env.compare_qo_delivery("M-CAP-REQ-RELEASE", first, ar)
            assert first.qo_fire and not first.ro_fire
            assert not first.qi_fire and not first.ri_fire
            assert first.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 0,
                "ro_valid": 1,
            }
            second = await env.step(qi=br, ri=b_s, qo_ready=0, ro_ready=1)
            env.check_pre_state(second, "M-CAP-BOTH-QFIRST")
            env.check_post_state(second, "M-CAP-BOTH-QFIRST")
            env.check_fires(second, "M-CAP-BOTH-QFIRST")
            env.compare_ro_delivery("M-CAP-BOTH-QFIRST", second, a_s)
            assert second.qi_fire and second.ro_fire
            assert not second.qo_fire and not second.ri_fire
            assert second.post.state() == {
                "qi_ready": 0,
                "qo_valid": 1,
                "ri_ready": 1,
                "ro_valid": 0,
            }
            third = await env.step(qi=None, ri=b_s, qo_ready=1, ro_ready=0)
            env.check_pre_state(third, "M-CAP-BOTH-QFIRST")
            env.check_post_state(third, "M-CAP-BOTH-QFIRST")
            env.check_fires(third, "M-CAP-BOTH-QFIRST")
            env.compare_qo_delivery("M-CAP-BOTH-QFIRST", third, br)
            assert third.qo_fire and third.ri_fire
            assert third.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 0,
                "ro_valid": 1,
            }
            fourth = await env.step(qo_ready=1, ro_ready=1)
            env.check_pre_state(fourth, "M-CAP-BOTH-QFIRST")
            env.check_post_state(fourth, "M-CAP-BOTH-QFIRST")
            env.check_fires(fourth, "M-CAP-BOTH-QFIRST")
            env.compare_ro_delivery("M-CAP-BOTH-QFIRST", fourth, b_s)
            assert fourth.ro_fire and not fourth.qo_fire
            assert fourth.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 1,
                "ro_valid": 0,
            }
        elif order == "rfirst":
            first = await env.step(qi=br, ri=b_s, qo_ready=0, ro_ready=1)
            env.check_pre_state(first, "M-CAP-RESP-RELEASE")
            env.check_post_state(first, "M-CAP-RESP-RELEASE")
            env.check_fires(first, "M-CAP-RESP-RELEASE")
            env.compare_ro_delivery("M-CAP-RESP-RELEASE", first, a_s)
            assert first.ro_fire and not first.qo_fire
            assert not first.qi_fire and not first.ri_fire
            assert first.post.state() == {
                "qi_ready": 0,
                "qo_valid": 1,
                "ri_ready": 1,
                "ro_valid": 0,
            }
            second = await env.step(qi=br, ri=b_s, qo_ready=1, ro_ready=0)
            env.check_pre_state(second, "M-CAP-BOTH-RFIRST")
            env.check_post_state(second, "M-CAP-BOTH-RFIRST")
            env.check_fires(second, "M-CAP-BOTH-RFIRST")
            env.compare_qo_delivery("M-CAP-BOTH-RFIRST", second, ar)
            assert second.qo_fire and second.ri_fire
            assert not second.ro_fire and not second.qi_fire
            assert second.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 0,
                "ro_valid": 1,
            }
            third = await env.step(qi=br, ri=None, qo_ready=0, ro_ready=1)
            env.check_pre_state(third, "M-CAP-BOTH-RFIRST")
            env.check_post_state(third, "M-CAP-BOTH-RFIRST")
            env.check_fires(third, "M-CAP-BOTH-RFIRST")
            env.compare_ro_delivery("M-CAP-BOTH-RFIRST", third, b_s)
            assert third.qi_fire and third.ro_fire
            assert third.post.state() == {
                "qi_ready": 0,
                "qo_valid": 1,
                "ri_ready": 1,
                "ro_valid": 0,
            }
            fourth = await env.step(qo_ready=1, ro_ready=1)
            env.check_pre_state(fourth, "M-CAP-BOTH-RFIRST")
            env.check_post_state(fourth, "M-CAP-BOTH-RFIRST")
            env.check_fires(fourth, "M-CAP-BOTH-RFIRST")
            env.compare_qo_delivery("M-CAP-BOTH-RFIRST", fourth, br)
            assert fourth.qo_fire and not fourth.ro_fire
            assert fourth.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 1,
                "ro_valid": 0,
            }
        else:
            first = await env.step(qi=br, ri=b_s, qo_ready=1, ro_ready=1)
            env.check_pre_state(first, "M-CAP-BOTH-SIMUL")
            env.check_post_state(first, "M-CAP-BOTH-SIMUL")
            env.check_fires(first, "M-CAP-BOTH-SIMUL")
            env.compare_qo_delivery("M-CAP-BOTH-SIMUL", first, ar)
            env.compare_ro_delivery("M-CAP-BOTH-SIMUL", first, a_s)
            assert first.qo_fire and first.ro_fire
            assert not first.qi_fire and not first.ri_fire
            assert first.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 1,
                "ro_valid": 0,
            }
            second = await env.step(qi=br, ri=b_s, qo_ready=0, ro_ready=0)
            env.check_pre_state(second, indep_mid)
            env.check_post_state(second, indep_mid)
            env.check_fires(second, indep_mid)
            assert second.qi_fire and second.ri_fire
            third = await env.step(qo_ready=1, ro_ready=1)
            env.check_pre_state(third, "M-CAP-BOTH-SIMUL")
            env.check_post_state(third, "M-CAP-BOTH-SIMUL")
            env.check_fires(third, "M-CAP-BOTH-SIMUL")
            env.compare_qo_delivery("M-CAP-BOTH-SIMUL", third, br)
            env.compare_ro_delivery("M-CAP-BOTH-SIMUL", third, b_s)
            assert third.qo_fire and third.ro_fire
            assert third.post.state() == {
                "qi_ready": 1,
                "qo_valid": 0,
                "ri_ready": 1,
                "ro_valid": 0,
            }
    report = await env.finish("", observe_cycles=3)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 * len(rounds)
    assert report.delivered_requests == 2 * len(rounds)
    assert report.accepted_responses == 2 * len(rounds)
    assert report.delivered_responses == 2 * len(rounds)
    assert report.cancelled_requests == 0 and report.cancelled_responses == 0
    assert report.width_gaps == {}


@pytest.mark.random
@pytest.mark.scenario("S-CLR-CONSEC")
@pytest.mark.scenario("S-CLR-MULTI-SRC")
@pytest.mark.asyncio
async def test_random_clear_history(uca_ptwrepeater_env, request):
    env = uca_ptwrepeater_env
    seed = request.config.getoption("toffee_ut_seed")
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    rng = Random(seed)
    await env.reset()
    consec_mid = "M-CLR-CONSEC"
    multi_mid = "M-CLR-MULTI"
    rounds = 4
    print(f"seed={seed} rounds={rounds}")
    for _ in range(rounds):
        req = _random_request(rng, rng.randrange(4))
        resp = _random_response(
            rng, rng.choice(("none", "s1_pf", "s1_af", "s2_gpf", "s2_gaf", "multi"))
        )
        fill = await env.step(qi=req, ri=resp, qo_ready=0, ro_ready=0)
        env.check_pre_state(fill, consec_mid)
        env.check_post_state(fill, consec_mid)
        env.check_fires(fill, consec_mid)
        assert fill.qi_fire and fill.ri_fire
        length = rng.randint(2, 4)
        masks = [rng.randrange(1, 1 << 5) for _ in range(length)]
        while masks[0].bit_count() < 2:
            masks[0] = rng.randrange(1, 1 << 5)
        print(
            f"round_seed={seed} length={length} masks={[bin(m) for m in masks]} "
            f"req_vpn={hex(req.vpn)}"
        )
        for step_index in range(2 * length):
            mask = masks[step_index] if step_index < length else 0
            edge = await env.step(inv=mask, qo_ready=0, ro_ready=0)
            env.check_pre_state(edge, consec_mid)
            env.check_post_state(edge, consec_mid)
            env.check_fires(edge, consec_mid)
            clear_expected = 2 <= step_index <= length + 1
            assert edge.prediction.clear_due == clear_expected
            if clear_expected:
                trigger_index = step_index - 2
                if masks[trigger_index].bit_count() >= 2:
                    env.check_pre_state(edge, multi_mid)
                    env.check_post_state(edge, multi_mid)
                    env.check_fires(edge, multi_mid)
                assert edge.post.state() == {
                    "qi_ready": 1,
                    "qo_valid": 0,
                    "ri_ready": 1,
                    "ro_valid": 0,
                }
            elif step_index < 2:
                assert edge.post.state() == {
                    "qi_ready": 0,
                    "qo_valid": 1,
                    "ri_ready": 0,
                    "ro_valid": 1,
                }
        new_req = _random_request(rng, rng.randrange(4))
        new_resp = _random_response(rng, "none")
        acc = await env.step(qi=new_req, ri=new_resp, qo_ready=0, ro_ready=0)
        env.check_pre_state(acc, consec_mid)
        env.check_post_state(acc, consec_mid)
        env.check_fires(acc, consec_mid)
        assert acc.qi_fire and acc.ri_fire
        deliver = await env.step(qo_ready=1, ro_ready=1)
        env.check_pre_state(deliver, consec_mid)
        env.check_post_state(deliver, consec_mid)
        env.check_fires(deliver, consec_mid)
        env.compare_qo_delivery(consec_mid, deliver, new_req)
        env.compare_ro_delivery(consec_mid, deliver, new_resp)
        assert deliver.post.state() == {
            "qi_ready": 1,
            "qo_valid": 0,
            "ri_ready": 1,
            "ro_valid": 0,
        }
    report = await env.finish("", observe_cycles=3)
    assert report.outstanding == {"request": False, "response": False}
    assert report.accepted_requests == 2 * rounds
    assert report.delivered_requests == rounds
    assert report.cancelled_requests == rounds
    assert report.accepted_responses == 2 * rounds
    assert report.delivered_responses == rounds
    assert report.cancelled_responses == rounds
    assert report.width_gaps == {}
