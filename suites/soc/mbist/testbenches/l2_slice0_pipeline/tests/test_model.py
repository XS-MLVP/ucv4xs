"""Fixed-answer, DUT-free controls for the L2Slice reference model and checker.

The hand-calculated vectors come from the sampling and model self-test tables
in docs/spec/verification/l2_slice0_pipeline.md. Timing and routing here
characterize this baseline. Bit projection and unsigned extension also have
independent arithmetic checks within the specified field widths.
"""

from dataclasses import replace
from unittest.mock import Mock

import pytest
from toffee import ScoreboardMismatch

from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import IncompleteObservations, LeafChecker, ObservationError
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.driver import encode_inputs
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.monitor import PinSnapshot
from suites.soc.mbist.testbenches.l2_slice0_pipeline.transactions import ChildResponse, Command, LeafInputs, ObservationId, Payload, Phase


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

READ_WORD = "mbist_outdata"
WIDE_BIT = 1 << 147
NARROW_BIT = 1 << 136
BOUNDARY_BIT = 1 << 137
PAYLOAD = Payload(0x16A5, 0x0D3C, 0xA5, WIDE_BIT + NARROW_BIT + 0x53)
COMMAND_FIELDS = ("array", "all", "req", "writeen", "readen", "addr", "addr_rd", "be", "indata")
CLEAR = (0, 0, 0, 0, 0, 0, 0, 0, 0)


def fixed_outputs(directory=CLEAR, data_storage=CLEAR, *, ack=0, word=None):
    outputs = {"mbist_ack": ack}
    for route, fields in enumerate((directory, data_storage)):
        outputs.update({
            f"toNextPipeline_{route}_{name}": value
            for name, value in zip(COMMAND_FIELDS, fields, strict=True)
        })
    if word is not None:
        outputs[READ_WORD] = word
    return outputs


# Fully specified output vectors. Keeping both command snapshots and the
# read word explicit lets a missed key fail just as a wrong pin value does.
FRESH = fixed_outputs()
FIRST = fixed_outputs(
    (0x1A, 0, 1, 1, 1, 0x2A5, 0x13C, 0xA5, WIDE_BIT + NARROW_BIT + 0x53),
    (0, 0, 1, 0, 0, 0, 0, 1, NARROW_BIT + 0x53),
    word=0,
)
DATA_SELECTED = fixed_outputs(
    (0, 0, 1, 0, 0, 0, 0, 0xA5, WIDE_BIT + NARROW_BIT + 0x53),
    (0x1B, 0, 1, 0, 0, 0x16A5, 0x0D3C, 1, NARROW_BIT + 0x53),
    word=WIDE_BIT + 0x12,
)
DIRECTORY_SELECTED = fixed_outputs(
    (0x1A, 0, 1, 0, 0, 0x2A5, 0x13C, 0xA5, WIDE_BIT + NARROW_BIT + 0x53),
    (0, 0, 1, 0, 0, 0, 0, 1, NARROW_BIT + 0x53),
    word=NARROW_BIT + 0x83,
)
RESET_HOLD = fixed_outputs(word=NARROW_BIT + 0x83)
RESET_ZERO = fixed_outputs(word=0)


def input_at_edge(number, command, *, reset=0, ack=(0, 0)):
    return LeafInputs(
        command=command,
        directory=ChildResponse(ack[0], WIDE_BIT + 0x10 + number),
        data_storage=ChildResponse(ack[1], NARROW_BIT + 0x80 + number),
        reset=reset,
    )


FIRST_EDGE = input_at_edge(1, Command(0x1A, request=1, write_enable=1, read_enable=1, payload=PAYLOAD))


def assert_fixed(observed, expected, sample):
    assert observed == expected, sample


def compare_model(model, sample, phase, frame, expected):
    assert_fixed(model.predict(phase, encode_inputs(frame)), expected, sample)


def compare_edge(model, sample, frame, before, after):
    compare_model(model, f"{sample}-", Phase.BEFORE_EDGE, frame, before)
    compare_model(model, f"{sample}+", Phase.EDGE, frame, after)


@pytest.mark.parametrize(
    "sample,expected,wrong",
    [
        ("early-word", FRESH, RESET_ZERO),
        ("zero-word-omitted", FIRST, {k: v for k, v in FIRST.items() if k != READ_WORD}),
        ("early-edge", FRESH, FIRST),
        ("low-ack-backpressure", FIRST, FRESH),
        ("exchange-addresses", FIRST, FIRST | {"toNextPipeline_0_addr": 0x13C,
                                              "toNextPipeline_0_addr_rd": 0x2A5}),
        ("unselected-payload-gated", FIRST, FIRST | {"toNextPipeline_1_be": 0,
                                                   "toNextPipeline_1_indata": 0}),
        ("new-route-0-to-1", DATA_SELECTED, DATA_SELECTED | {READ_WORD: NARROW_BIT + 0x82}),
        ("new-route-1-to-0", DIRECTORY_SELECTED, DIRECTORY_SELECTED | {READ_WORD: WIDE_BIT + 0x13}),
        ("previous-return-frame", DATA_SELECTED, DATA_SELECTED | {READ_WORD: WIDE_BIT + 0x11}),
        ("read-enable-gate", DATA_SELECTED, DATA_SELECTED | {READ_WORD: 0}),
        ("sign-extension", DIRECTORY_SELECTED,
         DIRECTORY_SELECTED | {READ_WORD: (0x7FF << 137) + NARROW_BIT + 0x83}),
        ("masked-array-alias", DIRECTORY_SELECTED, DIRECTORY_SELECTED | {"toNextPipeline_0_array": 0x11}),
        ("routed-ack", DIRECTORY_SELECTED | {"mbist_ack": 1}, DIRECTORY_SELECTED),
        ("current-request-ack", DIRECTORY_SELECTED | {"mbist_ack": 1}, DIRECTORY_SELECTED),
        ("asynchronous-word-clear", RESET_HOLD, RESET_ZERO),
        ("synchronous-command-clear", RESET_HOLD, DIRECTORY_SELECTED | {"mbist_ack": 1}),
        ("reset-blocks-active-word-write", RESET_ZERO, RESET_HOLD),
    ],
    ids=[
        "early-word", "zero-word-omitted", "early-edge", "low-ack-backpressure",
        "exchange-addresses", "unselected-payload-gated", "new-route-0-to-1",
        "new-route-1-to-0", "previous-return-frame", "read-enable-gate", "sign-extension",
        "masked-array-alias", "routed-ack", "current-request-ack", "asynchronous-word-clear",
        "synchronous-command-clear", "reset-blocks-active-word-write",
    ],
)
def test_fixed_answers_reject_wrong_rules(sample, expected, wrong):
    """Use the same full-map assertion for a frozen wrong prediction as for LeafModel."""
    with pytest.raises(AssertionError, match=sample):
        assert_fixed(wrong, expected, sample)


@pytest.mark.parametrize("active_while_reset", [False, True], ids=["hold-word", "clear-word"])
def test_model_phase_history_and_reset(l2_slice0_pipeline_reference_model, active_while_reset):
    for label, frame in (
        ("initial W with live inputs", FIRST_EDGE),
        ("reset assertion W", replace(FIRST_EDGE, reset=1)),
        ("reset release W", FIRST_EDGE),
    ):
        compare_model(l2_slice0_pipeline_reference_model, label, Phase.WINDOW, frame, FRESH)
    compare_edge(l2_slice0_pipeline_reference_model, "E1", FIRST_EDGE, FRESH, FIRST)

    second = input_at_edge(2, Command(0x1B, request=1))
    third = input_at_edge(3, Command(0x1A, request=1))
    compare_edge(l2_slice0_pipeline_reference_model, "E2", second, FIRST, DATA_SELECTED)
    compare_edge(l2_slice0_pipeline_reference_model, "E3", third, DATA_SELECTED, DIRECTORY_SELECTED)

    outside = input_at_edge(4, Command(0x31, request=1))
    compare_edge(l2_slice0_pipeline_reference_model, "E4", outside, DIRECTORY_SELECTED, DIRECTORY_SELECTED)
    high_ack = replace(outside, data_storage=replace(outside.data_storage, ack=1))
    idle = replace(high_ack, command=Command())
    live_ack = DIRECTORY_SELECTED | {"mbist_ack": 1}
    compare_model(l2_slice0_pipeline_reference_model, "unselected ACK W", Phase.WINDOW, high_ack, live_ack)
    compare_model(l2_slice0_pipeline_reference_model, "request withdrawal W", Phase.WINDOW, idle, live_ack)

    compare_model(l2_slice0_pipeline_reference_model, "stable reset assertion W", Phase.WINDOW, replace(idle, reset=1), RESET_HOLD)
    compare_edge(
        l2_slice0_pipeline_reference_model, "E5", input_at_edge(5, Command(), reset=1, ack=(0, 1)), RESET_HOLD, RESET_HOLD
    )

    # Give recovery the same vectors in both cases. The extra reset edge uses
    # vector 6; recovery vectors 7 and 8 keep a fixed expected low byte.
    after_reset = RESET_HOLD
    if active_while_reset:
        reset_broadcast = input_at_edge(6, Command(0x31, broadcast=1), reset=1, ack=(0, 1))
        compare_edge(l2_slice0_pipeline_reference_model, "active reset E6", reset_broadcast, RESET_HOLD, RESET_ZERO)
        after_reset = RESET_ZERO

    recover = input_at_edge(7, Command(0x1B, request=1), ack=(0, 1))
    first_recovery = fixed_outputs(
        (0, 0, 1, 0, 0, 0, 0, 0, 0), (0x1B, 0, 1, 0, 0, 0, 0, 0, 0), ack=1, word=0
    )
    compare_model(l2_slice0_pipeline_reference_model, "release with active input W", Phase.WINDOW, recover, after_reset)
    compare_edge(l2_slice0_pipeline_reference_model, "first recovery", recover, after_reset, first_recovery)
    second_recovery = fixed_outputs(
        (0x1A, 0, 1, 0, 0, 0, 0, 0, 0), (0, 0, 1, 0, 0, 0, 0, 0, 0), word=NARROW_BIT + 0x88
    )
    compare_edge(
        l2_slice0_pipeline_reference_model, "second recovery", input_at_edge(8, Command(0x1A, request=1)),
        first_recovery | {"mbist_ack": 0}, second_recovery,
    )


@pytest.mark.parametrize("extra_wide_bit", [0, BOUNDARY_BIT], ids=["base", "bit-137"])
def test_low_request_broadcast_slices_and_isolates_history(l2_slice0_pipeline_reference_model, extra_wide_bit):
    payload = replace(PAYLOAD, write_data=PAYLOAD.write_data ^ extra_wide_bit)
    command = Command(0x31, broadcast=1, write_enable=1, read_enable=1, payload=payload)
    frame = input_at_edge(1, command, ack=(1, 1))
    expected = fixed_outputs(
        (0x11, 1, 0, 1, 1, 0x2A5, 0x13C, 0xA5, WIDE_BIT + NARROW_BIT + extra_wide_bit + 0x53),
        (0x31, 1, 0, 1, 1, 0x16A5, 0x0D3C, 1, NARROW_BIT + 0x53),
        word=0,
    )
    # Each parameter instance starts with fresh state, even when previous
    # tests established a word. Nothing in the marked tests loads a DUT.
    compare_model(l2_slice0_pipeline_reference_model, "fresh broadcast W", Phase.WINDOW, frame, FRESH)
    compare_edge(l2_slice0_pipeline_reference_model, "broadcast E1", frame, FRESH, expected)


@pytest.mark.parametrize("phase", [Phase.WINDOW, Phase.EDGE], ids=["reported-too-soon", "omitted-at-zero"])
def test_checker_enforces_read_word_domain(l2_slice0_pipeline_reference_model, monkeypatch, phase):
    driven = encode_inputs(FIRST_EDGE)
    low = PinSnapshot(0, driven, RESET_ZERO)
    high = PinSnapshot(1, driven, FIRST)
    checker = LeafChecker(capture=False, model=l2_slice0_pipeline_reference_model)
    edge = phase is Phase.EDGE
    occurrence = 2 if edge else 1
    if edge:
        early = ObservationId("fixed-read-domain", 0, 1, Phase.BEFORE_EDGE, 1)
        checker.expect(early)
        assert checker.observe(early, driven, low).read_data is None

    identity = ObservationId("fixed-read-domain", 0, int(edge), phase, occurrence)
    checker.expect(identity)
    if edge:
        wrong_fields = {name: value for name, value in FIRST.items() if name != READ_WORD}
    else:
        wrong_fields = RESET_ZERO

    predict = Mock(return_value=wrong_fields)

    sample = high if edge else low
    before = low if edge else None
    with monkeypatch.context() as patch:
        patch.setattr(l2_slice0_pipeline_reference_model, "predict", predict)
        with pytest.raises(ObservationError, match="unexpected model fields .*mbist_outdata"):
            checker.observe(identity, driven, sample, before=before)
        predict.assert_called_once_with(phase, driven)
        with pytest.raises(IncompleteObservations, match="unsettled"):
            checker.finish()

    observation = checker.observe(identity, driven, sample, before=before)
    assert observation.read_data == (0 if edge else None)
    checker.finish()


@pytest.mark.parametrize("bad_sample", ["window", "edge-before", "edge-after"])
def test_checker_rejects_drive_mismatch_before_prediction(l2_slice0_pipeline_reference_model, monkeypatch, bad_sample):
    driven = encode_inputs(FIRST_EDGE)
    low = PinSnapshot(0, driven, RESET_ZERO)
    high = PinSnapshot(1, driven, FIRST)
    checker = LeafChecker(capture=False, model=l2_slice0_pipeline_reference_model)

    edge = bad_sample != "window"
    if edge:
        early = ObservationId("fixed-input-mismatch", 0, 1, Phase.BEFORE_EDGE, 1)
        checker.expect(early)
        assert checker.observe(early, driven, low).read_data is None

    phase = Phase.EDGE if edge else Phase.WINDOW
    identity = ObservationId("fixed-input-mismatch", 0, int(edge), phase, 2 if edge else 1)
    checker.expect(identity)
    sample = high if edge else low
    before = low if edge else None
    wrong_input = driven | {"mbist_req": 0}
    bad_main = sample if bad_sample == "edge-before" else replace(sample, inputs=wrong_input)
    bad_before = replace(low, inputs=wrong_input) if bad_sample == "edge-before" else before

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
