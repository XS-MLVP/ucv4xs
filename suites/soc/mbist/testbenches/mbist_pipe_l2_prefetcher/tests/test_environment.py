"""Check the native transaction environment and its failure diagnostics."""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import MbistCoverage
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.env.bundle import MbistBundle
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command, LaneReturn, Phase, ProducerContractUnavailable


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_command_requires_known_complete_width_checked_fields():
    idle = Command.idle()
    with pytest.raises(TypeError, match="unknown"):
        replace(idle, unknown=0)
    with pytest.raises(TypeError, match="write_data"):
        Command(0, 0, 0, 0, 0, 0, 0, 0)
    with pytest.raises(ValueError, match="array_code.*5-bit"):
        replace(idle, array_code=32)
    assert replace(idle, array_code=31).array_code == 31


async def test_producer_offer_is_blocked_before_port_probe(mbist_pipe_l2_prefetcher_env):
    async def scenario():
        idle = Command.idle()
        probe = replace(idle, request=1, array_code=31)
        first = await mbist_pipe_l2_prefetcher_env.sample()
        assert first.after.command == idle

        with pytest.raises(TypeError, match="complete Command"):
            await mbist_pipe_l2_prefetcher_env.offer({"request": 1})
        with pytest.raises(ProducerContractUnavailable, match="OPEN-CONTRACT and OPEN-PARENT"):
            await mbist_pipe_l2_prefetcher_env.offer(probe)

        driven = await mbist_pipe_l2_prefetcher_env.drive(probe)
        assert driven.index == first.index + 1
        assert driven.phase is Phase.COMMAND
        assert (driven.before.command, driven.after.command) == (idle, probe)
        assert driven.edge_index == first.edge_index == 0

        withdrawn = await mbist_pipe_l2_prefetcher_env.drive(idle)
        assert (withdrawn.before.command, withdrawn.after.command) == (probe, idle)
        completion = mbist_pipe_l2_prefetcher_env.finish(observations=3, edges=0)
        assert completion.accepted is completion.responded is completion.outstanding is None
        assert completion.completed is completion.cancelled is None

    await mbist_pipe_l2_prefetcher_env.run(scenario)


async def test_native_snapshot_and_phases(mbist_pipe_l2_prefetcher_env):
    async def scenario():
        first = await mbist_pipe_l2_prefetcher_env.sample()
        assert first.after.command == Command.idle()
        assert first.after.reset == 0
        assert tuple(lane.lane for lane in first.after.lanes) == tuple(range(17))
        patterns = (
            (1 << 12) | 1, (1 << 63) | 2, 3, 4, 5, 6, 7, 8, 9,
            (1 << 12) | 10, 11, 12, 13, 14, (1 << 99) | 15,
            (1 << 255) | 16, (1 << 254) | 17,
        )
        returns = await mbist_pipe_l2_prefetcher_env.set_returns(*(LaneReturn(i, data) for i, data in enumerate(patterns)))
        assert returns.phase is Phase.RETURNS
        assert returns.edge_index == first.edge_index == 0
        assert tuple(lane.return_data for lane in returns.after.lanes) == patterns
        assert all(lane.return_data == 0 for lane in first.after.lanes)

        asserted = await mbist_pipe_l2_prefetcher_env.set_reset(1)
        command = Command(0, 0, 11, 0, 0, 0x181, 0x109, 1 << 63, 1 << 255)
        changed = await mbist_pipe_l2_prefetcher_env.drive(command)
        assert changed.phase is Phase.COMMAND
        assert changed.before.command == Command.idle()
        assert changed.after.command == command
        assert changed.edge_index == asserted.edge_index == 0
        hold = await mbist_pipe_l2_prefetcher_env.tick()
        await mbist_pipe_l2_prefetcher_env.drive(Command.idle())
        released = await mbist_pipe_l2_prefetcher_env.set_reset(0)
        edge = await mbist_pipe_l2_prefetcher_env.tick()
        assert [x.phase for x in (asserted, hold, released, edge)] == [
            Phase.RESET_ASSERT, Phase.RESET_HOLD, Phase.RESET_RELEASE, Phase.FIRST_EDGE,
        ]
        assert [x.edge_index for x in (asserted, hold, released, edge)] == [0, 1, 1, 2]
        assert (asserted.before.reset, asserted.after.reset) == (0, 1)
        assert (released.before.reset, released.after.reset) == (1, 0)
        for observation in (hold, edge):
            assert (observation.before.clock, observation.after.clock) == (0, 1)
            assert tuple(lane.return_data for lane in observation.after.lanes) == patterns

        with pytest.raises(AssertionError, match=r"finish\.rising_edges"):
            mbist_pipe_l2_prefetcher_env.finish(observations=8, edges=3)
        completion = mbist_pipe_l2_prefetcher_env.finish(observations=8, edges=2)
        assert len(completion.open_checkpoints) == 6
        assert completion.accepted is completion.completed is completion.cancelled is None

    await mbist_pipe_l2_prefetcher_env.run(scenario)


@pytest.mark.parametrize("wrong_expected", [False, True], ids=["matching", "wrong-bit"])
async def test_expected_return_bit_at_same_monitor_comparison(mbist_pipe_l2_prefetcher_env, monkeypatch, wrong_expected):
    published = []
    observe = MbistCoverage.observe

    def record(coverage, before, after, *, rising, eligible=()):
        published.append((rising, frozenset(eligible)))
        return observe(coverage, before, after, rising=rising, eligible=eligible)

    monkeypatch.setattr(MbistCoverage, "observe", record)
    original_check = mbist_pipe_l2_prefetcher_env._checker.check_observation
    value = (1 << 255) | 9

    def check(observation, before, after):
        if wrong_expected and observation.phase is Phase.RETURNS:
            after = after.with_returns([LaneReturn(16, value ^ (1 << 255))])
        return original_check(observation, before, after)

    monkeypatch.setattr(mbist_pipe_l2_prefetcher_env._checker, "check_observation", check)

    async def scenario():
        first = await mbist_pipe_l2_prefetcher_env.sample()
        assert first.after.lanes[16].return_data == 0
        if wrong_expected:
            with pytest.raises(AssertionError, match=r"event\[2\].*after\.lane\[16\]\.return_data"):
                await mbist_pipe_l2_prefetcher_env.set_returns(LaneReturn(16, value))
        else:
            event = await mbist_pipe_l2_prefetcher_env.set_returns(LaneReturn(16, value))
            assert event.after.lanes[16].return_data == value
            mbist_pipe_l2_prefetcher_env.finish(observations=2, edges=0)

    await mbist_pipe_l2_prefetcher_env.run(scenario)
    assert published == [(False, frozenset())] * (1 if wrong_expected else 2)


def test_bundle_rejects_missing_fields_and_claim_conflicts(mbist_pipe_l2_prefetcher_native_dut):
    class MissingLaneField:
        def __getattr__(self, name):
            if name == "toSRAM_16_rdata":
                raise AttributeError(name)
            return getattr(mbist_pipe_l2_prefetcher_native_dut, name)

    with pytest.raises(ValueError, match=r"missing exported pins.*toSRAM_16_rdata"):
        MbistBundle(MissingLaneField())

    bundle = MbistBundle(mbist_pipe_l2_prefetcher_native_dut)
    with pytest.raises(ValueError, match="duplicate drive"):
        bundle.claim("driver", ("reset", "reset"))
    bundle.claim("driver", ("reset",))
    with pytest.raises(ValueError, match="claim conflict for reset"):
        bundle.claim("second driver", ("mbist_req", "reset"))
    bundle.claim("driver", ("mbist_req",))
    with pytest.raises(ValueError, match="cannot drive output mbist_ack"):
        bundle.claim("driver", ("mbist_ack",))
