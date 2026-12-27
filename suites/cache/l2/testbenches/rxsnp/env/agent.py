"""Assemble the native RXSNP transaction session under one Execution.

The public lifecycle keeps four boundaries distinct: ``offer`` registers an
unemitted request, ``step`` drives one low-phase frame and advances one rising
edge, ``CheckedEdge.accepted``/``delivered`` report real DUT handshakes, and
``finish`` closes only the local scenario ledger.  Native cosim termination is
owned by the root fixture's ``DUT.Finish()`` call.
"""

import asyncio
from contextlib import AsyncExitStack
from dataclasses import replace
from sys import exc_info

from toffee import Agent, Execution, FallingEdge, RisingEdge

from suites.cache.l2.testbenches.rxsnp.checker import RxsnpChecker
from suites.cache.l2.testbenches.rxsnp.coverage import CheckedEdge, CheckedReset, RxsnpCoverage, Terminal
from suites.cache.l2.testbenches.rxsnp.transactions import DriveFrame, IDLE_SLOTS, Snoop

from .backend import RxsnpClockBackend
from .bundle import RxsnpBundle
from .driver import RxsnpDriver
from .monitor import make_monitor


class RxsnpEnv:
    """One scenario's source, target, slot controls and independent checker."""

    def __init__(
        self,
        dut,
        *,
        capture=True,
        diagnostic=False,
        observation_control=None,
    ):
        if type(capture) is not bool:
            raise TypeError("capture must be boolean")
        if type(diagnostic) is not bool:
            raise TypeError("diagnostic must be boolean")
        if capture and observation_control is not None:
            raise ValueError("observation controls require isolated coverage")
        if diagnostic and capture:
            raise ValueError("diagnostic sessions cannot capture formal coverage")

        self._ports = RxsnpBundle(dut)
        self._native_clock = dut.GetXClock()
        self._clock = self._ports.control.clock
        self._diagnostic = diagnostic
        self._checker = RxsnpChecker(diagnostic=diagnostic)
        self._coverage = RxsnpCoverage(capture=capture and not diagnostic)
        self._observation_control = observation_control
        self._offer = None
        self._ready = False
        self._slots = IDLE_SLOTS
        self._cycle = 0
        self._finished = False
        self._used = False
        self._owner = None
        self._reset_pulse = None
        self._first_new_accept = None
        self._first_opportunity = None
        self._next_opportunity = None
        self._resources = None
        self._agent = None

    async def __aenter__(self):
        if self._used:
            raise RuntimeError("RXSNP environment is single-use")
        self._used = True
        self._resources = AsyncExitStack()
        try:
            backend = RxsnpClockBackend(self._native_clock)
            self._resources.callback(backend.close)
            self._agent = Agent(
                "rxsnp",
                driver=RxsnpDriver(self._ports),
                monitors={"pre_edge": make_monitor(self._ports)},
            )
            await self._resources.enter_async_context(
                Execution(backend, agents=[self._agent])
            )
            if self._clock.value:
                await FallingEdge(self._clock)
        except BaseException:
            await self._resources.__aexit__(*exc_info())
            raise
        self._owner = asyncio.current_task()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self._owner = None
        await self._resources.__aexit__(exc_type, exc, traceback)
        if exc_type is None and not self._finished:
            raise AssertionError("transaction session exited before an explicit finish")

    def _require_open(self):
        if self._owner is None or self._finished:
            raise RuntimeError("RXSNP transaction session is not open")
        if asyncio.current_task() is not self._owner:
            raise RuntimeError("RXSNP commands must run in the session's owning task")

    def offer(self, snoop: Snoop) -> None:
        """Register one complete source request for the next ``step``.

        Registration does not drive pins and does not mean DUT acceptance.  The
        request is emitted by the next ``step`` and held there until a real
        non-reset source handshake is observed or ``reset`` withdraws it.
        """
        self._require_open()
        if type(snoop) is not Snoop:
            raise TypeError("expected a Snoop transaction")
        if self._offer is not None:
            raise ValueError("source request still awaits acceptance")
        self._checker.offer(snoop)
        self._offer = snoop

    async def _snapshot(self, frame):
        async with asyncio.timeout(5):
            await self._agent.send(frame)
            observed = (await self._agent.recv("pre_edge")).value
        if self._observation_control is not None:
            observed = self._observation_control(observed)
        return observed

    async def _tick(self, frame) -> CheckedEdge:
        snapshot = await self._snapshot(frame)
        upcoming_cycle = self._cycle + 1
        checked = self._checker.consume(upcoming_cycle, frame, snapshot)
        await RisingEdge(self._clock)
        self._cycle = upcoming_cycle
        self._checker.commit_history(snapshot.slots)

        self._coverage.sample_edge(checked)
        if checked.diagnostic and len(checked.hit_slots) > 1 and checked.delivered is not None:
            self._coverage.sample_multi_hit(checked)

        if checked.accepted is not None:
            self._offer = None
            if self._reset_pulse is not None and self._first_new_accept is None:
                self._first_new_accept = checked

        if self._first_new_accept is not None:
            if (
                self._first_opportunity is None
                and checked.cycle == self._first_new_accept.cycle + 1
            ):
                self._first_opportunity = checked
            elif (
                self._first_opportunity is not None
                and self._next_opportunity is None
                and checked.cycle == self._first_opportunity.cycle + 1
            ):
                self._next_opportunity = checked

        await FallingEdge(self._clock)
        return checked

    async def step(
        self,
        *,
        ready=None,
        slots=None,
        inactive_payload=None,
    ) -> CheckedEdge:
        """Drive one low-phase frame and advance exactly one rising edge.

        ``ready`` and ``slots`` override only the corresponding sticky roles.
        The returned edge reports the pre-edge observation: ``accepted`` is a
        real non-reset source handshake, while ``delivered`` is a real
        non-reset target handshake.  A high ``target_valid`` without
        ``target_ready`` remains a wait and is not a response result.
        """
        self._require_open()
        if ready is not None and type(ready) is not bool:
            raise TypeError("ready must be boolean")
        if slots is not None and not isinstance(slots, tuple):
            slots = tuple(slots)
        frame = DriveFrame(
            self._offer,
            self._ready if ready is None else ready,
            self._slots if slots is None else slots,
            inactive_payload=inactive_payload,
        )
        self._ready = frame.ready
        self._slots = frame.slots
        return await self._tick(frame)

    async def reset(
        self,
        *,
        rising_edges: int = 2,
        initial_frame: DriveFrame | None = None,
        edge_frames: tuple[DriveFrame, ...] | None = None,
    ) -> CheckedReset:
        """Withdraw an unaccepted offer and cancel accepted local work.

        ``initial_frame`` optionally varies the idle reset assertion snapshot.
        ``edge_frames`` supplies one reset-high frame per sampled rising edge,
        allowing payload and handshake controls to change during the reset
        window without creating business handshakes.  This reports leaf queue
        cancellation only; parent/system terminal state remains O-RESET-SYSTEM.
        """
        self._require_open()
        if type(rising_edges) is not int or rising_edges < 0:
            raise ValueError("reset rising_edges must be a nonnegative integer")
        if initial_frame is None:
            initial_frame = DriveFrame(None, False, self._slots, reset=True)
        elif not isinstance(initial_frame, DriveFrame) or not initial_frame.reset:
            raise ValueError("initial_frame must be a reset-high DriveFrame")
        if edge_frames is None:
            frames = (initial_frame,) * rising_edges
        else:
            frames = tuple(edge_frames)
            if len(frames) != rising_edges:
                raise ValueError("edge_frames must provide one frame per rising edge")
            if any(
                not isinstance(frame, DriveFrame) or not frame.reset
                for frame in frames
            ):
                raise ValueError("every edge_frame must be a reset-high DriveFrame")

        self._slots = initial_frame.slots
        held_reset = initial_frame
        observed = await self._snapshot(held_reset)
        pulse = self._checker.cancel(held_reset, observed, self._offer)
        self._offer = None
        self._ready = False

        before = self._cycle
        for frame in frames:
            self._slots = frame.slots
            await self._tick(frame)
        pulse = replace(
            pulse,
            cycle=before,
            rising_edges=self._cycle - before,
        )

        released = DriveFrame(None, False, self._slots)
        self._checker.check_reset_release(released, await self._snapshot(released))
        self._reset_pulse = pulse
        self._first_new_accept = None
        self._first_opportunity = None
        self._next_opportunity = None
        self._checker.mark_post_reset()
        self._coverage.sample_reset(pulse)
        return pulse

    async def finish(
        self,
        *,
        timeout_cycles: int = 8,
        observe_cycles: int = 2,
        minimum_accepted: int = 1,
    ) -> Terminal:
        """Close the local ledger and verify a trailing quiet window.

        ``finish`` never manufactures responses or resets.  It does not call
        native ``DUT.Finish()``; that cosim teardown belongs to the root fixture
        after the session exits.  A returned ``Terminal`` proves only the
        declared leaf accepted/delivered/cancelled bookkeeping.
        """
        self._require_open()
        for name, value, lower_bound in (
            ("timeout_cycles", timeout_cycles, 0),
            ("observe_cycles", observe_cycles, 1),
            ("minimum_accepted", minimum_accepted, 0),
        ):
            if type(value) is not int or value < lower_bound:
                raise ValueError(f"{name} must be an integer >= {lower_bound}, got {value!r}")

        for _ in range(timeout_cycles):
            if self._offer is None and not self._checker.pending:
                break
            await self.step()

        self._checker.require_settled(minimum_accepted)
        for _ in range(observe_cycles):
            edge = await self.step()
            if edge.target_valid:
                raise AssertionError("unexpected target response in trailing quiet window")

        terminal = self._checker.terminal(
            minimum_accepted, observe_cycles, observe_cycles
        )
        self._coverage.sample_terminal(terminal)
        if (
            not self._diagnostic
            and self._reset_pulse is not None
            and self._first_new_accept is not None
            and self._first_new_accept.accepted in terminal.delivered
        ):
            self._coverage.sample_reset_recovery(
                self._reset_pulse,
                terminal,
                self._first_new_accept,
                self._first_opportunity,
                self._next_opportunity,
            )
        self._finished = True
        return terminal

    def compare_pair(self, first: CheckedEdge, second: CheckedEdge) -> None:
        """Sample pair-level coverage after both real deliveries were checked."""
        self._require_open()
        self._coverage.sample_pair(first, second)

    def diagnostic_reports(self):
        return self._coverage.diagnostic_report()

    def coverage_reports(self):
        return {
            group.definition.name: group.report()
            for group in self._coverage.execution_groups
        }
