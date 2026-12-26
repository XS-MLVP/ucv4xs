"""Public transaction API for the LsqWrapper verification environment.

Responsibility split:

* env/environment.py owns clock/edge timing, native pin binding, input driving
  and immutable output sampling.
* transactions.py owns transaction identity, legal-domain validation, the
  distinction between offering a request, its acceptance, its sampled response
  and completion, and the independent specification widths.
* Tests use this API only: they never write physical pins directly and never
  advance the clock themselves.

Four separate events are exposed:

1. issue_*        - validate and offer a request on the DUT inputs.
2. wait_accepted  - advance the environment to the acceptance edge and record
                    whether the DUT accepted the offer.
3. wait_response / observe - return an immutable Response whose values and
                    actual sampled widths come from the DUT snapshot.
4. finish         - verify that no request, response obligation or extra
                    response remains; it never invents completions, resets or
                    extra stimulus to clear debt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class TransactionError(RuntimeError):
    """Base class for transaction-layer failures."""


class TransactionValidationError(TransactionError, ValueError):
    """A transaction payload or field selection violated the contract."""


class UnknownFieldError(TransactionValidationError):
    """A field name is not part of the selected channel/direction."""


class MissingFieldError(TransactionValidationError):
    """A required field is absent from a request or sampled snapshot."""


class OutOfRangeError(TransactionValidationError):
    """A field value does not fit its independent specification width."""


class ContractGapError(TransactionValidationError):
    """The value is within bit width but its contract is not confirmed."""


class TransactionStateError(TransactionError):
    """The API was used in an invalid transaction state."""


class TransactionTimeoutError(TransactionError, TimeoutError):
    """A bounded wait expired before the required event was observed."""


class TransactionOutstandingError(TransactionError):
    """finish found an unaccepted request or an unpaid response obligation."""


class UnexpectedResponseError(TransactionError):
    """finish observed an unrequested response during its observe window."""


# ---------------------------------------------------------------------------
# Independent specification widths (design spec 2.2 / 2.4, inferred)
# ---------------------------------------------------------------------------

ENQ_LANES = 8

SPEC_WIDTHS: dict[str, int] = {}
for _lane in range(ENQ_LANES):
    SPEC_WIDTHS[f"enq_needAlloc_{_lane}"] = 2
    for _suffix, _width in (
        ("valid", 1),
        ("bits_uop_robIdx_flag", 1),
        ("bits_uop_robIdx_value", 8),
        ("bits_uop_robIdx_isFormer", 1),
        ("bits_uop_numLsElem", 5),
        ("bits_reqEndPtr_sqIdx_first_flag", 1),
        ("bits_reqEndPtr_sqIdx_second_flag", 1),
        ("bits_reqEndPtr_sqIdx_value", 6),
        ("bits_reqStartPtr_lqIdx_flag", 1),
        ("bits_reqStartPtr_lqIdx_value", 7),
    ):
        SPEC_WIDTHS[f"enq_req_{_lane}_{_suffix}"] = _width

SPEC_WIDTHS.update(
    {
        "sqEmpty": 1,
        "sqFull": 1,
        "toLsqEnqCtrl_sqDeq_valid": 1,
        "toLsqEnqCtrl_sqDeq_bits": 2,
        "toLsqEnqCtrl_lqDeq_valid": 1,
        "toLsqEnqCtrl_lqDeq_bits": 4,
        "toLsqEnqCtrl_lqRedirectPtr_valid": 1,
        "toLsqEnqCtrl_lqRedirectPtr_bits_flag": 1,
        "toLsqEnqCtrl_lqRedirectPtr_bits_value": 7,
        "toLsqEnqCtrl_sqRedirectPtr_valid": 1,
        "toLsqEnqCtrl_sqRedirectPtr_bits_first_flag": 1,
        "toLsqEnqCtrl_sqRedirectPtr_bits_second_flag": 1,
        "toLsqEnqCtrl_sqRedirectPtr_bits_value": 6,
        "toLsqEnqCtrl_lqRecoverStall": 1,
        "toLsqEnqCtrl_sqRecoverStall": 1,
        "lqDeqPtr_flag": 1,
        "lqDeqPtr_value": 7,
        "sqDeqPtr_first_flag": 1,
        "sqDeqPtr_second_flag": 1,
        "sqDeqPtr_value": 6,
        "issuePtrExt_first_flag": 1,
        "issuePtrExt_second_flag": 1,
        "issuePtrExt_value": 6,
        "replayAllocate": 1,
        "specialMode": 1,
    }
)
for _lane in range(3):
    SPEC_WIDTHS[f"ldu_rarNukeQuery_{_lane}_resp_valid"] = 1
    SPEC_WIDTHS[f"ldu_rarNukeQuery_{_lane}_resp_bits_nuke"] = 1


def spec_width(field: str) -> int:
    """Return the independent specification width for a known field."""
    try:
        return SPEC_WIDTHS[field]
    except KeyError as exc:
        raise MissingFieldError(
            f"no independent specification width recorded for field {field!r}"
        ) from exc


# ---------------------------------------------------------------------------
# Request payload (identity + data, no timing)
# ---------------------------------------------------------------------------

_ENQ_REQUEST_FIELDS = (
    "lane",
    "valid",
    "need_alloc",
    "rob_idx_flag",
    "rob_idx_value",
    "rob_idx_is_former",
    "num_ls_elem",
    "req_end_sq_idx_first_flag",
    "req_end_sq_idx_second_flag",
    "req_end_sq_idx_value",
    "req_start_lq_idx_flag",
    "req_start_lq_idx_value",
)

_ENQ_SCALAR_SPECS = (
    ("valid", "valid", 1),
    ("rob_idx_flag", "bits_uop_robIdx_flag", 1),
    ("rob_idx_value", "bits_uop_robIdx_value", 8),
    ("rob_idx_is_former", "bits_uop_robIdx_isFormer", 1),
    ("num_ls_elem", "bits_uop_numLsElem", 5),
    ("req_end_sq_idx_first_flag", "bits_reqEndPtr_sqIdx_first_flag", 1),
    ("req_end_sq_idx_second_flag", "bits_reqEndPtr_sqIdx_second_flag", 1),
    ("req_end_sq_idx_value", "bits_reqEndPtr_sqIdx_value", 6),
    ("req_start_lq_idx_flag", "bits_reqStartPtr_lqIdx_flag", 1),
    ("req_start_lq_idx_value", "bits_reqStartPtr_lqIdx_value", 7),
)


def _require_int(name: str, value: Any) -> int:
    if not isinstance(value, int):
        raise TransactionValidationError(
            f"field {name!r} expects int, got {type(value).__name__}"
        )
    return int(value)


@dataclass(frozen=True)
class EnqRequest:
    """One validated legal dispatch enq request for a single lane."""

    lane: int
    valid: int
    need_alloc: int
    rob_idx_flag: int
    rob_idx_value: int
    rob_idx_is_former: int
    num_ls_elem: int
    req_end_sq_idx_first_flag: int
    req_end_sq_idx_second_flag: int
    req_end_sq_idx_value: int
    req_start_lq_idx_flag: int
    req_start_lq_idx_value: int

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "EnqRequest":
        """Build from a mapping, rejecting unknown or missing fields."""
        if not isinstance(mapping, Mapping):
            raise TransactionValidationError("enq request expects a mapping")
        unknown = sorted(set(mapping) - set(_ENQ_REQUEST_FIELDS))
        if unknown:
            raise UnknownFieldError(
                "unknown enq request field(s): " + ", ".join(unknown)
            )
        missing = [name for name in _ENQ_REQUEST_FIELDS if name not in mapping]
        if missing:
            raise MissingFieldError(
                "missing enq request field(s): " + ", ".join(missing)
            )
        return cls(**{name: mapping[name] for name in _ENQ_REQUEST_FIELDS})

    def to_port_fields(self) -> dict[str, int]:
        """Map canonical fields onto the exact bound enq port field names."""
        lane = self.lane
        fields: dict[str, int] = {
            f"enq_needAlloc_{lane}": self.need_alloc,
        }
        for attr, suffix, _width in _ENQ_SCALAR_SPECS:
            fields[f"enq_req_{lane}_{suffix}"] = getattr(self, attr)
        return fields

    def validate(self, input_widths: Mapping[str, int]) -> "EnqRequest":
        """Validate legal range, required fields and contract gaps."""
        lane = _require_int("lane", self.lane)
        if lane < 0 or lane >= ENQ_LANES:
            raise OutOfRangeError(
                f"enq lane {lane} out of range 0..{ENQ_LANES - 1}"
            )
        need_alloc = _require_int("need_alloc", self.need_alloc)
        if need_alloc < 0 or need_alloc > 3:
            raise OutOfRangeError(
                f"enq need_alloc {need_alloc} does not fit 2 bits (0..3)"
            )
        if need_alloc == 3:
            raise ContractGapError(
                "enq need_alloc=0b11 is deferred by SC-ENQ-GATE-DUAL; "
                "the dual-branch allocation contract is not confirmed"
            )
        for attr, _suffix, width in _ENQ_SCALAR_SPECS:
            value = _require_int(attr, getattr(self, attr))
            if value < 0 or value >= (1 << width):
                raise OutOfRangeError(
                    f"enq field {attr!r}={value} out of range for spec width {width}"
                )
        port_fields = self.to_port_fields()
        for field, value in port_fields.items():
            if field not in input_widths:
                raise MissingFieldError(
                    f"bound input port field {field!r} is missing from the environment"
                )
            actual_width = int(input_widths[field])
            if value < 0 or value >= (1 << actual_width):
                raise OutOfRangeError(
                    f"enq port {field!r}={value} out of range for bound width "
                    f"{actual_width}"
                )
        return self


# ---------------------------------------------------------------------------
# Transaction observations and results
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Acceptance:
    """The acceptance event of one offered request."""

    request_id: int
    channel: str
    lane: int
    accepted: bool
    reason: str
    cycle: Any
    offered_fields: Mapping[str, int]

    @property
    def cycle_index(self) -> int:
        return self.cycle.index

    @property
    def pre_tick(self) -> int | None:
        return self.cycle.pre_tick

    @property
    def post_tick(self) -> int | None:
        return self.cycle.post_tick


@dataclass
class PendingRequest:
    """An issued but not yet accepted request."""

    request_id: int
    channel: str
    lane: int
    request: EnqRequest
    fields: Mapping[str, int]
    accepted: bool | None = None
    acceptance: Acceptance | None = None


@dataclass(frozen=True)
class Response:
    """An immutable sampled response with both values and actual widths."""

    channel: str
    values: Mapping[str, int]
    widths: Mapping[str, int]
    cycle_index: int
    tick: int | None
    phase: str
    request_id: int | None = None

    def value(self, field: str) -> int:
        if field not in self.values:
            raise MissingFieldError(f"response has no field {field!r}")
        return self.values[field]

    def width(self, field: str) -> int:
        if field not in self.widths:
            raise MissingFieldError(f"response has no width for field {field!r}")
        return self.widths[field]

    def as_dict(self, fields: Iterable[str] | None = None) -> dict[str, int]:
        names = list(self.values) if fields is None else list(fields)
        out: dict[str, int] = {}
        for name in names:
            if name not in self.values:
                raise MissingFieldError(f"response has no field {name!r}")
            out[name] = self.values[name]
        return out

    def width_dict(self, fields: Iterable[str] | None = None) -> dict[str, int]:
        names = list(self.widths) if fields is None else list(fields)
        out: dict[str, int] = {}
        for name in names:
            if name not in self.widths:
                raise MissingFieldError(f"response has no width for field {name!r}")
            out[name] = self.widths[name]
        return out

    def expected_widths(self, fields: Iterable[str] | None = None) -> dict[str, int]:
        """Independent specification widths, never copied from actual widths."""
        names = list(self.values) if fields is None else list(fields)
        return {name: spec_width(name) for name in names}

    def check_widths(
        self,
        checker: Any,
        matrix_id: str,
        *,
        fields: Iterable[str] | None = None,
        expected_widths: Mapping[str, int] | None = None,
    ) -> None:
        """Compare actual sampled widths against independent spec widths."""
        if expected_widths is None:
            expected_widths = self.expected_widths(fields)
        actual = self.width_dict(expected_widths)
        checker.check_widths(
            matrix_id,
            expected_widths=dict(expected_widths),
            actual_widths=actual,
        )


@dataclass(frozen=True)
class ResetResult:
    """Result of an explicit reset transaction."""

    records: tuple[Any, ...]
    assert_cycles: int
    release_cycles: int

    @property
    def last_cycle(self) -> Any:
        return self.records[-1]


@dataclass(frozen=True)
class FinishResult:
    """Result of the end-of-transaction completion check."""

    ok: bool
    accepted_count: int
    response_count: int
    observed_cycles: int
    cycle_index: int | None
    watched: tuple[str, ...]
    width_mismatches: Mapping[str, Any]


def _snapshot_field(snapshot: Any, field: str) -> Any:
    if isinstance(snapshot, Mapping):
        if field not in snapshot:
            raise MissingFieldError(
                f"sampled output snapshot is missing field {field!r}"
            )
        return snapshot[field]
    try:
        return snapshot[field]
    except (KeyError, IndexError, TypeError) as exc:
        raise MissingFieldError(
            f"sampled output snapshot is missing field {field!r}"
        ) from exc


def _logic_to_int(raw: Any, field: str) -> int:
    if hasattr(raw, "as_int"):
        return raw.as_int()
    if isinstance(raw, bool):
        return int(raw)
    if isinstance(raw, int):
        return int(raw)
    raise MissingFieldError(
        f"sampled output {field!r} has unsupported type {type(raw).__name__}"
    )


# ---------------------------------------------------------------------------
# Public transaction API attached to the environment
# ---------------------------------------------------------------------------


class LsqWrapperTransactions:
    """Stable public transaction API over one LsqWrapperEnv instance."""

    def __init__(self, env: Any) -> None:
        self.env = env
        self._next_id = 1
        self._pending: dict[int, PendingRequest] = {}
        self._acceptances: list[Acceptance] = []
        self._accepted_ids: set[int] = set()
        self._responses: list[Response] = []
        self._obligations: dict[int, dict[str, Any]] = {}
        self._reset_done = False
        self._last_cycle: Any = None

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    @property
    def pending(self) -> dict[int, PendingRequest]:
        return dict(self._pending)

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    @property
    def accepted_count(self) -> int:
        return len(self._acceptances)

    @property
    def response_count(self) -> int:
        return len(self._responses)

    @property
    def acceptances(self) -> tuple[Acceptance, ...]:
        return tuple(self._acceptances)

    @property
    def responses(self) -> tuple[Response, ...]:
        return tuple(self._responses)

    @property
    def outstanding_obligations(self) -> dict[int, dict[str, Any]]:
        return dict(self._obligations)

    @property
    def reset_done(self) -> bool:
        return self._reset_done

    @property
    def last_cycle(self) -> Any:
        return self._last_cycle

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    def _channel_fields(self, channel: str, side: str) -> set[str]:
        channel_index = self.env.ports.channel_index
        if channel not in channel_index:
            raise UnknownFieldError(
                f"unknown channel {channel!r}; known channels: "
                + ", ".join(sorted(channel_index))
            )
        ins, outs = channel_index[channel]
        return set(ins if side == "in" else outs)

    def _validate_output_fields(
        self, channel: str, fields: Iterable[str] | None
    ) -> list[str]:
        known = self._channel_fields(channel, "out")
        if fields is None:
            names = list(known)
        elif isinstance(fields, str):
            names = [fields]
        else:
            names = list(fields)
        if not names:
            raise MissingFieldError(
                f"channel {channel!r} requires at least one output field"
            )
        unknown = sorted({name for name in names if name not in known})
        if unknown:
            raise UnknownFieldError(
                f"unknown output field(s) for channel {channel!r}: "
                + ", ".join(unknown)
            )
        deduped: list[str] = []
        for name in names:
            if name not in deduped:
                deduped.append(name)
        return deduped

    def validate_enq_request(self, request: EnqRequest | Mapping[str, Any]) -> EnqRequest:
        """Validate an enq request without touching the DUT or advancing time."""
        req = request if isinstance(request, EnqRequest) else EnqRequest.from_mapping(request)
        return req.validate(self.env.ports.input_widths)

    def spec_width_mismatches(self) -> dict[str, dict[str, Any]]:
        """Report bound widths that differ from independent spec widths."""
        input_widths = self.env.ports.input_widths
        output_widths = self.env.ports.output_widths
        mismatches: dict[str, dict[str, Any]] = {}
        for field, spec in SPEC_WIDTHS.items():
            if field in input_widths:
                bound = int(input_widths[field])
            elif field in output_widths:
                bound = int(output_widths[field])
            else:
                mismatches[field] = {"spec": spec, "bound": None}
                continue
            if bound != spec:
                mismatches[field] = {"spec": spec, "bound": bound}
        return mismatches

    # ------------------------------------------------------------------
    # Event 0: explicit reset transaction
    # ------------------------------------------------------------------

    async def reset(self, *, assert_cycles: int = 2, release_cycles: int = 1) -> ResetResult:
        """Apply and release reset; refuse to hide outstanding debt."""
        if self._pending:
            raise TransactionStateError(
                "cannot reset while request(s) are pending: "
                + ", ".join(str(rid) for rid in sorted(self._pending))
            )
        if self._obligations:
            raise TransactionStateError(
                "cannot reset while response obligation(s) remain: "
                + ", ".join(str(rid) for rid in sorted(self._obligations))
            )
        records = await self.env.reset(
            assert_cycles=assert_cycles, release_cycles=release_cycles
        )
        self._reset_done = True
        self._acceptances.clear()
        self._accepted_ids.clear()
        self._responses.clear()
        self._last_cycle = records[-1]
        return ResetResult(
            records=tuple(records),
            assert_cycles=assert_cycles,
            release_cycles=release_cycles,
        )

    # ------------------------------------------------------------------
    # Event 1: issue/offer a request
    # ------------------------------------------------------------------

    def issue_enq(self, request: EnqRequest | Mapping[str, Any]) -> PendingRequest:
        """Validate and offer one enq request on its lane inputs.

        Offering does not advance the clock; acceptance is a separate event
        observed by wait_accepted.
        """
        req = self.validate_enq_request(request)
        for pending in self._pending.values():
            if pending.channel == "enq" and pending.lane == req.lane:
                raise TransactionStateError(
                    f"lane {req.lane} already has unaccepted request "
                    f"id={pending.request_id}"
                )
        fields = req.to_port_fields()
        known = self._channel_fields("enq", "in")
        missing = [field for field in fields if field not in known]
        if missing:
            raise MissingFieldError(
                "enq request maps to missing input port(s): " + ", ".join(missing)
            )
        self.env.driver.use(fields)
        request_id = self._next_id
        self._next_id += 1
        pending = PendingRequest(
            request_id=request_id,
            channel="enq",
            lane=req.lane,
            request=req,
            fields=fields,
        )
        self._pending[request_id] = pending
        return pending

    # ------------------------------------------------------------------
    # Event 2: acceptance
    # ------------------------------------------------------------------

    def _resolve_pending(self, handle: PendingRequest | int) -> PendingRequest:
        if isinstance(handle, PendingRequest):
            request_id = handle.request_id
        elif isinstance(handle, int):
            request_id = handle
        else:
            raise TransactionValidationError(
                "wait_accepted expects a PendingRequest or integer request id"
            )
        pending = self._pending.get(request_id)
        if pending is None:
            if request_id in self._accepted_ids:
                raise TransactionStateError(
                    f"request {request_id} was already accepted"
                )
            raise TransactionStateError(
                f"request {request_id} is not pending"
            )
        return pending

    async def wait_accepted(
        self,
        handle: PendingRequest | int,
        *,
        timeout_cycles: int = 8,
    ) -> Acceptance:
        """Advance to the acceptance edge and record the acceptance event.

        The enq input has no ready signal: the valid cycle is the acceptance
        opportunity.  All pending enq offers are evaluated on the same edge.
        """
        if not isinstance(timeout_cycles, int) or timeout_cycles < 1:
            raise TransactionValidationError("timeout_cycles must be >= 1")
        target = self._resolve_pending(handle)
        if target.channel != "enq":
            raise TransactionStateError(
                f"wait_accepted has no timing contract for channel {target.channel!r}"
            )
        record = await self.env.step()
        to_clear: dict[str, int] = {}
        produced: list[Acceptance] = []
        for request_id, pending in list(self._pending.items()):
            if pending.channel != "enq":
                continue
            lane = pending.lane
            valid = pending.fields[f"enq_req_{lane}_valid"]
            need_alloc = pending.fields[f"enq_needAlloc_{lane}"]
            accepted = valid == 1 and need_alloc in (1, 2)
            if accepted:
                reason = "valid_and_need_alloc"
            elif valid == 0:
                reason = "valid_0_no_request"
            elif need_alloc == 0:
                reason = "need_alloc_0_no_request"
            else:
                reason = "not_accepted"
            acceptance = Acceptance(
                request_id=request_id,
                channel="enq",
                lane=lane,
                accepted=accepted,
                reason=reason,
                cycle=record,
                offered_fields=dict(pending.fields),
            )
            pending.accepted = accepted
            pending.acceptance = acceptance
            if accepted:
                self._accepted_ids.add(request_id)
            to_clear.update(pending.fields)
            produced.append(acceptance)
            del self._pending[request_id]
            self._acceptances.append(acceptance)
        if to_clear:
            self.env.driver.clear_subset(to_clear)
        self._last_cycle = record
        for acceptance in produced:
            if acceptance.request_id == target.request_id:
                return acceptance
        raise TransactionStateError(
            f"pending request {target.request_id} was not evaluated on the edge"
        )


    # ------------------------------------------------------------------
    # Event 3: sampled response / observation (records actual widths)
    # ------------------------------------------------------------------

    def _build_response(
        self,
        channel: str,
        fields: list[str],
        cycle: Any,
        *,
        phase: str,
        request_id: int | None,
    ) -> Response:
        if phase not in ("pre", "post"):
            raise TransactionValidationError("phase must be 'pre' or 'post'")
        snapshot = cycle.pre if phase == "pre" else cycle.post
        values: dict[str, int] = {}
        widths: dict[str, int] = {}
        for field in fields:
            raw = _snapshot_field(snapshot, field)
            width = getattr(raw, "width", None)
            if width is None:
                raise MissingFieldError(
                    f"sampled output {field!r} has no width metadata"
                )
            values[field] = _logic_to_int(raw, field)
            widths[field] = int(width)
        tick = cycle.pre_tick if phase == "pre" else cycle.post_tick
        return Response(
            channel=channel,
            values=values,
            widths=widths,
            cycle_index=cycle.index,
            tick=tick,
            phase=phase,
            request_id=request_id,
        )

    def observe(
        self,
        channel: str,
        fields: Iterable[str] | None,
        *,
        cycle: Any = None,
        phase: str = "post",
    ) -> Response:
        """Return values and actual sampled widths from a recorded snapshot."""
        if phase not in ("pre", "post"):
            raise TransactionValidationError("phase must be 'pre' or 'post'")
        names = self._validate_output_fields(channel, fields)
        if cycle is None:
            cycle = self._last_cycle
            if cycle is None:
                history = getattr(self.env, "history", None)
                if not history:
                    raise TransactionStateError(
                        "observe requires a recorded cycle; none exists yet"
                    )
                cycle = history[-1]
        return self._build_response(
            channel, names, cycle, phase=phase, request_id=None
        )

    def expect_response(
        self,
        request_id: int,
        *,
        channel: str,
        valid_field: str,
        fields: Iterable[str] | None = None,
    ) -> None:
        """Register a bounded response obligation for an accepted request."""
        if request_id not in self._accepted_ids:
            raise TransactionStateError(
                f"request {request_id} is not an accepted request"
            )
        if request_id in self._obligations:
            raise TransactionStateError(
                f"request {request_id} already has a response obligation"
            )
        known_out = self._channel_fields(channel, "out")
        if valid_field not in known_out:
            raise UnknownFieldError(
                f"valid field {valid_field!r} is not an output of channel {channel!r}"
            )
        names = self._validate_output_fields(channel, fields)
        self._obligations[request_id] = {
            "channel": channel,
            "valid_field": valid_field,
            "fields": tuple(names),
        }

    async def wait_response(
        self,
        channel: str,
        *,
        valid_field: str,
        fields: Iterable[str] | None = None,
        ready_field: str | None = None,
        timeout_cycles: int = 20,
        request_id: int | None = None,
        phase: str = "pre",
    ) -> Response:
        """Wait for the first contract response and return it with widths.

        The payload is sampled at the handshake edge (pre-edge snapshot) when
        valid is observed.  The call never waits for a value to equal the
        expected answer; it returns the first valid response.
        """
        if not isinstance(timeout_cycles, int) or timeout_cycles < 1:
            raise TransactionValidationError("timeout_cycles must be >= 1")
        if phase not in ("pre", "post"):
            raise TransactionValidationError("phase must be 'pre' or 'post'")
        known_out = self._channel_fields(channel, "out")
        if valid_field not in known_out:
            raise UnknownFieldError(
                f"valid field {valid_field!r} is not an output of channel {channel!r}"
            )
        names = self._validate_output_fields(channel, fields)
        if ready_field is not None:
            known_in = self._channel_fields(channel, "in")
            if ready_field not in known_in:
                raise UnknownFieldError(
                    f"ready field {ready_field!r} is not an input of channel {channel!r}"
                )
            self.env.driver.use({ready_field: 1})
        last = None
        try:
            for _ in range(timeout_cycles):
                record = await self.env.step()
                last = record
                try:
                    valid = record.pre_int(valid_field)
                except KeyError as exc:
                    raise MissingFieldError(
                        f"sampled snapshot is missing valid field {valid_field!r}"
                    ) from exc
                if valid == 1:
                    if ready_field is not None:
                        self.env.driver.use({ready_field: 0})
                    response = self._build_response(
                        channel,
                        names,
                        record,
                        phase=phase,
                        request_id=request_id,
                    )
                    if request_id is not None:
                        obligation = self._obligations.get(request_id)
                        if obligation is None:
                            raise TransactionStateError(
                                f"request {request_id} has no registered response obligation"
                            )
                        if obligation["channel"] != channel:
                            raise TransactionStateError(
                                f"request {request_id} expects channel "
                                f"{obligation['channel']!r}, got {channel!r}"
                            )
                        missing = [
                            f
                            for f in obligation["fields"]
                            if f not in response.values
                        ]
                        if missing:
                            raise MissingFieldError(
                                "response obligation field(s) missing from "
                                "response: " + ", ".join(missing)
                            )
                        del self._obligations[request_id]
                    self._responses.append(response)
                    self._last_cycle = record
                    return response
        finally:
            if ready_field is not None:
                # Always release ready on timeout or exception as well.
                current = self.env.driver.value(ready_field)
                if current != 0:
                    self.env.driver.use({ready_field: 0})
        raise TransactionTimeoutError(
            f"no response on channel {channel!r} valid_field {valid_field!r} "
            f"within {timeout_cycles} cycles; last cycle="
            f"{getattr(last, 'index', None)}"
        )

    # ------------------------------------------------------------------
    # Event 4: finish / completion check
    # ------------------------------------------------------------------

    async def finish(
        self,
        *,
        timeout_cycles: int = 20,
        observe_cycles: int = 2,
        watch: Iterable[Any] = (),
    ) -> FinishResult:
        """Verify no request, obligation or extra response remains.

        finish never auto-completes, resets or injects stimulus to clear debt.
        It observes a bounded idle window and fails if a watched response
        channel asserts unexpectedly.
        """
        if not isinstance(timeout_cycles, int) or timeout_cycles < 1:
            raise TransactionValidationError("timeout_cycles must be >= 1")
        if not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise TransactionValidationError("observe_cycles must be >= 0")
        if self._pending:
            details = ", ".join(
                f"id={rid} lane={p.lane}" for rid, p in sorted(self._pending.items())
            )
            raise TransactionOutstandingError(
                f"finish found unaccepted request(s): {details}"
            )
        if self._obligations:
            details = ", ".join(
                f"id={rid} channel={ob['channel']} valid={ob['valid_field']}"
                for rid, ob in sorted(self._obligations.items())
            )
            raise TransactionOutstandingError(
                f"finish found unpaid response obligation(s): {details}"
            )
        leftover = self.env.driver.snapshot()
        if leftover:
            raise TransactionStateError(
                "inputs are still driven after transaction completion: "
                + ", ".join(sorted(leftover))
            )
        watched: list[tuple[str, str]] = []
        for item in watch:
            if isinstance(item, Mapping):
                channel = item["channel"]
                valid_field = item["valid_field"]
            else:
                try:
                    channel, valid_field = item
                except (TypeError, ValueError) as exc:
                    raise TransactionValidationError(
                        "watch entries must be (channel, valid_field)"
                    ) from exc
            known_out = self._channel_fields(channel, "out")
            if valid_field not in known_out:
                raise UnknownFieldError(
                    f"watch valid field {valid_field!r} is not an output of "
                    f"channel {channel!r}"
                )
            watched.append((channel, valid_field))
        extras: list[dict[str, Any]] = []
        last = self._last_cycle
        for _ in range(observe_cycles):
            record = await self.env.step()
            last = record
            for channel, valid_field in watched:
                try:
                    value = record.pre_int(valid_field)
                except KeyError as exc:
                    raise MissingFieldError(
                        f"sampled snapshot is missing watch field {valid_field!r}"
                    ) from exc
                if value == 1:
                    extras.append(
                        {
                            "channel": channel,
                            "valid_field": valid_field,
                            "cycle": record.index,
                        }
                    )
        self._last_cycle = last
        if extras:
            raise UnexpectedResponseError(
                f"finish observed unexpected response(s) during idle window: {extras}"
            )
        return FinishResult(
            ok=True,
            accepted_count=len(self._acceptances),
            response_count=len(self._responses),
            observed_cycles=observe_cycles,
            cycle_index=getattr(last, "index", None),
            watched=tuple(f"{channel}:{valid_field}" for channel, valid_field in watched),
            width_mismatches=self.spec_width_mismatches(),
        )
