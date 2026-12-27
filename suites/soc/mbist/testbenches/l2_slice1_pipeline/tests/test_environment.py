"""Facility controls against the registered native DUT."""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice1_pipeline.checker import OutstandingWindows, WindowMismatch
from suites.soc.mbist.testbenches.l2_slice1_pipeline.env.bundle import BindingError, ClaimError, check_native_ports, probe_bundle
from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, ExpectedWindow, Feedback, Forward, Inputs, Phase

pytestmark = [pytest.mark.envcheck, pytest.mark.selftest]


def test_bundle_binds_accepted_export(l2_slice1_pipeline_native_dut):
    assert check_native_ports(l2_slice1_pipeline_native_dut) == 35


def test_bundle_rejects_missing_field(l2_slice1_pipeline_native_dut):
    with pytest.raises(BindingError, match="reset: missing native pin binding"):
        probe_bundle(l2_slice1_pipeline_native_dut, "missing reset")


@pytest.mark.parametrize(("fault", "message"), [
    ("wrong width", "mbist_addr: expected width 13, got 12"),
    ("wrong direction", "mbist_ack: expected output"),
    ("alias", "toNextPipeline_0_all: inconsistent native pin binding"),
])
def test_bundle_rejects_incompatible_export(l2_slice1_pipeline_native_dut, fault, message):
    with pytest.raises(BindingError, match=message):
        probe_bundle(l2_slice1_pipeline_native_dut, fault)


def test_bundle_rejects_duplicate_claim(l2_slice1_pipeline_native_dut):
    with pytest.raises(ClaimError, match="clock: already claimed by execution"):
        probe_bundle(l2_slice1_pipeline_native_dut, "duplicate clock")


# Fixed facility vectors from the verification spec's phased window and
# old-domain comparisons. These are input-side answers for an inferred leaf
# relation. The later reference model owns general expected generation.
DATA_148 = (1 << 147) | (1 << 136) | 0x35
DATA_137 = (1 << 136) | 0x35
WORD_0 = (1 << 147) | 3
WORD_1 = (1 << 136) | 8
CK_FORWARD = frozenset({"CK-SELECT", "CK-PAYLOAD", "CK-WIDTH", "CK-REQ", "CK-ACK"})

FIRST = Inputs(
    Command(array=0x2C, req=1, writeen=1, be=0xA5, addr=0x1A55,
            indata=DATA_148, readen=1, addr_rd=0x15A3),
    Feedback(data=WORD_0),
    Feedback(data=WORD_1),
)
FIRST_EXPECTED = ExpectedWindow(
    Forward(array=0x2C, req=1, writeen=1, be=0xA5, addr=0x255,
            indata=DATA_148, readen=1, addr_rd=0x1A3),
    Forward(req=1, be=1, indata=DATA_137), 0, checkpoints=CK_FORWARD,
)
SWITCH = replace(FIRST, command=replace(FIRST.command, array=0x2D),
                 lane1=Feedback(ack=1, data=WORD_1))
SWITCH_EXPECTED = ExpectedWindow(
    Forward(req=1, be=0xA5, indata=DATA_148),
    Forward(array=0x2D, req=1, writeen=1, be=1, addr=0x1A55,
            indata=DATA_137, readen=1, addr_rd=0x15A3),
    1, WORD_0, CK_FORWARD | {"CK-RETURN"},
)


async def test_phased_positive_control(l2_slice1_pipeline_env, request):
    startup = await l2_slice1_pipeline_env.observe(Phase.BETWEEN_EDGES, Inputs(),
                                ExpectedWindow(Forward(), Forward(), 0))
    first = await l2_slice1_pipeline_env.observe(Phase.RISING, FIRST, FIRST_EXPECTED)
    ack = await l2_slice1_pipeline_env.observe(Phase.BETWEEN_EDGES, replace(FIRST, lane1=SWITCH.lane1),
                            replace(FIRST_EXPECTED, ack=1, checkpoints={"CK-ACK"}))
    switched = await l2_slice1_pipeline_env.observe(Phase.RISING, SWITCH, SWITCH_EXPECTED)
    sampled_d1 = await l2_slice1_pipeline_env.observe(Phase.RISING, SWITCH,
                                   replace(SWITCH_EXPECTED, readback=WORD_1))
    reset_expected = ExpectedWindow(Forward(), Forward(), 0, WORD_1,
                                    {"CK-RESET", "CK-RETURN"})
    asserted = await l2_slice1_pipeline_env.observe(Phase.RESET_ASSERT, replace(SWITCH, reset=1), reset_expected)
    released = await l2_slice1_pipeline_env.observe(Phase.RESET_RELEASE, SWITCH, reset_expected)
    l2_slice1_pipeline_env.finish()

    series = (startup, first, ack, switched, sampled_d1, asserted, released)
    assert [(w.before.rises, w.after.rises) for w in series] == [
        (0, 0), (0, 1), (1, 1), (1, 2), (2, 3), (3, 3), (3, 3),
    ]
    assert [len(w.compared_outputs) for w in series] == [19, 19, 19, 20, 20, 20, 20]
    assert all("CK-STABLE" in w.matched for w in series)
    select, _, _, returned, _ = l2_slice1_pipeline_env.coverage_groups
    assert select.point_coverage("stable_phase") == 100.0
    assert returned.point_coverage("old_domain_read") == 100.0
    request.node.user_properties.append((
        "checked_windows", "W:unknown,rise:D0,W:ACK,rise:old-D0,"
        "rise:old-D1,async-assert:hold,async-release:hold",
    ))


async def test_wrong_old_domain_detected_at_return_compare(l2_slice1_pipeline_env, request):
    await l2_slice1_pipeline_env.observe(Phase.RISING, FIRST, FIRST_EXPECTED)
    reports = tuple(group.report() for group in l2_slice1_pipeline_env.coverage_groups)
    with pytest.raises(WindowMismatch, match=r"window 2/rising CK-RETURN\.word:") as caught:
        await l2_slice1_pipeline_env.observe(Phase.RISING, SWITCH, replace(SWITCH_EXPECTED, readback=WORD_1))
    assert f"expected {WORD_1}, actual {WORD_0}" in str(caught.value)
    assert tuple(group.report() for group in l2_slice1_pipeline_env.coverage_groups) == reports
    with pytest.raises(OutstandingWindows, match="local comparison outstanding: 2/rising"):
        l2_slice1_pipeline_env.finish()
    request.node.user_properties.append(("rejected_expected", str(caught.value)))


async def test_missing_completion_detected_at_finish(l2_slice1_pipeline_env, request):
    await l2_slice1_pipeline_env.observe(Phase.RISING, FIRST, FIRST_EXPECTED)
    reports = tuple(group.report() for group in l2_slice1_pipeline_env.coverage_groups)
    await l2_slice1_pipeline_env.probe_uncompleted_window(Phase.RISING, SWITCH)
    with pytest.raises(OutstandingWindows, match="local comparison outstanding: 2/rising") as caught:
        l2_slice1_pipeline_env.finish()
    assert tuple(group.report() for group in l2_slice1_pipeline_env.coverage_groups) == reports
    request.node.user_properties.append(("rejected_completion", str(caught.value)))


@pytest.mark.parametrize("fault", ["none", "early-sample", "short-address", "short-data"])
async def test_first_rise_discriminators(l2_slice1_pipeline_env, l2_slice1_pipeline_pipeline_model, monkeypatch, request, fault):
    """Compare a fixed single write, changing only one observation or prediction."""
    from suites.soc.mbist.testbenches.l2_slice1_pipeline.env.monitor import Monitor

    inputs = replace(FIRST, command=replace(FIRST.command, readen=0))
    expected = l2_slice1_pipeline_pipeline_model.predict(Phase.RISING, inputs, checkpoints=CK_FORWARD)
    # Fixed answers precede any native observation. The reset history selects
    # neither feedback word on this first edge.
    assert expected == replace(
        FIRST_EXPECTED, lane0=replace(FIRST_EXPECTED.lane0, readen=0), readback=0,
    )
    if fault == "none":
        result = await l2_slice1_pipeline_env.offer(inputs, expected)
        assert (result.serial, result.rises, result.readback) == (1, 1, 0)
        assert (result.lane0, result.lane1) == (expected.lane0, expected.lane1)
        l2_slice1_pipeline_env.finish()
        return

    if fault == "early-sample":
        rising = Monitor.rising

        async def return_early_snapshot(monitor):
            before = monitor.snapshot()
            await rising(monitor)
            return before

        monkeypatch.setattr(Monitor, "rising", return_early_snapshot)
        diagnostic = "CK-STABLE.phase: expected (0, 1, 1, 0), actual (0, 0, 0, 0)"
    elif fault == "short-address":
        # Losing bit 9 in a nine-bit projection still fits the ten-bit field.
        expected = replace(expected, lane0=replace(expected.lane0, addr=0x55))
        diagnostic = "expected 85, actual 597"
    else:
        # A 136-bit projection incorrectly drops the top retained data bit.
        expected = replace(expected, lane1=replace(expected.lane1, indata=0x35))
        diagnostic = f"expected 53, actual {DATA_137}"

    reports = tuple(group.report() for group in l2_slice1_pipeline_env.coverage_groups)
    with pytest.raises(WindowMismatch) as caught:
        await l2_slice1_pipeline_env.offer(inputs, expected)
    assert str(caught.value).startswith("window 1/rising ")
    assert str(caught.value).endswith(diagnostic)
    assert tuple(group.report() for group in l2_slice1_pipeline_env.coverage_groups) == reports
    with pytest.raises(OutstandingWindows, match="local comparison outstanding: 1/rising"):
        l2_slice1_pipeline_env.finish()
    request.node.user_properties.append(("rejected_window", str(caught.value)))
