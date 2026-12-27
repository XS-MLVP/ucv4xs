"""Executable active scenarios for the L2 Slice 3 leaf diagnostics.

Each case drives the real native DUT through the registered transaction API,
derives every expected value from fixed input histories and independent width
projections, compares all planned public fields at E-/E+, and settles every
observation UID through env.finish(). These are structural leaf diagnostics;
production legality and cross-boundary obligations remain OPEN.
"""

import random
from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import (
    ACK_LIVE,
    OP_SAMPLE,
    PAY_HOLD,
    PAY_SAMPLE,
    PAY_WIDTH_0,
    PAY_WIDTH_1,
    REQ_BROADCAST,
    RESET_CMD,
    RESET_RETURN,
    RETURN_EMPTY,
    RETURN_HOLD,
    RETURN_PHASE,
    SEL_ALL,
    SEL_EMPTY,
    SEL_HIT,
    SEL_HOLD,
    Phase,
)
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import live_ack, project_commands
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback


# Fixed A-D payload vectors from the verification specification.
PAYLOAD_A = Command(
    array=0x50,
    all=1,
    req=1,
    readen=1,
    writeen=1,
    be=0xA5,
    addr=0x1555,
    addr_rd=0x0AAA,
    indata=(1 << 147) | (1 << 136) | 0x25,
)
PAYLOAD_B = replace(
    PAYLOAD_A,
    be=0x5A,
    addr=0x1A56,
    addr_rd=0x03AB,
    indata=(1 << 137) | 0x4A,
)
PAYLOAD_C = replace(
    PAYLOAD_A,
    be=0x81,
    addr=0x0401,
    addr_rd=0x1C02,
    indata=(1 << 146) | 0x93,
)
PAYLOAD_D = replace(
    PAYLOAD_A,
    be=0x3C,
    addr=0x1387,
    addr_rd=0x1123,
    indata=(1 << 135) | 0xE4,
)

U0 = (1 << 147) | (1 << 142) | 0x15
U1 = (1 << 136) | 0x2A
V0 = U0 ^ (1 << 140) ^ 0x60
V1 = U1 ^ (1 << 136) ^ 0x55

FEEDBACK_U = Feedback(ack0=0, ack1=0, word0=U0, word1=U1)
FEEDBACK_V = Feedback(ack0=0, ack1=0, word0=V0, word1=V1)

MISS_IDS = (0x46, 0x59, 0x00, 0x7F)
ADDRESS_VALUES = (0x000, 0x3FF, 0x400, 0x1FFF, 0x155, 0x555, 0x955, 0x1155)
WIDTH1_BITS = (
    ("addr", (10, 11, 12)),
    ("addr_rd", (10, 11, 12)),
    ("be", tuple(range(8))),
    ("indata", (0, 136, 137, 147)),
)


def _leaf_state(lanes=(), header=None, payload=None, sampled_req=0, read_word=None):
    return {
        "lanes": set(lanes),
        "header": Command.idle() if header is None else header,
        "payload": Command.idle() if payload is None else payload,
        "sampled_req": sampled_req,
        "read_word": read_word,
    }


def _answer(
    l2_slice3_pipeline_model_answer,
    source,
    command,
    feedback,
    phase,
    *,
    lanes,
    header,
    payload,
    sampled_req,
    read_word=None,
    reset=0,
):
    lane0, lane1 = project_commands(
        lanes=tuple(sorted(lanes)),
        header=header,
        payload=payload,
        sampled_req=sampled_req,
    )
    return l2_slice3_pipeline_model_answer(
        source,
        command=command,
        feedback=feedback,
        phase=phase,
        reset=reset,
        lane0=lane0,
        lane1=lane1,
        ack=live_ack(sampled_req, feedback),
        read_word=read_word,
    )


async def _edge(
    l2_slice3_pipeline_env,
    l2_slice3_pipeline_model_answer,
    checkpoint,
    uid,
    command,
    feedback,
    *,
    lanes,
    header,
    payload,
    sampled_req,
    after_lanes=None,
    after_header=None,
    after_payload=None,
    after_req=None,
    before_read=None,
    after_read=None,
    reference=None,
    history=(),
    reset=0,
):
    before = _answer(
        l2_slice3_pipeline_model_answer,
        f"{checkpoint}: checked prior history at E-",
        command,
        feedback,
        Phase.BEFORE_EDGE,
        lanes=lanes,
        header=header,
        payload=payload,
        sampled_req=sampled_req,
        read_word=before_read,
        reset=reset,
    )
    next_lanes = lanes if after_lanes is None else after_lanes
    next_header = header if after_header is None else after_header
    next_payload = payload if after_payload is None else after_payload
    next_req = sampled_req if after_req is None else after_req
    after = _answer(
        l2_slice3_pipeline_model_answer,
        f"{checkpoint}: fixed input-history projection at E+",
        command,
        feedback,
        Phase.AFTER_EDGE,
        lanes=next_lanes,
        header=next_header,
        payload=next_payload,
        sampled_req=next_req,
        read_word=after_read,
        reset=reset,
    )
    result = await l2_slice3_pipeline_env.edge(
        command=command,
        feedback=feedback,
        reset=reset,
        before=before,
        after=after,
        uid=uid,
        before_checkpoints=(checkpoint,),
        after_checkpoints=(checkpoint,),
        reference=reference,
        history=history,
    )
    return result.after, next_lanes, next_header, next_payload, next_req


async def _planned_edge(
    l2_slice3_pipeline_env,
    l2_slice3_pipeline_model_answer,
    checkpoint,
    uid,
    command,
    feedback,
    before_state,
    after_state,
    *,
    reference=None,
    history=(),
    reset=0,
):
    _, lanes, header, payload, sampled_req = await _edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        checkpoint,
        uid,
        command,
        feedback,
        lanes=before_state["lanes"],
        header=before_state["header"],
        payload=before_state["payload"],
        sampled_req=before_state["sampled_req"],
        after_lanes=after_state["lanes"],
        after_header=after_state["header"],
        after_payload=after_state["payload"],
        after_req=after_state["sampled_req"],
        before_read=before_state["read_word"],
        after_read=after_state["read_word"],
        reference=reference,
        history=history,
        reset=reset,
    )
    return _leaf_state(
        lanes,
        header,
        payload,
        sampled_req,
        after_state["read_word"],
    )


async def _planned_drive(
    l2_slice3_pipeline_env,
    l2_slice3_pipeline_model_answer,
    checkpoint,
    uid,
    command,
    feedback,
    state,
    *,
    reset=0,
):
    expected = _answer(
        l2_slice3_pipeline_model_answer,
        f"{checkpoint}: stable low-phase output history",
        command,
        feedback,
        Phase.BETWEEN_EDGES,
        lanes=state["lanes"],
        header=state["header"],
        payload=state["payload"],
        sampled_req=state["sampled_req"],
        read_word=state["read_word"],
        reset=reset,
    )
    return await l2_slice3_pipeline_env.drive(
        command=command,
        feedback=feedback,
        reset=reset,
        expected=expected,
        uid=uid,
        checkpoints=(checkpoint,),
    )


async def _run_edges(
    l2_slice3_pipeline_env,
    l2_slice3_pipeline_model_answer,
    checkpoint,
    vectors,
    *,
    start_lanes=(),
    start_header=None,
    start_payload=None,
    start_req=None,
    feedback=FEEDBACK_U,
):
    state = _leaf_state()
    uid_prefix = f"{checkpoint}-{l2_slice3_pipeline_env._sequence}"

    if start_header is not None:
        prime = replace(start_header, all=int(len(set(start_lanes)) == 2))
        prime_lanes = set(start_lanes)
        prime_payload = prime if start_payload is None else start_payload
        prime_req = prime.req if start_req is None else start_req
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            checkpoint,
            f"{uid_prefix}-prime",
            prime,
            feedback,
            state,
            _leaf_state(
                prime_lanes,
                prime,
                prime_payload,
                prime_req,
            ),
        )

    for index, command in enumerate(vectors):
        hit = (
            0
            if 0x47 <= command.array <= 0x50
            else (1 if 0x51 <= command.array <= 0x58 else None)
        )
        active = bool(command.all or (command.req and hit is not None))
        next_lanes = (
            {0, 1}
            if command.all
            else ({hit} if active else state["lanes"])
        )
        next_header = command if active else state["header"]
        next_payload = (
            command
            if active and (command.readen or command.writeen)
            else state["payload"]
        )
        next_state = _leaf_state(
            next_lanes,
            next_header,
            next_payload,
            command.req,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            checkpoint,
            f"{uid_prefix}-{index}",
            command,
            feedback,
            state,
            next_state,
        )
    return state


@pytest.mark.scenario("S-L2S3-SEL-ALL")
async def test_sel_all_broadcast_and_exit(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Exercise all-select broadcast, hold, and active exit from H0."""
    await l2_slice3_pipeline_env.reset(uid="sel-all-reset")
    setup = replace(
        PAYLOAD_A,
        array=0x50,
        all=0,
        req=1,
        readen=1,
        writeen=1,
    )
    vectors = (
        replace(PAYLOAD_B, array=0x51, all=0, req=0, readen=1, writeen=0),
        replace(PAYLOAD_B, array=0x51, all=1, req=0, readen=1, writeen=0),
        replace(PAYLOAD_A, array=0x51, all=1, req=1, readen=0, writeen=1),
        replace(PAYLOAD_C, array=0x59, all=1, req=0, readen=1, writeen=1),
        replace(PAYLOAD_D, array=0x59, all=1, req=1, readen=0, writeen=1),
        replace(PAYLOAD_D, array=0x50, all=0, req=0, readen=0, writeen=1),
        replace(PAYLOAD_D, array=0x50, all=0, req=1, readen=0, writeen=1),
    )
    await _run_edges(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        SEL_ALL,
        vectors,
        start_lanes={0},
        start_header=setup,
        start_payload=setup,
        start_req=1,
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-SEL-EMPTY")
async def test_sel_empty_rejects_out_of_domain_ids(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check reset-empty selection against four out-of-domain request IDs."""
    for index, code in enumerate(MISS_IDS):
        await l2_slice3_pipeline_env.reset(uid=f"sel-empty-reset-{index}")
        command = replace(
            PAYLOAD_B,
            array=code,
            all=0,
            req=1,
            readen=1,
            writeen=1,
        )
        await _run_edges(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            SEL_EMPTY,
            (command,),
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-SEL-HOLD")
async def test_sel_hold_preserves_previous_selection_and_payload(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Challenge H0, H1, and H-all with inactive miss and no-request vectors."""
    histories = (
        (0x50, 0, {0}),
        (0x51, 0, {1}),
        (0x51, 1, {0, 1}),
    )
    for index, (array, all_bit, lanes) in enumerate(histories):
        await l2_slice3_pipeline_env.reset(uid=f"sel-hold-reset-{index}")
        setup = replace(
            PAYLOAD_A,
            array=array,
            all=all_bit,
            req=1,
            readen=1,
            writeen=1,
        )
        vectors = tuple(
            replace(
                PAYLOAD_B,
                array=code,
                all=0,
                req=1,
                readen=1,
                writeen=1,
            )
            for code in MISS_IDS
        ) + (
            replace(
                PAYLOAD_C,
                array=0x47,
                all=0,
                req=0,
                readen=0,
                writeen=0,
            ),
        )
        await _run_edges(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            SEL_HOLD,
            vectors,
            start_lanes=lanes,
            start_header=setup,
            start_payload=setup,
            start_req=1,
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-OP-SAMPLE")
async def test_op_sample_crosses_all_read_write_combinations(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Sample all RW combinations across active, inactive, and all-select states."""
    await l2_slice3_pipeline_env.reset(uid="op-sample-reset")
    setup = replace(
        PAYLOAD_A,
        array=0x51,
        all=1,
        req=1,
        readen=1,
        writeen=1,
    )
    vectors = (
        replace(PAYLOAD_A, array=0x50, all=0, req=1, readen=1, writeen=0),
        replace(PAYLOAD_B, array=0x51, all=0, req=1, readen=0, writeen=0),
        replace(PAYLOAD_C, array=0x51, all=0, req=1, readen=0, writeen=1),
        replace(PAYLOAD_D, array=0x51, all=1, req=0, readen=1, writeen=1),
        replace(PAYLOAD_B, array=0x51, all=0, req=0, readen=0, writeen=0),
    )
    await _run_edges(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        OP_SAMPLE,
        vectors,
        start_lanes={0, 1},
        start_header=setup,
        start_payload=setup,
        start_req=1,
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-PAY-SAMPLE")
async def test_pay_sample_updates_complete_payload_groups(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check full payload capture under read-only, write-only, both, and all-select."""
    await l2_slice3_pipeline_env.reset(uid="pay-sample-reset")
    vectors = (
        replace(PAYLOAD_A, array=0x50, all=1, req=1, readen=1, writeen=0),
        replace(PAYLOAD_B, array=0x51, all=1, req=1, readen=0, writeen=1),
        replace(PAYLOAD_C, array=0x51, all=1, req=0, readen=1, writeen=1),
        replace(PAYLOAD_D, array=0x50, all=1, req=0, readen=1, writeen=0),
        replace(PAYLOAD_A, array=0x51, all=1, req=0, readen=0, writeen=1),
        replace(PAYLOAD_B, array=0x50, all=0, req=1, readen=0, writeen=1),
    )
    await _run_edges(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_SAMPLE,
        vectors,
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-PAY-HOLD")
async def test_pay_hold_separates_active_00_and_inactive_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Distinguish active RW=00, inactive RW=11, and qualified update in both directions."""
    for source_lane, source in enumerate((0x50, 0x51)):
        target_lane = 1 - source_lane
        target = (0x50, 0x51)[target_lane]
        await l2_slice3_pipeline_env.reset(uid=f"pay-hold-{target_lane}-reset")

        setup = replace(
            PAYLOAD_A,
            array=source,
            all=0,
            req=1,
            readen=1,
            writeen=1,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            PAY_HOLD,
            f"pay-hold-{target_lane}-setup",
            setup,
            FEEDBACK_U,
            _leaf_state(),
            _leaf_state({source_lane}, setup, setup, 1),
        )
        baseline = l2_slice3_pipeline_env.records[-1].evidence

        switch = replace(
            PAYLOAD_B,
            array=target,
            all=0,
            req=1,
            readen=0,
            writeen=0,
        )
        inactive = replace(
            PAYLOAD_B,
            array=target,
            all=0,
            req=0,
            readen=1,
            writeen=1,
        )
        capture = replace(
            PAYLOAD_B,
            array=target,
            all=0,
            req=1,
            readen=1,
            writeen=0,
        )

        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            PAY_HOLD,
            f"pay-hold-{target_lane}-active-00",
            switch,
            FEEDBACK_U,
            state,
            _leaf_state({target_lane}, switch, setup, 1),
            reference=baseline,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            PAY_HOLD,
            f"pay-hold-{target_lane}-inactive-rw",
            inactive,
            FEEDBACK_U,
            state,
            _leaf_state({target_lane}, switch, setup, 0),
            reference=baseline,
        )
        await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            PAY_HOLD,
            f"pay-hold-{target_lane}-qualified-update",
            capture,
            FEEDBACK_U,
            state,
            _leaf_state({target_lane}, capture, capture, 1),
            reference=baseline,
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-PAY-WIDTH-0")
async def test_pay_width_lane0_address_projection_and_switch(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check lane 0 low-ten address projection at ordering boundaries."""
    for field in ("addr", "addr_rd"):
        await l2_slice3_pipeline_env.reset(uid=f"pay-width0-{field}-reset")
        base = replace(
            PAYLOAD_A,
            array=0x51,
            all=1,
            req=1,
            readen=1,
            writeen=1,
            addr=0x02A6,
            addr_rd=0x02A6,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            PAY_WIDTH_0,
            f"pay-width0-{field}-prime",
            base,
            FEEDBACK_U,
            _leaf_state(),
            _leaf_state({0, 1}, base, base, 1),
        )
        for value in ADDRESS_VALUES:
            command = replace(base, **{field: value})
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                PAY_WIDTH_0,
                f"pay-width0-{field}-{value:04x}",
                command,
                FEEDBACK_U,
                state,
                _leaf_state({0, 1}, command, command, 1),
            )
        switch = replace(
            PAYLOAD_B,
            array=0x51,
            all=0,
            req=1,
            readen=0,
            writeen=0,
        )
        await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            PAY_WIDTH_0,
            f"pay-width0-{field}-switch",
            switch,
            FEEDBACK_U,
            state,
            _leaf_state({1}, switch, state["payload"], 1),
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-PAY-WIDTH-1")
async def test_pay_width_lane1_bit_projection_and_switch(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check lane 1 address width, mask bit, and write-word truncation."""
    await l2_slice3_pipeline_env.reset(uid="pay-width1-reset")
    base = replace(
        PAYLOAD_A,
        array=0x51,
        all=1,
        req=1,
        readen=1,
        writeen=1,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_WIDTH_1,
        "pay-width1-baseline",
        base,
        FEEDBACK_U,
        _leaf_state(),
        _leaf_state({0, 1}, base, base, 1),
    )
    baseline = l2_slice3_pipeline_env.records[-1].evidence

    for field, positions in WIDTH1_BITS:
        for bit in positions:
            command = replace(
                base,
                **{field: getattr(base, field) ^ (1 << bit)},
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                PAY_WIDTH_1,
                f"pay-width1-{field}-{bit}",
                command,
                FEEDBACK_U,
                state,
                _leaf_state({0, 1}, command, command, 1),
                reference=baseline,
            )

    switch = replace(
        PAYLOAD_B,
        array=0x50,
        all=0,
        req=1,
        readen=0,
        writeen=0,
    )
    await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_WIDTH_1,
        "pay-width1-switch",
        switch,
        FEEDBACK_U,
        state,
        _leaf_state({0}, switch, state["payload"], 1),
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RESET-CMD")
async def test_reset_cmd_asynchronous_clear_and_first_recovery_edge(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check asynchronous command clear, held reset, release, and first recovery."""
    await l2_slice3_pipeline_env.reset(uid="reset-cmd-reset")
    feedback = replace(FEEDBACK_U, ack0=1)
    full_command = replace(
        PAYLOAD_A,
        array=0x51,
        all=1,
        req=1,
        readen=1,
        writeen=1,
    )
    new_command = replace(
        PAYLOAD_D,
        array=0x50,
        all=1,
        req=1,
        readen=1,
        writeen=1,
    )
    empty = _leaf_state()

    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-prime",
        full_command,
        feedback,
        empty,
        _leaf_state({0, 1}, full_command, full_command, 1),
    )
    await _planned_drive(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-pre-reset",
        new_command,
        feedback,
        state,
    )
    await _planned_drive(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-assert",
        new_command,
        feedback,
        empty,
        reset=1,
    )
    await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-held-edge",
        new_command,
        feedback,
        empty,
        empty,
        reset=1,
    )
    await _planned_drive(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-held-low",
        new_command,
        feedback,
        empty,
        reset=1,
    )
    released = await _planned_drive(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-release",
        new_command,
        feedback,
        empty,
        reset=0,
    )
    await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RESET_CMD,
        "reset-cmd-first-edge",
        new_command,
        feedback,
        empty,
        _leaf_state({0, 1}, new_command, new_command, 1),
        reference=released,
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RESET-RETURN")
async def test_reset_return_holds_old_word_then_recaptures_after_release(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Check read-word hold and two-edge recovery for both R0 and R1 histories."""
    post_release = replace(
        PAYLOAD_C,
        array=0x51,
        all=0,
        req=1,
        readen=1,
        writeen=0,
    )
    held_arms = (
        (
            "inactive",
            replace(
                PAYLOAD_B,
                array=0x59,
                all=0,
                req=0,
                readen=1,
                writeen=1,
            ),
            True,
        ),
        (
            "all_without_req",
            replace(
                PAYLOAD_B,
                array=0x59,
                all=1,
                req=0,
                readen=1,
                writeen=1,
            ),
            False,
        ),
        (
            "hit_with_req",
            replace(
                PAYLOAD_C,
                array=0x51,
                all=0,
                req=1,
                readen=1,
                writeen=0,
            ),
            False,
        ),
    )

    for lane, array in enumerate((0x50, 0x51)):
        old_word = (U0, U1)[lane]
        source = replace(
            PAYLOAD_A,
            array=array,
            all=0,
            req=1,
            readen=1,
            writeen=0,
        )
        for name, held_command, inactive in held_arms:
            prefix = f"reset-return-{lane}-{name}"
            await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")

            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-prime",
                source,
                FEEDBACK_U,
                _leaf_state(),
                _leaf_state({lane}, source, source, 1, 0),
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-plant",
                source,
                FEEDBACK_U,
                state,
                _leaf_state({lane}, source, source, 1, old_word),
            )
            await _planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-before-assert",
                held_command,
                FEEDBACK_V,
                state,
                reset=0,
            )

            after_assert = _leaf_state(read_word=old_word)
            await _planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-assert",
                held_command,
                FEEDBACK_V,
                after_assert,
                reset=1,
            )
            after_held_word = old_word if inactive else 0
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-held-edge",
                held_command,
                FEEDBACK_V,
                after_assert,
                _leaf_state(read_word=after_held_word),
                reset=1,
            )
            await _planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-held-low",
                held_command,
                FEEDBACK_V,
                state,
                reset=1,
            )
            released = await _planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-release",
                held_command,
                FEEDBACK_V,
                state,
                reset=0,
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-first-edge",
                post_release,
                FEEDBACK_V,
                state,
                _leaf_state({1}, post_release, post_release, 1, 0),
                reference=released,
            )
            await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                RESET_RETURN,
                f"{prefix}-second-edge",
                post_release,
                FEEDBACK_V,
                state,
                _leaf_state(
                    {1},
                    post_release,
                    post_release,
                    1,
                    FEEDBACK_V.word1,
                ),
                reference=released,
            )
    l2_slice3_pipeline_env.finish()


def _captured_word(feedback, state):
    lanes = state["lanes"]
    if lanes == {0}:
        return feedback.word0
    if lanes == {1}:
        return feedback.word1
    if lanes == {0, 1}:
        array = state["header"].array
        if 0x47 <= array <= 0x50:
            return feedback.word0
        if 0x51 <= array <= 0x58:
            return feedback.word1
    return 0


def _advance_state(command, feedback, state):
    hit = (
        0
        if 0x47 <= command.array <= 0x50
        else (1 if 0x51 <= command.array <= 0x58 else None)
    )
    active = bool(command.all or (command.req and hit is not None))
    lanes = {0, 1} if command.all else ({hit} if active else set(state["lanes"]))
    header = command if active else state["header"]
    payload = (
        command
        if active and (command.readen or command.writeen)
        else state["payload"]
    )
    read_word = _captured_word(feedback, state) if active else state["read_word"]
    return _leaf_state(lanes, header, payload, command.req, read_word)


@pytest.mark.scenario("S-L2S3-SEL-HIT")
async def test_sel_hit_all_codes_phase_and_bidirectional_switches(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover all hit IDs, pre-edge input changes, and both boundary switches."""
    await l2_slice3_pipeline_env.reset(uid="sel-hit-reset")
    state = _leaf_state()
    for index, code in enumerate(range(0x47, 0x59)):
        payload = PAYLOAD_A if index % 2 == 0 else PAYLOAD_B
        readen = int(index % 2 == 0)
        command = replace(
            payload,
            array=code,
            all=0,
            req=1,
            readen=readen,
            writeen=1 - readen,
        )
        next_state = _advance_state(command, FEEDBACK_U, state)
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            SEL_HIT,
            f"sel-hit-{code:02x}",
            command,
            FEEDBACK_U,
            state,
            next_state,
        )

    for code in (0x51, 0x50):
        command = replace(
            PAYLOAD_A,
            array=code,
            all=0,
            req=1,
            readen=1,
            writeen=0,
        )
        next_state = _advance_state(command, FEEDBACK_U, state)
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            SEL_HIT,
            f"sel-hit-switch-{code:02x}",
            command,
            FEEDBACK_U,
            state,
            next_state,
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-SEL-ALL")
async def test_sel_all_no_request_single_history_hold(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover the no-request single-selection hold arm of the all-select point."""
    await l2_slice3_pipeline_env.reset(uid="sel-all-hold-reset")
    prime = replace(
        PAYLOAD_A,
        array=0x50,
        all=0,
        req=1,
        readen=1,
        writeen=1,
    )
    state = _leaf_state()
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        SEL_ALL,
        "sel-all-hold-prime",
        prime,
        FEEDBACK_U,
        state,
        _advance_state(prime, FEEDBACK_U, state),
    )
    hold = replace(
        PAYLOAD_C,
        array=0x50,
        all=0,
        req=0,
        readen=0,
        writeen=0,
    )
    await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        SEL_ALL,
        "sel-all-hold-no-req",
        hold,
        FEEDBACK_U,
        state,
        _advance_state(hold, FEEDBACK_U, state),
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-REQ-BROADCAST")
async def test_req_broadcast_histories_and_phase_events(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover all four histories across before/after edge and all-with-low-request arms."""
    for history in ("empty", "route0", "route1", "full"):
        prefix = f"req-broadcast-{history}"
        await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")
        state = _leaf_state()
        if history != "empty":
            array = 0x51 if history == "route1" else 0x50
            lanes = {
                "route0": {0},
                "route1": {1},
                "full": {0, 1},
            }[history]
            prime = replace(
                PAYLOAD_A,
                array=array,
                all=int(history == "full"),
                req=1,
                readen=1,
                writeen=1,
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                REQ_BROADCAST,
                f"{prefix}-prime",
                prime,
                FEEDBACK_U,
                state,
                _advance_state(prime, FEEDBACK_U, state),
            )
            lower = replace(
                PAYLOAD_C,
                array=0x46,
                all=0,
                req=0,
                readen=0,
                writeen=0,
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                REQ_BROADCAST,
                f"{prefix}-lower",
                lower,
                FEEDBACK_U,
                state,
                _advance_state(lower, FEEDBACK_U, state),
            )

        rise = replace(
            PAYLOAD_B,
            array=0x46,
            all=0,
            req=1,
            readen=0,
            writeen=0,
        )
        await _planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            REQ_BROADCAST,
            f"{prefix}-rise-before",
            rise,
            FEEDBACK_U,
            state,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            REQ_BROADCAST,
            f"{prefix}-rise-after",
            rise,
            FEEDBACK_U,
            state,
            _advance_state(rise, FEEDBACK_U, state),
        )

        fall = replace(rise, req=0)
        await _planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            REQ_BROADCAST,
            f"{prefix}-fall-before",
            fall,
            FEEDBACK_U,
            state,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            REQ_BROADCAST,
            f"{prefix}-fall-after",
            fall,
            FEEDBACK_U,
            state,
            _advance_state(fall, FEEDBACK_U, state),
        )

        all_low = replace(
            PAYLOAD_A,
            array=0x50,
            all=1,
            req=0,
            readen=0,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            REQ_BROADCAST,
            f"{prefix}-all-req-low",
            all_low,
            FEEDBACK_U,
            state,
            _advance_state(all_low, FEEDBACK_U, state),
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-ACK-LIVE")
async def test_ack_live_truth_histories_withdrawal_and_waits(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover feedback truth tables, request withdrawal phases, and bounded waits."""
    feedback_arms = (
        Feedback(ack0=0, ack1=0, word0=U0, word1=U1),
        Feedback(ack0=0, ack1=1, word0=U0, word1=U1),
        Feedback(ack0=1, ack1=1, word0=U0, word1=U1),
        Feedback(ack0=1, ack1=0, word0=U0, word1=U1),
        Feedback(ack0=0, ack1=0, word0=U0, word1=U1),
    )

    for history in ("empty", "route0", "route1", "full"):
        prefix = f"ack-live-{history}"
        await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")
        state = _leaf_state()
        if history != "empty":
            array = 0x51 if history == "route1" else 0x50
            prime = replace(
                PAYLOAD_A,
                array=array,
                all=int(history == "full"),
                req=1,
                readen=1,
                writeen=1,
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                ACK_LIVE,
                f"{prefix}-prime",
                prime,
                Feedback.idle(),
                state,
                _advance_state(prime, Feedback.idle(), state),
            )

        settle_zero = replace(
            PAYLOAD_B,
            array=0x46,
            all=0,
            req=0,
            readen=0,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            ACK_LIVE,
            f"{prefix}-settle-zero",
            settle_zero,
            Feedback.idle(),
            state,
            _advance_state(settle_zero, Feedback.idle(), state),
        )
        for index, feedback in enumerate(feedback_arms):
            await _planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                ACK_LIVE,
                f"{prefix}-req0-feedback-{index}",
                settle_zero,
                feedback,
                state,
            )

        settle_one = replace(settle_zero, req=1)
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            ACK_LIVE,
            f"{prefix}-settle-one",
            settle_one,
            Feedback.idle(),
            state,
            _advance_state(settle_one, Feedback.idle(), state),
        )
        for index, feedback in enumerate(feedback_arms):
            await _planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                ACK_LIVE,
                f"{prefix}-req1-feedback-{index}",
                settle_one,
                feedback,
                state,
            )

        low_feedback = Feedback(ack0=1, ack1=0, word0=U0, word1=U1)
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            ACK_LIVE,
            f"{prefix}-req-low",
            settle_zero,
            low_feedback,
            state,
            _advance_state(settle_zero, low_feedback, state),
        )

    for lane, array in enumerate((0x50, 0x51)):
        for mode in ("hold", "update"):
            prefix = f"ack-wait-{lane}-{mode}"
            await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")
            state = _leaf_state()
            prime = replace(
                PAYLOAD_A,
                array=array,
                all=0,
                req=1,
                readen=1,
                writeen=0,
            )
            state = await _planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                ACK_LIVE,
                f"{prefix}-prime",
                prime,
                Feedback.idle(),
                state,
                _advance_state(prime, Feedback.idle(), state),
            )
            if mode == "hold":
                commands = (
                    replace(
                        PAYLOAD_B,
                        array=0x46,
                        all=0,
                        req=1,
                        readen=1,
                        writeen=0,
                    ),
                ) * 3
            else:
                commands = tuple(
                    replace(
                        payload,
                        array=array,
                        all=0,
                        req=1,
                        readen=1,
                        writeen=0,
                    )
                    for payload in (PAYLOAD_B, PAYLOAD_C, PAYLOAD_D)
                )

            evidence = []
            for index, command in enumerate(commands):
                history = tuple(evidence)
                state = await _planned_edge(
                    l2_slice3_pipeline_env,
                    l2_slice3_pipeline_model_answer,
                    ACK_LIVE,
                    f"{prefix}-edge-{index}",
                    command,
                    Feedback.idle(),
                    state,
                    _advance_state(command, Feedback.idle(), state),
                    history=history,
                )
                evidence.append(l2_slice3_pipeline_env.records[-1].evidence)
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-PHASE")
async def test_return_phase_sources_controls_and_switches(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover route pairs, word boundaries, control arms, and both old histories."""
    await l2_slice3_pipeline_env.reset(uid="return-phase-main-reset")
    state = _leaf_state()
    route0 = replace(
        PAYLOAD_A,
        array=0x50,
        all=0,
        req=1,
        readen=1,
        writeen=0,
    )
    route1 = replace(
        PAYLOAD_B,
        array=0x51,
        all=0,
        req=1,
        readen=1,
        writeen=0,
    )
    for index, (command, feedback) in enumerate(
        (
            (route0, FEEDBACK_U),
            (route0, FEEDBACK_U),
            (route1, FEEDBACK_U),
            (
                route1,
                Feedback(ack0=0, ack1=0, word0=U0, word1=0x2A),
            ),
            (route1, FEEDBACK_U),
            (route0, FEEDBACK_U),
        )
    ):
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-main-{index}",
            command,
            feedback,
            state,
            _advance_state(command, feedback, state),
        )

    for lane, array in enumerate((0x50, 0x51)):
        # Old req=0/rw=00 and old single history into a current single edge.
        await l2_slice3_pipeline_env.reset(uid=f"return-phase-old-zero-{lane}-reset")
        state = _leaf_state()
        prime_zero = replace(
            PAYLOAD_A,
            array=array,
            all=0,
            req=1,
            readen=0,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-old-zero-{lane}-prime",
            prime_zero,
            FEEDBACK_U,
            state,
            _advance_state(prime_zero, FEEDBACK_U, state),
        )
        miss_zero = replace(
            PAYLOAD_C,
            array=0x46,
            all=0,
            req=0,
            readen=0,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-old-zero-{lane}-settle",
            miss_zero,
            FEEDBACK_U,
            state,
            _advance_state(miss_zero, FEEDBACK_U, state),
        )
        current = replace(
            PAYLOAD_B,
            array=array,
            all=0,
            req=1,
            readen=1,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-old-zero-{lane}-current",
            current,
            FEEDBACK_U,
            state,
            _advance_state(current, FEEDBACK_U, state),
        )

        # Old single req=1/rw=10 into current ack=11.
        await l2_slice3_pipeline_env.reset(uid=f"return-phase-ack11-{lane}-reset")
        state = _leaf_state()
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-ack11-{lane}-prime",
            current,
            FEEDBACK_U,
            state,
            _advance_state(current, FEEDBACK_U, state),
        )
        ack11 = Feedback(ack0=1, ack1=1, word0=U0, word1=U1)
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-ack11-{lane}-current",
            current,
            ack11,
            state,
            _advance_state(current, ack11, state),
        )

        # Old full history with a hit array into a current single edge.
        await l2_slice3_pipeline_env.reset(uid=f"return-phase-old-full-{lane}-reset")
        state = _leaf_state()
        full_old = replace(
            PAYLOAD_A,
            array=array,
            all=1,
            req=1,
            readen=1,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-old-full-{lane}-prime",
            full_old,
            FEEDBACK_U,
            state,
            _advance_state(full_old, FEEDBACK_U, state),
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-old-full-{lane}-current",
            current,
            FEEDBACK_U,
            state,
            _advance_state(current, FEEDBACK_U, state),
        )

        # Current full with req=1/rw=10.
        await l2_slice3_pipeline_env.reset(uid=f"return-phase-current-full-{lane}-reset")
        state = _leaf_state()
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-current-full-{lane}-prime",
            current,
            FEEDBACK_U,
            state,
            _advance_state(current, FEEDBACK_U, state),
        )
        full_current = replace(
            PAYLOAD_B,
            array=array,
            all=1,
            req=1,
            readen=1,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-current-full-{lane}-current",
            full_current,
            FEEDBACK_U,
            state,
            _advance_state(full_current, FEEDBACK_U, state),
        )

        # Current full bypass controls: req=0, rw=00, ack=00.
        await l2_slice3_pipeline_env.reset(uid=f"return-phase-bypass-{lane}-reset")
        state = _leaf_state()
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-bypass-{lane}-prime",
            current,
            FEEDBACK_U,
            state,
            _advance_state(current, FEEDBACK_U, state),
        )
        bypass = replace(
            PAYLOAD_B,
            array=array,
            all=1,
            req=0,
            readen=0,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_PHASE,
            f"return-phase-bypass-{lane}-current",
            bypass,
            FEEDBACK_U,
            state,
            _advance_state(bypass, FEEDBACK_U, state),
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-EMPTY")
async def test_return_empty_sources_and_selected_control(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover empty-to-single/full, miss-full-to-single, and selected control."""
    async def known_empty(prefix):
        await l2_slice3_pipeline_env.reset(uid=f"{prefix}-boot-reset")
        state = _leaf_state()
        boot = replace(
            PAYLOAD_A,
            array=0x59,
            all=1,
            req=0,
            readen=0,
            writeen=0,
        )
        await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_EMPTY,
            f"{prefix}-boot-zero",
            boot,
            FEEDBACK_U,
            state,
            _advance_state(boot, FEEDBACK_U, state),
        )
        await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")
        return _leaf_state(read_word=0)

    miss_req = replace(
        PAYLOAD_A,
        array=0x46,
        all=0,
        req=1,
        readen=0,
        writeen=0,
    )

    state = await known_empty("return-empty-single")
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-single-miss",
        miss_req,
        FEEDBACK_U,
        state,
        _advance_state(miss_req, FEEDBACK_U, state),
    )
    single = replace(
        PAYLOAD_B,
        array=0x50,
        all=0,
        req=1,
        readen=1,
        writeen=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-single-current",
        single,
        FEEDBACK_U,
        state,
        _advance_state(single, FEEDBACK_U, state),
    )

    state = await known_empty("return-empty-full")
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-full-miss",
        miss_req,
        FEEDBACK_U,
        state,
        _advance_state(miss_req, FEEDBACK_U, state),
    )
    full = replace(
        PAYLOAD_B,
        array=0x51,
        all=1,
        req=1,
        readen=1,
        writeen=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-full-current",
        full,
        FEEDBACK_U,
        state,
        _advance_state(full, FEEDBACK_U, state),
    )

    state = await known_empty("return-empty-miss-full")
    miss_full = replace(
        PAYLOAD_A,
        array=0x59,
        all=1,
        req=1,
        readen=0,
        writeen=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-miss-full-prime",
        miss_full,
        FEEDBACK_U,
        state,
        _advance_state(miss_full, FEEDBACK_U, state),
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-miss-full-current",
        single,
        FEEDBACK_U,
        state,
        _advance_state(single, FEEDBACK_U, state),
    )

    state = await known_empty("return-empty-selected")
    selected = replace(
        PAYLOAD_A,
        array=0x50,
        all=0,
        req=1,
        readen=1,
        writeen=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-selected-prime",
        selected,
        FEEDBACK_U,
        state,
        _advance_state(selected, FEEDBACK_U, state),
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        RETURN_EMPTY,
        "return-empty-selected-control",
        selected,
        FEEDBACK_U,
        state,
        _advance_state(selected, FEEDBACK_U, state),
    )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-RETURN-HOLD")
async def test_return_hold_feedback_ack_and_inactive_edges(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Cover all six hold events for both planted route histories."""
    for lane, array in enumerate((0x50, 0x51)):
        prefix = f"return-hold-{lane}"
        await l2_slice3_pipeline_env.reset(uid=f"{prefix}-reset")
        state = _leaf_state()
        active = replace(
            PAYLOAD_A,
            array=array,
            all=0,
            req=1,
            readen=1,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-prime",
            active,
            FEEDBACK_U,
            state,
            _advance_state(active, FEEDBACK_U, state),
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-plant",
            active,
            FEEDBACK_U,
            state,
            _advance_state(active, FEEDBACK_U, state),
        )

        miss_on = replace(
            PAYLOAD_B,
            array=0x46,
            all=0,
            req=1,
            readen=1,
            writeen=0,
        )
        await _planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-feedback-word",
            miss_on,
            FEEDBACK_V,
            state,
        )
        await _planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-ack-assertion",
            miss_on,
            replace(FEEDBACK_V, ack0=1),
            state,
        )
        await _planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-ack-withdrawal",
            miss_on,
            FEEDBACK_V,
            state,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-refresh",
            active,
            FEEDBACK_V,
            state,
            _advance_state(active, FEEDBACK_V, state),
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-miss-edge",
            miss_on,
            FEEDBACK_V,
            state,
            _advance_state(miss_on, FEEDBACK_V, state),
        )
        no_req = replace(
            miss_on,
            req=0,
            readen=0,
            writeen=0,
        )
        state = await _planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            RETURN_HOLD,
            f"{prefix}-no-req-edge",
            no_req,
            FEEDBACK_V,
            state,
            _advance_state(no_req, FEEDBACK_V, state),
        )
    l2_slice3_pipeline_env.finish()


@pytest.mark.scenario("S-L2S3-PAY-WIDTH-1")
async def test_full_width_toggle_sweep(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer):
    """Exercise both transition directions across all public and stored widths."""
    await l2_slice3_pipeline_env.reset(uid="toggle-sweep-reset")
    state = _leaf_state()

    select0 = Command(
        array=0x50,
        all=0,
        req=1,
        readen=0,
        writeen=0,
        be=0,
        addr=0,
        addr_rd=0,
        indata=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_SAMPLE,
        "toggle-sweep-select0",
        select0,
        Feedback.idle(),
        state,
        _advance_state(select0, Feedback.idle(), state),
    )

    ones_command = Command(
        array=0x7F,
        all=1,
        req=1,
        readen=1,
        writeen=1,
        be=0xFF,
        addr=0x1FFF,
        addr_rd=0x1FFF,
        indata=(1 << 148) - 1,
    )
    ones_feedback = Feedback(
        ack0=1,
        ack1=1,
        word0=(1 << 148) - 1,
        word1=(1 << 137) - 1,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_SAMPLE,
        "toggle-sweep-ones",
        ones_command,
        ones_feedback,
        state,
        _advance_state(ones_command, ones_feedback, state),
    )

    zeros_command = Command(
        array=0x00,
        all=1,
        req=1,
        readen=1,
        writeen=1,
        be=0,
        addr=0,
        addr_rd=0,
        indata=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_SAMPLE,
        "toggle-sweep-zeros",
        zeros_command,
        Feedback.idle(),
        state,
        _advance_state(zeros_command, Feedback.idle(), state),
    )

    clear_all = Command(
        array=0x50,
        all=0,
        req=1,
        readen=0,
        writeen=0,
        be=0,
        addr=0,
        addr_rd=0,
        indata=0,
    )
    state = await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_SAMPLE,
        "toggle-sweep-clear-all",
        clear_all,
        Feedback.idle(),
        state,
        _advance_state(clear_all, Feedback.idle(), state),
    )

    no_req = Command(
        array=0x46,
        all=0,
        req=0,
        readen=0,
        writeen=0,
        be=0,
        addr=0,
        addr_rd=0,
        indata=0,
    )
    await _planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        PAY_SAMPLE,
        "toggle-sweep-no-req",
        no_req,
        Feedback.idle(),
        state,
        _advance_state(no_req, Feedback.idle(), state),
    )
    l2_slice3_pipeline_env.finish()


def _random_feedback(rng):
    return Feedback(
        ack0=rng.randrange(2),
        ack1=rng.randrange(2),
        word0=rng.getrandbits(148),
        word1=rng.getrandbits(137),
    )


def _random_command(rng):
    rw = rng.randrange(4)
    return Command(
        array=rng.randrange(1 << 7),
        all=rng.randrange(2),
        req=rng.randrange(2),
        writeen=(rw >> 1) & 1,
        be=rng.randrange(1 << 8),
        addr=rng.randrange(1 << 13),
        indata=rng.getrandbits(148),
        readen=rw & 1,
        addr_rd=rng.randrange(1 << 13),
    )


def _random_selection_command(rng):
    """Sample every selection/history class, including misses and inactive edges."""
    mode = rng.randrange(6)
    if mode == 0:
        array, all_bit, req = rng.randrange(0x47, 0x59), 0, 1
    elif mode == 1:
        array, all_bit, req = rng.randrange(0x47, 0x59), 1, rng.randrange(2)
    elif mode == 2:
        array, all_bit, req = rng.randrange(1 << 7), 0, 1
    elif mode == 3:
        array, all_bit, req = rng.choice(MISS_IDS), 0, 1
    elif mode == 4:
        array, all_bit, req = rng.randrange(1 << 7), 1, rng.randrange(2)
    else:
        array, all_bit, req = rng.randrange(1 << 7), 0, 0

    rw = rng.randrange(4)
    return Command(
        array=array,
        all=all_bit,
        req=req,
        writeen=(rw >> 1) & 1,
        be=rng.randrange(1 << 8),
        addr=rng.randrange(1 << 13),
        indata=rng.getrandbits(148),
        readen=rw & 1,
        addr_rd=rng.randrange(1 << 13),
    )


def _random_return_command(rng):
    """Bias toward lane switches and empty/all histories while retaining misses."""
    mode = rng.randrange(5)
    if mode == 0:
        array, all_bit, req = rng.choice((0x50, 0x51)), 0, 1
    elif mode == 1:
        array, all_bit, req = rng.randrange(0x47, 0x59), 1, rng.randrange(2)
    elif mode == 2:
        array, all_bit, req = rng.choice(MISS_IDS), 0, rng.randrange(2)
    elif mode == 3:
        array, all_bit, req = rng.choice(MISS_IDS), 1, rng.randrange(2)
    else:
        array, all_bit, req = (
            rng.randrange(1 << 7),
            rng.randrange(2),
            rng.randrange(2),
        )

    rw = rng.randrange(4)
    return Command(
        array=array,
        all=all_bit,
        req=req,
        writeen=(rw >> 1) & 1,
        be=rng.randrange(1 << 8),
        addr=rng.randrange(1 << 13),
        indata=rng.getrandbits(148),
        readen=rw & 1,
        addr_rd=rng.randrange(1 << 13),
    )


async def _random_planned_edge(
    l2_slice3_pipeline_env,
    l2_slice3_pipeline_model_answer,
    uid,
    command,
    feedback,
    before_state,
    after_state,
    *,
    reset=0,
):
    before = _answer(
        l2_slice3_pipeline_model_answer,
        "randomized fixed input-history projection at E-",
        command,
        feedback,
        Phase.BEFORE_EDGE,
        lanes=before_state["lanes"],
        header=before_state["header"],
        payload=before_state["payload"],
        sampled_req=before_state["sampled_req"],
        read_word=before_state["read_word"],
        reset=reset,
    )
    after = _answer(
        l2_slice3_pipeline_model_answer,
        "randomized fixed input-history projection at E+",
        command,
        feedback,
        Phase.AFTER_EDGE,
        lanes=after_state["lanes"],
        header=after_state["header"],
        payload=after_state["payload"],
        sampled_req=after_state["sampled_req"],
        read_word=after_state["read_word"],
        reset=reset,
    )
    return await l2_slice3_pipeline_env.edge(
        command=command,
        feedback=feedback,
        reset=reset,
        before=before,
        after=after,
        uid=uid,
    )


async def _random_planned_drive(
    l2_slice3_pipeline_env,
    l2_slice3_pipeline_model_answer,
    uid,
    command,
    feedback,
    state,
    *,
    reset=0,
):
    expected = _answer(
        l2_slice3_pipeline_model_answer,
        "randomized stable low-phase output history",
        command,
        feedback,
        Phase.BETWEEN_EDGES,
        lanes=state["lanes"],
        header=state["header"],
        payload=state["payload"],
        sampled_req=state["sampled_req"],
        read_word=state["read_word"],
        reset=reset,
    )
    return await l2_slice3_pipeline_env.drive(
        command=command,
        feedback=feedback,
        reset=reset,
        expected=expected,
        uid=uid,
    )


def _reset_held_state(command, state):
    hit = (
        0
        if 0x47 <= command.array <= 0x50
        else (1 if 0x51 <= command.array <= 0x58 else None)
    )
    active = bool(command.all or (command.req and hit is not None))
    return _leaf_state(read_word=0 if active else state["read_word"])


async def _random_prime_return(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, rng, prefix, state):
    command = replace(
        _random_command(rng),
        array=rng.choice((0x50, 0x51)),
        all=0,
        req=1,
        readen=1,
        writeen=1,
    )
    feedback = _random_feedback(rng)
    next_state = _advance_state(command, feedback, state)
    await _random_planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        f"{prefix}-prime",
        command,
        feedback,
        state,
        next_state,
    )
    return next_state


@pytest.mark.random
@pytest.mark.scenario(
    "S-L2S3-REQ-BROADCAST",
    "S-L2S3-SEL-HIT",
    "S-L2S3-SEL-ALL",
    "S-L2S3-SEL-EMPTY",
    "S-L2S3-SEL-HOLD",
    "S-L2S3-OP-SAMPLE",
    "S-L2S3-PAY-SAMPLE",
    "S-L2S3-PAY-HOLD",
    "S-L2S3-PAY-WIDTH-0",
    "S-L2S3-PAY-WIDTH-1",
)
async def test_random_selection_payload_and_ack_history(
    l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, l2_slice3_pipeline_native_seed
):
    """Explore mixed hit/miss/all, RW, payload, address and feedback histories."""
    rng = random.Random(l2_slice3_pipeline_native_seed ^ 0x5345_4C45)
    await l2_slice3_pipeline_env.reset(uid="random-selection-reset")
    state = _leaf_state()
    state = await _random_prime_return(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, rng, "random-selection", state
    )

    for index in range(96):
        if index > 0 and index % 16 == 0:
            held_word = state["read_word"]
            await l2_slice3_pipeline_env.reset(uid=f"random-selection-reset-{index}")
            state = _leaf_state(read_word=held_word)
            command = replace(
                _random_selection_command(rng),
                array=rng.choice(MISS_IDS),
                all=0,
                req=1,
            )
        else:
            command = _random_selection_command(rng)

        if index % 3 == 0:
            await _random_planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                f"random-selection-{index}-pre-drive",
                _random_command(rng),
                _random_feedback(rng),
                state,
            )

        feedback = _random_feedback(rng)
        next_state = _advance_state(command, feedback, state)
        await _random_planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            f"random-selection-{index}-edge",
            command,
            feedback,
            state,
            next_state,
        )
        state = next_state

        if index % 4 == 1:
            await _random_planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                f"random-selection-{index}-hold",
                _random_command(rng),
                _random_feedback(rng),
                state,
            )

    l2_slice3_pipeline_env.finish()


@pytest.mark.random
@pytest.mark.scenario(
    "S-L2S3-ACK-LIVE",
    "S-L2S3-RETURN-PHASE",
    "S-L2S3-RETURN-EMPTY",
    "S-L2S3-RETURN-HOLD",
)
async def test_random_feedback_and_return_history(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, l2_slice3_pipeline_native_seed):
    """Randomize ACK truth tables, return words, lane switches and hold windows."""
    rng = random.Random(l2_slice3_pipeline_native_seed ^ 0x5245_5455)
    await l2_slice3_pipeline_env.reset(uid="random-return-reset")
    state = _leaf_state()

    # Establish an empty-selection request, then capture the independently known zero.
    miss = replace(
        _random_return_command(rng),
        array=rng.choice(MISS_IDS),
        all=0,
        req=1,
        readen=1,
        writeen=1,
    )
    feedback = _random_feedback(rng)
    next_state = _advance_state(miss, feedback, state)
    await _random_planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        "random-return-empty-miss",
        miss,
        feedback,
        state,
        next_state,
    )
    state = next_state

    hit = replace(
        _random_return_command(rng),
        array=rng.choice((0x50, 0x51)),
        all=0,
        req=1,
        readen=1,
        writeen=1,
    )
    feedback = _random_feedback(rng)
    next_state = _advance_state(hit, feedback, state)
    await _random_planned_edge(
        l2_slice3_pipeline_env,
        l2_slice3_pipeline_model_answer,
        "random-return-empty-hit",
        hit,
        feedback,
        state,
        next_state,
    )
    state = next_state

    for index in range(64):
        command = _random_return_command(rng)
        feedback = _random_feedback(rng)
        if index % 2 == 0:
            await _random_planned_drive(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                f"random-return-{index}-between",
                command,
                _random_feedback(rng),
                state,
            )
        next_state = _advance_state(command, feedback, state)
        await _random_planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            f"random-return-{index}-edge",
            command,
            feedback,
            state,
            next_state,
        )
        state = next_state

    l2_slice3_pipeline_env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-L2S3-RESET-CMD", "S-L2S3-RESET-RETURN")
async def test_random_reset_and_recovery_history(l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, l2_slice3_pipeline_native_seed):
    """Randomize active histories, asynchronous reset holds and recovery edges."""
    rng = random.Random(l2_slice3_pipeline_native_seed ^ 0x5253_4554)
    await l2_slice3_pipeline_env.reset(uid="random-reset-boot")
    state = _leaf_state()
    state = await _random_prime_return(
        l2_slice3_pipeline_env, l2_slice3_pipeline_model_answer, rng, "random-reset-boot", state
    )

    for cycle in range(4):
        for history_index in range(2):
            command = replace(
                _random_command(rng),
                all=1,
                readen=1,
                writeen=1,
            )
            feedback = _random_feedback(rng)
            next_state = _advance_state(command, feedback, state)
            await _random_planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                f"random-reset-{cycle}-history-{history_index}",
                command,
                feedback,
                state,
                next_state,
            )
            state = next_state

        cleared = _leaf_state(read_word=state["read_word"])
        await _random_planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            f"random-reset-{cycle}-assert",
            _random_command(rng),
            _random_feedback(rng),
            cleared,
            reset=1,
        )
        state = cleared

        for held_index in range(2):
            command = _random_command(rng)
            feedback = _random_feedback(rng)
            after_held = _reset_held_state(command, state)
            await _random_planned_edge(
                l2_slice3_pipeline_env,
                l2_slice3_pipeline_model_answer,
                f"random-reset-{cycle}-held-{held_index}",
                command,
                feedback,
                state,
                after_held,
                reset=1,
            )
            state = after_held

        await _random_planned_drive(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            f"random-reset-{cycle}-release",
            _random_command(rng),
            _random_feedback(rng),
            state,
            reset=0,
        )

        first = replace(
            _random_command(rng),
            array=rng.choice((0x50, 0x51)),
            all=0,
            req=1,
            readen=1,
            writeen=1,
        )
        feedback = _random_feedback(rng)
        next_state = _advance_state(first, feedback, state)
        await _random_planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            f"random-reset-{cycle}-recover-first",
            first,
            feedback,
            state,
            next_state,
        )
        state = next_state

        second = _random_command(rng)
        feedback = _random_feedback(rng)
        next_state = _advance_state(second, feedback, state)
        await _random_planned_edge(
            l2_slice3_pipeline_env,
            l2_slice3_pipeline_model_answer,
            f"random-reset-{cycle}-recover-second",
            second,
            feedback,
            state,
            next_state,
        )
        state = next_state

    l2_slice3_pipeline_env.finish()
