"""Fixed input-history checks for the inferred relations in the verification spec."""

from dataclasses import fields, replace
import re

import pytest

from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, ExpectedWindow, Feedback, Forward, Inputs, Phase

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


# The verification spec's D0 single-write vector and model discriminator table.
# Expected windows are fixed before calling the model and use no native observations.
D0_WRITE = Inputs(
    Command(array=0x2C, req=1, writeen=1, be=0xA5, addr=0x1A55,
            indata=(1 << 147) | 0x35, addr_rd=0x15A3),
    Feedback(data=3),
    Feedback(data=8),
)
IDLE = ExpectedWindow(Forward(), Forward(), ack=0, readback=None)
D0_CAPTURED = ExpectedWindow(
    Forward(array=0x2C, req=1, writeen=1, be=0xA5, addr=0x255,
            indata=(1 << 147) | 0x35, addr_rd=0x1A3),
    Forward(req=1, be=1, indata=0x35),
    ack=0,
    readback=0,
)
D0_WORD = (1 << 147) + 3
D1_WORD = (1 << 136) + 8
D1_NO_ENABLE = Inputs(
    Command(array=0x2D, req=1),
    Feedback(data=D0_WORD),
    Feedback(data=D1_WORD),
)
D1_SWITCHED = ExpectedWindow(
    Forward(req=1, be=0xA5, indata=(1 << 147) | 0x35),
    Forward(array=0x2D, req=1, be=1, addr=0x1A55, indata=0x35, addr_rd=0x15A3),
    ack=0,
    readback=D0_WORD,
)
D1_REPEATED = replace(D1_SWITCHED, readback=D1_WORD)
RESET_HOLD = ExpectedWindow(Forward(), Forward(), ack=0, readback=D1_WORD)
RESET_CLEAR = ExpectedWindow(Forward(), Forward(), ack=0, readback=0)


def _compare_window(phase, label, expected, prediction):
    for lane in ("lane0", "lane1"):
        for field in fields(Forward):
            want = getattr(getattr(expected, lane), field.name)
            got = getattr(getattr(prediction, lane), field.name)
            assert got == want, (
                f"{phase}/{label} {lane}.{field.name}: expected {want!r}, got {got!r}"
            )
    for name in ("ack", "readback", "checkpoints"):
        want = getattr(expected, name)
        got = getattr(prediction, name)
        assert got == want, f"{phase}/{label} {name}: expected {want!r}, got {got!r}"


def _expect(model, phase, label, inputs, expected):
    _compare_window(phase, label, expected, model.predict(phase, inputs))


def _reject(phase, label, field, expected, wrong_prediction):
    # Feed one frozen wrong answer through the same comparison as the positive window.
    diagnostic = re.escape(f"{phase}/{label} {field}: expected ")
    with pytest.raises(AssertionError, match=f"^{diagnostic}"):
        _compare_window(phase, label, expected, wrong_prediction)


def _establish_d1_readback(model):
    _expect(model, Phase.RISING, "capture_d0", D0_WRITE, D0_CAPTURED)
    _expect(model, Phase.RISING, "switch_to_d1", D1_NO_ENABLE, D1_SWITCHED)
    _expect(model, Phase.RISING, "repeat_d1", D1_NO_ENABLE, D1_REPEATED)


def test_d0_single_write_and_unknown_startup(l2_slice1_pipeline_pipeline_model):
    _expect(l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "idle", Inputs(), IDLE)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RESET_ASSERT, "idle_reset", Inputs(reset=1), IDLE)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RESET_RELEASE, "idle_release", Inputs(), IDLE)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "setup_d0", D0_WRITE, IDLE)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "capture_d0", D0_WRITE, D0_CAPTURED)
    _expect(
        l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "d0_ack",
        replace(D0_WRITE, lane0=Feedback(ack=1, data=3)), replace(D0_CAPTURED, ack=1),
    )

    _reject(Phase.RESET_ASSERT, "idle_reset", "readback", IDLE, replace(IDLE, readback=0))
    _reject(
        Phase.RISING, "capture_d0", "readback",
        D0_CAPTURED, replace(D0_CAPTURED, readback=3),
    )
    _reject(
        Phase.RISING, "capture_d0", "lane0.addr",
        D0_CAPTURED, replace(D0_CAPTURED, lane0=replace(D0_CAPTURED.lane0, addr=0x055)),
    )
    with pytest.raises(ValueError, match="lane0.addr: expected an unsigned 10-bit integer"):
        replace(D0_CAPTURED, lane0=replace(D0_CAPTURED.lane0, addr=0x1A55))


def test_switch_reads_previous_domain_and_zero_extends_d1(l2_slice1_pipeline_pipeline_model):
    _establish_d1_readback(l2_slice1_pipeline_pipeline_model)

    _reject(
        Phase.RISING, "switch_to_d1", "readback",
        D1_SWITCHED, replace(D1_SWITCHED, readback=D1_WORD),
    )
    _reject(
        Phase.RISING, "repeat_d1", "readback",
        D1_REPEATED, replace(D1_REPEATED, readback=(1 << 148) - (1 << 136) + 8),
    )


def test_live_ack_is_gated_by_sampled_request(l2_slice1_pipeline_pipeline_model):
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "capture_d0", D0_WRITE, D0_CAPTURED)
    # Cut-point pressure: D1 asserts ACK while only D0 is expanded.
    live_feedback = replace(
        D0_WRITE, command=replace(D0_WRITE.command, req=0), lane1=Feedback(ack=1, data=8),
    )
    before_rise = replace(D0_CAPTURED, ack=1)
    after_rise = replace(
        D0_CAPTURED, lane0=replace(D0_CAPTURED.lane0, req=0),
        lane1=replace(D0_CAPTURED.lane1, req=0),
    )
    _expect(l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "live_d1_ack", live_feedback, before_rise)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "sample_low_req", live_feedback, after_rise)

    _reject(
        Phase.BETWEEN_EDGES, "live_d1_ack", "ack",
        before_rise, replace(before_rise, ack=0),
    )
    _reject(Phase.RISING, "sample_low_req", "ack", after_rise, replace(after_rise, ack=1))


def test_reset_preserves_known_readback_until_active_held_reset_edge(l2_slice1_pipeline_pipeline_model):
    _establish_d1_readback(l2_slice1_pipeline_pipeline_model)
    reset_idle = Inputs(lane0=Feedback(data=D0_WORD), lane1=Feedback(data=D1_WORD), reset=1)
    reset_active = replace(reset_idle, command=Command(all=1))
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RESET_ASSERT, "assert_reset", reset_idle, RESET_HOLD)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "inactive_reset_edge", reset_idle, RESET_HOLD)
    _expect(
        l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "place_reset_command", reset_active, RESET_HOLD,
    )
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "active_reset_edge", reset_active, RESET_CLEAR)
    _expect(
        l2_slice1_pipeline_pipeline_model, Phase.RESET_RELEASE, "release_reset",
        replace(reset_active, reset=0), RESET_CLEAR,
    )

    _reject(Phase.RESET_ASSERT, "assert_reset", "readback", RESET_HOLD, RESET_CLEAR)
    _reject(Phase.RISING, "inactive_reset_edge", "readback", RESET_HOLD, RESET_CLEAR)
    _reject(Phase.RISING, "active_reset_edge", "readback", RESET_CLEAR, RESET_HOLD)


@pytest.mark.parametrize("leave_reset_asserted", [False, True], ids=["active", "held-reset"])
def test_model_fixture_starts_with_isolated_history(l2_slice1_pipeline_pipeline_model, leave_reset_asserted):
    _expect(l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "fresh_fixture", Inputs(), IDLE)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "capture_d0", D0_WRITE, D0_CAPTURED)

    # Intentionally leave different non-idle histories at case exit.
    d0_known = replace(D0_CAPTURED, readback=3)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "repeat_d0", D0_WRITE, d0_known)
    if leave_reset_asserted:
        _expect(
            l2_slice1_pipeline_pipeline_model, Phase.RESET_ASSERT, "leave_reset_held", Inputs(reset=1),
            replace(IDLE, readback=3),
        )


def test_rejected_predictions_preserve_history(l2_slice1_pipeline_pipeline_model):
    _establish_d1_readback(l2_slice1_pipeline_pipeline_model)
    with pytest.raises(ValueError, match="unexpected reset transition 0->1"):
        l2_slice1_pipeline_pipeline_model.predict(Phase.RISING, Inputs(reset=1))
    # Even an error during window construction must leave the old domain intact.
    with pytest.raises(TypeError, match="checkpoints: expected nonempty string names"):
        l2_slice1_pipeline_pipeline_model.predict(Phase.RISING, D0_WRITE, checkpoints=frozenset({""}))
    _expect(l2_slice1_pipeline_pipeline_model, Phase.BETWEEN_EDGES, "after_error", Inputs(), D1_REPEATED)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RISING, "retry_d0", D0_WRITE, replace(D0_CAPTURED, readback=8))


def test_broadcast_single_write_projections(l2_slice1_pipeline_pipeline_model):
    """Check the inferred S-PAYLOAD-CAPTURE table, edges 0 through 10."""
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RESET_ASSERT, "assert", Inputs(reset=1), IDLE)
    _expect(l2_slice1_pipeline_pipeline_model, Phase.RESET_RELEASE, "release", Inputs(), IDLE)
    checks = frozenset({"CK-PAYLOAD", "CK-WIDTH"})
    high, middle, top_d1 = 1 << 147, 1 << 137, 1 << 136
    command = Command(array=0x30, all=1, writeen=1, addr=0x1A55, addr_rd=0x15A3,
                      be=0x81, indata=high | middle | top_d1 | 1)
    # Fixed answers from the verification table and unsigned widths in ports.csv.
    lane0 = Forward(array=0x30, all=1, writeen=1, addr=0x255, addr_rd=0x1A3,
                    be=0x81, indata=high | middle | top_d1 | 1)
    lane1 = Forward(array=0x30, all=1, writeen=1, addr=0x1A55, addr_rd=0x15A3,
                    be=1, indata=top_d1 | 1)
    # Field, input XOR, new D0 value, new D1 value. Other fields must hold.
    changes = (
        ("addr", 0x400, 0x255, 0x1E55),
        ("addr", 1, 0x254, 0x1E54),
        ("addr_rd", 0x400, 0x1A3, 0x11A3),
        ("addr_rd", 1, 0x1A2, 0x11A2),
        ("be", 1, 0x80, 0),
        ("be", 0x80, 0, 0),
        ("indata", 1, high | middle | top_d1, top_d1),
        ("indata", top_d1, high | middle, 0),
        ("indata", middle, high, 0),
        ("indata", high, 0, 0),
    )
    windows = [ExpectedWindow(lane0, lane1, 0, 0, checks)]
    commands = [command]
    for name, mask, value0, value1 in changes:
        command = replace(command, **{name: getattr(command, name) ^ mask})
        commands.append(command)
        lane0 = replace(lane0, **{name: value0})
        lane1 = replace(lane1, **{name: value1})
        windows.append(ExpectedWindow(lane0, lane1, 0, 8, checks))

    for edge, (command, expected) in enumerate(zip(commands, windows, strict=True)):
        inputs = Inputs(command, Feedback(data=3), Feedback(data=8))
        prediction = l2_slice1_pipeline_pipeline_model.predict(Phase.RISING, inputs, checkpoints=checks)
        label = f"broadcast_{edge}"
        _compare_window(Phase.RISING, label, expected, prediction)

        # Wrong wiring takes input bit 137 for D1 bit 136 on every edge.
        miswired = (command.indata & (top_d1 - 1)) | ((command.indata & middle) >> 1)
        wrong = replace(expected, lane1=replace(expected.lane1, indata=miswired))
        if edge == 8:
            assert miswired == top_d1
            _reject(Phase.RISING, label, "lane1.indata", expected, wrong)
        else:
            _compare_window(Phase.RISING, label, expected, wrong)

    for edge, field, value in (
        (0, "lane0.writeen", 0),  # Decode as single select.
        (0, "readback", 8),      # Use the new domain.
        (1, "readback", 3),      # Give D0 priority on broadcast.
        (3, "lane1.addr_rd", 0x15A3),
        (5, "lane1.be", 1),
        (7, "lane1.indata", 0),
        (9, "lane0.indata", high | middle),
    ):
        expected = windows[edge]
        if field == "readback":
            wrong = replace(expected, readback=value)
        else:
            lane, name = field.split(".")
            changed = replace(getattr(expected, lane), **{name: value})
            wrong = replace(expected, **{lane: changed})
        _reject(Phase.RISING, f"broadcast_{edge}", field, expected, wrong)
