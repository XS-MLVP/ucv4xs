"""Exercise fixed basic transactions and public API admission through the native env."""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice1_pipeline.checker import OutstandingWindows
from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, ExpectedWindow, Feedback, Forward, Inputs, Phase, WindowResult


def _check_result(result, serial, phase, rises, expected):
    """Verify that the API delivers the same fields checked at the sampling point."""
    assert result == WindowResult(
        serial, phase, rises, expected.lane0, expected.lane1, expected.ack, expected.readback,
    )


def _d0_command():
    return Command(
        array=0x2C, all=0, req=1, writeen=1, readen=0, be=0xA5,
        addr=0x1A55, indata=(1 << 147) | 0x35, addr_rd=0x15A3,
    )


@pytest.mark.api
@pytest.mark.scenario("S-DOMAINS", "S-REQ", "S-ACK", "S-RETURN-GATES")
async def test_d0_single_write_api(l2_slice1_pipeline_env):
    """Compare the first n+ window and stable feedback against fixed input history."""
    await _check_d0_write(l2_slice1_pipeline_env)


@pytest.mark.api
@pytest.mark.scenario("S-DOMAINS", "S-REQ", "S-ACK", "S-RETURN-GATES")
@pytest.mark.parametrize('l2_slice1_pipeline_native_dut', ["asserted"], indirect=True)
async def test_d0_after_asserted_start(l2_slice1_pipeline_env):
    """Check the same post-reset transaction after starting with reset asserted."""
    await _check_d0_write(l2_slice1_pipeline_env)


@pytest.mark.api
@pytest.mark.scenario("S-DOMAINS", "S-REQ", "S-ACK", "S-RETURN-GATES")
async def test_public_api_rejects_bad_admission_before_time(l2_slice1_pipeline_env):
    """Reject malformed admission and leave the next legal window at serial one."""
    whole_ack = Feedback(ack=1, data=3)
    quiet_lane0 = Feedback(ack=0, data=3)
    quiet_lane1 = Feedback(ack=0, data=8)
    idle = ExpectedWindow(Forward(), Forward(), ack=0)
    command = _d0_command()
    legal = Inputs(command=command, lane0=quiet_lane0, lane1=quiet_lane1, reset=0)

    # Python/dataclass boundaries reject unknown or incomplete expectations;
    # type and width guards reject values that cannot map to the 35 pins.
    with pytest.raises(TypeError, match="typo"):
        Inputs(command=command, lane0=quiet_lane0, lane1=quiet_lane1, reset=0, typo=1)
    with pytest.raises(TypeError, match="ack"):
        ExpectedWindow(lane0=Forward(), lane1=Forward())
    with pytest.raises(TypeError, match="command"):
        Inputs(command=object(), lane0=quiet_lane0, lane1=quiet_lane1, reset=0)
    with pytest.raises(ValueError, match=r"command\.array"):
        replace(command, array=0x40)
    with pytest.raises(ValueError, match="ack"):
        Feedback(ack=2, data=0)
    with pytest.raises(ValueError, match=r"lane 1 data"):
        replace(legal, lane1=Feedback(ack=0, data=1 << 137))
    with pytest.raises(ValueError, match="reset"):
        replace(legal, reset=2)

    # Ordinary admission rejects out-of-domain, conflicting, and unavailable
    # response histories before any checker offer or clock transition.
    rejected = (
        (replace(legal, command=replace(command, array=0x22)),
         "outside the local domain"),
        (replace(legal, command=replace(command, all=1, req=0, array=0x35)),
         "outside the local domain"),
        (replace(legal, command=replace(command, readen=1)),
         "simultaneous read and write"),
        (replace(legal, lane0=whole_ack, lane1=Feedback(ack=1, data=8)),
         "simultaneous ACK levels"),
        (replace(legal, lane0=whole_ack), "no established selection"),
    )
    for inputs, message in rejected:
        with pytest.raises(ValueError, match=message):
            await l2_slice1_pipeline_env.offer(inputs, idle)
    with pytest.raises(ValueError, match="expected.readback is required"):
        await l2_slice1_pipeline_env.offer(legal, idle)
    with pytest.raises(ValueError, match="unexpected reset transition 0->0"):
        await l2_slice1_pipeline_env.release_reset(idle)
    with pytest.raises(OutstandingWindows, match="finish requires at least one"):
        l2_slice1_pipeline_env.finish()

    # No rejected admission consumed a serial, rise, or response obligation.
    lane0 = Forward(
        array=0x2C, all=0, req=1, writeen=1, readen=0, be=0xA5, addr=0x255,
        indata=(1 << 147) | 0x35, addr_rd=0x1A3,
    )
    lane1 = Forward(
        array=0, all=0, req=1, writeen=0, readen=0, be=1, addr=0,
        indata=0x35, addr_rd=0,
    )
    checkpoints = frozenset({
        "CK-SELECT", "CK-PAYLOAD", "CK-WIDTH", "CK-REQ", "CK-ACK", "CK-RETURN",
    })
    expected = ExpectedWindow(lane0, lane1, ack=0, readback=0, checkpoints=checkpoints)
    result = await l2_slice1_pipeline_env.offer(legal, expected)
    _check_result(result, 1, Phase.RISING, 1, expected)
    l2_slice1_pipeline_env.finish()


async def _check_d0_write(l2_slice1_pipeline_env):
    idle = ExpectedWindow(Forward(), Forward(), ack=0)
    asserted = await l2_slice1_pipeline_env.assert_reset(idle)
    _check_result(asserted, 1, Phase.RESET_ASSERT, 0, idle)
    released = await l2_slice1_pipeline_env.release_reset(idle)
    _check_result(released, 2, Phase.RESET_RELEASE, 0, idle)

    data = (1 << 147) | 0x35
    inputs = Inputs(
        command=Command(
            array=0x2C, req=1, writeen=1, be=0xA5, addr=0x1A55,
            indata=data, readen=0, addr_rd=0x15A3,
        ),
        lane0=Feedback(data=3),
        lane1=Feedback(data=8),
    )
    placed = await l2_slice1_pipeline_env.drive(inputs, idle)
    _check_result(placed, 3, Phase.BETWEEN_EDGES, 0, idle)

    lane0 = Forward(
        array=0x2C, req=1, writeen=1, be=0xA5, addr=0x255,
        indata=data, readen=0, addr_rd=0x1A3,
    )
    lane1 = Forward(req=1, be=1, indata=0x35)
    checkpoints = frozenset({
        "CK-SELECT", "CK-PAYLOAD", "CK-WIDTH", "CK-REQ", "CK-ACK", "CK-RETURN",
    })
    first_response = ExpectedWindow(lane0, lane1, ack=0, readback=0, checkpoints=checkpoints)
    feedback_response = ExpectedWindow(lane0, lane1, ack=1, readback=0, checkpoints=checkpoints)

    # Activation needs a readback expectation. Rejection must consume no window or rise.
    with pytest.raises(ValueError, match="expected.readback is required"):
        await l2_slice1_pipeline_env.offer(inputs, ExpectedWindow(lane0, lane1, ack=0))
    edge = await l2_slice1_pipeline_env.offer(inputs, first_response)
    _check_result(edge, 4, Phase.RISING, 1, first_response)

    stable = await l2_slice1_pipeline_env.set_feedback(Feedback(ack=1, data=3), Feedback(data=8), feedback_response)
    _check_result(stable, 5, Phase.BETWEEN_EDGES, 1, feedback_response)
    l2_slice1_pipeline_env.finish()
