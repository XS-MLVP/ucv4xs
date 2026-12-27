"""CK-SIDE-SAMPLE fixed answers and discrimination controls without a DUT."""

from dataclasses import replace
from re import escape
from types import SimpleNamespace

import pytest

from suites.cache.l2.testbenches.l2top.checker import IrqChecker
from suites.cache.l2.testbenches.l2top.coverage import IrqWindow, L2TopCoverage
from suites.cache.l2.testbenches.l2top.transactions import IrqLevels


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Literal column names and answers in docs/spec/verification/l2top.md,
# "模型自检样本" under CK-SIDE-SAMPLE. P-SIDEBAND supplies the stable-window
# property. These answers do not use the model, observed pins, or RTL order.
LANES = ("nmi_0", "nmi_1", "plic_0", "plic_1", "debug", "clint_0", "clint_1")
ANSWERS = {
    ():                     (0, 0, 0, 0, 0, 0, 0),
    ("nmi_0",):             (1, 0, 0, 0, 0, 0, 0),
    ("nmi_1",):             (0, 1, 0, 0, 0, 0, 0),
    ("plic_0",):            (0, 0, 1, 0, 0, 0, 0),
    ("plic_1",):            (0, 0, 0, 1, 0, 0, 0),
    ("debug",):             (0, 0, 0, 0, 1, 0, 0),
    ("clint_0",):           (0, 0, 0, 0, 0, 1, 0),
    ("clint_1",):           (0, 0, 0, 0, 0, 0, 1),
    ("nmi_0", "nmi_1"):     (1, 1, 0, 0, 0, 0, 0),
    ("plic_0", "clint_1"):  (0, 0, 1, 0, 0, 0, 1),
}
OVERLAPS = {
    "same_family": ("nmi_0", "nmi_1"),
    "cross_family": ("plic_0", "clint_1"),
}


def _literal_answer(asserted):
    return dict(zip(LANES, ANSWERS[asserted], strict=True))


def _check_prediction(predict, asserted):
    expected = _literal_answer(asserted)
    actual = predict(IrqLevels(asserted))
    differences = {
        lane: (expected.get(lane), actual.get(lane))
        for lane in sorted(expected.keys() | actual.keys())
        if lane not in expected or lane not in actual or expected[lane] != actual[lane]
    }
    assert not differences, f"{asserted!r}: {differences!r}"


@pytest.mark.parametrize("asserted", ANSWERS, ids=lambda lanes: "+".join(lanes) or "low")
def test_irq_model_literal_answer(l2top_reference_model, asserted):
    _check_prediction(l2top_reference_model, asserted)


def test_irq_model_answer_isolation(l2top_reference_model):
    prior = l2top_reference_model(IrqLevels(("nmi_0",)))
    prior["nmi_0"] = 0
    prior["clint_1"] = 1
    _check_prediction(l2top_reference_model, ("nmi_0",))
    _check_prediction(l2top_reference_model, ())


@pytest.mark.parametrize(
    "command",
    [
        pytest.param({"asserted": ("nmi_0",)}, id="dict"),
        pytest.param(SimpleNamespace(asserted=("nmi_0",)), id="asserted-attribute"),
    ],
)
def test_irq_model_requires_command(l2top_reference_model, command):
    with pytest.raises(TypeError, match="requires IrqLevels"):
        l2top_reference_model(command)


def _level_windows(lane):
    # Phase, frozen command, sample edge, and last drive edge.
    return (
        ("baseline", (), 0, 0),
        ("asserted", (lane,), 0, 0),
        ("held_across_edge", (lane,), 1, 0),
        ("cleared", (), 1, 1),
    )


def _overlap_windows(first, second):
    return (
        ("baseline", (), 0, 0),
        ("first", (first,), 0, 0),
        ("overlap", (first, second), 0, 0),
        ("overlap_held_across_edge", (first, second), 1, 0),
        ("remaining", (second,), 1, 1),
        ("cleared", (), 1, 1),
    )


def _new_history(selection):
    coverage = L2TopCoverage(capture=False)
    if selection in OVERLAPS:
        return coverage.start_irq_overlap(selection), _overlap_windows(*OVERLAPS[selection])
    return coverage.start_irq_level(selection), _level_windows(selection)


def _make_window(history, phase, asserted, edge, drive_edge):
    command = IrqLevels(asserted)
    history.validate_command(phase, command.asserted, hold=edge != drive_edge)
    bits = ANSWERS[asserted]
    return command, IrqWindow(
        inputs=bits, outputs=bits, epoch=1, edge=edge, drive_edge=drive_edge,
    )


@pytest.mark.parametrize("selection", (*LANES, *OVERLAPS))
def test_irq_model_and_checker_legal_history(l2top_reference_model, selection):
    history, windows = _new_history(selection)
    checker = IrqChecker()
    for phase, asserted, edge, drive_edge in windows:
        _check_prediction(l2top_reference_model, asserted)
        command, window = _make_window(history, phase, asserted, edge, drive_edge)
        completed = checker.check_window(history, phase, window, command)
        assert completed.phase == phase
        assert completed.offered == asserted
        assert completed.accepted and completed.completed
    history.finish()


def test_irq_checker_keeps_actual_width_separate_from_spec_width():
    history, windows = _new_history("nmi_0")
    checker = IrqChecker()
    phase, asserted, edge, drive_edge = windows[0]
    command, window = _make_window(history, phase, asserted, edge, drive_edge)
    narrow_input = replace(window, input_widths=(0,) + window.input_widths[1:])
    with pytest.raises(AssertionError, match=r"(?s)CK-SIDE-SAMPLE Tile widths.*nmi_0"):
        checker.check_window(history, phase, narrow_input, command)

    # A rejected width is not an accepted observation; the same phase remains available.
    completed = checker.check_window(history, phase, window, command)
    assert completed.input_widths == (1,) * 7
    assert completed.completed

    history, windows = _new_history("nmi_0")
    checker = IrqChecker()
    phase, asserted, edge, drive_edge = windows[0]
    command, window = _make_window(history, phase, asserted, edge, drive_edge)
    narrow_output = replace(window, output_widths=(0,) + window.output_widths[1:])
    with pytest.raises(AssertionError, match=r"(?s)CK-SIDE-SAMPLE core widths.*nmi_0"):
        checker.check_window(history, phase, narrow_output, command)
    with pytest.raises(AssertionError, match=r"uncompared windows=\('baseline',\)"):
        history.finish()


def _swap_lanes(command, first, second):
    answer = _literal_answer(command.asserted)
    answer[first], answer[second] = answer[second], answer[first]
    return answer


def _swap_nmi(command):
    return _swap_lanes(command, "nmi_0", "nmi_1")


def _swap_plic(command):
    return _swap_lanes(command, "plic_0", "plic_1")


def _invert_debug(command):
    answer = _literal_answer(command.asserted)
    answer["debug"] ^= 1
    return answer


def _add_clint(command):
    answer = _literal_answer(command.asserted)
    answer["clint_1"] = 1
    return answer


@pytest.mark.parametrize(
    "wrong_model,asserted,differences",
    [
        pytest.param(_swap_nmi, ("nmi_0",), {"nmi_0": (1, 0), "nmi_1": (0, 1)}, id="nmi-swap"),
        pytest.param(_swap_plic, ("plic_0",), {"plic_0": (1, 0), "plic_1": (0, 1)}, id="plic-swap"),
        pytest.param(_invert_debug, ("debug",), {"debug": (1, 0)}, id="debug-inverted-high"),
        pytest.param(_invert_debug, (), {"debug": (0, 1)}, id="debug-inverted-low"),
        pytest.param(_add_clint, ("nmi_0",), {"clint_1": (0, 1)}, id="extra-clint"),
    ],
)
def test_irq_literal_oracle_rejects_wrong_model(l2top_reference_model, wrong_model, asserted, differences):
    _check_prediction(l2top_reference_model, asserted)
    with pytest.raises(AssertionError, match=escape(f"{asserted!r}: {differences!r}")):
        _check_prediction(wrong_model, asserted)


def test_irq_literal_oracle_rejects_previous_window_model(l2top_reference_model):
    previous = ()

    def delayed(command):
        nonlocal previous
        answer = _literal_answer(previous)
        previous = command.asserted
        return answer

    lagged_lanes = {
        "first": {"plic_0": (1, 0)},
        "overlap": {"clint_1": (1, 0)},
        "remaining": {"plic_0": (0, 1)},
        "cleared": {"clint_1": (0, 1)},
    }
    for phase, asserted, _, _ in _overlap_windows("plic_0", "clint_1"):
        _check_prediction(l2top_reference_model, asserted)
        if phase in lagged_lanes:
            error = escape(f"{asserted!r}: {lagged_lanes[phase]!r}")
            with pytest.raises(AssertionError, match=error):
                _check_prediction(delayed, asserted)
        else:
            _check_prediction(delayed, asserted)


@pytest.mark.parametrize(
    "selection,bad_phase,wrong_outputs,lane",
    [
        pytest.param("nmi_0", "asserted", ANSWERS[("nmi_1",)], "nmi_0", id="nmi-swap"),
        pytest.param("plic_0", "asserted", ANSWERS[("plic_1",)], "plic_0", id="plic-swap"),
        pytest.param("debug", "asserted", ANSWERS[()], "debug", id="debug-inverted"),
        pytest.param("nmi_0", "asserted", (1, 0, 0, 0, 0, 0, 1), "clint_1", id="extra-clint"),
        pytest.param(
            "cross_family", "remaining", ANSWERS[("plic_0", "clint_1")],
            "plic_0", id="stale-after-hold",
        ),
    ],
)
def test_irq_checker_rejects_wrong_core_snapshot(selection, bad_phase, wrong_outputs, lane):
    history, windows = _new_history(selection)
    checker = IrqChecker()
    for phase, asserted, edge, drive_edge in windows:
        command, window = _make_window(history, phase, asserted, edge, drive_edge)
        if phase == bad_phase:
            error = rf"(?s)CK-SIDE-SAMPLE core levels.*{lane}"
            with pytest.raises(AssertionError, match=error):
                checker.check_window(history, phase, replace(window, outputs=wrong_outputs), command)
        else:
            checker.check_window(history, phase, window, command)

    error = escape(f"next IRQ phase=None, uncompared windows={(bad_phase,)!r}")
    with pytest.raises(AssertionError, match=error):
        history.finish()


def test_irq_checker_rejects_matching_wrong_tile_and_core():
    history, windows = _new_history("nmi_0")
    checker = IrqChecker()
    for phase, asserted, edge, drive_edge in windows:
        command, window = _make_window(history, phase, asserted, edge, drive_edge)
        if phase == "asserted":
            wrong_bits = ANSWERS[("nmi_1",)]
            wrong = replace(window, inputs=wrong_bits, outputs=wrong_bits)
            with pytest.raises(AssertionError, match=r"(?s)CK-SIDE-SAMPLE Tile drive.*nmi_0"):
                checker.check_window(history, phase, wrong, command)

        # Tile rejection must leave the phase available for the correct snapshot.
        checker.check_window(history, phase, window, command)
    history.finish()
