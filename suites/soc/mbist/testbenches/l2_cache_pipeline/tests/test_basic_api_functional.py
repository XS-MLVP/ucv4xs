"""Basic native transaction-API scenarios for the fixed L2Cache port cut.

The scripted commands and feedback come only from the verification spec and
fixed input history. Expected lane fields are projected from declared widths;
expected return data comes from the independent reference-model fixture. These
cases establish local pin-level comparisons only and do not claim target
acceptance, response validity, or system completion.
"""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.transactions import Command, Expectation, Feedback, IDLE, PortsExpected


pytestmark = pytest.mark.api

_SOURCE = (
    "docs/spec/verification/l2_cache_pipeline.md#oracle-sampling; "
    "fixed scripted input history and declared lane-width table"
)
_ALL_LANES = (0, 1, 2, 3, 4)
_QUIET = (Feedback(0, 0),) * 5
_IDLE_PORTS = PortsExpected((IDLE,) * 5, ack=0, data=None)


def _command(array, signature, *, req=1, broadcast=0, read=1, write=0):
    """Build one complete, width-valid command with distinguishable fields."""
    return Command(
        array=array,
        all=broadcast,
        req=req,
        writeen=write,
        readen=read,
        be=(1 << 63) | 0x180 | signature,
        addr=0x1800 | 0x300 | signature,
        indata=(1 << 255) | (1 << 148) | (1 << 147) | signature,
        addr_rd=0x1000 | 0x300 | (0x40 + signature),
    )


def _ports(captured, lanes, data, *, ack=0):
    """Project fixed captured fields onto declared visible lane widths."""
    outputs = []
    for lane, array_mask in enumerate((0x1F, 0x3F, 0x3F, 0x7F, 0x7F)):
        selected = lane in lanes
        addr_mask = 0x1FF if lane == 0 else 0x1FFF
        be_mask = (1 << 64) - 1 if lane == 0 else 0xFF
        data_mask = (1 << 256) - 1 if lane == 0 else (1 << 148) - 1
        outputs.append(
            Command(
                array=captured.array & array_mask if selected else 0,
                all=captured.all if selected else 0,
                req=captured.req,
                writeen=captured.writeen if selected else 0,
                readen=captured.readen if selected else 0,
                be=captured.be & be_mask,
                addr=captured.addr & addr_mask if selected else 0,
                indata=captured.indata & data_mask,
                addr_rd=captured.addr_rd & addr_mask if selected else 0,
            )
        )
    return PortsExpected(tuple(outputs), ack=ack, data=data)


def _with_ack(data, high=()):
    high = frozenset(high)
    return tuple(
        Feedback(int(lane in high), value) for lane, value in enumerate(data)
    )


class _Scenario:
    """Drive one finite script through the registered transaction API."""

    def __init__(self, agent, checkpoint):
        self.agent = agent
        self.checked = frozenset({checkpoint})
        self.outputs = _IDLE_PORTS
        self.clock = 0
        self.rises = 0
        self.tick = 0

    def _expect(self, outputs, credit):
        previous_full = self.outputs.data is not None
        can_credit = credit and previous_full and outputs.data is not None
        return Expectation(
            outputs,
            _SOURCE,
            self.checked if can_credit else frozenset(),
        )

    async def settle(self, *, command=None, feedback=None, outputs=None, credit=False):
        if outputs is None:
            outputs = self.outputs
        boundary = await self.agent.settle(
            self._expect(outputs, credit),
            command=command,
            feedback=feedback,
        )
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == ("interedge", self.tick, self.clock, None)
        self.outputs = outputs
        return boundary

    async def fall(self, *, credit=False):
        boundary = await self.agent.fall(self._expect(self.outputs, credit))
        self.tick += 1
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == ("fall", self.tick, 0, None)
        self.clock = 0
        return boundary

    async def reset(self, asserted, outputs):
        boundary = await self.agent.reset(asserted, self._expect(outputs, True))
        phase = "assert" if asserted else "release"
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == (phase, self.tick, self.clock, None)
        self.outputs = outputs
        return boundary

    async def cycle(
        self,
        command,
        outputs,
        *,
        feedback=_QUIET,
        pre=None,
        credit=True,
    ):
        if self.clock:
            await self.fall()
        await self.settle(
            command=command,
            feedback=feedback,
            outputs=pre,
        )
        boundary = await self.agent.rise(self._expect(outputs, credit))
        self.tick += 1 if self.rises else 2  # First native low-low barrier.
        self.rises += 1
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == ("rise", self.tick, 1, self.rises)
        self.clock = 1
        self.outputs = outputs
        return boundary

    def finish(self, rises):
        assert self.rises == rises
        self.agent.finish()


@pytest.mark.scenario("S-INGRESS-HIT", "S-PAYLOAD-SINGLE", "S-DISPATCH-EDGE")
async def test_single_request_first_rise_and_hold(l2_cache_pipeline_env, l2_cache_pipeline_reference_model):
    """Compare the first local rise and the following hold through the API."""
    command = Command(
        array=0x10,
        all=0,
        req=1,
        writeen=0,
        readen=1,
        be=0xFEDCBA9876543210,
        addr=0x1AB,
        indata=(1 << 255) | (1 << 148) | (1 << 147) | 0x5A,
        addr_rd=0x155,
    )
    peers = (
        Feedback(0, (1 << 255) | (1 << 212) | 0xA5),
        Feedback(0, (1 << 147) | 0x11),
        Feedback(0, (1 << 147) | 0x22),
        Feedback(0, (1 << 147) | 0x33),
        Feedback(1, (1 << 147) | 0x44),
    )
    expected_return = l2_cache_pipeline_reference_model(previous_lane=0, feedback=peers)
    before = Expectation(
        _IDLE_PORTS,
        _SOURCE,
    )
    after = Expectation(
        _ports(command, (0,), expected_return, ack=1),
        _SOURCE,
    )

    async with l2_cache_pipeline_env() as agent:
        offered, sampled = await agent.sample_single_request(
            command,
            feedback=peers,
            before=before,
            after=after,
        )
        assert (offered.phase, offered.tick, offered.uid) == (
            "interedge",
            0,
            None,
        )
        assert offered.snapshot.incoming == command
        assert offered.snapshot.feedback_ack == (0, 0, 0, 0, 1)
        assert (sampled.phase, sampled.tick, sampled.uid) == ("rise", 2, 1)
        assert sampled.snapshot.lanes == after.outputs.lanes
        assert sampled.snapshot.ack == 1
        assert sampled.snapshot.data == expected_return

        held = await agent.fall(
            replace(after, checked=frozenset({"CK-INPUT-KNOWN"}))
        )
        assert (held.phase, held.tick, held.uid) == ("fall", 3, None)
        assert held.snapshot.lanes == sampled.snapshot.lanes
        assert held.snapshot.ack == sampled.snapshot.ack
        assert held.snapshot.data == sampled.snapshot.data
        agent.finish()

        print(
            f"first rise uid={sampled.uid} at tick={sampled.tick}; "
            f"lane0 array=0x{sampled.snapshot.lanes[0].array:02x}, "
            f"five-lane req={tuple(lane.req for lane in sampled.snapshot.lanes)}, "
            f"mbist_ack={sampled.snapshot.ack}, "
            f"mbist_outdata=0x{sampled.snapshot.data:064x}; "
            f"hold checked at tick={held.tick}; no local obligation pending"
        )


@pytest.mark.scenario("S-CLOCK-PHASE", "S-RETURN-OLD")
async def test_clock_phase_and_old_group_return(l2_cache_pipeline_env, l2_cache_pipeline_reference_model):
    """Check interedge, falling-edge, t- and t+ hold/update boundaries."""
    seed = _command(0x11, 1)
    updated = _command(0x47, 2, read=0, write=1)
    first_feedback = _with_ack((1 << 205, 0x21, 0x31, 0x41, 0x51))
    next_feedback = _with_ack((0x12, 0x22, 0x32, 0x42, 0x52))
    first_return = l2_cache_pipeline_reference_model(previous_lane=0, feedback=first_feedback)
    next_return = l2_cache_pipeline_reference_model(previous_lane=1, feedback=next_feedback)
    old = _ports(seed, (1,), first_return)
    new = _ports(updated, (4,), next_return)

    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "CK-INPUT-KNOWN")
        await scenario.cycle(seed, old, feedback=first_feedback)
        await scenario.settle(
            command=updated,
            feedback=next_feedback,
            credit=True,
        )
        await scenario.fall(credit=True)
        return_rise = await scenario.cycle(
            updated,
            new,
            feedback=next_feedback,
        )
        assert return_rise.snapshot.data == next_return
        scenario.finish(2)


@pytest.mark.scenario("S-ACK-OR", "S-ACK-HISTORY")
async def test_live_ack_or_is_gated_by_captured_req(l2_cache_pipeline_env):
    """Sweep feedback acks without extra clock edges for req histories 0 and 1."""
    patterns = (
        (),
        (0,),
        (1,),
        (2,),
        (3,),
        (4,),
        (1, 3),
        _ALL_LANES,
        (),
    )
    idle_req = _command(0x10, 13, req=0, broadcast=1)
    active_req = _command(0x10, 14)

    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "CK-ACK")
        for req, command, lanes in (
            (0, idle_req, _ALL_LANES),
            (1, active_req, (0,)),
        ):
            await scenario.cycle(
                command,
                _ports(command, lanes, 0),
            )
            for high in patterns:
                peers = _with_ack((0, 0, 0, 0, 0), high)
                expected = _ports(
                    command,
                    lanes,
                    0,
                    ack=int(bool(req and high)),
                )
                boundary = await scenario.settle(
                    feedback=peers,
                    outputs=expected,
                    credit=True,
                )
                assert boundary.snapshot.ack == expected.ack
        scenario.finish(2)


@pytest.mark.scenario("S-RESET-ASSERT")
async def test_reset_assertion_clears_ingress_and_preserves_return(
    l2_cache_pipeline_env, l2_cache_pipeline_reference_model
):
    """Asynchronous reset clears ingress and ack without clearing return data."""
    seed = _command(0x46, 44)
    seed_data = (1 << 203) | 0x76
    feedback_data = (seed_data, 0x21, 0x31, 0x41, 0x51)
    seed_feedback = _with_ack(feedback_data)
    seed_return = l2_cache_pipeline_reference_model(previous_lane=0, feedback=seed_feedback)
    captured = _ports(seed, (3,), seed_return)

    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "CK-RESET")
        await scenario.cycle(
            seed,
            captured,
            feedback=seed_feedback,
        )
        await scenario.settle(
            feedback=_with_ack(feedback_data, (3,)),
            outputs=_ports(seed, (3,), seed_return, ack=1),
            credit=True,
        )
        cleared = await scenario.reset(
            1,
            replace(_IDLE_PORTS, data=seed_return),
        )
        assert cleared.snapshot.clock == 1
        assert cleared.snapshot.reset == 1
        assert cleared.snapshot.ack == 0
        assert cleared.snapshot.lanes == (IDLE,) * 5
        assert cleared.snapshot.data == seed_return
        scenario.finish(1)
