"""Transaction API for IssueQueueVialuVimacVmoveVfcvtVfmac.

This is the single, stable entry point that tests use instead of driving
physical pins.  It distinguishes four events that the guide deliberately keeps
apart:

* **offer**    -- the producer submits a request and the pins are driven for one
  sampling edge (``driver.send`` returning is not acceptance);
* **accept**   -- the DUT state shows the request counted after the sampling
  edge (``status.validNum`` increment under a legal producer history);
* **issue**    -- ``deq_0.valid`` offers the item to the consumer, captured from
  the same-cycle all-port snapshot;
* **response / completion** -- a success or failure pulse is consumed by the
  matching issued item, checked by the observed ``status.validNum`` delta and
  recorded in the obligation ledger.

The API validates the legal input domain (widths, ``vp psrc[7] == 0``), rejects
unknown or missing core fields before any edge is driven, and refuses a
non-legal producer history (enqueue while ``out_canAccept`` is low).  The
independent expected payload for a directly-issued request is produced by
``expected_issued_fields`` from the caller-owned request only; it never reads a
DUT output to build the answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .bundle import PORT_SPECS


ENQ_GROUPS: Tuple[str, str] = ("enq_0", "enq_1")
VALID_PORTS: Tuple[int, ...] = (0, 1)

_ENQ_WIDTHS: Dict[str, int] = {}
for _spec in PORT_SPECS:
    if _spec.group == "enq_0" and _spec.direction == "in" and _spec.name != "valid":
        _ENQ_WIDTHS[_spec.name] = _spec.width

# Fields a caller must state explicitly because they carry the request's
# observable identity; silently defaulting them would hide a missing request.
REQUIRED_FIELDS: Tuple[str, ...] = ("opcode", "robIdx_value")

_IMM_LOW_WIDTH = 5
_VP_PSRC_MASK = 0x7F

# Legal-domain defaults.  Every value is inside the physical width and keeps the
# basic request issuable: all five sources are stored-ready, no wakeup, no
# writeback-busy, no vp source high bit.  Callers override what they care about.
LEGAL_DEFAULTS: Dict[str, int] = {
    "fuType": 1,
    "opcode": 0,
    "vm": 0,
    "src12Rev": 0,
    "vtype_illegal": 0,
    "vtype_vma": 0,
    "vtype_vta": 0,
    "vtype_vsew": 0,
    "vtype_vlmul": 0,
    "srcType_0": 0,
    "srcType_1": 0,
    "srcType_2": 0,
    "v0Ren": 0,
    "vlRen": 0,
    "uopIdx": 0,
    "gpWen": 0,
    "fpWen": 0,
    "vpWen": 0,
    "v0Wen": 0,
    "selImm": 0,
    "imm": 0,
    "frm": 0,
    "fflagsWen": 0,
    "vxsatWen": 0,
    "latency": 0,
    "robIdx_flag": 0,
    "robIdx_value": 0,
    "robIdx_isFormer": 0,
    "chanelIdx": 0,
    "psrc_0": 0,
    "psrc_1": 0,
    "psrc_2": 0,
    "psrcV0": 0,
    "psrcVl": 0,
    "pdest": 0,
    "pdestV0": 0,
    "srcState_0": 1,
    "srcState_1": 1,
    "srcState_2": 1,
    "srcStateV0": 1,
    "srcStateVl": 1,
}


class TransactionError(ValueError):
    """Base class for a rejected transaction request."""


class UnknownFieldError(TransactionError):
    """The request carries a field that the enqueue port does not have."""


class MissingFieldError(TransactionError):
    """A required identity field is absent from the request."""


class IllegalDomainError(TransactionError):
    """A field value is outside its physical width or the legal input domain."""


class IllegalProducerError(TransactionError):
    """The producer history violates the documented acceptance admission."""


class AcceptanceError(AssertionError):
    """The observed state does not confirm the requested acceptance."""


class ResponseMismatchError(AssertionError):
    """A response did not settle the intended issued identity."""


@dataclass(frozen=True)
class EnqueueRequest:
    """One validated enqueue transaction on a logical port."""

    uid: str
    port: int
    payload: Mapping[str, int]

    @property
    def rob_index(self) -> Tuple[int, int, int]:
        return (
            int(self.payload["robIdx_flag"]),
            int(self.payload["robIdx_value"]),
            int(self.payload["robIdx_isFormer"]),
        )

    @property
    def identity(self) -> Tuple[int, int, int]:
        """Request identity is (port, ROB value, opcode)."""

        return (self.port, int(self.payload["robIdx_value"]), int(self.payload["opcode"]))

    def port_values(self) -> Dict[str, int]:
        """Return the exact enqueue-group mapping to drive (including ``valid``)."""

        values = dict(self.payload)
        values["valid"] = 1
        return values


@dataclass
class EnqueueHandle:
    """Per-request lifecycle: offered -> accepted -> issued -> completed/replayed."""

    request: EnqueueRequest
    offered: bool = False
    accepted: Optional[bool] = None
    suppressed: bool = False
    accept_snapshot: Optional[Any] = None
    issue: Optional["IssueHandle"] = None
    response: Optional[str] = None
    completed: bool = False

    @property
    def uid(self) -> str:
        return self.request.uid

    @property
    def identity(self) -> Tuple[int, int, int]:
        return self.request.identity


@dataclass(frozen=True)
class IssueHandle:
    """One observed ``deq_0.valid`` cycle with the frozen same-cycle fields."""

    snapshot: Any
    index: int
    fields: Mapping[str, int]

    @property
    def identity(self) -> Tuple[int, int, int]:
        return (
            int(self.fields["robIdx_flag"]),
            int(self.fields["robIdx_value"]),
            int(self.fields["opcode"]),
        )

    @property
    def valid(self) -> bool:
        return True


def _deq_fields(snapshot: Any) -> Dict[str, int]:
    return {name: int(value) for name, value in snapshot.group("deq_0").items()}


def expected_issued_fields(request: EnqueueRequest) -> Dict[str, int]:
    """Independent structural expectation for a directly issued request.

    Only fields with a fixed one-to-one (or documented truncation) mapping from
    the enqueue payload are returned.  ``bypassDelay``/``bypassSource`` are
    derived from the wakeup history and are intentionally excluded from this
    minimal expectation; they belong to the dedicated wakeup scenarios.
    """

    p = request.payload
    expected: Dict[str, int] = {
        "fuType": p["fuType"],
        "opcode": p["opcode"],
        "robIdx_flag": p["robIdx_flag"],
        "robIdx_value": p["robIdx_value"],
        "robIdx_isFormer": p["robIdx_isFormer"],
        "chanelIdx": p["chanelIdx"],
        "uopIdx": p["uopIdx"],
        "psrc_0": p["psrc_0"],
        "psrc_1": p["psrc_1"],
        "psrc_2": p["psrc_2"],
        "psrcV0_valid": p["v0Ren"],
        "psrcV0_bits": p["psrcV0"],
        "psrcVl_valid": p["vlRen"],
        "psrcVl_bits": p["psrcVl"],
        "imm": p["imm"] & ((1 << _IMM_LOW_WIDTH) - 1),
        "immType": p["selImm"],
        "gpWen": p["gpWen"],
        "fpWen": p["fpWen"],
        "vpWen": p["vpWen"],
        "v0Wen": p["v0Wen"],
        "pdest": p["pdest"],
        "pdestV0": p["pdestV0"],
        "fflagsWen": p["fflagsWen"],
        "vxsatWen": p["vxsatWen"],
        "latency": p["latency"],
        "vm": p["vm"],
        "src12Rev": p["src12Rev"],
        "frm": p["frm"],
        "vtype_illegal": p["vtype_illegal"],
        "vtype_vma": p["vtype_vma"],
        "vtype_vta": p["vtype_vta"],
        "vtype_vsew": p["vtype_vsew"],
        "vtype_vlmul": p["vtype_vlmul"],
    }
    for index in range(3):
        src_type = p[f"srcType_{index}"]
        expected[f"gpRen_{index}"] = src_type & 0x1
        expected[f"fpRen_{index}"] = (src_type >> 1) & 0x1
        expected[f"vpRen_{index}"] = (src_type >> 2) & 0x1
    return expected


class IssueQueueAPI:
    """Validated transaction layer over the owned execution environment."""

    def __init__(self, environment: Any) -> None:
        self.env = environment
        self._uid = 0
        self._last_marker = 0
        self._last_handles: List[EnqueueHandle] = []

    # -- request construction -------------------------------------------------

    def next_uid(self) -> str:
        uid = f"u{self._uid}"
        self._uid += 1
        return uid

    def _validate_payload(self, payload: Mapping[str, int]) -> Dict[str, int]:
        clean: Dict[str, int] = {}
        for name, value in payload.items():
            if name not in _ENQ_WIDTHS:
                raise UnknownFieldError(f"enqueue field {name!r} is not a DUT input")
            if not isinstance(value, int) or isinstance(value, bool):
                raise IllegalDomainError(
                    f"enqueue field {name!r} must be an int, got {value!r}"
                )
            width = _ENQ_WIDTHS[name]
            if value < 0 or value >= (1 << width):
                raise IllegalDomainError(
                    f"enqueue field {name!r}={value} is outside {width}-bit range"
                )
            clean[name] = value
        for index in range(3):
            src_type = clean[f"srcType_{index}"]
            if src_type & 0x4 and clean[f"psrc_{index}"] > _VP_PSRC_MASK:
                raise IllegalDomainError(
                    f"psrc_{index}={clean[f'psrc_{index}']} has bit 7 set but is a "
                    "vp source; legal vp psrc[7] must be 0"
                )
        return clean

    def make_request(
        self,
        port: int,
        *,
        uid: Optional[str] = None,
        **fields: int,
    ) -> EnqueueRequest:
        """Build a validated request, defaulting non-identity fields legally."""

        if port not in VALID_PORTS:
            raise IllegalDomainError(f"port must be one of {VALID_PORTS}, got {port}")
        missing = [name for name in REQUIRED_FIELDS if name not in fields]
        if missing:
            raise MissingFieldError(
                "enqueue request is missing required field(s): " + ", ".join(missing)
            )
        unknown = sorted(set(fields) - set(_ENQ_WIDTHS))
        if unknown:
            raise UnknownFieldError(
                "enqueue request has unknown field(s): " + ", ".join(unknown)
            )
        payload = dict(LEGAL_DEFAULTS)
        payload.update(fields)
        payload = self._validate_payload(payload)
        return EnqueueRequest(
            uid=self.next_uid() if uid is None else str(uid),
            port=port,
            payload=payload,
        )

    # -- offer / accept -------------------------------------------------------

    async def offer(
        self,
        requests: Sequence[EnqueueRequest],
        *,
        flush: Optional[Mapping[str, int]] = None,
        require_can_accept: bool = True,
        extra: Optional[Mapping[str, Any]] = None,
        settle_extra: Optional[Mapping[str, Any]] = None,
    ) -> List[EnqueueHandle]:
        """Drive the enqueue requests for one edge and confirm acceptance.

        ``offer`` is emission; ``accepted`` is only set after the post-edge
        ``status.validNum`` confirms the expected count.  A flush-suppressed
        enqueue is marked ``suppressed`` and is not counted as accepted.

        ``extra`` merges additional upstream-network inputs (for example a
        writeback ``wakeup_*`` or ``busy`` group) into the enqueue edge.
        ``settle_extra`` is applied on the first settle cycle after the edge;
        it lets a scenario present a same-cycle wakeup while the just-accepted
        item is still in its entry staging slot.  These are legitimate upstream
        stimulus ports, not a way to read DUT internals.
        """

        if not requests:
            raise TransactionError("offer requires at least one request")
        ports = [request.port for request in requests]
        if len(set(ports)) != len(ports):
            raise TransactionError("at most one request per enqueue port per edge")
        fresh: List[EnqueueHandle] = []
        seen_uids = set()
        for request in requests:
            if not isinstance(request, EnqueueRequest):
                raise TransactionError("offer expects EnqueueRequest objects")
            if request.uid in seen_uids:
                raise TransactionError(f"duplicate uid {request.uid!r} in one offer")
            seen_uids.add(request.uid)
            fresh.append(EnqueueHandle(request=request, offered=True))

        env = self.env
        if env.monitor.count == 0:
            await env.idle(1)
        current = env.monitor.last()
        flush_active = flush is not None and int(flush.get("valid", 0)) == 1
        if require_can_accept and not flush_active:
            if int(current.group("status")["canAccept"]) == 0:
                raise IllegalProducerError(
                    "out_canAccept is low; enqueue now would violate the producer "
                    "admission and could merge payload into an occupied entry slot"
                )

        overrides: Dict[str, Any] = {}
        for handle in fresh:
            overrides[ENQ_GROUPS[handle.request.port]] = handle.request.port_values()
        if flush is not None:
            overrides["flush"] = dict(flush)
        if extra:
            overrides.update(extra)

        before_valid = int(current.group("status")["validNum"])
        marker = env.monitor.count
        for handle in fresh:
            env.checker.ledger.offer(handle.uid)
        await env.cycle(overrides)
        self._last_marker = marker
        self._last_handles = fresh

        if settle_extra is not None:
            settled = await env.cycle(settle_extra)
        else:
            settled = await env.idle(1)
        expected = len(fresh)
        if not flush_active:
            deadline = env.monitor.count + 4
            while int(settled.group("status")["validNum"]) - before_valid < expected:
                if env.monitor.count >= deadline:
                    raise AcceptanceError(
                        f"expected {expected} accepted request(s), status.validNum "
                        f"stayed at {int(settled.group('status')['validNum'])} "
                        f"(before={before_valid}) after "
                        f"{env.monitor.count - marker} settle cycles"
                    )
                settled = await env.idle(1)

        if flush_active:
            for handle in fresh:
                handle.suppressed = True
                handle.accepted = False
                handle.accept_snapshot = settled
            return fresh

        observed = int(settled.group("status")["validNum"]) - before_valid
        if observed != expected:
            raise AcceptanceError(
                f"expected {expected} accepted request(s), status.validNum changed "
                f"by {observed} (before={before_valid}, after="
                f"{int(settled.group('status')['validNum'])})"
            )
        for handle in fresh:
            env.checker.ledger.accept(handle.uid)
            handle.accepted = True
            handle.accept_snapshot = settled
        return fresh

    # -- issue ----------------------------------------------------------------

    async def wait_issue(
        self,
        *,
        timeout_cycles: int = 8,
        start: Optional[int] = None,
    ) -> IssueHandle:
        """Return the first ``deq_0.valid`` cycle at/after the offer marker.

        The scan starts at the offer cycle so an item that issues from the entry
        slot on the settle edge is still observed.  It does not filter on an
        expected answer; it returns the contract-defined first issue.
        """

        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        env = self.env
        cursor = self._last_marker if start is None else start
        for idle in range(timeout_cycles + 1):
            snapshots = env.monitor.snapshots
            for index in range(cursor, len(snapshots)):
                snapshot = snapshots[index]
                if int(snapshot.group("deq_0")["valid"]) == 1:
                    return IssueHandle(
                        snapshot=snapshot,
                        index=index,
                        fields=_deq_fields(snapshot),
                    )
            cursor = len(snapshots)
            if idle == timeout_cycles:
                break
            await env.idle(1)
        raise AssertionError(
            f"no deq_0.valid within {timeout_cycles} idle cycles after offer"
        )

    def bind_issue(self, handle: EnqueueHandle, issue: IssueHandle) -> None:
        """Attach an observed issue to a handle after identity agreement."""

        if not handle.accepted:
            raise ResponseMismatchError(f"{handle.uid} is not accepted")
        expected = expected_issued_fields(handle.request)
        for field_name in ("robIdx_flag", "robIdx_value", "opcode"):
            if expected[field_name] != issue.fields[field_name]:
                raise ResponseMismatchError(
                    f"{handle.uid} issue identity mismatch on {field_name}: "
                    f"expected {expected[field_name]}, got {issue.fields[field_name]}"
                )
        if self.env is not None:
            self.env.checker.ledger.issue(handle.uid)
        handle.issue = issue

    def check_issue(
        self,
        request: EnqueueRequest,
        issue: IssueHandle,
        *,
        fields: Optional[Sequence[str]] = None,
    ) -> None:
        """Compare the independent expectation against the frozen issue fields."""

        expected = expected_issued_fields(request)
        names = list(fields) if fields is not None else list(expected)
        for name in names:
            if name not in expected:
                raise KeyError(f"no independent expectation for deq field {name!r}")
            if name not in issue.fields:
                raise KeyError(f"issue snapshot has no deq field {name!r}")
            self.env.checker.check(
                expected=expected[name],
                actual=issue.fields[name],
                label=f"{request.uid}.{name}",
            )

    # -- response / completion ------------------------------------------------

    def _resp_override(self, channel: str, fail: bool) -> Dict[str, Any]:
        if channel not in ("is0", "is1"):
            raise IllegalDomainError(f"response channel must be is0/is1, got {channel}")
        return {
            "resp": {
                f"{channel}_fail": 1 if fail else 0,
                f"{channel}_success": 0 if fail else 1,
            }
        }

    async def respond_success(
        self,
        handle: Optional[EnqueueHandle] = None,
        *,
        channel: str = "is1",
    ) -> Any:
        """Apply one success pulse and confirm the issued item is released.

        The default ``is1`` reaches the ``issuedTimer == 1`` window with this
        environment's single-edge sampling; the ``is0`` timer-0 window requires
        the pulse to be applied one sampling edge earlier and is exercised in
        the response-timing scenario, not claimed here.
        """

        env = self.env
        before = int(env.monitor.last().group("status")["validNum"])
        await env.cycle(self._resp_override(channel, fail=False))
        settled = await env.idle(1)
        after = int(settled.group("status")["validNum"])
        for _ in range(3):
            if after != before - 1:
                settled = await env.idle(1)
                after = int(settled.group("status")["validNum"])
        if handle is not None:
            if not handle.accepted or handle.issue is None:
                raise ResponseMismatchError(
                    f"{handle.uid} is not an accepted+issued identity"
                )
            if after != before - 1:
                raise ResponseMismatchError(
                    f"{handle.uid} success did not release exactly one item: "
                    f"validNum {before}->{after}"
                )
            env.checker.ledger.success(handle.uid)
            handle.response = f"{channel}:success"
            handle.completed = True
        return settled

    async def respond_fail(
        self,
        handle: EnqueueHandle,
        *,
        channel: str = "is1",
    ) -> Any:
        """Apply one failure pulse, retain the item and allow replay."""

        env = self.env
        if not handle.accepted or handle.issue is None:
            raise ResponseMismatchError(f"{handle.uid} is not an accepted+issued identity")
        before = int(env.monitor.last().group("status")["validNum"])
        await env.cycle(self._resp_override(channel, fail=True))
        settled = await env.idle(1)
        settled = await env.idle(1)
        after = int(settled.group("status")["validNum"])
        if after != before:
            raise ResponseMismatchError(
                f"{handle.uid} failure changed validNum {before}->{after}; a replay "
                "must retain the item"
            )
        env.checker.ledger.fail(handle.uid)
        handle.response = f"{channel}:fail"
        return settled

    # -- flush / reset / finish ----------------------------------------------

    async def flush(
        self,
        *,
        level: int,
        robIdx_flag: int,
        robIdx_value: int,
        robIdx_isFormer: int = 0,
    ) -> Any:
        """Drive one flush edge and return the post-edge snapshot."""

        env = self.env
        override = {
            "flush": {
                "valid": 1,
                "level": level,
                "robIdx_flag": robIdx_flag,
                "robIdx_value": robIdx_value,
                "robIdx_isFormer": robIdx_isFormer,
            }
        }
        await env.cycle(override)
        # The drive-stable sampler exposes a driven effect one to two snapshots
        # later; settle two edges so the flush removal is reflected in the
        # returned snapshot and the monitor history used by the checker.
        return await env.idle(2)

    def finish(self) -> None:
        """Assert every accepted identity has a recorded completion/cancel."""

        self.env.checker.ledger.finish()


__all__ = [
    "AcceptanceError",
    "EnqueueHandle",
    "EnqueueRequest",
    "IllegalDomainError",
    "IllegalProducerError",
    "IssueHandle",
    "IssueQueueAPI",
    "LEGAL_DEFAULTS",
    "MissingFieldError",
    "REQUIRED_FIELDS",
    "ResponseMismatchError",
    "TransactionError",
    "UnknownFieldError",
    "expected_issued_fields",
]
