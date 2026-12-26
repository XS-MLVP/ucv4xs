"""DUT environment and transaction API for the MemTrigger combinational unit.

The root conftest creates and registers one native DUTMemTrigger per test and
starts one MemTriggerEnv with a single Execution that owns the single input
driver and the single observation monitor.  All real exported ports are bound
through the checked Toffee Bundle defined in `env.bundle` (fields, directions,
widths and single ownership; missing or extra fields raise instead of being
zero-filled).

MemTrigger has no clock, reset, handshake or backpressure port.  Each
transaction is a complete combinational input vector validated against the
exact field set and port-width legal domain, then driven by the single input
driver.  The transaction lifecycle is explicit:

* offered  - a caller presents a request to `issue`/`apply`; unknown or
  missing fields and out-of-width values are rejected before any DUT input is
  written.
* issued   - the validated request is launched to the single-owner driver.
* accepted - all 38 real input leaves have been written and `CombStable` has
  been reached.  There is no ready/valid handshake, so every issued valid
  request is accepted exactly once.
* observed - the single monitor consumer receives the immutable all-port
  snapshot captured on `CombStable` (`receive`).
* completed/checked - the independent checker evaluates triggerAction against
  the specification formula (`complete`); formal coverage is sampled only after
  that evaluation.  The unresolved breakpoint 4'h0/4'hA branch is recorded as
  open and never counted as checked/completed; its reached coverage bins still
  record the observed legal stimulus and observed RTL encoding, not a
  correctness verdict.  `finish` reconciles
  offered/issued/accepted/observed/checked/open/completed and never resets the
  DUT or fabricates responses.

The minimal legal transaction is the all-zero vector
(`MemTriggerTransaction()` or `minimal_legal_transaction()`): no slot is
enabled or can fire, so the independent action aggregation formula returns the
fixed expected 4'hF.  A single-slot scalar matchType=0 equal match with
`action=4'h1` is the minimal positive-hit legal transaction (fixed expected
4'h1).  Both expectations come from the verification-spec formula, never from
the observed DUT output.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import BundleValue, Execution, XCommClockBackend

from checker import CheckResult, MemTriggerChecker
from coverage import create_coverage
from dut.MemTrigger import DUTMemTrigger

from .bundle import (
    BundleBindingError,
    INPUT_PORT_NAMES,
    OUTPUT_PORT_NAMES,
    MemTriggerPorts,
    PortSpec,
    bind_memtrigger_ports,
    idle_input_values,
)
from .driver import MemTriggerInputDriver
from .monitor import MemTriggerMonitor

__all__ = [
    "BundleBindingError",
    "PortSpec",
    "INPUT_PORTS",
    "OUTPUT_PORT",
    "TransactionValidationError",
    "TriggerSlot",
    "MemTriggerTransaction",
    "TransactionTicket",
    "TransactionResponse",
    "minimal_legal_transaction",
    "MemTriggerEnv",
]

# Backwards-compatible flat names derived from the single port contract table.
INPUT_PORTS = INPUT_PORT_NAMES
OUTPUT_PORT = OUTPUT_PORT_NAMES[0]

_SLOT_FIELDS: tuple[str, ...] = (
    "matchType",
    "select",
    "timing",
    "action",
    "chain",
    "load",
    "tdata2",
)
_SLOT_WIDTHS: Mapping[str, int] = {
    "matchType": 2,
    "select": 1,
    "timing": 1,
    "action": 4,
    "chain": 1,
    "load": 1,
    "tdata2": 64,
}
_SLOT_ATTR_TO_API: Mapping[str, str] = {
    "match_type": "matchType",
    "select": "select",
    "timing": "timing",
    "action": "action",
    "chain": "chain",
    "load": "load",
    "tdata2": "tdata2",
}
_TOP_FIELDS: tuple[str, ...] = ("csr", "loadStore")
_CSR_FIELDS: tuple[str, ...] = (
    "slots",
    "tEnableVec",
    "debugMode",
    "triggerCanRaiseBpExp",
)
_LOADSTORE_FIELDS: tuple[str, ...] = (
    "vaddr",
    "isVectorUnitStride",
    "mask",
    "isPrf",
)


class TransactionValidationError(ValueError):
    """Raised when a request violates the exact MemTrigger input contract."""


def _require_exact_mapping(
    mapping: Any, expected: tuple[str, ...], where: str
) -> Mapping[str, Any]:
    if not isinstance(mapping, Mapping):
        raise TransactionValidationError(
            "request shape mismatch: "
            f"{where} must be a mapping, got {type(mapping).__name__}"
        )
    keys = set(mapping.keys())
    expected_set = set(expected)
    missing = [name for name in expected if name not in keys]
    extra = sorted(str(name) for name in keys - expected_set)

    def qualify(name: str) -> str:
        return name if where == "request" else f"{where}.{name}"

    if missing or extra:
        details: list[str] = []
        if missing:
            details.append(
                "missing field(s): " + ", ".join(qualify(name) for name in missing)
            )
        if extra:
            details.append(
                "unknown field(s): " + ", ".join(qualify(name) for name in extra)
            )
        raise TransactionValidationError("request shape mismatch: " + "; ".join(details))
    return mapping


def _check_width(name: str, value: Any, width: int) -> None:
    if not isinstance(value, int):
        raise TransactionValidationError(
            f"field {name} requires an integer value, got {type(value).__name__}"
        )
    maximum = (1 << width) - 1
    if value < 0 or value > maximum:
        raise TransactionValidationError(
            f"field {name} value {value} is outside the {width}-bit unsigned "
            f"legal range [0, {maximum}]"
        )


@dataclass(frozen=True)
class TriggerSlot:
    """One validated CSR trigger slot input configuration (all fields required)."""

    match_type: int = 0
    select: int = 0
    timing: int = 0
    action: int = 0
    chain: int = 0
    load: int = 0
    tdata2: int = 0

    def __post_init__(self) -> None:
        for attr, api_name in _SLOT_ATTR_TO_API.items():
            _check_width(
                f"slot.{api_name}", getattr(self, attr), _SLOT_WIDTHS[api_name]
            )

    @classmethod
    def from_mapping(cls, mapping: Any, where: str = "slot") -> "TriggerSlot":
        slot = _require_exact_mapping(mapping, _SLOT_FIELDS, where)
        for api_name in _SLOT_FIELDS:
            _check_width(
                f"{where}.{api_name}", slot[api_name], _SLOT_WIDTHS[api_name]
            )
        return cls(
            match_type=slot["matchType"],
            select=slot["select"],
            timing=slot["timing"],
            action=slot["action"],
            chain=slot["chain"],
            load=slot["load"],
            tdata2=slot["tdata2"],
        )

    def to_bundle_values(self) -> dict[str, int]:
        """Return this slot using the exact real Bundle field names."""

        return {
            "matchType": self.match_type,
            "select": self.select,
            "timing": self.timing,
            "action": self.action,
            "chain": self.chain,
            "load": self.load,
            "tdata2": self.tdata2,
        }


@dataclass(frozen=True)
class MemTriggerTransaction:
    """A complete legal input transaction for the combinational MemTrigger.

    Construction validates exact field presence, rejects unknown fields and
    checks every field against its port width.  Missing values are never
    zero-filled; the all-zero and all-disabled state must be requested
    explicitly via `MemTriggerTransaction()` / `minimal_legal_transaction()`.
    Producer legal-domain gaps recorded as inferred/open in the verification
    spec are not narrowed by invented extra restrictions here.
    """

    slots: tuple[TriggerSlot, ...] = (TriggerSlot(),) * 4
    t_enable_vec: tuple[int, ...] = (0, 0, 0, 0)
    debug_mode: int = 0
    trigger_can_raise_bp_exp: int = 0
    vaddr: int = 0
    is_vector_unit_stride: int = 0
    mask: int = 0
    is_prf: int = 0

    def __post_init__(self) -> None:
        raw_slots = self.slots
        if isinstance(raw_slots, (str, bytes, Mapping)) or not isinstance(
            raw_slots, (tuple, list)
        ):
            raise TransactionValidationError(
                "request shape mismatch: csr.slots must be a sequence of 4 slots"
            )
        if len(raw_slots) != 4:
            raise TransactionValidationError(
                "request shape mismatch: csr.slots expects exactly 4 slots, "
                f"got {len(raw_slots)}"
            )
        converted_slots: list[TriggerSlot] = []
        for index, item in enumerate(raw_slots):
            if isinstance(item, TriggerSlot):
                converted_slots.append(item)
            elif isinstance(item, Mapping):
                converted_slots.append(
                    TriggerSlot.from_mapping(item, where=f"csr.slots[{index}]")
                )
            else:
                raise TransactionValidationError(
                    f"request shape mismatch: csr.slots[{index}] must be a "
                    "TriggerSlot or mapping"
                )
        object.__setattr__(self, "slots", tuple(converted_slots))

        raw_enables = self.t_enable_vec
        if isinstance(raw_enables, (str, bytes, Mapping)) or not isinstance(
            raw_enables, (tuple, list)
        ):
            raise TransactionValidationError(
                "request shape mismatch: csr.tEnableVec must be a sequence of 4 values"
            )
        if len(raw_enables) != 4:
            raise TransactionValidationError(
                "request shape mismatch: csr.tEnableVec expects exactly 4 "
                f"values, got {len(raw_enables)}"
            )
        enables = tuple(raw_enables)
        for index, value in enumerate(enables):
            _check_width(f"csr.tEnableVec[{index}]", value, 1)
        object.__setattr__(self, "t_enable_vec", enables)

        _check_width("csr.debugMode", self.debug_mode, 1)
        _check_width("csr.triggerCanRaiseBpExp", self.trigger_can_raise_bp_exp, 1)
        _check_width("loadStore.vaddr", self.vaddr, 50)
        _check_width("loadStore.isVectorUnitStride", self.is_vector_unit_stride, 1)
        _check_width("loadStore.mask", self.mask, 16)
        _check_width("loadStore.isPrf", self.is_prf, 1)

    @classmethod
    def from_mapping(cls, mapping: Any) -> "MemTriggerTransaction":
        """Build a transaction from the exact nested Bundle-shaped mapping."""

        request = _require_exact_mapping(mapping, _TOP_FIELDS, "request")
        csr = _require_exact_mapping(request["csr"], _CSR_FIELDS, "csr")
        load_store = _require_exact_mapping(
            request["loadStore"], _LOADSTORE_FIELDS, "loadStore"
        )

        raw_slots = csr["slots"]
        if isinstance(raw_slots, (str, bytes, Mapping)) or not isinstance(
            raw_slots, (tuple, list)
        ):
            raise TransactionValidationError(
                "request shape mismatch: csr.slots must be a sequence of 4 slot mappings"
            )
        if len(raw_slots) != 4:
            raise TransactionValidationError(
                "request shape mismatch: csr.slots expects exactly 4 slots, "
                f"got {len(raw_slots)}"
            )
        slots = tuple(
            TriggerSlot.from_mapping(item, where=f"csr.slots[{index}]")
            for index, item in enumerate(raw_slots)
        )

        raw_enables = csr["tEnableVec"]
        if isinstance(raw_enables, (str, bytes, Mapping)) or not isinstance(
            raw_enables, (tuple, list)
        ):
            raise TransactionValidationError(
                "request shape mismatch: csr.tEnableVec must be a sequence of 4 values"
            )
        if len(raw_enables) != 4:
            raise TransactionValidationError(
                "request shape mismatch: csr.tEnableVec expects exactly 4 "
                f"values, got {len(raw_enables)}"
            )
        return cls(
            slots=slots,
            t_enable_vec=tuple(raw_enables),
            debug_mode=csr["debugMode"],
            trigger_can_raise_bp_exp=csr["triggerCanRaiseBpExp"],
            vaddr=load_store["vaddr"],
            is_vector_unit_stride=load_store["isVectorUnitStride"],
            mask=load_store["mask"],
            is_prf=load_store["isPrf"],
        )

    def to_bundle_values(self) -> dict[str, Any]:
        """Return the exact nested Bundle-shaped mapping for the single driver."""

        return {
            "csr": {
                "slots": tuple(slot.to_bundle_values() for slot in self.slots),
                "tEnableVec": tuple(self.t_enable_vec),
                "debugMode": self.debug_mode,
                "triggerCanRaiseBpExp": self.trigger_can_raise_bp_exp,
            },
            "loadStore": {
                "vaddr": self.vaddr,
                "isVectorUnitStride": self.is_vector_unit_stride,
                "mask": self.mask,
                "isPrf": self.is_prf,
            },
        }

    @classmethod
    def minimal(cls) -> "MemTriggerTransaction":
        """Return the minimal legal all-zero/no-slot transaction (expected 4'hF)."""

        return cls()


def minimal_legal_transaction() -> MemTriggerTransaction:
    """Return the minimal legal all-zero transaction with fixed expected 4'hF."""

    return MemTriggerTransaction.minimal()


@dataclass(frozen=True)
class TransactionTicket:
    """Handle returned after a request was launched and accepted by the driver.

    Issuance is presentation of the complete combinational vector to the single
    driver; acceptance is completion of all input writes and `CombStable`.
    MemTrigger has no ready/valid handshake, so no response or comparison is
    implied by this handle.
    """

    uid: int
    request: MemTriggerTransaction


@dataclass(frozen=True)
class TransactionResponse:
    """One immutable all-port observation delivered by the single monitor."""

    uid: int
    request: MemTriggerTransaction
    snapshot: Any


class MemTriggerEnv:
    """Bind the native DUT, single driver, monitor, checker and coverage."""

    def __init__(self, dut: DUTMemTrigger):
        if dut is None:
            raise ValueError("MemTriggerEnv requires a native DUT instance")
        self.dut = dut
        self.ports: MemTriggerPorts = bind_memtrigger_ports(dut)
        self.bundle = self.ports.full
        self.inputs = self.ports.inputs
        self.outputs = self.ports.outputs
        self.input_driver = MemTriggerInputDriver(self.ports)
        self.monitor = MemTriggerMonitor(self.ports)
        self.checker = MemTriggerChecker()
        self.coverage = create_coverage(capture=True)
        self._backend: XCommClockBackend | None = None
        self._execution_cm: Execution | None = None
        self.execution: Execution | None = None
        self.last_snapshot: Any = None
        self._next_uid = 1
        self._pending: dict[int, TransactionTicket] = {}
        self._awaiting_completion: dict[int, TransactionResponse] = {}
        self.ledger = {
            "offered": 0,
            "issued": 0,
            "accepted": 0,
            "observed": 0,
            "checked": 0,
            "completed": 0,
            "open": 0,
        }

    async def start(self) -> "MemTriggerEnv":
        """Create the single backend/Execution and enter it."""
        if self._execution_cm is not None:
            raise RuntimeError("MemTriggerEnv Execution is already active")
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution_cm = Execution(
            self._backend,
            drivers=[self.input_driver],
            monitors=[self.monitor],
        )
        try:
            self.execution = await self._execution_cm.__aenter__()
        except BaseException:
            cm, self._execution_cm = self._execution_cm, None
            backend, self._backend = self._backend, None
            try:
                await cm.__aexit__(None, None, None)
            except BaseException:
                pass
            if backend is not None:
                backend.close()
            raise
        return self

    async def close(self, exc_type=None, exc=None, tb=None) -> None:
        """Close Execution/components first, then the backend; never the DUT."""
        try:
            cm, self._execution_cm = self._execution_cm, None
            if cm is not None:
                try:
                    await cm.__aexit__(exc_type, exc, tb)
                finally:
                    self.execution = None
        finally:
            backend, self._backend = self._backend, None
            if backend is not None:
                backend.close()

    async def __aenter__(self) -> "MemTriggerEnv":
        return await self.start()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close(exc_type, exc, tb)

    @staticmethod
    def validate(request: Any) -> MemTriggerTransaction:
        """Validate and normalize a request without driving any DUT pin."""
        if isinstance(request, MemTriggerTransaction):
            return request
        if isinstance(request, Mapping):
            return MemTriggerTransaction.from_mapping(request)
        raise TransactionValidationError(
            "request shape mismatch: expected MemTriggerTransaction or a "
            "mapping with csr/loadStore groups, got "
            f"{type(request).__name__}"
        )

    def _require_active_execution(self) -> None:
        if self.execution is None:
            raise RuntimeError(
                "MemTriggerEnv requires an active Execution; use the env "
                "fixture or 'async with env'"
            )

    async def issue(self, request: Any) -> TransactionTicket:
        """Offer, validate, launch and accept one complete input transaction.

        On validation failure the request is counted as offered but not
        issued/accepted and no DUT input is written.
        """
        self._require_active_execution()
        self.ledger["offered"] += 1
        transaction = self.validate(request)
        uid = self._next_uid
        self._next_uid += 1
        ticket = TransactionTicket(uid=uid, request=transaction)
        self.ledger["issued"] += 1
        await self.input_driver.send(transaction)
        self.ledger["accepted"] += 1
        self._pending[uid] = ticket
        return ticket

    async def receive(self, ticket: TransactionTicket) -> TransactionResponse:
        """Consume the first immutable observation for an accepted request."""
        self._require_active_execution()
        if not isinstance(ticket, TransactionTicket):
            raise TypeError("receive() requires a TransactionTicket from issue()")
        if ticket.uid not in self._pending or self._pending[ticket.uid] != ticket:
            raise RuntimeError(
                f"unknown or already-received transaction ticket uid={ticket.uid}"
            )
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        self._pending.pop(ticket.uid)
        self.ledger["observed"] += 1
        self.last_snapshot = snapshot
        response = TransactionResponse(
            uid=ticket.uid, request=ticket.request, snapshot=snapshot
        )
        self._awaiting_completion[ticket.uid] = response
        return response

    def complete(self, response: TransactionResponse) -> CheckResult:
        """Independently compare a received response and settle the obligation."""
        self._require_active_execution()
        if not isinstance(response, TransactionResponse):
            raise TypeError(
                "complete() requires a TransactionResponse from receive()"
            )
        if (
            response.uid not in self._awaiting_completion
            or self._awaiting_completion[response.uid] != response
        ):
            raise RuntimeError(
                f"unknown or already-completed transaction response uid={response.uid}"
            )
        snapshot = response.snapshot
        self.last_snapshot = snapshot
        result = self.checker.check(snapshot)
        self._awaiting_completion.pop(response.uid)
        if result.open:
            self.ledger["open"] += 1
        else:
            self.ledger["checked"] += 1
            self.ledger["completed"] += 1
        # The independent checker has evaluated this observation: either a
        # checked value comparison or an explicit open classification for the
        # unresolved breakpoint encoding.  Reached coverage records the legal
        # stimulus and observed encoding; an open result is still never
        # counted as checked/completed/passed.
        self.coverage.sample_snapshot(snapshot, compared=True)
        return result

    async def apply(self, request: Any) -> CheckResult:
        """Drive one complete input vector, observe and independently check it."""
        ticket = await self.issue(request)
        response = await self.receive(ticket)
        return self.complete(response)

    async def reset(self) -> CheckResult:
        """Drive the minimal legal all-zero transaction (fixed expected 4'hF)."""
        return await self.apply(minimal_legal_transaction())

    async def finish(self) -> dict[str, Any]:
        """Verify obligation conservation; never reset or add responses."""
        ledger = dict(self.ledger)
        if ledger["offered"] != ledger["accepted"]:
            raise AssertionError(
                "MemTrigger finish: "
                f"{ledger['offered'] - ledger['accepted']} offered request(s) "
                "were not accepted"
            )
        if ledger["offered"] != ledger["issued"]:
            raise AssertionError(
                "MemTrigger finish: "
                f"{ledger['offered'] - ledger['issued']} offered request(s) "
                "were not issued"
            )
        if ledger["issued"] != ledger["accepted"]:
            raise AssertionError(
                "MemTrigger finish: "
                f"{ledger['issued'] - ledger['accepted']} issued request(s) "
                "were not accepted"
            )
        if ledger["accepted"] != ledger["observed"]:
            raise AssertionError(
                "MemTrigger finish: "
                f"{ledger['accepted'] - ledger['observed']} accepted request(s) "
                "have no observation"
            )
        if ledger["observed"] != ledger["checked"] + ledger["open"]:
            raise AssertionError(
                "MemTrigger finish: "
                f"{ledger['observed'] - ledger['checked'] - ledger['open']} "
                "observation(s) were neither checked nor recorded open"
            )
        if ledger["completed"] != ledger["checked"]:
            raise AssertionError(
                "MemTrigger finish: "
                f"{ledger['checked'] - ledger['completed']} checked "
                "observation(s) were not completed"
            )
        if self.monitor.captured_count != ledger["observed"]:
            raise AssertionError(
                "MemTrigger finish: monitor captured "
                f"{self.monitor.captured_count} snapshot(s), consumed "
                f"{ledger['observed']}"
            )
        if self._pending or self._awaiting_completion:
            raise AssertionError(
                "MemTrigger finish: outstanding transaction handles remain "
                f"(pending={len(self._pending)}, "
                f"awaiting_completion={len(self._awaiting_completion)})"
            )
        status = self.checker.status()
        if status["failed"]:
            raise AssertionError(
                f"MemTrigger finish: {status['failed']} comparison(s) failed"
            )
        if status["checked"] != ledger["checked"]:
            raise AssertionError(
                "MemTrigger finish: checker checked "
                f"{status['checked']} vs ledger {ledger['checked']}"
            )
        if status["open"] != ledger["open"]:
            raise AssertionError(
                "MemTrigger finish: checker open "
                f"{status['open']} vs ledger {ledger['open']}"
            )
        return {"ledger": ledger, "checker": status}

    def evaluate(self) -> None:
        """Re-evaluate the combinational DUT outside an active Execution."""
        if self.execution is not None:
            raise RuntimeError(
                "evaluate() is not used with an active Execution; use apply()"
            )
        self.dut.RefreshComb()

    @property
    def trigger_action(self) -> int:
        """Read the sampled 4-bit triggerAction output."""
        return int(self.outputs.toLoadStore.triggerAction.value)

    def input_snapshot(self) -> Mapping[str, Any]:
        """Return an immutable snapshot of all input ports."""
        return self.inputs.sample().as_dict()

    def output_snapshot(self) -> BundleValue:
        """Return an immutable snapshot of the observable output ports."""
        return self.outputs.sample()
