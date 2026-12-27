"""Positive and single-defect controls of the native L2Cache environment."""

import asyncio
from dataclasses import FrozenInstanceError, replace

import pytest
from toffee import SamplingMonitor, ScoreboardMismatch

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.checker import CompletionError
from suites.soc.mbist.testbenches.l2_cache_pipeline.env.runtime import _NativeBackend
from suites.soc.mbist.testbenches.l2_cache_pipeline.env.transactions import Command, CoverageObserver, Expectation, Feedback, IDLE, PortsExpected


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

# Independently fixed discriminator vectors from the input history and the
# verification spec. They are self-check controls, not a reference model or a
# claim that production MBIST encodings are legal.
SOURCE = (
    "docs/spec/verification/l2_cache_pipeline.md#S-CLOCK-PHASE, "
    "#S-RETURN-OLD / fixed lane-0 to lane-1 history"
)
SOURCE_SINGLE = (
    "docs/spec/verification/l2_cache_pipeline.md#"
    "basic-transaction-api-and-local-single-read"
)
WIDE = (1 << 201) | 0xA7
NARROW = (1 << 147) | 0xB9
PEERS = (
    Feedback(0, WIDE),
    Feedback(0, NARROW),
    Feedback(0, 0xC3),
    Feedback(0, 0xDA),
    Feedback(1, 0xED),
)
CMD = Command(
    array=0x11,
    all=0,
    req=1,
    writeen=0,
    readen=1,
    be=0x103,
    addr=0x423,
    indata=(1 << 180) | 0x79,
    addr_rd=0x424,
)
EMPTY = Expectation(
    PortsExpected((IDLE,) * 5, 0, None),
    "current fixture reset/idle ingress; return history not asserted",
)
OUT = (
    Command(0, 0, 1, 0, 0, 0x103, 0, (1 << 180) | 0x79, 0),
    Command(0x11, 0, 1, 0, 1, 3, 0x423, 0x79, 0x424),
    Command(0, 0, 1, 0, 0, 3, 0, 0x79, 0),
    Command(0, 0, 1, 0, 0, 3, 0, 0x79, 0),
    Command(0, 0, 1, 0, 0, 3, 0, 0x79, 0),
)
FIRST = Expectation(PortsExpected(OUT, 1, WIDE), SOURCE)
SECOND = Expectation(
    PortsExpected(OUT, 1, NARROW), SOURCE, frozenset({"CK-RETURN"})
)


async def prepare(agent):
    return await agent.settle(EMPTY, command=CMD, feedback=PEERS)


async def test_stable_snapshot(l2_cache_pipeline_env, monkeypatch):
    # Watch the already registered observer, forwarding the identical immutable
    # object into it; this is not a second sampling path. Auxiliary capture is off.
    seen = []
    observe = CoverageObserver.observe

    def track(self, snapshot, *, checked=()):
        observe(self, snapshot, checked=checked)
        seen.append((snapshot, checked))

    monkeypatch.setattr(CoverageObserver, "observe", track)
    async with l2_cache_pipeline_env(capture=False) as agent:
        setup = await prepare(agent)
        assert setup.tick == 0 and setup.phase == "interedge"
        await asyncio.sleep(0)  # no pending clock request: DUT remains at tick zero
        first = await agent.rise(FIRST)
        fall = await agent.fall(FIRST)
        second = await agent.rise(SECOND)
        reset = await agent.reset(
            1, Expectation(PortsExpected((IDLE,) * 5, 0, NARROW), SOURCE)
        )
        release = await agent.reset(
            0, Expectation(PortsExpected((IDLE,) * 5, 0, NARROW), SOURCE)
        )
        assert [b.tick for b in (first, fall, second, reset, release)] == [
            2,
            3,
            4,
            4,
            4,
        ]
        assert (first.uid, second.uid) == (1, 2)
        assert [b.phase for b in (first, fall, second, reset, release)] == [
            "rise",
            "fall",
            "rise",
            "assert",
            "release",
        ]
        assert first.snapshot is seen[first.sequence][0]
        assert second.snapshot is seen[second.sequence][0]
        assert seen[second.sequence][1] == frozenset({"CK-RETURN"})
        assert first.snapshot.data == WIDE and second.snapshot.data == NARROW
        with pytest.raises(FrozenInstanceError):
            first.snapshot.data = 0
        print(
            f"UID {first.uid} compared at first rising tick {first.tick}; "
            f"UID {second.uid} at {second.tick}; observer received the same "
            "immutable object; later reset preserved return"
        )


async def test_wrong_return_field(l2_cache_pipeline_env):
    # Inject only wrong expected data (current rather than old route), not a DUT write.
    bad = replace(FIRST, outputs=replace(FIRST.outputs, data=NARROW))
    with pytest.raises(ScoreboardMismatch) as error:
        async with l2_cache_pipeline_env(capture=False) as agent:
            await prepare(agent)
            await agent.rise(bad)
    failure = str(error.value)
    assert "L2Cache stable cut mismatch" in failure
    assert "sequence_id: 1" in failure and "observed_tick: 2" in failure
    assert f"data: expected {NARROW}, actual {WIDE}" in failure
    print(
        "first rise rejects the new-route data oracle; original scoreboard "
        f"mismatch survived cleanup: {failure}"
    )


async def test_outstanding_local_rise(l2_cache_pipeline_env):
    with pytest.raises(
        CompletionError, match=r"outstanding local rise uid=1 \(offered\)"
    ):
        async with l2_cache_pipeline_env(capture=False) as agent:
            setup = await prepare(agent)
            assert setup.tick == 0
            assert agent.offer_rise(FIRST) == 1
    print(
        "normal session exit rejected offered uid=1 without stepping or "
        "resetting to retire it"
    )


async def test_cancelled_plan_has_no_side_effect(l2_cache_pipeline_env):
    async with l2_cache_pipeline_env(capture=False) as agent:
        setup = await prepare(agent)
        uid = agent.offer_rise(FIRST)
        agent.cancel_rise(uid)
        with pytest.raises(
            CompletionError,
            match=r"no offered local rise uid=1;.*cancelled-before-rise",
        ):
            await agent.sample_rise(uid)
        still = await agent.settle(EMPTY)
        assert still.tick == setup.tick == 0
        assert still.snapshot == setup.snapshot
        first = await agent.rise(FIRST)
        assert (first.uid, first.tick) == (2, 2)
    print(
        "cancelled first plan left no pin changes; new UID compared on the "
        "first physical rise"
    )


async def test_missing_rise_delivery(l2_cache_pipeline_env, monkeypatch):
    recv = SamplingMonitor.recv
    discarded = []
    published = []
    observe = CoverageObserver.observe

    async def drop_rise(self):
        transfer = await recv(self)
        if transfer.event.tick == 2:
            discarded.append(transfer.event.tick)
            await asyncio.Future()  # delivery is lost; watchdog must exit
        return transfer

    def track(self, snapshot, *, checked=()):
        observe(self, snapshot, checked=checked)
        published.append(snapshot)

    monkeypatch.setattr(SamplingMonitor, "recv", drop_rise)
    monkeypatch.setattr(CoverageObserver, "observe", track)
    with pytest.raises(
        CompletionError, match=r"rise uid=1: stable monitor did not deliver"
    ):
        async with l2_cache_pipeline_env(capture=False) as agent:
            await prepare(agent)
            await agent.rise(FIRST)
    assert discarded == [2]
    assert [sample.clock for sample in published] == [0, 0, 0]
    print(
        "drop after real monitor capture at rise tick 2 timed out uid=1; "
        "no failed pair published"
    )


async def test_comparison_and_independent_cleanup_failure(l2_cache_pipeline_env, monkeypatch):
    close = _NativeBackend.close
    cleanup = RuntimeError("injected native backend close failure after real close")

    def close_then_fail(self):
        close(self)
        raise cleanup

    monkeypatch.setattr(_NativeBackend, "close", close_then_fail)
    bad = replace(FIRST, outputs=replace(FIRST.outputs, data=NARROW))
    with pytest.raises(ExceptionGroup) as error:
        async with l2_cache_pipeline_env(capture=False) as agent:
            await prepare(agent)
            await agent.rise(bad)
    comparison, teardown = error.value.exceptions
    assert isinstance(comparison, ScoreboardMismatch)
    assert f"data: expected {NARROW}, actual {WIDE}" in str(comparison)
    assert teardown is cleanup
    print(
        "first rising data mismatch stayed primary; independent post-close "
        "error was retained separately"
    )


async def test_single_request_api(l2_cache_pipeline_env):
    """Check invalid input has no side effects and the next local UID settles."""
    command = Command(
        array=0x10,
        all=0,
        req=1,
        writeen=0,
        readen=1,
        be=0,
        addr=0,
        indata=0,
        addr_rd=0x24,
    )
    peers = (Feedback(0, 0),) * 5
    selected = Command(0x10, 0, 1, 0, 1, 0, 0, 0, 0x24)
    unselected = Command(0, 0, 1, 0, 0, 0, 0, 0, 0)
    after = Expectation(
        PortsExpected((selected,) + (unselected,) * 4, 0, 0),
        SOURCE_SINGLE,
    )
    before = Expectation(PortsExpected((IDLE,) * 5, 0, None), SOURCE_SINGLE)
    async with l2_cache_pipeline_env(capture=False) as agent:
        baseline = await agent.settle(before)
        with pytest.raises(TypeError, match="addr_rd"):
            Command(
                array=0x10,
                all=0,
                req=1,
                writeen=0,
                readen=1,
                be=0,
                addr=0,
                indata=0,
            )
        with pytest.raises(TypeError, match="unexpected"):
            await agent.sample_single_request(
                command,
                feedback=peers,
                before=before,
                after=after,
                unexpected=0,
            )
        with pytest.raises(TypeError, match="feedback"):
            await agent.sample_single_request(command, before=before, after=after)
        for invalid, diagnostic in (
            (replace(command, req=0), "req=1 and all=0"),
            (replace(command, all=1), "req=1 and all=0"),
            (replace(command, array=0x59), "array must hit"),
            (replace(command, writeen=1), "exactly one"),
            (replace(command, readen=0), "exactly one"),
            (replace(command, addr_rd=1 << 13), "upstream.addr_rd"),
        ):
            with pytest.raises(ValueError, match=diagnostic):
                await agent.sample_single_request(
                    invalid,
                    feedback=peers,
                    before=before,
                    after=after,
                )
        with pytest.raises(ValueError, match="lane4.outdata"):
            await agent.sample_single_request(
                command,
                feedback=peers[:-1] + (Feedback(0, 1 << 148),),
                before=before,
                after=after,
            )
        with pytest.raises(ValueError, match="full post-edge expectation"):
            await agent.sample_single_request(
                command, feedback=peers, before=before, after=before
            )
        still = await agent.settle(before)
        assert still.tick == baseline.tick == 0
        assert still.snapshot == baseline.snapshot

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
        assert (sampled.phase, sampled.tick, sampled.uid) == ("rise", 2, 1)
        agent.finish()


@pytest.mark.parametrize(
    'l2_cache_pipeline_startup_reset', [0], ids=["startup-reset-low"], indirect=True
)
async def test_startup_ingress_binding(l2_cache_pipeline_env):
    """Exercise the optional internal startup-register capture without value claims."""
    widths = (7, 1, 1, 1, 64, 13, 256, 1, 13)
    async with l2_cache_pipeline_env(capture=False, startup_expect=None) as agent:
        boundary = agent.startup_boundary()
        assert boundary.sequence == 0
        assert boundary.phase == "baseline"
        assert boundary.tick == 0
        assert isinstance(boundary.startup_ingress, tuple)
        assert len(boundary.startup_ingress) == len(widths)
        assert all(
            type(value) is int and 0 <= value < 1 << width
            for value, width in zip(
                boundary.startup_ingress, widths, strict=True
            )
        )
        agent.finish()


async def test_env_fixture_is_single_use(l2_cache_pipeline_env):
    async with l2_cache_pipeline_env(capture=False):
        with pytest.raises(RuntimeError, match="fresh native DUT"):
            l2_cache_pipeline_env(capture=False)
