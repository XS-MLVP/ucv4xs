"""Pending active scenarios from docs/spec/verification/l2_slice3_pipeline.md.

These are leaf-level diagnostics under the specification's structural
candidates. Each answer is fixed by a planned input history and phase, using
literal words or independent unsigned bit projections. Public outputs confirm
that history and are compared against the answer. Production legality, target
completion, return attribution, and platform recovery remain OPEN.

Use the registered env and model_answer fixtures when implementing these
entries. Build H-empty with a low-phase reset and H0/H1/H-all with a checked
setup edge. Build R0/R1 with one further checked active edge to plant the
specified U0/U1. A/B/C/D and U0/U1/V0/V1 are the specification's fixed vectors.
Use drive for stable low-phase I samples (zero rises), edge for paired E-/E+
samples (one rise), and finish to verify that every planned phase UID settled.
Check the actual inputs, setup history and fields required to hold or clear
along with the listed outputs. The budgets count challenge edges after setup
unless stated otherwise.
"""

import os
import pytest
from dataclasses import replace


@pytest.mark.scenario("S-L2S3-REQ-BROADCAST")
async def test_req_broadcast_across_selection_histories(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check request rise, withdrawal and low request with all asserted.

    For H-empty, H0, H1 and H-all, first sample req=0/all=0 with selection
    held. Raise raw req in I with miss ID 0x46, all=0, RW=00 and B. Both
    sampled requests stay 0 through E1- and become 1 at E1+, including
    unopened lanes. Withdraw raw req in I with ACK0 high: both requests
    and the upstream ACK stay high through E2-, then clear at E2+.
    Sample (0x51, all=1, req=0, RW=00, B) at E3: both all bits assert
    while both requests stay 0. Use the fixed sampled-bit sequence and
    compare both requests and ACK throughout the three edges and adjacent
    I samples per history. The basic API sample only asserts a request.
    """
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import REQ_BROADCAST

    feedback = Feedback.idle()
    histories = (
        ("empty", (), Command.idle(), 0),
        ("lane0", {0}, _cmd(0x50, 0, 1, 2, 1), 0),
        ("lane1", {1}, _cmd(0x51, 0, 1, 2, 2), 0),
        ("all", {0, 1}, _cmd(0x50, 1, 1, 2, 3), 1),
    )
    for index, (name, lanes, setup, all_bit) in enumerate(histories):
        await l2_slice3_pipeline_env.reset(uid=f"req-broadcast-{name}-reset")
        state = _leaf_state()
        if lanes:
            selected = _leaf_state(lanes, setup, setup, 1)
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST, f"req-{index}-setup",
                setup, feedback, state, selected,
            )
            if state["sampled_req"]:
                cleared = _leaf_state(state["lanes"], state["header"],
                                      state["payload"], 0)
                state = await _planned_edge(
                    l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST, f"req-{index}-clear-setup",
                    _cmd(0x46, 0, 0, 0, 1), feedback, state, cleared,
                )

        low = _cmd(0x46, 0, 0, 0, 1)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST,
                             f"req-{index}-initial-low", low, feedback, state)
        rising = _cmd(0x46, 0, 1, 0, 2)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST,
                             f"req-{index}-rise-input", rising, feedback, state)
        requested = _leaf_state(state["lanes"], state["header"],
                                state["payload"], 1)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST, f"req-{index}-rise",
            rising, feedback, state, requested,
        )

        ack_feedback = Feedback(ack0=1, ack1=0, word0=0x15, word1=0x2A)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST,
                             f"req-{index}-withdraw-input", rising,
                             ack_feedback, state)
        withdrawn = _leaf_state(state["lanes"], state["header"],
                                state["payload"], 0)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST, f"req-{index}-withdraw",
            _cmd(0x46, 0, 0, 0, 2), ack_feedback, state, withdrawn,
        )

        full = _cmd(0x51, 1, 0, 0, 2)
        all_state = _leaf_state({0, 1}, full, state["payload"], 0)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, REQ_BROADCAST, f"req-{index}-all-low",
            full, ack_feedback, state, all_state,
        )
        l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-SEL-HIT")
async def test_sel_hit_all_ids_and_both_boundary_transitions(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Exercise each hit ID and both switch directions with all=0, req=1.

    Start from H-empty. Sweep 0x47..0x50, then drive 0x51 -> 0x50
    before completing the lane 1 sweep with 0x52..0x58. Alternate
    RW=10/01 and payload A/B. On all 19 edges compare both lanes'
    array/all/req/RW and both addresses at E-/E+. E- retains the previous
    presentation after the input changes in I. The fixed route table and
    address-width projections determine the E+ answers, including zeros for
    the closed lane's gated fields. The 0x46/0x59 neighbors are checked in
    the empty and held histories below. The basic API sample only uses 0x50.
    """
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import SEL_HIT

    await l2_slice3_pipeline_env.reset(uid="sel-hit-reset")
    state = _leaf_state()
    feedback = Feedback.idle()
    ids = (*range(0x47, 0x51), 0x51, 0x50, *range(0x52, 0x59))
    for index, array in enumerate(ids):
        lane = 0 if array <= 0x50 else 1
        rw = 2 if index % 2 == 0 else 1
        command = _cmd(array, 0, 1, rw, 1 + index % 2)
        next_state = _leaf_state({lane}, command, command, 1)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, SEL_HIT, f"sel-hit-{index:02d}",
            command, feedback, state, next_state,
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-ACK-LIVE")
async def test_ack_live_complete_truth_table_with_withdrawal_and_wait_controls(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Use stable feedback changes without advancing the clock.

    For H-empty/H0/H1/H-all verify req is sampled high, using a missed
    request to establish that state for H-empty. Drive ACK0/ACK1 as
    00,01,11,10,00 across I. Upstream ACK must read 0,1,1,1,0 even
    with no selected lane or only an unselected lane acknowledging.
    Hold ACK at 10, drive (0x51, all=0, req=0, RW=00, B) and verify
    ACK is high through E- then low at E+ with selection held. Repeat
    the five I samples and expect all zeros. At all ten I samples and
    the withdrawal pair compare actual child ACKs, sampled requests,
    the retained selection and the upstream ACK for every history.

    Separately for H0 and H1, verify a qualified selected request and
    hold ACK=00 for three edges. Miss commands (0x46, all=0, req=1,
    RW=00, D) retain A. Matching ID, all=0, req=1 and RW=10 instead
    update B/C/D. Compare both requests,
    selection, qualification, payload and ACK on all three edges in
    each of the four wait arms, with fixed ACK=0. These are leaf
    observation windows. The basic API sample only raises selected ACK0.
    """
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import ACK_LIVE

    ack_vectors = ((0, 0), (0, 1), (1, 1), (1, 0), (0, 0))
    histories = (
        ("empty", (), Command.idle()),
        ("lane0", {0}, _cmd(0x50, 0, 1, 2, 1)),
        ("lane1", {1}, _cmd(0x51, 0, 1, 2, 2)),
        ("all", {0, 1}, _cmd(0x51, 1, 1, 2, 3)),
    )
    for index, (name, lanes, setup) in enumerate(histories):
        await l2_slice3_pipeline_env.reset(uid=f"ack-live-{name}-reset")
        state = _leaf_state()
        feedback = Feedback.idle()
        if lanes:
            selected = _leaf_state(lanes, setup, setup, 1)
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE, f"ack-{index}-setup",
                setup, feedback, state, selected,
            )
        else:
            missed = _cmd(0x46, 0, 1, 0, 4)
            pending = _leaf_state((), Command.idle(), Command.idle(), 1)
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE, f"ack-{index}-miss",
                missed, feedback, state, pending,
            )

        command = _cmd(0x51, 1, 1, 0, 4) if name == "all" else _cmd(0x46, 0, 1, 0, 4)
        for sample, (ack0, ack1) in enumerate(ack_vectors):
            fb = Feedback(ack0=ack0, ack1=ack1, word0=0x15, word1=0x2A)
            await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE,
                                 f"ack-{index}-truth-{sample}", command, fb, state)

        waiting_feedback = Feedback(ack0=1, ack1=0, word0=0x15, word1=0x2A)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE,
                             f"ack-{index}-withdraw-input", command,
                             waiting_feedback, state)
        cleared = _leaf_state(state["lanes"], state["header"],
                              state["payload"], 0)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE, f"ack-{index}-withdraw",
            _cmd(0x51, 0, 0, 0, 4), waiting_feedback, state, cleared,
        )
        for sample, (ack0, ack1) in enumerate(ack_vectors):
            fb = Feedback(ack0=ack0, ack1=ack1, word0=0x15, word1=0x2A)
            await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE,
                                 f"ack-{index}-after-{sample}",
                                 _cmd(0x51, 0, 0, 0, 4), fb, state)
        l2_slice3_pipeline_env.finish()

    # Keep the checked E+ snapshots that form each contiguous wait window.
    for lane, array in enumerate((0x50, 0x51)):
        for mode in ("hold", "update"):
            await l2_slice3_pipeline_env.reset(uid=f"ack-wait-{lane}-{mode}-reset")
            state = _leaf_state()
            fb = Feedback.idle()
            setup = replace(PAYLOAD_A, array=array, all=0, writeen=0)
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE, f"wait-{lane}-{mode}-setup",
                setup, fb, state, _leaf_state({lane}, setup, setup, 1),
            )
            held = replace(PAYLOAD_D, array=0x46, all=0, readen=0, writeen=0)
            history = []
            for index, payload in enumerate((PAYLOAD_B, PAYLOAD_C, PAYLOAD_D)):
                if mode == "update":
                    command = replace(payload, array=array, all=0, writeen=0)
                    next_state = _leaf_state({lane}, command, command, 1)
                else:
                    command = held
                    next_state = state
                state = await _planned_edge(
                    l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, ACK_LIVE, f"wait-{lane}-{mode}-{index}",
                    command, fb, state, next_state, history=history,
                )
                history.append(l2_slice3_pipeline_env.records[-1].evidence)
            l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-PHASE")
async def test_return_phase_old_lane_in_each_direction_and_control_pairs(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Distinguish the old route from the new route on the capture edge.

    Start with R0. With all=0/req=1/RW=10, use IDs 50,50,51,51,51,50
    (hex) with the specified A/B sequence and alternate U and V
    feedback pairs. The six E+ answers are U0, V0, U0, zero-extended
    V1, zero-extended U1, zero-extended V1. Compare both same-lane
    stretches, the two directions of switching and E- read retention.

    For each old ID, rebuild a known selected history for each arm and
    use one challenge edge with the other hit ID and fixed B and U0/U1.
    Pair old single/all with the same challenge. Change only current
    all at req=1, then only current req at all=1. With all=1/req=0,
    pair current RW=10/00 and, separately, child ACK=00/11. With old
    all=1, also pair old req=0/1 and old RW=00/10 against the same
    all=1/req=0/RW=00/ACK=00 challenge. At each E-/E+ compare selection, both
    feedback words, ACK, RW and the full read word, including lane 1's
    high 11 zeros. Each E+ word comes from the fixed old ID and input
    feedback. The basic API sample only captures on established lane 0.
    """
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import RETURN_PHASE

    u0, u1 = (1 << 147) | 0x15, (1 << 136) | 0x2A
    v0, v1 = u0 ^ (1 << 140) ^ 0x60, u1 ^ (1 << 136) ^ 0x55
    feedback_u = Feedback(ack0=0, ack1=0, word0=u0, word1=u1)
    feedback_v = Feedback(ack0=0, ack1=0, word0=v0, word1=v1)

    # Capture a known R0, then check same-route and both route-switch edges.
    await l2_slice3_pipeline_env.reset(uid="return-phase-sequence-reset")
    state = _leaf_state()
    setup = _cmd(0x50, 0, 1, 1, 1)
    selected0 = _leaf_state({0}, setup, setup, 1, 0)
    state = await _planned_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, "phase-r0-first",
                                setup, feedback_u, state, selected0)
    state = await _planned_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, "phase-r0-capture",
                                setup, feedback_u, state, _leaf_state({0}, setup, setup, 1, u0))
    commands = (0x50, 0x50, 0x51, 0x51, 0x51, 0x50)
    words = (feedback_u, feedback_v, feedback_u, feedback_v, feedback_u, feedback_v)
    payloads = (1, 2, 1, 2, 1, 2)
    for index, (array, fb, payload_id) in enumerate(zip(commands, words, payloads)):
        command = _cmd(array, 0, 1, 1, payload_id)
        old_lane = 0 if 0x47 <= state["header"].array <= 0x50 else 1
        next_lane = 0 if array <= 0x50 else 1
        word = (fb.word0, fb.word1)[old_lane]
        next_state = _leaf_state({next_lane}, command, command, 1, word)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, f"phase-sequence-{index}",
            command, fb, state, next_state,
        )
    l2_slice3_pipeline_env.finish()

    # Hold the old route fixed while changing one capture control at a time.
    for old_lane, old_id in enumerate((0x50, 0x51)):
        controls = (
            ("single-to-all", 0, 1, 1, 1, 0),
            ("req-high-to-low", 1, 0, 1, 1, 0),
            ("rw-active-to-zero", 1, 0, 1, 0, 0),
            ("ack-low-to-high", 1, 0, 1, 0, 3),
        )
        for label, old_all, current_all, current_req, current_rw, current_ack in controls:
            await l2_slice3_pipeline_env.reset(uid=f"return-phase-{old_lane}-{label}-reset")
            state = _leaf_state()
            fb = feedback_u
            old_command = _cmd(old_id, old_all, 1, 1, 1)
            old_lanes = {0, 1} if old_all else {old_lane}
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, f"phase-{old_lane}-{label}-setup",
                old_command, fb, state,
                _leaf_state(old_lanes, old_command, old_command, 1, 0),
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, f"phase-{old_lane}-{label}-plant",
                old_command, fb, state,
                _leaf_state(old_lanes, old_command, old_command, 1,
                            (u0, u1)[old_lane]),
            )
            challenge = _cmd(0x51 if old_lane == 0 else 0x50,
                             current_all, current_req, current_rw, 2)
            ack = current_ack & 1
            child_ack = (ack, ack)
            fb_challenge = Feedback(ack0=child_ack[0], ack1=child_ack[1],
                                    word0=u0, word1=u1)
            if current_all or current_req:
                new_lanes = {0, 1} if current_all else {1 - old_lane}
                new_header = challenge
                new_payload = challenge if current_rw else state["payload"]
            else:
                new_lanes, new_header, new_payload = state["lanes"], state["header"], state["payload"]
            next_state = _leaf_state(new_lanes, new_header, new_payload,
                                     current_req, (u0, u1)[old_lane])
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, f"phase-{old_lane}-{label}-challenge",
                challenge, fb_challenge, state, next_state,
            )
            l2_slice3_pipeline_env.finish()

    # The old full-select request and RW bits are independent control pairs.
    for old_lane, old_id in enumerate((0x50, 0x51)):
        for old_req, old_rw in ((0, 0), (0, 1), (1, 0), (1, 1)):
            await l2_slice3_pipeline_env.reset(uid=f"return-phase-old-{old_lane}-{old_req}-{old_rw}-reset")
            state = _leaf_state()
            old_command = _cmd(old_id, 1, old_req, old_rw, 1)
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE,
                f"old-full-{old_lane}-{old_req}-{old_rw}-setup",
                old_command, feedback_u, state,
                _leaf_state({0, 1}, old_command,
                            old_command if old_rw else state["payload"],
                            old_req, 0),
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE,
                f"old-full-{old_lane}-{old_req}-{old_rw}-plant",
                old_command, feedback_u, state,
                _leaf_state({0, 1}, old_command,
                            old_command if old_rw else state["payload"],
                            old_req, (u0, u1)[old_lane]),
            )
            challenge = _cmd(0x59, 1, 0, 0, 2)
            next_state = _leaf_state({0, 1}, challenge, state["payload"], 0,
                                     (u0, u1)[old_lane])
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE,
                f"old-full-{old_lane}-{old_req}-{old_rw}-challenge",
                challenge, feedback_u, state, next_state,
            )
            l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-PHASE")
async def test_native_feedback_and_payload_rails(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Compare wide payload rails and old-route feedback with all asserted."""
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import RETURN_PHASE

    await l2_slice3_pipeline_env.reset(uid="native-rails-reset")
    prior = Command.idle()
    lanes = set()
    word = None
    step = 0
    for array in (0x47, 0x67, 0x51):
        for high in (False, True, False):
            data = (1 << 148) - 1 if high else 0
            narrow = (1 << 137) - 1 if high else 0
            address = (1 << 13) - 1 if high else 0
            command = replace(
                PAYLOAD_A,
                array=array,
                all=1,
                addr=address,
                addr_rd=address,
                be=0xFF if high else 0,
                indata=data,
            )
            feedback = Feedback(ack0=0, ack1=0, word0=data, word1=narrow)
            if prior.array == 0x47:
                returned = data
            elif prior.array == 0x51:
                returned = narrow
            else:
                returned = 0
            await _edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, f"native-rails-{step}",
                command, feedback,
                lanes=lanes,
                header=prior,
                payload=prior,
                sampled_req=prior.req,
                after_lanes={0, 1},
                after_header=command,
                after_payload=command,
                after_req=1,
                before_read=word,
                after_read=returned,
            )
            lanes, prior, word = {0, 1}, command, returned
            step += 1
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-EMPTY")
async def test_return_empty_with_pending_request_and_stored_miss_under_all(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Separate an old empty source from new selection and an old hit.

    In both H-empty arms first use (0x46, all=0, req=1, RW=00, A)
    to establish an empty selection with sampled req=1 and ACK=00.
    Keep nonzero U0/U1. At E1 give either a single hit 0x50 or all=1
    with miss 0x59, each req=1/RW=10/B. The first read from the known
    empty selection is zero with the new route visible at E1+.
    In the all arm follow with a lane 1 hit (0x51, all=0, req=1,
    RW=10, C): the stored miss yields zero again while lane 1 opens.
    From H0, the same E1 single-hit command must return U0.
    Close two and three edges for the empty arms, and one challenge
    edge for H0. E0+ establishes the empty command history and req=1
    on both lanes with ACK=0. At the challenge E-/E+ pairs compare
    selection, both child words and ACKs, both req bits and upstream
    ACK. Compare the full read word when the history sets an answer.
    The basic API sample only covers the first zero from reset.
    """
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import RETURN_EMPTY

    u0, u1 = (1 << 147) | 0x15, (1 << 136) | 0x2A
    feedback = Feedback(ack0=0, ack1=0, word0=u0, word1=u1)

    # Empty history: miss establishes req, then the old empty source returns 0.
    for arm, command in enumerate((_cmd(0x50, 0, 1, 2, 2),
                                   _cmd(0x59, 1, 1, 2, 2))):
        await l2_slice3_pipeline_env.reset(uid=f"return-empty-empty-{arm}-reset")
        state = _leaf_state()
        miss = _cmd(0x46, 0, 1, 0, 1)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_EMPTY, f"empty-{arm}-miss",
            miss, feedback, state, _leaf_state((), Command.idle(), Command.idle(), 1),
        )
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_EMPTY,
                             f"empty-{arm}-feedback", miss, feedback, state)
        selected = ({0} if arm == 0 else {0, 1})
        next_state = _leaf_state(selected, command, command, 1, 0)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_EMPTY, f"empty-{arm}-first-read",
            command, feedback, state, next_state,
        )
        if arm == 1:
            lane1 = _cmd(0x51, 0, 1, 2, 3)
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_EMPTY, "empty-all-stored-miss",
                lane1, feedback, state, _leaf_state({1}, lane1, lane1, 1, 0),
            )
        l2_slice3_pipeline_env.finish()

    # A selected old lane supplies its fixed input word on the same challenge.
    await l2_slice3_pipeline_env.reset(uid="return-empty-hit-reset")
    state = _leaf_state()
    setup = _cmd(0x50, 0, 1, 2, 1)
    state = await _planned_edge(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_EMPTY, "return-empty-hit-setup",
        setup, feedback, state, _leaf_state({0}, setup, setup, 1, 0),
    )
    challenge = _cmd(0x50, 0, 1, 2, 2)
    state = await _planned_edge(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_EMPTY, "return-empty-hit-capture",
        challenge, feedback, state, _leaf_state({0}, challenge, challenge, 1, u0),
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-HOLD")
async def test_return_hold_across_feedback_changes_and_inactive_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Separate live ACK and replacement child words from the read latch.

    From each R0/R1, replace U0/U1 with V0/V1 in I, then raise and drop
    ACK0 in separate I samples. Expect ACK 0,1,0 while the fixed old
    full read word stays unchanged without a rise. Give E1 miss 0x46,
    req=1/RW=10/B, then E2 hit 0x51 with req=0/RW=10/C, both all=0.
    Their E+ words remain the same. E3 gives a matching request for the
    original lane, all=0/RW=10/ACK=00, and captures V0 or zero-extended
    V1. Close the three I samples and three E-/E+ pairs per original
    lane, comparing driven activity conditions, both child feedbacks,
    ACK and the full 148-bit read word. The API sample only changes ACK0
    in I and has no inactive edge or lane 1 history.
    """
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import RETURN_HOLD

    u0, u1 = (1 << 147) | 0x15, (1 << 136) | 0x2A
    v0, v1 = u0 ^ (1 << 140) ^ 0x60, u1 ^ (1 << 136) ^ 0x55
    feedback_u = Feedback(ack0=0, ack1=0, word0=u0, word1=u1)
    feedback_v = Feedback(ack0=0, ack1=0, word0=v0, word1=v1)

    for lane, array in enumerate((0x50, 0x51)):
        await l2_slice3_pipeline_env.reset(uid=f"return-hold-lane-{lane}-reset")
        state = _leaf_state()
        setup = _cmd(array, 0, 1, 1, 1)
        selected = _leaf_state({lane}, setup, setup, 1, 0)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"hold-{lane}-select",
            setup, feedback_u, state, selected,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"hold-{lane}-plant",
            setup, feedback_u, state, _leaf_state({lane}, setup, setup, 1,
                                                   (u0, u1)[lane]),
        )

        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD,
                             f"hold-{lane}-feedback-change",
                             setup, feedback_v, state)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD,
                             f"hold-{lane}-ack-raise",
                             setup, replace(feedback_v, ack0=1), state)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD,
                             f"hold-{lane}-ack-drop", setup, feedback_v, state)

        miss = _cmd(0x46, 0, 1, 1, 2)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"hold-{lane}-miss",
            miss, feedback_v, state,
            _leaf_state({lane}, state["header"], state["payload"], 1,
                        (u0, u1)[lane]),
        )
        idle_req = _cmd(0x51, 0, 0, 1, 3)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"hold-{lane}-inactive",
            idle_req, feedback_v, state,
            _leaf_state({lane}, state["header"], state["payload"], 0,
                        (u0, u1)[lane]),
        )
        refresh = _cmd(array, 0, 1, 1, 4)
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"hold-{lane}-refresh",
            refresh, feedback_v, state,
            _leaf_state({lane}, refresh, refresh, 1, (v0, v1)[lane]),
        )
        l2_slice3_pipeline_env.finish()


from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import (
    OP_SAMPLE, PAY_HOLD, PAY_SAMPLE, PAY_WIDTH_0, PAY_WIDTH_1,
    RESET_CMD, RESET_RETURN, SEL_ALL, SEL_EMPTY, SEL_HOLD,
)
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import live_ack, project_commands, sampled_return
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback


# Fixed A–D vectors in the verification specification. All four payload
# fields differ, including the projections visible on the narrow lane.
PAYLOAD_A = Command(array=0x50, all=1, req=1, readen=1, writeen=1, be=0xA5,
                    addr=0x1555, addr_rd=0x0AAA, indata=(1 << 147) | (1 << 136) | 0x25)
PAYLOAD_B = replace(PAYLOAD_A, be=0x5A, addr=0x1A56, addr_rd=0x03AB, indata=(1 << 137) | 0x4A)
PAYLOAD_C = replace(PAYLOAD_A, be=0x81, addr=0x0401, addr_rd=0x1C02, indata=(1 << 146) | 0x93)
PAYLOAD_D = replace(PAYLOAD_A, be=0x3C, addr=0x1387, addr_rd=0x1123, indata=(1 << 135) | 0xE4)


def _cmd(array=0x50, all=0, req=1, rw=3, payload=0):
    return Command(array=array, all=all, req=req, readen=rw & 1,
                   writeen=(rw >> 1) & 1, be=(payload & 0xFF),
                   addr=(0x1555 ^ payload) & 0x1FFF,
                   addr_rd=(0x0AAA ^ payload) & 0x1FFF,
                   indata=(1 << 147) | (payload + 1))


def _answer(model_answer, source, command, feedback, phase, *, lanes, header,
            payload, sampled_req, read_word=None, reset=0):
    lane0, lane1 = project_commands(
        lanes=tuple(sorted(lanes)), header=header, payload=payload,
        sampled_req=sampled_req,
    )
    return model_answer(
        source, command=command, feedback=feedback, phase=phase, reset=reset,
        lane0=lane0, lane1=lane1, ack=live_ack(sampled_req, feedback),
        read_word=read_word,
    )


async def _edge(env, model_answer, checkpoint, uid, command, feedback, *,
                lanes, header, payload, sampled_req, after_lanes=None,
                after_header=None, after_payload=None, after_req=None,
                before_read=None, after_read=None, reference=None, history=(), reset=0):
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase

    before = _answer(
        model_answer, f"{checkpoint}: checked prior history at E-",
        command, feedback, Phase.BEFORE_EDGE, lanes=lanes, header=header,
        payload=payload, sampled_req=sampled_req, read_word=before_read,
        reset=reset,
    )
    next_lanes = lanes if after_lanes is None else after_lanes
    next_header = header if after_header is None else after_header
    next_payload = payload if after_payload is None else after_payload
    next_req = sampled_req if after_req is None else after_req
    after = _answer(
        model_answer, f"{checkpoint}: fixed input-history projection at E+",
        command, feedback, Phase.AFTER_EDGE, lanes=next_lanes, header=next_header,
        payload=next_payload, sampled_req=next_req, read_word=after_read,
        reset=reset,
    )
    result = await env.edge(
        command=command, feedback=feedback, reset=reset,
        before=before, after=after, uid=uid,
        before_checkpoints=(checkpoint,), after_checkpoints=(checkpoint,),
        reference=reference, history=history,
    )
    return result.after, next_lanes, next_header, next_payload, next_req


async def _run_edges(env, model_answer, checkpoint, vectors, *, start_lanes=(),
                     start_header=None, start_payload=None, start_req=0, history_id="single"):
    header = Command.idle()
    payload = Command.idle()
    lanes = set()
    req = 0
    feedback = Feedback(ack0=0, ack1=0, word0=(1 << 147) | 0x15,
                        word1=(1 << 136) | 0x2A)
    read_word = None
    uid_prefix = f"{checkpoint}-{history_id}"

    if start_header is not None:
        prime = replace(start_header, all=int(len(start_lanes) == 2))
        prime_lanes = set(start_lanes)
        prime_payload = start_payload if start_payload is not None else prime
        prime_req = start_req if start_req else prime.req
        read_word = 0 if prime.readen or prime.writeen else None
        _, lanes, header, payload, req = await _edge(
            env, model_answer, checkpoint, f"{uid_prefix}-prime", prime, feedback,
            lanes=lanes, header=header, payload=payload, sampled_req=req,
            after_lanes=prime_lanes, after_header=prime,
            after_payload=prime_payload, after_req=prime_req,
            before_read=None, after_read=read_word,
        )

    for index, command in enumerate(vectors):
        hit = 0 if 0x47 <= command.array <= 0x50 else (
            1 if 0x51 <= command.array <= 0x58 else None
        )
        active = bool(command.all or (command.req and hit is not None))
        next_lanes = set((0, 1)) if command.all else ({hit} if active else lanes)
        next_header = command if active else header
        next_payload = command if active and (command.readen or command.writeen) else payload
        next_read = None
        _, lanes, header, payload, req = await _edge(
            env, model_answer, checkpoint, f"{uid_prefix}-{index}", command, feedback,
            lanes=lanes, header=header, payload=payload, sampled_req=req,
            after_lanes=next_lanes, after_header=next_header,
            after_payload=next_payload, after_req=command.req,
            before_read=read_word, after_read=next_read,
        )
        read_word = next_read
    env.finish()


def _leaf_state(lanes=(), header=None, payload=None, sampled_req=0, read_word=None):
    return {
        "lanes": set(lanes),
        "header": Command.idle() if header is None else header,
        "payload": Command.idle() if payload is None else payload,
        "sampled_req": sampled_req,
        "read_word": read_word,
    }


async def _planned_drive(env, model_answer, checkpoint, uid, command, feedback, state,
                         *, reset=0):
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase

    expected = _answer(
        model_answer, f"{checkpoint}: stable low-phase output history",
        command, feedback, Phase.BETWEEN_EDGES, lanes=state["lanes"],
        header=state["header"], payload=state["payload"],
        sampled_req=state["sampled_req"], read_word=state["read_word"], reset=reset,
    )
    return await env.drive(
        command=command, feedback=feedback, reset=reset, expected=expected, uid=uid,
        checkpoints=(checkpoint,),
    )


async def _reset_edge(env, model_answer, checkpoint, uid, command, feedback, *,
                      lanes, header, payload, sampled_req, before_read, after_read,
                      reset, reference=None):
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase

    before = _answer(
        model_answer, f"{checkpoint}: reset-history projection at E-",
        command, feedback, Phase.BEFORE_EDGE, lanes=lanes, header=header,
        payload=payload, sampled_req=sampled_req, read_word=before_read, reset=reset,
    )
    after = _answer(
        model_answer, f"{checkpoint}: reset-history projection at E+",
        command, feedback, Phase.AFTER_EDGE, lanes=lanes, header=header,
        payload=payload, sampled_req=sampled_req, read_word=after_read, reset=reset,
    )
    return await env.edge(
        command=command, feedback=feedback, reset=reset, before=before, after=after,
        uid=uid, before_checkpoints=(checkpoint,), after_checkpoints=(checkpoint,),
        reference=reference,
    )


async def _planned_edge(env, model_answer, checkpoint, uid, command, feedback,
                        before_state, after_state, *, reference=None, history=()):
    result, lanes, header, payload, sampled_req = await _edge(
        env, model_answer, checkpoint, uid, command, feedback,
        lanes=before_state["lanes"], header=before_state["header"],
        payload=before_state["payload"], sampled_req=before_state["sampled_req"],
        after_lanes=after_state["lanes"], after_header=after_state["header"],
        after_payload=after_state["payload"], after_req=after_state["sampled_req"],
        before_read=before_state["read_word"], after_read=after_state["read_word"],
        reference=reference, history=history,
    )
    return _leaf_state(lanes, header, payload, sampled_req, after_state["read_word"])


@pytest.mark.scenario("S-L2S3-SEL-ALL")
async def test_sel_all_without_req_hold_and_exit(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Exercise all=1 with both ID classes and both sampled request levels.

    From H0, start with (0x51, all=0, req=0, RW=10, B), which keeps lane 0
    open, then repeat with only all changed to 1. Include that edge in the
    four full-select combinations 0x51/0x59 x req=0/1 using RW=10 or 01
    and A/B. Both lanes show the input ID, all and RW, their respective
    address projections and the sampled req. End with (0x50, all=0,
    req=0, RW=01, D) to hold full select, then change only req to 1 to
    exit to lane 0. Close seven paired edge samples with both lanes'
    array/all/req/RW/addr/addr_rd compared against the fixed history.
    """
    await l2_slice3_pipeline_env.reset(uid="sel-all-reset")
    await _run_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, SEL_ALL, [
        _cmd(0x51, 0, 0, 1, 1), _cmd(0x51, 1, 0, 1, 1),
        _cmd(0x51, 1, 1, 2, 2), _cmd(0x59, 1, 0, 2, 3),
        _cmd(0x59, 1, 1, 1, 4),
        _cmd(0x50, 0, 0, 2, 5), _cmd(0x50, 0, 1, 2, 5),
    ], start_lanes={0}, start_header=_cmd(0x50), start_payload=_cmd(0x50))


@pytest.mark.scenario("S-L2S3-SEL-EMPTY")
async def test_sel_empty_rejects_misses_after_reset(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Observe broadcast req without opening either lane for a missed ID.

    Rebuild H-empty separately for 0x46, 0x59, 0x00 and 0x7F. Drive each
    with all=0, req=1, RW=11, payload B and ACK=00, using the same command
    as the held-selection controls. Require E- reset-established zeros
    and E+ req=1 on both lanes with all other command fields and upstream
    ACK zero. Finish one E-/E+ pair per ID with both command bundles,
    ACK and the driven nonzero controls and payload compared.
    """
    for index, code in enumerate((0x46, 0x59, 0x00, 0x7F)):
        await l2_slice3_pipeline_env.reset(uid=f"sel-empty-reset-{index}")
        await _run_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, SEL_EMPTY,
                         [_cmd(code, 0, 1, 3, 9)], history_id=f"empty-{index}")


@pytest.mark.scenario("S-L2S3-SEL-HOLD")
async def test_sel_hold_preserves_single_and_all_history(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Use the empty-selection miss vectors against known selected history.

    For H0, H1 and H-all first sample A, req=1 and RW=11 with the same
    ID/all. Apply the four SEL-EMPTY commands in order, then a hit
    (0x47, all=0, req=0, RW=00, C) with request low. Both lanes'
    array/all/RW/addr/addr_rd retain the fixed old presentation. be and
    indata retain each lane's A projection. Both req bits are high at
    the first four E+ samples and low at the fifth. Finish five E-/E+
    pairs per history, including both-open retention from H-all.
    """
    for index, initial in enumerate((0x50, 0x51, 0x51)):
        await l2_slice3_pipeline_env.reset(uid=f"sel-hold-reset-{index}")
        lanes = {0} if initial == 0x50 else ({0, 1} if index == 2 else {1})
        await _run_edges(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, SEL_HOLD,
            [_cmd(code, 0, req, 3, 8) for code, req in
             ((0x46, 1), (0x59, 1), (0x00, 1), (0x7F, 1), (0x47, 0))],
            start_lanes=lanes, start_header=_cmd(initial),
            start_payload=_cmd(initial), start_req=1, history_id=f"hold-{index}",
        )


@pytest.mark.scenario("S-L2S3-OP-SAMPLE")
async def test_op_sample_all_rw_pairs_and_inactive_control(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Distinguish the two sampled qualification bits and active RW=00.

    After H-all, drive lane 0/RW=10/A, then lane 1/RW=00/B, then
    lane 1/RW=01/C (all=0, req=1 for each). Follow with ID 0x51,
    all=1, req=0, RW=11, D, then ID 0x51, all=0, req=0, RW=00, B.
    In I/E- qualification is still the previous sampled pair. E2+
    opens lane 1 with RW=00 and both addresses still from A, while
    the closed lane's gated fields clear. E3+ presents RW=01. E4+
    presents RW=11 on both lanes despite req=0, and E5+ retains it.
    Check both lanes' ID/all/req/RW and address fields at the five
    edge pairs, using the written RW sequence and fixed A-D inputs.
    """
    await l2_slice3_pipeline_env.reset(uid="op-sample-reset")
    await _run_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, OP_SAMPLE, [
        _cmd(0x50, 0, 1, 2, 1), _cmd(0x51, 0, 1, 0, 2),
        _cmd(0x51, 0, 1, 1, 3), _cmd(0x51, 1, 0, 3, 4),
        _cmd(0x51, 0, 0, 0, 5),
    ], start_lanes={0, 1}, start_header=_cmd(0x51, 1, 1), start_payload=_cmd(0x51, 1, 1))


@pytest.mark.scenario("S-L2S3-PAY-SAMPLE")
async def test_pay_sample_updates_all_fields_under_either_qualifier(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Show that either qualifier updates one whole payload on an active edge.

    From H-empty use the fixed sequence (ID, all, req, RW, payload):
    (50,1,1,10,A), (51,1,1,01,B), (51,1,0,11,C), (50,1,0,10,D),
    (51,1,0,01,A), (50,0,1,01,B), with IDs in hex and ACKs at 00.
    Compare be, both addresses and the complete write word in each lane
    against projections of the previous sample at E- and this sample at
    E+. Read-only must also update write fields and write-only must
    update addr_rd. At the final E+, lane 1's addresses are zero but its
    be/indata come from B. Close all six E-/E+ pairs with qualification,
    request and ACK checks and verify the prescribed field changes.
    """
    await l2_slice3_pipeline_env.reset(uid="pay-sample-reset")
    await _run_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_SAMPLE, [
        replace(PAYLOAD_A, writeen=0),
        replace(PAYLOAD_B, array=0x51, readen=0),
        replace(PAYLOAD_C, array=0x51, req=0),
        replace(PAYLOAD_D, req=0, writeen=0),
        replace(PAYLOAD_A, array=0x51, req=0, readen=0),
        replace(PAYLOAD_B, all=0, readen=0),
    ])


@pytest.mark.scenario("S-L2S3-PAY-HOLD")
async def test_pay_hold_on_rw_zero_and_inactive_edges_in_both_directions(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Use the same changed payload for a switch, a hold and an update.

    Start at H0 with A and target 0x51, then independently start at H1
    with A and target 0x50. With all=0 and B fixed, drive (req,RW) =
    (1,00), (0,11), (1,10). E1+ shows the new selection with RW=00,
    the new lane's addresses from A and the closed lane's addresses
    zero. E2+ keeps that presentation. Both lanes keep their A
    be/indata projections until E3+ presents B. For each direction
    check both lanes' addresses, be/indata, array/all and RW on all
    three E-/E+ pairs. Replay each same history once and compare only
    the established, checked fields at matching phases.
    """
    feedback = Feedback.idle()
    for source_lane, source in enumerate((0x50, 0x51)):
        lane = 1 - source_lane
        target = (0x50, 0x51)[lane]
        setup = replace(PAYLOAD_A, array=source, all=0)
        switch = replace(PAYLOAD_B, array=target, all=0, readen=0, writeen=0)
        inactive = replace(PAYLOAD_B, array=target, all=0, req=0)
        capture = replace(PAYLOAD_B, array=target, all=0, writeen=0)
        replay = []
        for attempt in range(2):
            prefix = f"pay-hold-{lane}-{attempt}"
            await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_HOLD, f"{prefix}-setup",
                setup, feedback, _leaf_state(), _leaf_state({source_lane}, setup, setup, 1),
            )
            baseline = l2_slice3_pipeline_env.records[-1].evidence
            vectors = (
                ("switch", switch, _leaf_state({lane}, switch, setup, 1)),
                ("inactive", inactive, _leaf_state({lane}, switch, setup, 0)),
                ("capture", capture, _leaf_state({lane}, capture, capture, 1)),
            )
            snapshots = []
            for phase, command, expected in vectors:
                state = await _planned_edge(
                    l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_HOLD, f"{prefix}-{phase}",
                    command, feedback, state, expected, reference=baseline,
                )
                snapshots.extend(record.evidence.matched_fields for record in l2_slice3_pipeline_env.records[-2:])
            replay.append(snapshots)
            l2_slice3_pipeline_env.finish()
        assert replay[0] == replay[1], f"lane {lane} payload hold replay differs"


@pytest.mark.scenario("S-L2S3-PAY-WIDTH-0")
async def test_pay_width_0_separate_address_boundaries_and_closed_lane_payload(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check low-ten address bits independently of lane 0's full payload.

    From H-all, with req=1/RW=11 and A's be/indata, sweep write address
    and read address separately through 0x000, 0x3ff, 0x400, 0x1fff,
    0x0155, 0x0555, 0x0955 and 0x1155. Keep the other address 0x02a6.
    Lane 0 expects 0, 0x3ff, 0, 0x3ff and four copies of 0x155.
    Lane 1 sees the full input and both see the fixed other address.
    End each sweep with (0x51, all=0, req=1, RW=00, B), which clears
    lane 0's addresses while its be=0xa5 and full 148-bit A word persist.
    Check old samples at E- and compare both lanes' addresses, be and
    indata at E+ on eight sweep edges and one switch edge per sweep.
    """
    values = (0x000, 0x3FF, 0x400, 0x1FFF, 0x155, 0x555, 0x955, 0x1155)
    for field in ("addr", "addr_rd"):
        await l2_slice3_pipeline_env.reset(uid=f"width0-{field}-reset")
        base = replace(PAYLOAD_A, array=0x51, addr=0x2A6, addr_rd=0x2A6)
        await _run_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_WIDTH_0, [
            *(replace(base, **{field: value}) for value in values),
            replace(PAYLOAD_B, array=0x51, all=0, readen=0, writeen=0),
        ], history_id=field)


@pytest.mark.scenario("S-L2S3-PAY-WIDTH-1")
async def test_pay_width_1_single_bit_deltas_and_closed_lane_payload(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Separate visible and removed bits using one change per vector.

    From H-all, sample A with all=1/req=1/RW=11 as the baseline. Relative
    to A flip bits 10, 11 and 12 of each address separately, each be bit,
    and indata bits 0, 136, 137 and 147. Fixed XOR deltas yield full
    address changes, only be[0] and only indata[0] or [136] on lane 1.
    Compare lane 0 simultaneously for all mask and data flips and its
    unchanged address projections. Finally drive (0x50, all=0, req=1,
    RW=00, B). Lane 1's addresses clear while its last one-bit mask
    and 137-bit word remain. Compare both lanes' addresses, be/indata
    and gating over the baseline, 18 challenge edges and one switch.
    """
    await l2_slice3_pipeline_env.reset(uid="width1-reset")
    base = replace(PAYLOAD_A, array=0x51)
    feedback = Feedback.idle()
    state = await _planned_edge(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_WIDTH_1, "width1-baseline", base, feedback,
        _leaf_state(), _leaf_state({0, 1}, base, base, 1),
    )
    baseline = l2_slice3_pipeline_env.records[-1].evidence
    bit_positions = (
        ("addr", (10, 11, 12)),
        ("addr_rd", (10, 11, 12)),
        ("be", range(8)),
        ("indata", (0, 136, 137, 147)),
    )
    for field, positions in bit_positions:
        for bit in positions:
            command = replace(base, **{field: getattr(base, field) ^ (1 << bit)})
            state = await _planned_edge(
                l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_WIDTH_1, f"width1-{field}-{bit}",
                command, feedback, state, _leaf_state({0, 1}, command, command, 1),
                reference=baseline,
            )
    switch = replace(PAYLOAD_B, all=0, readen=0, writeen=0)
    await _planned_edge(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, PAY_WIDTH_1, "width1-close-lane1",
        switch, feedback, state, _leaf_state({0}, switch, state["payload"], 1),
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RESET-CMD")
async def test_reset_cmd_clears_every_field_before_edge_and_recaptures_on_release(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Compare every cleared command field and the first post-release sample."""
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase

    await l2_slice3_pipeline_env.reset(uid="reset-cmd")
    command = _cmd(0x51, 1, 1, 3, 1)
    zero = _leaf_state()
    full = _leaf_state({0, 1}, command, command, 1)
    feedback = Feedback(ack0=1, ack1=0, word0=(1 << 147) | 0x15,
                        word1=(1 << 136) | 0x2A)

    # Plant a nonzero full-route command and a nonzero, independently chosen
    # return word before testing asynchronous reset.
    await _planned_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-prime",
                        command, feedback, zero, full)
    await _reset_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-return-prime",
                      command, feedback, lanes={0, 1}, header=command,
                      payload=command, sampled_req=1, before_read=0,
                      after_read=feedback.word1, reset=0)

    changed = _cmd(0x50, 1, 1, 3, 4)
    await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-low-before",
                         changed, feedback, full)
    await _planned_drive(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-assert",
        changed, feedback, zero, reset=1,
    )
    await _reset_edge(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-held-edge", changed,
        Feedback(ack0=1, ack1=1, word0=feedback.word0, word1=feedback.word1),
        lanes=(), header=Command.idle(), payload=Command.idle(),
        sampled_req=0, before_read=feedback.word1, after_read=0,
        reset=1,
    )
    await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-held-low",
                         changed, feedback, _leaf_state(read_word=0), reset=1)
    released = await _planned_drive(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_CMD, "reset-cmd-release",
        changed, feedback, zero, reset=0,
    )

    before = _answer(
        l2_slice3_pipeline_model_answer, "RESET-CMD empty history before release capture",
        changed, feedback, Phase.BEFORE_EDGE, lanes=(), header=Command.idle(),
        payload=Command.idle(), sampled_req=0, read_word=0,
    )
    after = _answer(
        l2_slice3_pipeline_model_answer, "RESET-CMD first unreset edge recaptures fixed command",
        changed, feedback, Phase.AFTER_EDGE, lanes={0, 1}, header=changed,
        payload=changed, sampled_req=1, read_word=0,
    )
    await l2_slice3_pipeline_env.edge(
        command=changed, feedback=feedback, before=before, after=after,
        uid="reset-cmd-first-edge", before_checkpoints=(RESET_CMD,),
        after_checkpoints=(RESET_CMD,), reference=released,
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RESET-RETURN")
async def test_reset_return_inactive_and_two_active_paths_while_reset_held(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Compare reset hold, release and both post-release capture edges."""
    feedback = Feedback(ack0=0, ack1=0, word0=(1 << 147) | 0x15,
                        word1=(1 << 136) | 0x2A)
    source = _cmd(0x47, 0, 1, 2, 0x15)
    selected = _leaf_state({0}, source, source, 1)
    empty = _leaf_state(read_word=feedback.word0)
    known = _leaf_state({0}, source, source, 1, feedback.word0)
    arms = (
        ("inactive", _cmd(0x59, 0, 0, 2, 2), known, feedback.word0),
        ("all_without_req", _cmd(0x59, 1, 0, 0, 3), known, 0),
        ("id_with_req", _cmd(0x47, 0, 1, 0, 4), known, 0),
    )

    for name, held_command, before_state, held_read in arms:
        await l2_slice3_pipeline_env.reset(uid=f"reset-return-{name}")
        # A checked route-0 capture establishes nonzero R0 independently of
        # reset behavior, then a second active edge plants the known return.
        await _planned_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-prime",
                            source, feedback, _leaf_state(), selected)
        await _planned_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-plant",
                            source, feedback, selected, known)

        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-before-assert",
                             held_command, feedback, known, reset=0)
        await _planned_drive(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-assert",
                             held_command, feedback, empty, reset=1)
        held_after = _leaf_state(read_word=held_read)
        await _edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-held",
            held_command, feedback, lanes=(), header=Command.idle(),
            payload=Command.idle(), sampled_req=0, after_lanes=(),
            after_header=Command.idle(), after_payload=Command.idle(),
            after_req=0, before_read=feedback.word0, after_read=held_read,
            reset=1,
        )
        await _planned_drive(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-held-low",
            held_command, feedback, held_after, reset=1,
        )
        released = await _planned_drive(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-release",
            held_command, feedback, held_after, reset=0,
        )

        first = _cmd(0x47, 0, 1, 2, 5)
        first_state = _leaf_state({0}, first, first, 1, 0)
        await _edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-first-after-release",
            first, feedback, lanes=(), header=Command.idle(),
            payload=Command.idle(), sampled_req=0, after_lanes={0},
            after_header=first, after_payload=first, after_req=1,
            before_read=held_read, after_read=0, reference=released,
        )
        second = _cmd(0x47, 0, 1, 2, 6)
        await _edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RESET_RETURN, f"{name}-second-after-release",
            second, feedback, lanes={0}, header=first, payload=first,
            sampled_req=1, after_lanes={0}, after_header=second,
            after_payload=second, after_req=1, before_read=0,
            after_read=feedback.word0, reference=released,
        )

    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario(
    "S-L2S3-SEL-HIT",
    "S-L2S3-SEL-ALL",
    "S-L2S3-SEL-HOLD",
    "S-L2S3-PAY-SAMPLE",
    "S-L2S3-PAY-HOLD",
    "S-L2S3-PAY-WIDTH-0",
    "S-L2S3-PAY-WIDTH-1",
    "S-L2S3-RETURN-PHASE",
    "S-L2S3-RETURN-HOLD",
)
@pytest.mark.random
async def test_seeded_random_interleaved_leaf_histories(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, request):
    """Exercise seeded multi-field payloads across route and hold histories."""
    from random import Random
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import RETURN_HOLD, RETURN_PHASE

    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = Random(1 if seed is None else int(seed))

    def feedback_vector():
        word0 = rng.getrandbits(148)
        word1 = rng.getrandbits(137)
        if word0 == word1:
            word1 ^= 1
        return Feedback(
            ack0=rng.getrandbits(1),
            ack1=rng.getrandbits(1),
            word0=word0,
            word1=word1,
        )

    def command_vector(lane):
        array = rng.randint(0x47, 0x50) if lane == 0 else rng.randint(0x51, 0x58)
        all_lanes = rng.getrandbits(1)
        req = rng.getrandbits(1) if all_lanes else 1
        rw = rng.choice((1, 2, 3))
        return Command(
            array=array,
            all=all_lanes,
            req=req,
            readen=rw & 1,
            writeen=(rw >> 1) & 1,
            be=rng.getrandbits(8),
            addr=rng.getrandbits(13),
            addr_rd=rng.getrandbits(13),
            indata=rng.getrandbits(148),
        )

    await l2_slice3_pipeline_env.reset(uid="random-interleaved-reset")
    state = _leaf_state()
    for index in range(12):
        command = command_vector(rng.getrandbits(1))
        feedback = feedback_vector()
        if state["lanes"]:
            old_lane = 0 if state["header"].array <= 0x50 else 1
        else:
            old_lane = None
        captured_word = sampled_return(feedback, old_lane=old_lane)
        next_lanes = {0, 1} if command.all else {
            0 if command.array <= 0x50 else 1
        }
        next_state = _leaf_state(
            next_lanes,
            command,
            command,
            command.req,
            captured_word,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_PHASE, f"random-active-{index}",
            command, feedback, state, next_state,
        )

        changed_feedback = feedback_vector()
        await _planned_drive(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"random-feedback-{index}",
            command, changed_feedback, state,
        )

        inactive = Command(
            array=0x46,
            all=0,
            req=1,
            readen=rng.getrandbits(1),
            writeen=rng.getrandbits(1),
            be=rng.getrandbits(8),
            addr=rng.getrandbits(13),
            addr_rd=rng.getrandbits(13),
            indata=rng.getrandbits(148),
        )
        held_state = _leaf_state(
            state["lanes"],
            state["header"],
            state["payload"],
            inactive.req,
            state["read_word"],
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, RETURN_HOLD, f"random-inactive-{index}",
            inactive, changed_feedback, state, held_state,
        )
    l2_slice3_pipeline_env.finish()
