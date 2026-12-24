"""Transaction environment for SyncDataModuleTemplate_BackendPC_64entry.

Responsibilities and design notes
--------------------------------
* Single advancer.  The DUT is a single-clock synchronous memory with no
  ready/valid, busy, error or cancel port.  Exactly one clock advancer exists:
  :meth:`Driver.advance` calls ``self.dut.Step(1)`` once per accepted edge.  No
  other component calls ``Step``, and no Toffee ``Execution`` is entered, so
  there is no second timing driver.  Toffee's Driver/Monitor/Scoreboard are
  ready/valid and Execution-phase oriented; this interface exposes no
  handshake or response token, so a minimal cycle-accurate driver/monitor is
  used and the difference is recorded here instead of inventing a handshake.
* Port contract.  Every physical leaf is resolved and uniquely owned by
  :func:`env.bundle.bind_dut` before any transaction.  This module drives and
  samples the exported leaves by the names in that validated map, so a missing,
  mis-directed, mis-sized or doubly claimed leaf fails during construction
  instead of being silently zero-filled.
* Independent oracle.  :class:`IndependentModel` is a 64 x 50 software store
  updated only from write events this environment accepted and that committed at
  the documented edge.  It never reads a DUT internal register and never copies
  a DUT output back into the model.
* Checker.  Every edge takes one snapshot of all 17 read-data outputs and
  compares the full 50-bit payload against the model, or against the effective
  write data during a write-effective cycle.  Addresses that were never written
  (OPEN-RESET-01) are counted as undefined, never silently passed.

Timing model (derived from observed native behaviour and the confirmed spec)
----------------------------------------------------------------------------
At rising edge E_n a read request with ren=1 latches raddr; the output for that
address is observable only after the next edge evaluation, so the environment
samples the read data on E_{n+1}.  A write with wen=1 at E_n latches
waddr/wdata, is effective during (E_n, E_{n+1}) with a same-address read
bypass, and commits to the bank at E_{n+1}.  Concretely, at each edge the
environment:

* keeps the read addresses registered at the previous edge,
* commits the write accepted at the previous edge,
* latches the current read addresses (ren=1) for the next sample edge,
* accepts the current write (wen=1) as the pending write, and
* compares the sampled outputs against the previous-edge addresses, using the
  just-committed write as the same-address bypass.
"""

from __future__ import annotations

import importlib.util as _importlib_util
import os as _os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUT = _ucv_load_dut_class('sync_data_module_template_backend_pc_64_entry')

from .bundle import (
    ADDR_WIDTH,
    DATA_WIDTH,
    READ_PORTS,
    READ_PORT_COUNT,
    WRITE_PORT,
    DUTBundle,
    bind_dut,
)
from .driver import Driver
from .monitor import Monitor
from .transaction import (
    ADDRESS_SPACE,
    DATA_LIMIT,
    AcceptBatch,
    BasicTransactionAPI,
    InvalidAddressError,
    InvalidDataError,
    InvalidReadPortError,
    MissingFieldError,
    ObserveBatch,
    ReadAccept,
    ReadRequest,
    ReadResponse,
    ReadTransaction,
    TransactionError,
    UnknownFieldError,
    WriteAccept,
    WriteComplete,
    WriteRequest,
    WriteTransaction,
    build_read_request,
    build_write_request,
    validate_address,
    validate_data,
    validate_read_port,
)

ADDRESS_MASK = (1 << ADDR_WIDTH) - 1
DATA_MASK = (1 << DATA_WIDTH) - 1
DEPTH = 1 << ADDR_WIDTH  # 64 entries
BANK_SHIFT = 4
ENTRY_MASK = 0xF


def _load_functional_coverage():
    """Load the project-level coverage.py without shadowing the named package."""

    project_root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    module_path = _os.path.join(project_root, "coverage.py")
    spec = _importlib_util.spec_from_file_location("_dut_functional_coverage", module_path)
    module = _importlib_util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_COVERAGE_MODULE = None
_SHARED_FUNCTIONAL_COVERAGE = None


def functional_coverage():
    """Return the process-wide functional coverage hub for non-selftest tests."""

    global _COVERAGE_MODULE, _SHARED_FUNCTIONAL_COVERAGE
    if _SHARED_FUNCTIONAL_COVERAGE is None:
        if _COVERAGE_MODULE is None:
            _COVERAGE_MODULE = _load_functional_coverage()
        _SHARED_FUNCTIONAL_COVERAGE = _COVERAGE_MODULE.build_functional_coverage()
    return _SHARED_FUNCTIONAL_COVERAGE


def bank_of(address: int) -> int:
    """Return the bank selected by address bits [5:4]."""

    return (address >> BANK_SHIFT) & 0x3


def entry_of(address: int) -> int:
    """Return the entry selected by address bits [3:0]."""

    return address & ENTRY_MASK


class CheckerMismatch(AssertionError):
    """A sampled read output disagrees with the independent model."""


class UnsettledWriteError(AssertionError):
    """An accepted write was never committed (or explicitly discarded)."""


class UnsettledReadError(AssertionError):
    """A read was emitted or accepted but its response was never compared."""


@dataclass
class WriteEvent:
    """One accepted write, from the accept edge to its commit edge."""

    accept_cycle: int
    address: int
    data: int
    commit_cycle: Optional[int] = None
    discarded: bool = False


@dataclass
class ReadEvent:
    """One accepted read: which port registered which address at which edge."""

    accept_cycle: int
    port: int
    address: int


@dataclass
class TickSnapshot:
    """All relevant ports captured for one edge (post-edge combinational cycle)."""

    cycle: int
    reset: int
    ren: Tuple[int, ...]
    raddr: Tuple[int, ...]
    rdata: Tuple[int, ...]
    registered_addr: Tuple[int, ...]
    expected: Tuple[Optional[int], ...]
    compared: Tuple[bool, ...]
    bypass: Tuple[bool, ...]
    wen: int
    waddr: int
    wdata: int
    committed: Optional[WriteEvent]
    accepted: Optional[WriteEvent]


class IndependentModel:
    """64 x 50 software store updated only by committed write events."""

    def __init__(self) -> None:
        self._data: Dict[int, int] = {}

    def commit(self, address: int, data: int) -> None:
        self._data[address & ADDRESS_MASK] = data & DATA_MASK

    def is_known(self, address: int) -> bool:
        return (address & ADDRESS_MASK) in self._data

    def value(self, address: int) -> int:
        return self._data[address & ADDRESS_MASK]

    def snapshot(self) -> Dict[int, int]:
        return dict(self._data)


class MemoryChecker:
    """Per-port, per-edge full-width comparison against the independent model.

    A mismatch is recorded and raised for the *current* edge after all 17 ports
    of that snapshot have been compared, so one cycle's evidence is complete
    before the first failure stops the run.
    """

    def __init__(self) -> None:
        self.compared_port_cycles = 0
        self.bypass_checks = 0
        self.undefined_skips = 0
        self.mismatches: List[dict] = []

    def observe(self, snapshot: TickSnapshot) -> None:
        cycle_mismatches = []
        for port in range(READ_PORT_COUNT):
            if not snapshot.compared[port]:
                self.undefined_skips += 1
                continue
            self.compared_port_cycles += 1
            if snapshot.bypass[port]:
                self.bypass_checks += 1
            actual = snapshot.rdata[port]
            expected = snapshot.expected[port]
            if actual != expected:
                cycle_mismatches.append(
                    {
                        "cycle": snapshot.cycle,
                        "port": port,
                        "address": snapshot.registered_addr[port],
                        "bank": bank_of(snapshot.registered_addr[port]),
                        "entry": entry_of(snapshot.registered_addr[port]),
                        "bypass": snapshot.bypass[port],
                        "expected": expected,
                        "actual": actual,
                    }
                )
        if cycle_mismatches:
            self.mismatches.extend(cycle_mismatches)
            details = "; ".join(
                f"port {m['port']} addr {m['address']:#04x} "
                f"expected {m['expected']:#014x} actual {m['actual']:#014x} "
                f"(bypass={m['bypass']})"
                for m in cycle_mismatches
            )
            raise CheckerMismatch(f"read-data mismatch at cycle {snapshot.cycle}: {details}")

    def assert_clean(self) -> None:
        if self.mismatches:
            first = self.mismatches[0]
            raise CheckerMismatch(
                f"{len(self.mismatches)} read-data mismatch(es); first at cycle "
                f"{first['cycle']} port {first['port']} addr {first['address']:#04x}: "
                f"expected {first['expected']:#014x} actual {first['actual']:#014x}"
            )


class DUTEnv(BasicTransactionAPI):
    """Own the native DUT, its validated port bundle and the transaction model.

    Tests only call transaction helpers (:meth:`reset`, :meth:`write`,
    :meth:`read`, :meth:`accept_write`, :meth:`commit_write`,
    :meth:`hold`, :meth:`step`, :meth:`finish`); they never touch a pin or the
    clock directly.  Reset is applied through the same single advancer and is
    never re-issued by a teardown to "clear" obligations.
    """

    def __init__(self, dut: DUT, coverage=None) -> None:
        self.dut = dut
        self.bundle: DUTBundle = bind_dut(dut)
        # The bundle above is the only authority for which physical leaves exist
        # and who owns them; the driver writes them and the monitor samples them.
        self.driver = Driver(dut, self.bundle)
        self.monitor = Monitor(dut, self.bundle)
        self.model = IndependentModel()
        self.checker = MemoryChecker()
        self._coverage = coverage

        self.cycle = 0
        self.pending: Optional[WriteEvent] = None
        self.registered_addr: List[int] = [0] * READ_PORT_COUNT
        self.port_known: List[bool] = [False] * READ_PORT_COUNT

        self.read_history: List[ReadEvent] = []
        self.write_history: List[WriteEvent] = []
        self.reads_accepted = 0
        self.writes_accepted = 0
        self.writes_committed = 0
        self.writes_discarded = 0
        self.last: Optional[TickSnapshot] = None
        self.closed = False
        # Functional-coverage bookkeeping (sampling only; never affects a compare).
        self._hold_cycles = [0] * READ_PORT_COUNT
        self._hold_write = [0] * READ_PORT_COUNT
        self._consecutive_reads = 0
        self._prev_accept_write = False
        self._accepted_addresses = set()
        self._committed_addresses = set()
        # Explicit emit/accept/observe/complete state (see env/transaction.py).
        self._init_transaction_api()

    # -- core edge ---------------------------------------------------------

    def _edge(
        self,
        ren: Optional[List[int]] = None,
        raddr: Optional[List[int]] = None,
        wen: int = 0,
        waddr: int = 0,
        wdata: int = 0,
    ) -> TickSnapshot:
        """Apply one rising edge, update the model and compare all read outputs."""

        ren = list(ren) if ren is not None else [0] * READ_PORT_COUNT
        raddr = list(raddr) if raddr is not None else [0] * READ_PORT_COUNT
        # Reject an out-of-domain drive instead of silently masking it; the
        # public API already validates, and this is the defensive inner gate.
        validate_address(waddr)
        validate_data(wdata)
        for value in raddr:
            validate_address(value)

        # Addresses/known flags as they stood after the *previous* edge.  The
        # DUT read output becomes observable one evaluation after the address is
        # registered, so the rdata sampled below is the data of the read that
        # was accepted at the previous edge.
        sampled_addr = list(self.registered_addr)
        sampled_known = list(self.port_known)

        inflight_at_entry = self.pending is not None

        self.driver.apply(ren, raddr, wen, waddr, wdata)
        # The only clock advance in the environment lives in Driver.advance().
        self.driver.advance()
        self.cycle += 1

        # Sample this edge's read outputs and reset level before deciding the
        # write commit, so the reset level of *this* edge gates the commit.
        rdata, reset = self.monitor.capture()

        # A write accepted at the previous edge commits at this edge, using the
        # address/data it latched then (independent of the current inputs).  It
        # is also the write whose same-address bypass is visible in the rdata
        # sampled for this edge.  The asynchronous reset clears the write-enable
        # pipeline, so an accepted-but-uncommitted write is discarded, never
        # committed, while reset is high on this edge (R-RESET-WEN).
        committed = None
        if self.pending is not None:
            if reset:
                self.pending.discarded = True
                self.writes_discarded += 1
                self.pending = None
            else:
                committed = self.pending
                self.model.commit(committed.address, committed.data)
                committed.commit_cycle = self.cycle
                self.writes_committed += 1
                self.pending = None

        # Reads latch their address at this edge; ports with ren=0 keep theirs.
        # These addresses are sampled on the following edge, not this one.
        for port in range(READ_PORT_COUNT):
            if ren[port]:
                self.registered_addr[port] = raddr[port]
                self.port_known[port] = True
                self.reads_accepted += 1
                self.read_history.append(
                    ReadEvent(self.cycle, port, raddr[port] & ADDRESS_MASK)
                )

        # A write accepted now is effective during the cycle that follows and
        # bypasses same-address reads on the next sampled edge.
        accepted = None
        if wen:
            accepted = WriteEvent(self.cycle, waddr, wdata)
            self.write_history.append(accepted)
            self.pending = accepted
            self.writes_accepted += 1

        expected: List[Optional[int]] = [None] * READ_PORT_COUNT
        compared: List[bool] = [False] * READ_PORT_COUNT
        bypass: List[bool] = [False] * READ_PORT_COUNT
        for port in range(READ_PORT_COUNT):
            if not sampled_known[port]:
                # No legal read had registered this port before this edge:
                # its output content is undefined, not a legal observation.
                continue
            address = sampled_addr[port]
            if committed is not None and committed.address == address:
                # The write accepted at the previous edge bypasses this read
                # during exactly the cycle whose output is sampled now.
                expected[port] = committed.data
                bypass[port] = True
                compared[port] = True
            elif self.model.is_known(address):
                expected[port] = self.model.value(address)
                compared[port] = True

        snapshot = TickSnapshot(
            cycle=self.cycle,
            reset=reset,
            ren=tuple(ren),
            raddr=tuple(raddr),
            rdata=rdata,
            registered_addr=tuple(sampled_addr),
            expected=tuple(expected),
            compared=tuple(compared),
            bypass=tuple(bypass),
            wen=wen,
            waddr=waddr,
            wdata=wdata,
            committed=committed,
            accepted=accepted,
        )
        self.checker.observe(snapshot)
        inflight = (
            inflight_at_entry
            or committed is not None
            or accepted is not None
        )
        if self._coverage is not None:
            self._sample_functional(
                snapshot, sampled_addr, sampled_known, ren, raddr, wen,
                committed, accepted, reset, rdata, inflight,
            )
        self.last = snapshot
        return snapshot

    def _hold_write_activity(self, held_address: int, committed, accepted) -> int:
        """Classify write activity for a hold window: 0 none, 1 other, 2 same."""

        if committed is not None:
            return 2 if committed.address == held_address else 1
        if accepted is not None:
            return 2 if accepted.address == held_address else 1
        if self.pending is not None:
            return 2 if self.pending.address == held_address else 1
        return 0

    def _sample_functional(
        self,
        snapshot,
        sampled_addr,
        sampled_known,
        ren,
        raddr,
        wen,
        committed,
        accepted,
        reset,
        rdata,
        inflight,
    ) -> None:
        """Feed the shared functional coverage hub from exported-port snapshots.

        Sampling never changes pins, clock edges, the model or the checker; it
        only classifies what the independent comparison already observed.
        """

        cov = self._coverage
        any_read = any(ren)

        for port in range(READ_PORT_COUNT):
            if sampled_known[port]:
                cov.sample_read_cycle(
                    port=port,
                    ren=ren[port],
                    raddr=raddr[port],
                    rdata=rdata[port],
                    registered_addr=sampled_addr[port],
                )
                if snapshot.compared[port]:
                    cov.sample_config(address=sampled_addr[port], data=rdata[port])

            if ren[port] == 0:
                if self._hold_cycles[port] == 0:
                    self._hold_write[port] = 0
                self._hold_cycles[port] += 1
                self._hold_write[port] = max(
                    self._hold_write[port],
                    self._hold_write_activity(sampled_addr[port], committed, accepted),
                )
                cov.sample_hold_cycle(
                    hold_cycles=self._hold_cycles[port],
                    reissued=False,
                    write_activity=self._hold_write[port],
                )
            else:
                if self._hold_cycles[port] > 0:
                    cov.sample_hold_cycle(
                        hold_cycles=self._hold_cycles[port],
                        reissued=True,
                        write_activity=self._hold_write[port],
                    )
                self._hold_cycles[port] = 0
                self._hold_write[port] = 0

        if accepted is not None:
            first_accept = accepted.address not in self._accepted_addresses
            cov.sample_write_cycle(
                phase=1,
                address=accepted.address,
                first_write=first_accept,
                back_to_back=self._prev_accept_write,
            )
            self._accepted_addresses.add(accepted.address)
        if committed is not None:
            first_commit = committed.address not in self._committed_addresses
            cov.sample_write_cycle(
                phase=2,
                address=committed.address,
                first_write=first_commit,
                back_to_back=False,
            )
            self._committed_addresses.add(committed.address)
        if accepted is None and committed is None:
            cov.sample_write_cycle(
                phase=0, address=0, first_write=False, back_to_back=False
            )
        self._prev_accept_write = accepted is not None

        if committed is not None:
            for port in range(READ_PORT_COUNT):
                if sampled_known[port]:
                    cov.sample_bypass_cycle(
                        read_address=sampled_addr[port],
                        write_address=committed.address,
                        ren=ren[port],
                    )

        if reset:
            cov.sample_reset_cycle(reset_high=True, inflight=inflight, followup=0)
        else:
            followup = 0
            if accepted is not None:
                followup = 2
            elif any_read:
                followup = 1
            cov.sample_reset_cycle(
                reset_high=False, inflight=inflight, followup=followup
            )

        if any_read:
            self._consecutive_reads += 1
        else:
            self._consecutive_reads = 0
        cov.sample_iface(
            read_active=any_read,
            write_active=bool(wen),
            consecutive_reads=self._consecutive_reads if any_read else 1,
        )

    # -- transaction helpers ----------------------------------------------

    def _check_port(self, port: int) -> None:
        validate_read_port(port)

    def read(self, port: int, address: int) -> TickSnapshot:
        """Read *address* on *port* and return the raw response-edge snapshot.

        The DUT registers the read address on the request edge and presents the
        data on the following edge, so this transaction advances two edges: the
        request then a held sample edge.  The returned TickSnapshot is a raw
        response sample, not an accept or completion token; use
        read_transaction when the emitted/accepted/responded states must stay
        explicit.
        """

        self._check_port(port)
        ren = [0] * READ_PORT_COUNT
        raddr = [0] * READ_PORT_COUNT
        ren[port] = 1
        raddr[port] = validate_address(address)
        self._edge(ren=ren, raddr=raddr)
        return self._edge()

    def read_many(self, requests: Dict[int, int]) -> TickSnapshot:
        """Read every requested port together and return the sampled data edge.

        All addresses are registered on one request edge, then captured on the
        following held edge so the comparison is a true same-cycle snapshot.
        Like read, the returned snapshot is a response sample, not an
        acceptance/completion token.
        """

        ren = [0] * READ_PORT_COUNT
        raddr = [0] * READ_PORT_COUNT
        for port, address in requests.items():
            self._check_port(port)
            ren[port] = 1
            raddr[port] = validate_address(address)
        self._edge(ren=ren, raddr=raddr)
        return self._edge()

    def stream_edge(
        self,
        reads: Optional[Dict[int, int]] = None,
        write: Optional[Tuple[int, int]] = None,
    ) -> TickSnapshot:
        """Drive exactly one rising edge with optional reads and at most one write.

        Unlike the emit/accept/observe helpers, this advances a single edge, so
        a caller can keep io_ren_i=1 on consecutive rising edges (the observe
        helper always inserts a held sample edge).  The returned snapshot's
        rdata/registered_addr belong to the addresses registered before this
        edge; ren/raddr show the request driven on this edge.  Test stimulus
        history, not the output level, decides which response this is.  The
        write accepted here commits on the next edge, like accept_write.
        """

        ren = [0] * READ_PORT_COUNT
        raddr = [0] * READ_PORT_COUNT
        for port, address in (reads or {}).items():
            self._check_port(port)
            ren[port] = 1
            raddr[port] = validate_address(address)

        wen = 0
        waddr = 0
        wdata = 0
        if write is not None:
            waddr = validate_address(write[0])
            wdata = validate_data(write[1])
            wen = 1

        return self._edge(ren=ren, raddr=raddr, wen=wen, waddr=waddr, wdata=wdata)

    def stream_read(self, port: int, address: int) -> TickSnapshot:
        """Drive one read on one edge and sample the previous registration."""

        return self.stream_edge({port: address})

    def accept_write(self, address: int, data: int) -> TickSnapshot:
        """Accept a write at this edge.

        Its same-address bypass appears in the rdata sampled on the following
        edge, which is also the commit edge returned by :meth:`commit_write`.
        """

        validate_address(address)
        validate_data(data)
        return self._edge(wen=1, waddr=address, wdata=data)

    def commit_write(self) -> TickSnapshot:
        """Advance one edge so the accepted write commits to the bank."""

        if self.pending is None:
            raise UnsettledWriteError("commit_write called without an accepted write")
        return self._edge(wen=0)

    def write(self, address: int, data: int) -> TickSnapshot:
        """Accept and commit one write (accept edge then commit edge)."""

        self.accept_write(address, data)
        return self.commit_write()

    def hold(self, cycles: int = 1) -> Optional[TickSnapshot]:
        """Advance *cycles* idle edges, keeping registered addresses held."""

        snapshot = None
        for _ in range(max(1, cycles)):
            snapshot = self._edge()
        return snapshot

    def step(self, cycles: int = 1) -> Optional[TickSnapshot]:
        """Advance *cycles* idle edges through the same single advancer."""

        return self.hold(cycles)

    def reset_sequence(self, cycles: int = 2):
        """Assert reset, advance the high edges, release and settle one edge.

        Returns (high_snapshots, release_snapshot).  The reset only clears the
        write-enable pipeline, so any accepted but uncommitted write is
        discarded (R-RESET-WEN); the committed model, the registered read
        addresses and the storage are preserved (R-RESET-PRESERVE).  The
        high-edge snapshots let a scenario prove the read path was observed
        while reset was asserted instead of only after release.
        """

        # Keep any accepted-but-uncommitted write visible across the first
        # reset-high edge; the reset-aware commit in _edge discards it there, so
        # the reset window still shows the in-flight obligation (R-RESET-WEN).
        self.driver.set_reset(1)
        high = []
        for _ in range(max(1, cycles)):
            high.append(self._edge())
        self.driver.set_reset(0)
        release = self._edge()
        return tuple(high), release

    def reset(self, cycles: int = 2) -> TickSnapshot:
        """Assert the asynchronous reset, release it and return the settle edge."""

        _high, release = self.reset_sequence(cycles)
        return release

    # -- completion --------------------------------------------------------

    def finish(self) -> dict:
        """Verify no read mismatch and no unsettled accepted write remains.

        ``finish`` never commits, resets or fabricates a response to clear an
        obligation; it only reports the outstanding one.
        """

        self.checker.assert_clean()
        if self.pending is not None:
            raise UnsettledWriteError(
                "accepted write at cycle "
                f"{self.pending.accept_cycle} to address {self.pending.address:#04x} "
                "was never committed"
            )
        if self._pending_write is not None:
            raise UnsettledWriteError(
                "write emitted at cycle "
                f"{self._pending_write.emit_cycle} to address "
                f"{self._pending_write.address:#04x} was never accepted"
            )
        if self._pending_accept is not None:
            raise UnsettledReadError(
                "an accepted batch at cycle "
                f"{self._pending_accept.edge_cycle} was never observed"
            )
        if self._pending_reads:
            ports = sorted(request.port for request in self._pending_reads)
            raise UnsettledReadError(
                f"read request(s) emitted but never accepted on port(s) {ports}"
            )
        return self.summary()

    def __enter__(self) -> "DUTEnv":
        """Enter the environment lifecycle; the fixture yields this instance."""

        self.closed = False
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        """Leave the lifecycle without clearing obligations or touching the DUT."""

        self.release()
        return False

    def release(self) -> None:
        """Drop the environment reference from fixture teardown.

        Teardown must not reset, commit or re-drive anything to "clear" an
        obligation; a pending write stays visible to :meth:`finish`.  The flag
        only records that the owning fixture has released this instance.
        """

        self.closed = True

    def summary(self) -> dict:
        return {
            "cycles": self.cycle,
            "reads_accepted": self.reads_accepted,
            "writes_accepted": self.writes_accepted,
            "writes_committed": self.writes_committed,
            "writes_discarded": self.writes_discarded,
            "compared_port_cycles": self.checker.compared_port_cycles,
            "bypass_checks": self.checker.bypass_checks,
            "undefined_skips": self.checker.undefined_skips,
            "mismatches": len(self.checker.mismatches),
            "storage_snapshot": self.model.snapshot(),
        }
