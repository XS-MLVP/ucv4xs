"""Fixed-answer and mutant controls for the independent leaf reference model.

The tests build expectations only from verification-spec vectors and explicit
input histories. They do not instantiate or read the DUT, and modelcheck
selftests receive no functional DUT coverage credit.
"""

from dataclasses import replace
import re

import pytest

from suites.soc.mbist.testbenches.l2_slice3_pipeline.checker import IncompleteObservation
from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase, Snapshot
from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.bundle import DRIVEN, PORTS
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import (
    RESET_COMMANDS,
    Basis,
    Expected,
    live_ack,
    project_commands,
    sampled_return,
)
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

A = Command(
    array=0x50,
    all=0,
    req=1,
    writeen=0,
    be=0xA5,
    addr=0x1555,
    indata=(1 << 147) + (1 << 136) + 0x25,
    readen=1,
    addr_rd=0x0AAA,
)
B = Command(
    array=0x51,
    all=0,
    req=1,
    writeen=0,
    be=0x5A,
    addr=0x1A56,
    indata=(1 << 137) + 0x4A,
    readen=0,
    addr_rd=0x03AB,
)
U = Feedback(
    ack0=0,
    ack1=0,
    word0=(1 << 147) + (1 << 142) + 0x15,
    word1=(1 << 136) + 0x2A,
)
V = Feedback(
    ack0=0,
    ack1=0,
    word0=(1 << 147) + (1 << 142) + (1 << 140) + 0x75,
    word1=0x7F,
)


def test_expected_scope_and_basis_are_not_confirmed(l2_slice3_pipeline_model_answer):
    assert {basis.name for basis in Basis} == {"STRUCTURAL", "PROPERTY"}
    assert RESET_COMMANDS.basis is Basis.STRUCTURAL
    assert RESET_COMMANDS.read_word is None

    answer = l2_slice3_pipeline_model_answer(
        "RETURN-EMPTY, known empty source",
        command=replace(B, readen=1),
        feedback=U,
        phase=Phase.AFTER_EDGE,
        read_word=sampled_return(U, old_lane=None),
    )
    assert answer.basis is Basis.STRUCTURAL
    assert answer.phase is Phase.AFTER_EDGE
    assert answer.output_fields() == {"mbist_outdata": 0}
    assert answer.input_fields["mbist_array"] == 0x51
    assert answer.input_fields["toNextPipeline_1_outdata"] == U.word1

    with pytest.raises(ValueError, match="source and basis"):
        Expected("", ack=0)
    with pytest.raises(ValueError, match="requires a driven pin"):
        Expected(
            "outputs cannot be input identities",
            ack=0,
            input_fields={"toNextPipeline_0_array": 0},
        )


def test_payload_hold_then_read_only_update():
    hold = (
        Command(
            array=0,
            all=0,
            req=1,
            writeen=0,
            be=0xA5,
            addr=0,
            indata=(1 << 147) + (1 << 136) + 0x25,
            readen=0,
            addr_rd=0,
        ),
        Command(
            array=0x51,
            all=0,
            req=1,
            writeen=0,
            be=1,
            addr=0x1555,
            indata=(1 << 136) + 0x25,
            readen=0,
            addr_rd=0x0AAA,
        ),
    )
    update = (
        Command(
            array=0,
            all=0,
            req=1,
            writeen=0,
            be=0x5A,
            addr=0,
            indata=(1 << 137) + 0x4A,
            readen=0,
            addr_rd=0,
        ),
        Command(
            array=0x51,
            all=0,
            req=1,
            writeen=0,
            be=0,
            addr=0x1A56,
            indata=0x4A,
            readen=1,
            addr_rd=0x03AB,
        ),
    )
    read_only_b = replace(B, readen=1)
    held = project_commands(
        lanes=(1,), header=B, payload=A, sampled_req=1
    )
    updated = project_commands(
        lanes=(1,), header=read_only_b, payload=read_only_b, sampled_req=1
    )
    assert held == hold
    assert updated == update

    force_capture = project_commands(
        lanes=(1,), header=B, payload=B, sampled_req=1
    )
    clear_payload = project_commands(
        lanes=(1,), header=B, payload=Command.idle(), sampled_req=1
    )
    read_address_only = project_commands(
        lanes=(1,),
        header=read_only_b,
        payload=replace(A, addr_rd=read_only_b.addr_rd),
        sampled_req=1,
    )
    clear_unselected_payload = (replace(held[0], be=0, indata=0), held[1])
    assert force_capture[1].addr == 0x1A56 != hold[1].addr
    assert clear_payload[1].addr == 0 != hold[1].addr
    assert read_address_only[1].addr_rd == update[1].addr_rd
    assert read_address_only[1].addr == 0x1555 != update[1].addr
    assert clear_unselected_payload != hold


@pytest.mark.parametrize(
    ("changes", "addresses"),
    [
        pytest.param(
            {}, ((0x155, 0x2AA), (0x1555, 0x0AAA)), id="original"
        ),
        pytest.param(
            {"addr": 0x1556},
            ((0x156, 0x2AA), (0x1556, 0x0AAA)),
            id="write-only",
        ),
        pytest.param(
            {"addr_rd": 0x0AAB},
            ((0x155, 0x2AB), (0x1555, 0x0AAB)),
            id="read-only",
        ),
    ],
)
def test_independent_addresses_and_widths(changes, addresses):
    command = replace(A, array=0x51, all=1, writeen=1, **changes)
    lane0, lane1 = project_commands(
        lanes=(0, 1), header=command, payload=command, sampled_req=1
    )
    assert (
        (lane0.addr, lane0.addr_rd),
        (lane1.addr, lane1.addr_rd),
    ) == addresses
    assert (lane0.be, lane0.indata) == (
        0xA5,
        (1 << 147) + (1 << 136) + 0x25,
    )
    assert (lane1.be, lane1.indata) == (1, (1 << 136) + 0x25)

    swapped_addresses = project_commands(
        lanes=(0, 1),
        header=command,
        payload=replace(
            command, addr=command.addr_rd, addr_rd=command.addr
        ),
        sampled_req=1,
    )
    assert (
        swapped_addresses[0].addr,
        swapped_addresses[0].addr_rd,
    ) == addresses[0][::-1]
    assert addresses[0][0] != addresses[0][1]

    # Compare representative wrong slices against literal expected values.
    too_wide_address = command.addr & 0x7FF
    too_narrow_word = command.indata & ((1 << 136) - 1)
    assert too_wide_address != addresses[0][0]
    assert too_narrow_word == 0x25 != (1 << 136) + 0x25


@pytest.mark.parametrize(
    "addr",
    [0x000, 0x3FF, 0x400, 0x1FFF, 0x1555, 0x1A56],
)
def test_address_projection_boundaries_and_swap_control(addr):
    addr_rd = addr ^ 0x1FFF
    payload = replace(A, addr=addr, addr_rd=addr_rd)
    lane0, lane1 = project_commands(
        lanes=(0, 1), header=payload, payload=payload, sampled_req=1
    )
    assert lane0.addr == addr & 0x3FF
    assert lane1.addr == addr
    assert lane0.addr_rd == addr_rd & 0x3FF
    assert lane1.addr_rd == addr_rd
    assert (lane0.addr, lane0.addr_rd) != (lane1.addr, lane1.addr_rd)

    wrong_11_bit = addr & 0x7FF
    if addr & (1 << 10):
        assert wrong_11_bit != lane0.addr
    assert addr_rd == (addr ^ 0x1FFF)
    assert addr_rd != addr


def test_lane1_mask_and_write_word_are_projected_not_shifted():
    payload = replace(A, be=0x80)
    lane0, lane1 = project_commands(
        lanes=(0, 1), header=payload, payload=payload, sampled_req=1
    )
    assert lane0.be == 0x80
    assert lane1.be == 0
    assert payload.be >> 7 == 1 != lane1.be
    assert lane0.indata == payload.indata
    assert lane0.indata & (1 << 136)
    assert lane1.indata == payload.indata & ((1 << 137) - 1)
    assert lane1.indata & (1 << 136)
    assert lane1.indata == (1 << 136) + 0x25
    assert lane1.indata != payload.indata & ((1 << 136) - 1)


def test_explicit_empty_history_broadcasts_only_request():
    header = replace(A, all=1, writeen=1, readen=1)
    lane0, lane1 = project_commands(
        lanes=(),
        header=header,
        payload=Command.idle(),
        sampled_req=1,
    )
    for lane in (lane0, lane1):
        assert lane.req == 1
        assert (
            lane.array,
            lane.all,
            lane.readen,
            lane.writeen,
            lane.be,
            lane.addr,
            lane.addr_rd,
            lane.indata,
        ) == (0, 0, 0, 0, 0, 0, 0, 0)


def test_ack_uses_sampled_request_and_live_feedback():
    feedback_pattern = tuple(
        replace(U, ack0=ack0, ack1=ack1)
        for ack0, ack1 in ((0, 0), (0, 1), (1, 0), (1, 1))
    )
    high_request_ack = (0, 1, 1, 1)
    assert tuple(
        live_ack(1, feedback) for feedback in feedback_pattern
    ) == high_request_ack
    assert tuple(
        live_ack(0, feedback) for feedback in feedback_pattern
    ) == (0, 0, 0, 0)

    prior_feedback, lane1_ack, _, _ = feedback_pattern
    assert lane1_ack.ack0 != high_request_ack[1]
    assert (lane1_ack.ack0 & lane1_ack.ack1) != high_request_ack[1]
    assert live_ack(1, prior_feedback) != high_request_ack[1]

    withdrawn = replace(A, req=0)
    withdrawal_answers = (1, 0)
    assert (
        live_ack(1, lane1_ack),
        live_ack(0, lane1_ack),
    ) == withdrawal_answers
    raw_request_before_edge = live_ack(withdrawn.req, lane1_ack)
    assert raw_request_before_edge == 0 != withdrawal_answers[0]


@pytest.mark.parametrize(
    ("old_lane", "new_lane", "word", "new_word"),
    [
        pytest.param(
            0,
            1,
            (1 << 147) + (1 << 142) + 0x15,
            (1 << 136) + 0x2A,
            id="lane0-to-lane1",
        ),
        pytest.param(
            1,
            0,
            (1 << 136) + 0x2A,
            (1 << 147) + (1 << 142) + 0x15,
            id="lane1-to-lane0",
        ),
    ],
)
def test_return_uses_old_lane_and_zero_extends(
    old_lane, new_lane, word, new_word
):
    captured = sampled_return(U, old_lane=old_lane)
    assert captured == word
    wrong_new_lane = sampled_return(U, old_lane=new_lane)
    assert wrong_new_lane == new_word != word

    if old_lane == 1:
        assert captured >> 137 == 0
        sign_extended = U.word1 | (0x7FF << 137)
        assert sign_extended >> 137 == 0x7FF
        assert sign_extended != word


def test_known_empty_capture_compares_zero_but_unknown_word_is_omitted(
    l2_slice3_pipeline_model_answer,
):
    first = l2_slice3_pipeline_model_answer(
        "RETURN-EMPTY, known empty source",
        command=replace(B, readen=1),
        feedback=U,
        phase=Phase.AFTER_EDGE,
        read_word=sampled_return(U, old_lane=None),
    )
    cold = l2_slice3_pipeline_model_answer(
        "RESET-CMD, cold word is unknown",
        command=Command.idle(),
        feedback=U,
        phase=Phase.BETWEEN_EDGES,
        ack=0,
    )
    assert first.output_fields() == {"mbist_outdata": 0}
    assert cold.output_fields() == {"mbist_ack": 0}


def test_between_edges_return_uses_held_answer(
    l2_slice3_pipeline_model_answer, l2_slice3_pipeline_model_checker
):
    source = (
        "RETURN-HOLD, fixed lane 1 capture under U and feedback change to V"
    )
    held_word = sampled_return(U, old_lane=1)
    answer = l2_slice3_pipeline_model_answer(
        source,
        command=B,
        feedback=V,
        phase=Phase.BETWEEN_EDGES,
        read_word=held_word,
    )
    offered = {
        **dict.fromkeys(DRIVEN, 0),
        "mbist_array": 0x51,
        "mbist_req": 1,
        "mbist_be": 0x5A,
        "mbist_addr": 0x1A56,
        "mbist_addr_rd": 0x03AB,
        "mbist_indata": (1 << 137) + 0x4A,
        "toNextPipeline_0_outdata": (
            (1 << 147) + (1 << 142) + (1 << 140) + 0x75
        ),
        "toNextPipeline_1_outdata": 0x7F,
    }
    pins = {
        **dict.fromkeys(PORTS, 0),
        **offered,
        "mbist_outdata": (1 << 136) + 0x2A,
    }
    hold = Snapshot(2, 1, Phase.BETWEEN_EDGES, pins)
    l2_slice3_pipeline_model_checker.offer("hold", hold.phase, 1)
    evidence = l2_slice3_pipeline_model_checker.compare("hold", hold, offered, answer)
    assert evidence.matched_fields["mbist_outdata"] == (1 << 136) + 0x2A
    l2_slice3_pipeline_model_checker.finish()

    # The same snapshot rejects taking the held answer from live feedback V.
    wrong_live_word = replace(
        answer, read_word=sampled_return(V, old_lane=1)
    )
    later = replace(hold, ordinal=3)
    l2_slice3_pipeline_model_checker.offer("live-word", later.phase, 1)
    diagnostic = (
        f"mbist_outdata: expected 127, actual {(1 << 136) + 0x2A}"
    )
    with pytest.raises(AssertionError, match=re.escape(diagnostic)):
        l2_slice3_pipeline_model_checker.compare(
            "live-word", later, offered, wrong_live_word
        )
    assert l2_slice3_pipeline_model_checker.records["live-word"].state == "failed"


@pytest.mark.parametrize(
    "delivery",
    ["complete", "input-mismatch", "phase-mismatch", "missing"],
)
def test_uid_completion_with_frozen_snapshots(
    delivery, l2_slice3_pipeline_model_answer, l2_slice3_pipeline_model_checker
):
    assert not l2_slice3_pipeline_model_checker.records
    command = replace(A, req=0)
    feedback = replace(U, ack1=1, word0=0, word1=0)
    offered = {
        **dict.fromkeys(DRIVEN, 0),
        "mbist_array": 0x50,
        "mbist_readen": 1,
        "mbist_be": 0xA5,
        "mbist_addr": 0x1555,
        "mbist_addr_rd": 0x0AAA,
        "mbist_indata": (1 << 147) + (1 << 136) + 0x25,
        "toNextPipeline_1_ack": 1,
    }
    source = "ACK-LIVE, 01 held while raw request is withdrawn"
    before = l2_slice3_pipeline_model_answer(
        source,
        command=command,
        feedback=feedback,
        phase=Phase.BEFORE_EDGE,
        ack=live_ack(1, feedback),
    )
    after = l2_slice3_pipeline_model_answer(
        source,
        command=command,
        feedback=feedback,
        phase=Phase.AFTER_EDGE,
        ack=live_ack(0, feedback),
    )
    pins = {**dict.fromkeys(PORTS, 0), **offered}
    early = Snapshot(
        0, 1, Phase.BEFORE_EDGE, {**pins, "clock": 0, "mbist_ack": 1}
    )
    late = Snapshot(
        1, 2, Phase.AFTER_EDGE, {**pins, "clock": 1, "mbist_ack": 0}
    )
    l2_slice3_pipeline_model_checker.offer(
        "withdraw/before", Phase.BEFORE_EDGE, 1
    )
    l2_slice3_pipeline_model_checker.offer(
        "withdraw/after", Phase.AFTER_EDGE, 2
    )
    evidence = l2_slice3_pipeline_model_checker.compare(
        "withdraw/before", early, offered, before
    )
    assert evidence.matched_fields["mbist_ack"] == 1
    assert l2_slice3_pipeline_model_checker.records["withdraw/before"].state == "completed"

    record = l2_slice3_pipeline_model_checker.records["withdraw/after"]
    if delivery == "complete":
        evidence = l2_slice3_pipeline_model_checker.compare(
            "withdraw/after", late, offered, after
        )
        assert evidence.matched_fields["mbist_ack"] == 0
        assert record.state == "completed"
        assert record.evidence is evidence
        l2_slice3_pipeline_model_checker.finish()
        return

    if delivery == "missing":
        assert record.state == "offered"
        assert record.snapshot is None
    else:
        if delivery == "input-mismatch":
            wrong = replace(
                after,
                input_fields={
                    **after.input_fields,
                    "mbist_addr_rd": 0x0AAB,
                },
            )
            diagnostic = (
                "model input mbist_addr_rd: planned 2731, "
                "driver offered 2730"
            )
        else:
            wrong = replace(after, phase=Phase.BEFORE_EDGE)
            diagnostic = (
                "model expects phase before_edge, "
                "observation offers after_edge"
            )
        with pytest.raises(AssertionError, match=re.escape(diagnostic)):
            l2_slice3_pipeline_model_checker.compare(
                "withdraw/after", late, offered, wrong
            )
        assert record.state == "failed"
        assert record.snapshot is late
        assert record.error == diagnostic
    assert record.evidence is None
    with pytest.raises(
        IncompleteObservation,
        match=(
            r"withdraw/after \(after_edge, rise=2, "
            r"(offered|failed)\)"
        ),
    ) as failure:
        l2_slice3_pipeline_model_checker.finish()
    assert str(failure.value) == (
        "Unsettled observations: withdraw/after "
        f"(after_edge, rise=2, {record.state})"
    )


def test_rejects_ambiguous_lane_and_source_identities():
    with pytest.raises(ValueError, match="unique lane"):
        project_commands(
            lanes=(0, 0), header=A, payload=A, sampled_req=1
        )
    with pytest.raises(ValueError, match="public lane"):
        project_commands(
            lanes=(2,), header=A, payload=A, sampled_req=1
        )
    with pytest.raises(TypeError, match="complete input"):
        project_commands(
            lanes=(0,), header={"array": 0}, payload=A, sampled_req=1
        )
    with pytest.raises(ValueError, match="does not fit"):
        live_ack(2, U)
    with pytest.raises(ValueError, match="Return source"):
        sampled_return(U, old_lane=2)
    with pytest.raises(TypeError, match="complete input Feedback"):
        live_ack(1, {"ack0": 0, "ack1": 0})
