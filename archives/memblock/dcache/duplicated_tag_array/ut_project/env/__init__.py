"""Transaction environment for the real DuplicatedTagArray DUT.

The environment owns one Toffee Execution with a single clock backend, one
unique-owner driver for all input ports, one rising-edge SamplingMonitor, and
one independent model/checker pair.  Tests interact through the transaction
methods below; they do not write raw DUT pins or advance DUT.Step directly.
"""

from __future__ import annotations

from typing import Iterable, Mapping

from toffee import Execution, XCommClockBackend

from checker import (
    CheckedCycle,
    CheckerIncompleteError,
    DuplicatedTagArrayChecker,
)
from coverage import CoverageRecorder
from dut.DuplicatedTagArray import DUTDuplicatedTagArray
from env.bundle import DuplicatedTagArrayBundle
from env.driver import DuplicatedTagArrayDriver
from env.monitor import DuplicatedTagArrayMonitor
from transactions import (
    MbistReceipt,
    MbistRequest,
    ReadAttempt,
    ReadNotAcceptedError,
    ReadRequest,
    ReadResponse,
    WriteReceipt,
    WriteRequest,
)


DFT_SUFFIXES = (
    "ram_hold",
    "ram_bypass",
    "ram_bp_clken",
    "ram_aux_clk",
    "ram_aux_ckbp",
    "ram_mcp_hold",
    "cgen",
)


class DuplicatedTagArrayEnv:
    """Bind the real DUT and expose legal transaction-level operations."""

    def __init__(self, dut: DUTDuplicatedTagArray):
        if not isinstance(dut, DUTDuplicatedTagArray):
            raise TypeError(
                "DuplicatedTagArrayEnv requires the real native "
                f"DUTDuplicatedTagArray, got {type(dut).__name__}"
            )
        self.dut = dut
        self.clock = dut.clock
        self.bundle = DuplicatedTagArrayBundle.from_dut(dut)
        self.driver = DuplicatedTagArrayDriver(self.bundle, self.clock)
        self.monitor = DuplicatedTagArrayMonitor(self.bundle, self.clock)
        self.coverage = CoverageRecorder()
        self.checker = DuplicatedTagArrayChecker(coverage=self.coverage)
        self.backend = XCommClockBackend(dut)
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        self._entered = False

    # ------------------------------------------------------------------
    # Legacy/setup helpers (used before Execution is entered)
    # ------------------------------------------------------------------
    def drive_idle_inputs(self) -> None:
        """Drive all optional valids/DFT controls to functional-idle 0."""
        dut = self.dut
        dut.reset.value = 0
        for port in range(4):
            getattr(dut, f"io_read_{port}_valid").value = 0
        dut.io_write_valid.value = 0
        dut.boreChildrenBd_bore_req.value = 0
        dut.boreChildrenBd_bore_writeen.value = 0
        dut.boreChildrenBd_bore_readen.value = 0
        dut.boreChildrenBd_bore_all.value = 0
        for suffix in DFT_SUFFIXES:
            for index in range(8):
                name = (
                    f"sigFromSrams_bore_{suffix}"
                    if index == 0
                    else f"sigFromSrams_bore_{index}_{suffix}"
                )
                getattr(dut, name).value = 0

    def reset_and_scan(self, reset_cycles: int = 2, scan_cycles: int = 258) -> None:
        """Synchronous pre-Execution reset helper retained from fixture setup."""
        if reset_cycles < 1:
            raise ValueError("reset_cycles must be at least 1")
        if scan_cycles < 256:
            raise ValueError("scan_cycles must cover at least 256 scan sets")
        dut = self.dut
        self.drive_idle_inputs()
        dut.reset.value = 1
        dut.Step(reset_cycles)
        dut.reset.value = 0
        dut.Step(scan_cycles)

    # ------------------------------------------------------------------
    # Execution lifecycle
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "DuplicatedTagArrayEnv":
        if self._entered:
            raise RuntimeError("DuplicatedTagArrayEnv is already active")
        await self.execution.__aenter__()
        self._entered = True
        try:
            # Clock is owned by the Execution backend, not by the signal driver.
            self.bundle.claim("execution_clock", ["clock"])
            self.bundle.validate_ownership()
        except BaseException:
            self._entered = False
            await self.execution.__aexit__(*__import__("sys").exc_info())
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        if not self._entered:
            return
        self._entered = False
        try:
            self.driver.idle()
        finally:
            await self.execution.__aexit__(exc_type, exc, traceback)

    # ------------------------------------------------------------------
    # Cycle-level transaction API
    # ------------------------------------------------------------------
    async def step(
        self,
        *,
        read_requests: Iterable[ReadRequest] = (),
        write: WriteRequest | None = None,
        mbist: MbistRequest | None = None,
        reset: bool = False,
    ) -> CheckedCycle:
        """Drive one legal cycle, sample it, and run the independent checker."""
        if not self._entered:
            raise RuntimeError(
                "DuplicatedTagArrayEnv must be used inside 'async with env:'"
            )
        if not isinstance(reset, bool):
            raise TypeError(
                f"reset must be bool, got {type(reset).__name__}"
            )
        if write is not None and not isinstance(write, WriteRequest):
            raise TypeError(
                f"write must be WriteRequest or None, got {type(write).__name__}"
            )
        if mbist is not None and not isinstance(mbist, MbistRequest):
            raise TypeError(
                f"mbist must be MbistRequest or None, got {type(mbist).__name__}"
            )
        read_list = tuple(read_requests)
        seen_ports: set[int] = set()
        for request in read_list:
            if not isinstance(request, ReadRequest):
                raise TypeError(
                    "read_requests must contain ReadRequest, got "
                    f"{type(request).__name__}"
                )
            if request.port in seen_ports:
                raise ValueError(
                    f"duplicate read request for port {request.port} in one cycle"
                )
            seen_ports.add(request.port)
        self.driver.drive_cycle(
            read_requests=read_list,
            write=write,
            mbist=mbist,
            reset=reset,
        )
        try:
            await self.driver.wait_cycles(1)
            snapshot = await self.monitor.next_snapshot()
        finally:
            self.driver.idle()
        return self.checker.on_snapshot(snapshot)

    async def idle(self, cycles: int = 1) -> CheckedCycle | None:
        """Advance legal idle cycles with all optional inputs low."""
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        last = None
        for _ in range(cycles):
            last = await self.step()
        return last

    async def reset(
        self, reset_cycles: int = 2, scan_cycles: int = 258
    ) -> CheckedCycle | None:
        """Apply high-active reset, release, and cover the full 256-set scan."""
        if reset_cycles < 1:
            raise ValueError("reset_cycles must be at least 1")
        if scan_cycles < 256:
            raise ValueError("scan_cycles must cover at least 256 scan sets")
        for _ in range(reset_cycles):
            await self.step(reset=True)
        return await self.idle(scan_cycles)

    async def write(
        self,
        idx: int,
        way_en: int = 0xF,
        tag: int = 0,
    ) -> WriteReceipt:
        """Emit one functional write and report independent commit status."""
        request = WriteRequest(idx=idx, way_en=way_en, tag=tag)
        checked = await self.step(write=request)
        return WriteReceipt(
            request=request,
            issue_cycle=checked.snapshot.cycle,
            committed=checked.write_committed,
        )

    async def emit_reads(
        self, requests: Iterable[ReadRequest]
    ) -> tuple[ReadAttempt, ...]:
        """Emit one same-cycle read batch and report independent acceptance.

        Emission is the sampled request cycle; acceptance comes from the
        independent model acceptance contract, not from a DUT ready output.
        """
        request_list = tuple(requests)
        if not request_list:
            raise ValueError("emit_reads requires at least one ReadRequest")
        checked = await self.step(read_requests=request_list)
        accepted_ports = {request.port for request in checked.accepted_reads}
        return tuple(
            ReadAttempt(
                request=request,
                issue_cycle=checked.snapshot.cycle,
                accepted=request.port in accepted_ports,
            )
            for request in request_list
        )

    async def receive_reads(
        self, attempts: Iterable[ReadAttempt]
    ) -> Mapping[int, ReadResponse]:
        """Collect the next-edge responses owed by accepted read attempts."""
        attempt_list = tuple(attempts)
        for attempt in attempt_list:
            if not isinstance(attempt, ReadAttempt):
                raise TypeError(
                    "receive_reads expects ReadAttempt objects, got "
                    f"{type(attempt).__name__}"
                )
        accepted_ports = {
            attempt.request.port for attempt in attempt_list if attempt.accepted
        }
        if not accepted_ports:
            raise ReadNotAcceptedError(
                "no accepted read attempt in batch; no response is owed"
            )
        checked = await self.step()
        responses = {response.port: response for response in checked.read_responses}
        missing = accepted_ports - set(responses)
        unexpected = set(responses) - accepted_ports
        if missing or unexpected:
            raise CheckerIncompleteError(
                "read response obligation mismatch: "
                f"missing={sorted(missing)}, unexpected={sorted(unexpected)}"
            )
        return {port: responses[port] for port in accepted_ports}

    async def read(
        self,
        port: int,
        idx: int,
    ) -> ReadResponse:
        """Emit one functional read and return its next-edge checked response.

        Raises ReadNotAcceptedError when the independent acceptance contract
        rejects the request; rejected cycles have no response obligation.
        """
        request = ReadRequest(port=port, idx=idx)
        attempts = await self.emit_reads([request])
        if not attempts[0].accepted:
            raise ReadNotAcceptedError(
                f"read port={port} idx={idx} was not accepted in cycle "
                f"{attempts[0].issue_cycle}; no response is owed"
            )
        responses = await self.receive_reads(attempts)
        return responses[port]

    async def read_many(
        self, requests: Iterable[ReadRequest]
    ) -> Mapping[int, ReadResponse]:
        """Emit same-cycle reads and return next-edge responses for all of them."""
        request_list = tuple(requests)
        if not request_list:
            raise ValueError("read_many requires at least one ReadRequest")
        attempts = await self.emit_reads(request_list)
        rejected = [attempt for attempt in attempts if not attempt.accepted]
        if rejected:
            raise ReadNotAcceptedError(
                "read request(s) not accepted: "
                + ", ".join(
                    f"port={attempt.request.port} idx={attempt.request.idx}"
                    for attempt in rejected
                )
            )
        return await self.receive_reads(attempts)

    async def mbist(self, request: MbistRequest) -> MbistReceipt:
        """Emit one MBIST/DFT request and report independent capture status."""
        if not isinstance(request, MbistRequest):
            raise TypeError(
                f"mbist requires MbistRequest, got {type(request).__name__}"
            )
        checked = await self.step(mbist=request)
        return MbistReceipt(
            request=request,
            issue_cycle=checked.snapshot.cycle,
            captured=checked.mbist_captured,
        )

    async def finish(
        self,
        *,
        timeout_cycles: int = 0,
        observe_cycles: int = 0,
    ) -> None:
        """Close obligations without resetting or synthesising missing responses."""
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        if timeout_cycles and observe_cycles > timeout_cycles:
            raise ValueError("observe_cycles cannot exceed timeout_cycles")
        if observe_cycles:
            await self.idle(observe_cycles)
        self.checker.finish()


__all__ = [
    "DuplicatedTagArrayEnv",
    "ReadNotAcceptedError",
]
