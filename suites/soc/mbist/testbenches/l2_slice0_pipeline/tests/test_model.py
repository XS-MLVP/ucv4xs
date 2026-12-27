"""DUT-free fixed-answer and discriminating-rule controls for LeafModel.

The vectors below are hand-calculated from the six fixed model samples and the
representative wrong algorithms in the verification specification.  These are
``inferred`` characterization checks for the fixed two-state leaf interface,
not a confirmed product contract.  No test requests ``native_dut`` or ``env``;
every case is a self-check and grants no DUT functional or native coverage
credit.  The tests also do not upgrade the oracle source status or close any
OPEN item.
"""

from dataclasses import replace
from types import MappingProxyType
from unittest.mock import Mock

import pytest
from toffee import ScoreboardMismatch

from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import IncompleteObservations, LeafChecker, ObservationError
from suites.soc.mbist.testbenches.l2_slice0_pipeline.coverage import OUTPUTS
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.driver import encode_inputs
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.monitor import PinSnapshot
from suites.soc.mbist.testbenches.l2_slice0_pipeline.model import LeafModel
from suites.soc.mbist.testbenches.l2_slice0_pipeline.transactions import (
    ChildResponse,
    Command,
    LeafInputs,
    ObservationId,
    Payload,
    Phase,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

READ_WORD = "mbist_outdata"
WIDE_BIT = 1 << 147
BOUNDARY_BIT = 1 << 137
NARROW_BIT = 1 << 136
COMMAND_FIELDS = (
    "array",
    "all",
    "req",
    "writeen",
    "readen",
    "addr",
    "addr_rd",
    "be",
    "indata",
)
CLEAR = (0, 0, 0, 0, 0, 0, 0, 0, 0)

PAYLOAD = Payload(
    0x16A5,
    0x0D3C,
    0xA5,
    WIDE_BIT | NARROW_BIT | 0x53,
)
READ_ONLY_PAYLOAD = Payload(
    0x1234,
    0x0ABC,
    0x5A,
    (1 << 140) | 0x44,
)
BROADCAST_PAYLOAD = Payload(
    0x16A5,
    0x0D3C,
    0xA5,
    WIDE_BIT | BOUNDARY_BIT | NARROW_BIT | 0x53,
)


def fixed_outputs(directory=CLEAR, data_storage=CLEAR, *, ack=0, word=None):
    """Build an exact output map without deriving any value from a DUT."""
    outputs = {"mbist_ack": ack}
    for route, fields in enumerate((directory, data_storage)):
        outputs.update({
            f"toNextPipeline_{route}_{name}": value
            for name, value in zip(COMMAND_FIELDS, fields, strict=True)
        })
    if word is not None:
        outputs[READ_WORD] = word
    return outputs


# Exact expected maps for the fixed model samples.  Omitting the read word from
# FRESH is deliberate: before the first active edge that field is not defined.
FRESH = fixed_outputs()
FIRST = fixed_outputs(
    (
        0x1A,
        0,
        1,
        1,
        1,
        0x2A5,
        0x13C,
        0xA5,
        WIDE_BIT | NARROW_BIT | 0x53,
    ),
    (0, 0, 1, 0, 0, 0, 0, 1, NARROW_BIT | 0x53),
    word=0,
)
DATA_SELECTED = fixed_outputs(
    (0, 0, 1, 0, 0, 0, 0, 0xA5, WIDE_BIT | NARROW_BIT | 0x53),
    (0x1B, 0, 1, 0, 0, 0x16A5, 0x0D3C, 1, NARROW_BIT | 0x53),
    word=WIDE_BIT + 0x12,
)
DIRECTORY_SELECTED = fixed_outputs(
    (
        0x1A,
        0,
        1,
        0,
        0,
        0x2A5,
        0x13C,
        0xA5,
        WIDE_BIT | NARROW_BIT | 0x53,
    ),
    (0, 0, 1, 0, 0, 0, 0, 1, NARROW_BIT | 0x53),
    word=NARROW_BIT + 0x83,
)
RESET_HOLD = fixed_outputs(word=NARROW_BIT + 0x83)
RESET_ZERO = fixed_outputs(word=0)
BROADCAST = fixed_outputs(
    (
        0x11,
        1,
        0,
        1,
        1,
        0x2A5,
        0x13C,
        0xA5,
        WIDE_BIT | BOUNDARY_BIT | NARROW_BIT | 0x53,
    ),
    (
        0x31,
        1,
        0,
        1,
        1,
        0x16A5,
        0x0D3C,
        1,
        NARROW_BIT | 0x53,
    ),
    word=0,
)
READ_ONLY_UPDATED = fixed_outputs(
    (
        0x1A,
        0,
        1,
        0,
        1,
        0x234,
        0x2BC,
        0x5A,
        (1 << 140) | 0x44,
    ),
    (0, 0, 1, 0, 0, 0, 0, 0, 0x44),
    word=WIDE_BIT + 0x12,
)

# Frozen wrong-answer maps.  Each preserves the expected field set and differs
# only in the behavior named by the corresponding representative error rule.
OUTSIDE_ALIAS_WRONG = fixed_outputs(
    (
        0x11,
        0,
        1,
        0,
        0,
        0x2A5,
        0x13C,
        0xA5,
        WIDE_BIT | NARROW_BIT | 0x53,
    ),
    (0, 0, 1, 0, 0, 0, 0, 1, NARROW_BIT | 0x53),
    word=NARROW_BIT + 0x84,
)
RETURN_NEW_ROUTE_WRONG = DATA_SELECTED | {READ_WORD: NARROW_BIT + 0x82}
ACK_QUALIFIED_WRONG = dict(DATA_SELECTED)
ACK_CURRENT_REQ_WRONG = DATA_SELECTED | {
    "mbist_ack": 0,
    "toNextPipeline_0_req": 0,
    "toNextPipeline_1_req": 0,
}
PAYLOAD_WRITE_ONLY_WRONG = fixed_outputs(
    (
        0x1A,
        0,
        1,
        0,
        1,
        0x2A5,
        0x13C,
        0xA5,
        WIDE_BIT | NARROW_BIT | 0x53,
    ),
    (0, 0, 1, 0, 0, 0, 0, 1, NARROW_BIT | 0x53),
    word=WIDE_BIT + 0x12,
)
RESET_CLEAR_READ_WRONG = RESET_HOLD | {READ_WORD: 0}
RESET_BLOCK_READ_WRONG = RESET_ZERO | {READ_WORD: NARROW_BIT + 0x83}
ROUTE1_WIDTH_WRONG = BROADCAST | {
    "toNextPipeline_1_indata": WIDE_BIT | BOUNDARY_BIT | NARROW_BIT | 0x53
}


def input_at_edge(number, command, *, reset=0, ack=(0, 0)):
    return LeafInputs(
        command=command,
        directory=ChildResponse(ack[0], WIDE_BIT + 0x10 + number),
        data_storage=ChildResponse(ack[1], NARROW_BIT + 0x80 + number),
        reset=reset,
    )


FIRST_FRAME = input_at_edge(
    1,
    Command(
        0x1A,
        request=1,
        write_enable=1,
        read_enable=1,
        payload=PAYLOAD,
    ),
)
SWAP_FRAME = input_at_edge(2, Command(0x1B, request=1))
RETURN_FRAME = input_at_edge(3, Command(0x1A, request=1))
OUTSIDE_FRAME = input_at_edge(4, Command(0x31, request=1))
READ_ONLY_FRAME = input_at_edge(
    2,
    Command(
        0x1A,
        request=1,
        write_enable=0,
        read_enable=1,
        payload=READ_ONLY_PAYLOAD,
    ),
)
BROADCAST_FRAME = input_at_edge(
    1,
    Command(
        0x31,
        broadcast=1,
        write_enable=1,
        read_enable=1,
        payload=BROADCAST_PAYLOAD,
    ),
)
RESET_WINDOW_FRAME = replace(RETURN_FRAME, reset=1)
RESET_IDLE_FRAME = input_at_edge(4, Command(), reset=1, ack=(0, 1))
RESET_BROADCAST_FRAME = input_at_edge(
    5,
    Command(0x31, broadcast=1),
    reset=1,
    ack=(0, 1),
)


def sample_outputs(expected):
    """Complete an expected map to a full frozen monitor output snapshot."""
    outputs = dict.fromkeys(OUTPUTS, 0)
    unexpected = set(expected) - set(outputs)
    assert not unexpected, f"unexpected output keys: {sorted(unexpected)}"
    outputs.update(expected)
    return MappingProxyType(outputs)


class ModelScript:
    """Drive checker obligations from fixed expected maps, never from a DUT."""

    def __init__(self, model):
        self.checker = LeafChecker(capture=False, model=model)
        self._edge = 0
        self._occurrence = 0
        self._generation = 0
        self._reset = 0

    def _identity(self, phase, edge):
        self._occurrence += 1
        return ObservationId(
            "modelcheck",
            self._generation,
            edge,
            phase,
            self._occurrence,
        )

    def window(self, frame, expected):
        driven = encode_inputs(frame)
        if frame.reset and not self._reset:
            self._generation += 1
        identity = self._identity(Phase.WINDOW, self._edge)
        self.checker.expect(identity)
        sample = PinSnapshot(
            0,
            MappingProxyType(driven),
            sample_outputs(expected),
        )
        observation = self.checker.observe(identity, driven, sample)
        self._reset = frame.reset
        return observation

    def edge(self, frame, before_expected, after_expected):
        if frame.reset != self._reset:
            raise ValueError("reset must change in a low window")
        self._edge += 1
        before_id = self._identity(Phase.BEFORE_EDGE, self._edge)
        edge_id = self._identity(Phase.EDGE, self._edge)
        self.checker.expect(before_id, edge_id)
        driven = encode_inputs(frame)
        low = PinSnapshot(
            0,
            MappingProxyType(driven),
            sample_outputs(before_expected),
        )
        high = PinSnapshot(
            1,
            MappingProxyType(driven),
            sample_outputs(after_expected),
        )
        self.checker.observe(before_id, driven, low)
        return self.checker.observe(edge_id, driven, high, before=low)

    def finish(self):
        self.checker.finish()


class WrongRuleModel(LeafModel):
    """Production model with one frozen, behavior-specific wrong answer."""

    def __init__(self, rule):
        super().__init__()
        self._rule = rule

    def predict(self, phase, inputs):
        expected = super().predict(phase, inputs)
        wrong = None
        if (
            self._rule == "ERR-ARRAY-TRUNC"
            and phase is Phase.EDGE
            and inputs["mbist_array"] == 0x31
        ):
            wrong = OUTSIDE_ALIAS_WRONG
        elif (
            self._rule == "ERR-RETURN-NEW-ROUTE"
            and phase is Phase.EDGE
            and inputs["mbist_array"] == 0x1B
        ):
            wrong = RETURN_NEW_ROUTE_WRONG
        elif (
            self._rule == "ERR-ACK-QUALIFIED"
            and phase is Phase.WINDOW
            and not inputs["mbist_req"]
            and inputs["toNextPipeline_0_ack"] == 1
            and inputs["toNextPipeline_1_ack"] == 0
        ):
            wrong = ACK_QUALIFIED_WRONG
        elif (
            self._rule == "ERR-ACK-CURRENT-REQ"
            and phase is Phase.WINDOW
            and not inputs["mbist_req"]
            and inputs["toNextPipeline_0_ack"] == 0
            and inputs["toNextPipeline_1_ack"] == 1
        ):
            wrong = ACK_CURRENT_REQ_WRONG
        elif (
            self._rule == "ERR-PAYLOAD-WRITE-ONLY"
            and phase is Phase.EDGE
            and inputs["mbist_readen"] == 1
            and inputs["mbist_writeen"] == 0
            and inputs["mbist_addr"] == 0x1234
        ):
            wrong = PAYLOAD_WRITE_ONLY_WRONG
        elif (
            self._rule == "ERR-RESET-CLEAR-READ"
            and phase is Phase.WINDOW
            and inputs["reset"] == 1
        ):
            wrong = RESET_CLEAR_READ_WRONG
        elif (
            self._rule == "ERR-RESET-BLOCK-READ"
            and phase is Phase.EDGE
            and inputs["reset"] == 1
            and inputs["mbist_all"] == 1
        ):
            wrong = RESET_BLOCK_READ_WRONG
        elif (
            self._rule == "ERR-ROUTE1-WIDTH"
            and phase is Phase.EDGE
            and inputs["mbist_all"] == 1
            and inputs["mbist_array"] == 0x31
        ):
            wrong = ROUTE1_WIDTH_WRONG

        if wrong is None:
            return expected
        assert set(wrong) == set(expected), self._rule
        return dict(wrong)


def prime_route1(script):
    script.edge(FIRST_FRAME, FRESH, FIRST)
    script.edge(SWAP_FRAME, FIRST, DATA_SELECTED)


def prime_return_route0(script):
    prime_route1(script)
    script.edge(RETURN_FRAME, DATA_SELECTED, DIRECTORY_SELECTED)


def reported_hits(checker):
    total = 0
    for group in checker.coverage.groups.values():
        report = group.report()
        for item in (*report["points"], *report["crosses"]):
            total += sum(item["counts"].values())
    return total


def expect_rejected(script, field, operation):
    hits_before = reported_hits(script.checker)
    with pytest.raises(ScoreboardMismatch, match=field) as rejected:
        operation()
    assert any("modelcheck" in note for note in rejected.value.__notes__)
    assert reported_hits(script.checker) == hits_before
    with pytest.raises(IncompleteObservations, match="unsettled"):
        script.finish()


@pytest.mark.parametrize("case", [1, 2], ids=["first", "second"])
def test_reference_model_fixture_is_function_scoped(l2_slice0_pipeline_reference_model, case):
    driven = encode_inputs(FIRST_FRAME)
    assert l2_slice0_pipeline_reference_model.predict(Phase.WINDOW, driven) == FRESH
    assert l2_slice0_pipeline_reference_model.predict(Phase.EDGE, driven) == FIRST


def test_mv_first_swap_outside_and_ack_window(l2_slice0_pipeline_reference_model):
    script = ModelScript(l2_slice0_pipeline_reference_model)
    script.edge(FIRST_FRAME, FRESH, FIRST)
    script.edge(SWAP_FRAME, FIRST, DATA_SELECTED)
    script.edge(OUTSIDE_FRAME, DATA_SELECTED, DATA_SELECTED)

    expected_ack = DATA_SELECTED | {"mbist_ack": 1}
    script.window(
        input_at_edge(4, Command(), ack=(0, 1)),
        expected_ack,
    )
    script.window(
        input_at_edge(5, Command(), ack=(1, 0)),
        expected_ack,
    )
    script.finish()


def test_mv_reset_word_and_reset_edge(l2_slice0_pipeline_reference_model):
    script = ModelScript(l2_slice0_pipeline_reference_model)
    prime_return_route0(script)

    script.window(RESET_WINDOW_FRAME, RESET_HOLD)
    script.edge(RESET_IDLE_FRAME, RESET_HOLD, RESET_HOLD)
    script.edge(RESET_BROADCAST_FRAME, RESET_HOLD, RESET_ZERO)
    script.finish()


def test_payload_read_only_updates_all_fields(l2_slice0_pipeline_reference_model):
    script = ModelScript(l2_slice0_pipeline_reference_model)
    script.edge(FIRST_FRAME, FRESH, FIRST)
    script.edge(READ_ONLY_FRAME, FIRST, READ_ONLY_UPDATED)
    script.finish()


def test_route1_width_projection_keeps_bit136_and_clears_upper_bits(l2_slice0_pipeline_reference_model):
    script = ModelScript(l2_slice0_pipeline_reference_model)
    script.window(BROADCAST_FRAME, FRESH)
    script.edge(BROADCAST_FRAME, FRESH, BROADCAST)
    script.finish()

    assert BROADCAST["toNextPipeline_1_indata"] >> 137 == 0
    assert BROADCAST["toNextPipeline_1_indata"] & NARROW_BIT


def test_err_array_trunc_is_rejected():
    script = ModelScript(WrongRuleModel("ERR-ARRAY-TRUNC"))
    prime_route1(script)
    expect_rejected(
        script,
        "toNextPipeline_0_array",
        lambda: script.edge(OUTSIDE_FRAME, DATA_SELECTED, DATA_SELECTED),
    )


def test_err_return_new_route_is_rejected():
    script = ModelScript(WrongRuleModel("ERR-RETURN-NEW-ROUTE"))
    script.edge(FIRST_FRAME, FRESH, FIRST)
    expect_rejected(
        script,
        "mbist_outdata",
        lambda: script.edge(SWAP_FRAME, FIRST, DATA_SELECTED),
    )


@pytest.mark.parametrize(
    "rule,ack",
    [
        ("ERR-ACK-QUALIFIED", (1, 0)),
        ("ERR-ACK-CURRENT-REQ", (0, 1)),
    ],
    ids=["qualified-child-ack", "current-request"],
)
def test_ack_wrong_rules_are_rejected(rule, ack):
    script = ModelScript(WrongRuleModel(rule))
    prime_route1(script)
    expect_rejected(
        script,
        "mbist_ack",
        lambda: script.window(
            input_at_edge(3, Command(), ack=ack),
            DATA_SELECTED | {"mbist_ack": 1},
        ),
    )


def test_err_payload_write_only_is_rejected():
    script = ModelScript(WrongRuleModel("ERR-PAYLOAD-WRITE-ONLY"))
    script.edge(FIRST_FRAME, FRESH, FIRST)
    expect_rejected(
        script,
        "toNextPipeline_0_addr",
        lambda: script.edge(READ_ONLY_FRAME, FIRST, READ_ONLY_UPDATED),
    )


def test_err_reset_clear_read_is_rejected():
    script = ModelScript(WrongRuleModel("ERR-RESET-CLEAR-READ"))
    prime_return_route0(script)
    expect_rejected(
        script,
        "mbist_outdata",
        lambda: script.window(RESET_WINDOW_FRAME, RESET_HOLD),
    )


def test_err_reset_block_read_is_rejected():
    script = ModelScript(WrongRuleModel("ERR-RESET-BLOCK-READ"))
    prime_return_route0(script)
    script.window(RESET_WINDOW_FRAME, RESET_HOLD)
    expect_rejected(
        script,
        "mbist_outdata",
        lambda: script.edge(RESET_BROADCAST_FRAME, RESET_HOLD, RESET_ZERO),
    )


def test_err_route1_width_is_rejected():
    script = ModelScript(WrongRuleModel("ERR-ROUTE1-WIDTH"))
    script.window(BROADCAST_FRAME, FRESH)
    expect_rejected(
        script,
        "toNextPipeline_1_indata",
        lambda: script.edge(BROADCAST_FRAME, FRESH, BROADCAST),
    )


@pytest.mark.parametrize(
    "phase",
    [Phase.WINDOW, Phase.EDGE],
    ids=["reported-too-soon", "omitted-at-zero"],
)
def test_checker_enforces_read_word_field_domain(
    l2_slice0_pipeline_reference_model,
    monkeypatch,
    phase,
):
    driven = encode_inputs(FIRST_FRAME)
    low = PinSnapshot(0, MappingProxyType(driven), sample_outputs(RESET_ZERO))
    high = PinSnapshot(1, MappingProxyType(driven), sample_outputs(FIRST))
    checker = LeafChecker(capture=False, model=l2_slice0_pipeline_reference_model)
    edge = phase is Phase.EDGE
    occurrence = 2 if edge else 1

    if edge:
        early = ObservationId(
            "fixed-field-domain",
            0,
            1,
            Phase.BEFORE_EDGE,
            1,
        )
        checker.expect(early)
        assert checker.observe(early, driven, low).read_data is None

    identity = ObservationId(
        "fixed-field-domain",
        0,
        int(edge),
        phase,
        occurrence,
    )
    checker.expect(identity)
    if edge:
        wrong_fields = {
            name: value
            for name, value in FIRST.items()
            if name != READ_WORD
        }
    else:
        wrong_fields = RESET_ZERO

    predict = Mock(return_value=wrong_fields)
    sample = high if edge else low
    before = low if edge else None
    with monkeypatch.context() as patch:
        patch.setattr(l2_slice0_pipeline_reference_model, "predict", predict)
        with pytest.raises(
            ObservationError,
            match="unexpected model fields .*mbist_outdata",
        ):
            checker.observe(identity, driven, sample, before=before)
        predict.assert_called_once_with(phase, driven)
        with pytest.raises(IncompleteObservations, match="unsettled"):
            checker.finish()

    observation = checker.observe(identity, driven, sample, before=before)
    assert observation.read_data == (0 if edge else None)
    checker.finish()


@pytest.mark.parametrize(
    "bad_sample",
    ["window", "edge-before", "edge-after"],
)
def test_checker_rejects_drive_mismatch_before_prediction(
    l2_slice0_pipeline_reference_model,
    monkeypatch,
    bad_sample,
):
    driven = encode_inputs(FIRST_FRAME)
    low = PinSnapshot(0, MappingProxyType(driven), sample_outputs(RESET_ZERO))
    high = PinSnapshot(1, MappingProxyType(driven), sample_outputs(FIRST))
    checker = LeafChecker(capture=False, model=l2_slice0_pipeline_reference_model)
    edge = bad_sample != "window"

    if edge:
        early = ObservationId(
            "fixed-input-mismatch",
            0,
            1,
            Phase.BEFORE_EDGE,
            1,
        )
        checker.expect(early)
        assert checker.observe(early, driven, low).read_data is None

    phase = Phase.EDGE if edge else Phase.WINDOW
    identity = ObservationId(
        "fixed-input-mismatch",
        0,
        int(edge),
        phase,
        2 if edge else 1,
    )
    checker.expect(identity)
    sample = high if edge else low
    before = low if edge else None
    wrong_input = {**driven, "mbist_req": 0}
    bad_main = (
        sample
        if bad_sample == "edge-before"
        else replace(sample, inputs=MappingProxyType(wrong_input))
    )
    bad_before = (
        replace(low, inputs=MappingProxyType(wrong_input))
        if bad_sample == "edge-before"
        else before
    )

    predict = Mock(wraps=l2_slice0_pipeline_reference_model.predict)
    monkeypatch.setattr(l2_slice0_pipeline_reference_model, "predict", predict)
    with pytest.raises(ScoreboardMismatch, match="mbist_req") as rejected:
        checker.observe(identity, driven, bad_main, before=bad_before)
    predict.assert_not_called()
    assert any(repr(identity) in note for note in rejected.value.__notes__)
    with pytest.raises(IncompleteObservations, match="unsettled"):
        checker.finish()

    observation = checker.observe(identity, driven, sample, before=before)
    predict.assert_called_once_with(phase, driven)
    assert observation.read_data == (0 if edge else None)
    checker.finish()
