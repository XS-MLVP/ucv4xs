"""Native transaction environment for the Rob DUT.

``RobEnv`` owns exactly one ``Execution`` over ``XCommClockBackend``, one
single-owner input driver, one rising-edge monitor and one checker.  Tests use
the transaction methods below; they never drive physical pins or advance the
clock themselves.  Expected values are built from the offered request history
and the confirmed acceptance/commit rules, not from DUT internal state.
"""

from __future__ import annotations

from typing import Any

from toffee import ClockCycles, CombStable, Execution, XCommClockBackend

from suites.backend.ctrl.testbenches.rob.checker import RobChecker
from suites.backend.ctrl.testbenches.rob.coverage import build_formal_coverage
from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTRob = _ucv_load_dut_class('rob')
from suites.backend.ctrl.testbenches.rob.env.bundle import PortOwnership, build_channels
from suites.backend.ctrl.testbenches.rob.env.driver import RobDriver
from suites.backend.ctrl.testbenches.rob.env.monitor import RobMonitor, RobSnapshot
from suites.backend.ctrl.testbenches.rob.transactions import (
    AcceptSnapshot,
    CommitSnapshot,
    CsrControl,
    EnqRequest,
    Redirect,
    TraceControl,
    WfiControl,
    Writeback,
)


class RobEnv:
    """Transaction environment and agent for the real Rob DUT."""

    def __init__(self, dut: Any) -> None:
        if not isinstance(dut, DUTRob):
            raise TypeError(f"expected DUTRob, got {type(dut)!r}")
        if not getattr(dut, "_rob_clock_bound", False):
            dut.InitClock("clock")
            dut._rob_clock_bound = True
        self.dut = dut
        self.backend = XCommClockBackend(dut.GetXClock())
        self.clock = self.backend.clock
        self.ownership = PortOwnership()
        self.channels = build_channels(dut, ownership=self.ownership)
        self.driver = RobDriver(dut, self.channels, self.clock)
        self.monitor = RobMonitor(self.clock, self.channels)
        self.checker = RobChecker()
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=build_formal_coverage(self.clock, dut),
        )
        self._offered: list[EnqRequest] = []
        self._accepted: set[int] = set()
        self._completed: set[int] = set()
        self._committed: set[int] = set()
        self._flushed: set[int] = set()
        self._outstanding: set[int] = set()
        self._accepted_count = 0
        self._completed_count = 0
        self._committed_count = 0
        self._flushed_count = 0

    async def __aenter__(self) -> "RobEnv":
        await self.execution.__aenter__()
        self.driver.idle_all()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.execution.__aexit__(exc_type, exc, traceback)

    async def _advance(self, cycles: int = 1) -> RobSnapshot | None:
        await ClockCycles(self.clock, cycles)
        snapshot = None
        for _ in range(cycles):
            snapshot = (await self.monitor.recv()).value
        return snapshot

    async def reset(self, cycles: int = 2) -> None:
        self.driver.idle_all()
        self.driver.drive_reset(1)
        await self._advance(cycles)
        self.driver.drive_reset(0)
        await self._advance(2)
        self._offered.clear()
        self._accepted.clear()
        self._completed.clear()
        self._committed.clear()
        self._flushed.clear()
        self._outstanding.clear()
        self._accepted_count = 0
        self._completed_count = 0
        self._committed_count = 0
        self._flushed_count = 0

    def sample_accept(self) -> AcceptSnapshot:
        return AcceptSnapshot.from_dict(
            self.channels["enq_accept"].bundle.sample().as_dict()
        )

    def sample_commit(self) -> CommitSnapshot:
        return CommitSnapshot.from_dict(
            self.channels["commits"].bundle.sample().as_dict()
        )

    def sample_status(self) -> dict[str, int]:
        """Sample the registered empty flag and the exported dequeue pointer."""
        accept = self.channels["enq_accept"].bundle.sample().as_dict()
        deq_ptr = self.channels["rob_deq_ptr"].bundle.sample().as_dict()
        return {
            "is_empty": accept["in_enq_isEmpty"],
            "rob_deq_ptr_flag": deq_ptr["out_robDeqPtr_flag"],
            "rob_deq_ptr_value": deq_ptr["out_robDeqPtr_value"],
        }

    def sample_flush(self) -> dict[str, int]:
        return self.channels["flush"].bundle.sample().as_dict()

    def sample_exception(self) -> dict[str, int]:
        return self.channels["exception"].bundle.sample().as_dict()

    def sample_recovery(self) -> dict[str, int]:
        rab = self.channels["rab_commits"].bundle.sample().as_dict()
        vl = self.channels["vl_commits"].bundle.sample().as_dict()
        return {**rab, **vl}

    async def settle(self) -> None:
        await CombStable()

    async def advance(self, cycles: int = 1) -> RobSnapshot | None:
        return await self._advance(cycles)

    async def drive_redirect(self, redirect: Redirect) -> None:
        self.driver.drive_redirect(redirect)
        await CombStable()

    async def release_redirect(self) -> None:
        self.driver.idle_redirect()
        await CombStable()

    async def drive_csr(self, control: CsrControl) -> None:
        self.driver.drive_csr(control)
        await CombStable()

    async def release_csr(self) -> None:
        self.driver.idle_csr()
        await CombStable()

    async def drive_wfi(self, control: WfiControl) -> None:
        self.driver.drive_wfi(control)
        await CombStable()

    async def release_wfi(self) -> None:
        self.driver.idle_wfi()
        await CombStable()

    async def drive_trace(self, control: TraceControl) -> None:
        self.driver.drive_trace(control)
        await CombStable()

    async def release_trace(self) -> None:
        self.driver.idle_trace()
        await CombStable()

    async def drive_vec_excp_busy(self, value: int) -> None:
        channel = self.channels["misc_input"]
        payload = {port: 0 for port in channel.ports if port != "clock"}
        payload["in_fromVecExcpMod_busy"] = value
        channel.drive(payload)
        await CombStable()

    async def release_vec_excp_busy(self) -> None:
        channel = self.channels["misc_input"]
        channel.drive({port: 0 for port in channel.ports if port != "clock"})
        await CombStable()

    async def drive_snpt(self, *, snpt_deq: int = 0, use_snpt: int = 0,
                         snpt_select: int = 0,
                         flush_vec=(0, 0, 0, 0)) -> None:
        """Drive the legal snapshot control inputs (all in_snpt_* are inputs)."""
        channel = self.channels["snpt"]
        payload = {port: 0 for port in channel.ports if port != "clock"}
        payload["in_snpt_snptDeq"] = snpt_deq
        payload["in_snpt_useSnpt"] = use_snpt
        payload["in_snpt_snptSelect"] = snpt_select
        for index, value in enumerate(flush_vec):
            payload[f"in_snpt_flushVec_{index}"] = value
        channel.drive(payload)
        await CombStable()

    async def release_snpt(self) -> None:
        channel = self.channels["snpt"]
        channel.drive({port: 0 for port in channel.ports if port != "clock"})
        await CombStable()

    def retire_commit(self, commit: CommitSnapshot) -> None:
        """Retire every valid slot of an observed commit window exactly once."""
        retired = []
        for slot, valid in enumerate(commit.valid):
            if not valid:
                continue
            rob_idx = commit.rob_idx[slot]
            if rob_idx not in self._outstanding:
                raise AssertionError(
                    f"commit response for rob_idx {rob_idx} "
                    "without an outstanding entry"
                )
            self._committed.add(rob_idx)
            self._outstanding.discard(rob_idx)
            self._committed_count += 1
            retired.append(rob_idx)
        if not retired:
            raise AssertionError("retire_commit called without a valid slot")

    def mark_flushed(self, rob_idx: int) -> None:
        """Settle an accepted entry that the DUT legally removed by a flush."""
        if rob_idx not in self._accepted:
            raise AssertionError(f"flush for rob_idx {rob_idx} without an accepted entry")
        if rob_idx not in self._outstanding:
            raise AssertionError(
                f"flush for rob_idx {rob_idx} without an outstanding entry"
            )
        self._flushed.add(rob_idx)
        self._outstanding.discard(rob_idx)
        self._accepted.discard(rob_idx)
        self._completed.discard(rob_idx)
        self._flushed_count += 1

    async def wait_commit(self, timeout_cycles: int = 40) -> CommitSnapshot:
        """Wait for the first non-empty commit window without retiring it."""
        for _ in range(timeout_cycles):
            await CombStable()
            commit = self.sample_commit()
            if commit.is_commit and commit.first_valid() is not None:
                return commit
            await self._advance(1)
        raise TimeoutError(f"no commit window within {timeout_cycles} cycles")

    async def wait_walk_done(self, timeout_cycles: int = 80) -> None:
        """Wait until both rename/vector walks report idle after starting."""
        seen_walk = False
        for _ in range(timeout_cycles):
            recovery = self.sample_recovery()
            walking = bool(recovery.get("out_rabCommits_isWalk", 0)) or bool(
                recovery.get("out_vlCommits_isWalk", 0)
            )
            if walking:
                seen_walk = True
            elif seen_walk:
                return
            await self._advance(1)
        raise TimeoutError(f"walk did not finish within {timeout_cycles} cycles")

    def _enq_payload(self, request: EnqRequest) -> dict[str, int]:
        channel = self.channels[f"enq_req_{request.lane}"]
        payload = {port: 0 for port in channel.ports if port != "clock"}
        payload.update(request.port_values())
        return payload

    async def emit(self, request: EnqRequest) -> AcceptSnapshot:
        """Present a request on its lane.

        Emission is only the producer intent: it records the offered history and
        returns the current combinational acceptance view, but it does not
        advance the clock, consume the request or mark it accepted.
        """
        channel = self.channels[f"enq_req_{request.lane}"]
        channel.drive(self._enq_payload(request))
        await CombStable()
        self._offered.append(request)
        return self.sample_accept()

    async def wait_accept(self, request: EnqRequest,
                          timeout_cycles: int = 20) -> AcceptSnapshot:
        """Wait for the documented global accept condition, then consume it.

        The request is considered accepted only at the rising edge where
        ``canAccept`` is observed while the payload is stable.  The returned
        snapshot is the acceptance observation, not a completion response.
        """
        channel = self.channels[f"enq_req_{request.lane}"]
        payload = self._enq_payload(request)
        idle = {port: 0 for port in channel.ports if port != "clock"}
        for _ in range(timeout_cycles):
            channel.drive(payload)
            await CombStable()
            accept = self.sample_accept()
            if accept.can_accept:
                await self._advance(1)
                channel.drive(idle)
                if request.rob_idx in self._accepted:
                    raise AssertionError(
                        f"rob_idx {request.rob_idx} accepted twice"
                    )
                self._accepted.add(request.rob_idx)
                self._outstanding.add(request.rob_idx)
                self._accepted_count += 1
                return accept
            await self._advance(1)
        channel.drive(idle)
        raise TimeoutError(
            f"enqueue lane {request.lane} not accepted within {timeout_cycles} cycles"
        )

    async def offer(self, request: EnqRequest, timeout_cycles: int = 20) -> AcceptSnapshot:
        """Emit then accept; the returned snapshot is the acceptance observation."""
        await self.emit(request)
        return await self.wait_accept(request, timeout_cycles)

    async def present(self, request: EnqRequest) -> AcceptSnapshot:
        """Drive one lane and return the combinational acceptance view.

        The request is held on the pins; the caller is responsible for idling
        the lane.  This is used to sample a backpressure pre-state without
        accepting the request.
        """
        channel = self.channels[f"enq_req_{request.lane}"]
        channel.drive(self._enq_payload(request))
        await CombStable()
        self._offered.append(request)
        return self.sample_accept()

    async def idle_enq(self, lane: int) -> None:
        channel = self.channels[f"enq_req_{lane}"]
        channel.drive({port: 0 for port in channel.ports if port != "clock"})
        await CombStable()

    async def offer_multi(self, requests: list[EnqRequest],
                          timeout_cycles: int = 20) -> AcceptSnapshot:
        """Drive several lanes in the same cycle and accept the global batch.

        Only unique ``robIdx`` identities are recorded as accepted entries;
        non-first uops share their preceding entry and do not add a new item.
        """
        for request in requests:
            channel = self.channels[f"enq_req_{request.lane}"]
            channel.drive(self._enq_payload(request))
        await CombStable()
        accept = self.sample_accept()
        if not accept.can_accept:
            for request in requests:
                await self.idle_enq(request.lane)
            raise TimeoutError("multi-lane request not accepted")
        await self._advance(1)
        for request in requests:
            self._offered.append(request)
        for rob_idx in sorted({request.rob_idx for request in requests}):
            if rob_idx in self._accepted:
                raise AssertionError(f"rob_idx {rob_idx} accepted twice")
            self._accepted.add(rob_idx)
            self._outstanding.add(rob_idx)
            self._accepted_count += 1
        for request in requests:
            await self.idle_enq(request.lane)
        return accept

    async def complete(self, writeback: Writeback, timeout_cycles: int = 20) -> None:
        """Drive the completion input for an already-accepted entry.

        ``complete`` is an input stimulus, not a response: it only records that
        the completion was supplied.  The commit response is observed separately
        through ``receive_commit``.
        """
        if writeback.rob_idx not in self._accepted:
            raise AssertionError(
                f"completion for rob_idx {writeback.rob_idx} without an accepted entry"
            )
        if writeback.rob_idx in self._completed:
            raise AssertionError(
                f"completion for rob_idx {writeback.rob_idx} supplied twice"
            )
        channel = self.channels[f"writeback_{writeback.lane}"]
        payload = {port: 0 for port in channel.ports}
        payload.update(writeback.port_values())
        channel.drive(payload)
        await self._advance(1)
        channel.drive({port: 0 for port in channel.ports})
        self._completed.add(writeback.rob_idx)
        self._completed_count += 1

    async def receive_commit(self, timeout_cycles: int = 20) -> CommitSnapshot:
        """Read the first valid commit response and retire its identity."""
        for _ in range(timeout_cycles):
            snapshot = await self._advance(1)
            commit = snapshot.commit
            if commit.is_commit and commit.first_valid() is not None:
                _, rob_idx, _ = commit.first_valid()
                if rob_idx not in self._outstanding:
                    raise AssertionError(
                        f"commit response for rob_idx {rob_idx} "
                        "without an outstanding entry"
                    )
                self._committed.add(rob_idx)
                self._outstanding.discard(rob_idx)
                self._committed_count += 1
                return commit
        raise TimeoutError(f"no commit observed within {timeout_cycles} cycles")

    async def finish(self, timeout_cycles: int = 20, observe_cycles: int = 2) -> dict[str, int]:
        """Check transaction conservation without auto-completing or resetting."""
        missing_completion = self._accepted - self._completed
        missing_commit = self._accepted - self._committed - self._flushed
        if missing_completion:
            raise AssertionError(
                f"accepted entries without completion input: {sorted(missing_completion)}"
            )
        if missing_commit:
            raise AssertionError(
                f"accepted entries without a commit response: {sorted(missing_commit)}"
            )
        if self._outstanding:
            raise AssertionError(
                f"outstanding entries at finish: {sorted(self._outstanding)}"
            )
        await self._advance(observe_cycles)
        return {
            "offered": len(self._offered),
            "accepted": self._accepted_count,
            "completed": self._completed_count,
            "committed": self._committed_count,
            "outstanding": len(self._outstanding),
        }

    @property
    def offered(self) -> tuple[EnqRequest, ...]:
        return tuple(self._offered)

    @property
    def accepted(self) -> frozenset[int]:
        return frozenset(self._accepted)

    @property
    def completed(self) -> frozenset[int]:
        return frozenset(self._completed)

    @property
    def committed(self) -> frozenset[int]:
        return frozenset(self._committed)

    @property
    def flushed(self) -> frozenset[int]:
        return frozenset(self._flushed)

    @property
    def outstanding(self) -> frozenset[int]:
        return frozenset(self._outstanding)


RobAgent = RobEnv


__all__ = ["RobAgent", "RobEnv"]
