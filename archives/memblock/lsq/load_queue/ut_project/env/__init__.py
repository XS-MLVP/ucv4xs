"""LoadQueue verification environment.

The environment owns the validated port bundle wrapper, a single cycle driver
for all input channel views, a lossless per-cycle output sampling monitor, and
the independent comparison helper.  All components are registered with one
Execution so timing is advanced only by the Toffee backend.
"""

from __future__ import annotations

from types import MappingProxyType

from toffee import Execution, XCommClockBackend

from ut_project.checker import LoadQueueChecker
from ut_project.coverage import (
    TRANSACTION_SAMPLED_GROUPS,
    make_bound_top_glue_group,
    make_group,
    sample_transaction,
)

from .bundle import (
    CHANNEL_SPECS,
    ChannelSpec,
    DirectionError,
    LaneSpec,
    LoadQueuePorts,
    MissingPortError,
    OwnershipError,
    PortBindingError,
    WidthMismatch,
    bind_loadqueue,
)
from .driver import LoadQueueDriver
from .ledger import CompletionError, LedgerSummary, TransactionLedger
from .monitor import make_output_monitor
from .transaction import (
    Acceptance,
    AcceptanceTimeout,
    AcceptedRequest,
    IssuedRequest,
    Request,
    Response,
    ResponseTimeout,
    TransactionValidationError,
    format_view,
    handshake_for,
    validate_request,
)

__all__ = [
    "Acceptance",
    "AcceptanceTimeout",
    "AcceptedRequest",
    "CHANNEL_SPECS",
    "ChannelSpec",
    "CompletionError",
    "DirectionError",
    "IssuedRequest",
    "LedgerSummary",
    "TransactionLedger",
    "TransactionValidationError",
    "Request",
    "Response",
    "ResponseTimeout",
    "LaneSpec",
    "LoadQueueChecker",
    "LoadQueueDriver",
    "LoadQueueEnvironment",
    "LoadQueuePorts",
    "MissingPortError",
    "OwnershipError",
    "PortBindingError",
    "WidthMismatch",
    "bind_loadqueue",
]


class LoadQueueEnvironment:
    """Transaction/observation environment for one real native LoadQueue DUT."""

    def __init__(self, dut, ut_check=None, *, enable_formal_coverage=True) -> None:
        self.dut = dut
        self.ut_check = ut_check
        self.ports = bind_loadqueue(dut)
        self.checker = LoadQueueChecker(self.ports, ut_check)
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = LoadQueueDriver(self.ports, self.dut.clock)
        self.monitor = make_output_monitor(self.ports, self.dut.clock)
        self.enable_formal_coverage = bool(enable_formal_coverage)
        self.coverage_groups = {}
        self._top_glue_group = None
        if self.enable_formal_coverage:
            self.coverage_groups = {
                name: make_group(name) for name in TRANSACTION_SAMPLED_GROUPS
            }
        self._execution = None
        self.tick = 0
        self.last_snapshot = None
        self.ledger = TransactionLedger()
        self._transaction_counter = 0
        self._response_watch: dict[str, int] = {}
        self._response_valid_fields: dict[str, str] = {}

    async def open(self):
        """Enter the single Execution that owns driver and monitor lifecycle."""
        if self._execution is not None:
            raise RuntimeError("environment is already open")
        coverage = []
        if self.enable_formal_coverage:
            self._top_glue_group = make_bound_top_glue_group(
                self.dut, clock=self.backend.clock
            )
            coverage.append(self._top_glue_group)
        self._execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=coverage,
        )
        await self._execution.__aenter__()
        return self

    async def close(self) -> None:
        """Exit Execution, close backend, and release input ownership claims."""
        try:
            if self._execution is not None:
                await self._execution.__aexit__(None, None, None)
                self._execution = None
        finally:
            self.ports.release_owner(self.driver.owner)
            self.ports.release_owner("xclock.backend")
            self.backend.close()

    async def __aenter__(self):
        return await self.open()

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()

    async def step(self, updates=None):
        """Drive one cycle of channel-view updates and return that edge's snapshot."""
        if self._execution is None:
            raise RuntimeError("environment is not open")
        request = dict(updates or {})
        handle = self.driver.send(request)
        await handle
        transfer = await self.monitor.recv()
        self.last_snapshot = transfer.value
        self.tick = transfer.event.tick
        return transfer.value

    async def run(self, updates=None, *, cycles: int = 1):
        """Run the same sparse channel updates for several rising edges."""
        if cycles < 1:
            raise ValueError("cycles must be positive")
        snapshots = []
        for _ in range(cycles):
            snapshots.append(await self.step(updates))
        return snapshots

    async def reset(self, *, hold_cycles: int = 2, settle_cycles: int = 1):
        """Hold reset high for the requested edges, then release and observe."""
        if hold_cycles < 1:
            raise ValueError("hold_cycles must be positive")
        for _ in range(hold_cycles):
            await self.step({"reset": {"reset": 1}})
        snapshots = []
        for _ in range(settle_cycles):
            snapshots.append(await self.step({}))
        return snapshots[-1]

    def channel(self, name: str):
        """Return the bound input or output bundle(s) for a named channel."""
        return self.ports.channel(name)

    def sample_coverage(self, group_name: str, record: dict):
        """Sample one transaction-level formal coverage group (no-op in selftest)."""
        if not self.enable_formal_coverage:
            return None
        if group_name not in self.coverage_groups:
            raise KeyError(f"unknown or non-transaction coverage group: {group_name!r}")
        return sample_transaction(self.coverage_groups[group_name], record)

    def check_widths(self, *, strict: bool = False):
        """Report or enforce specification versus actual port widths."""
        return self.ports.check_widths(strict=strict)

    def claim_owner(self, owner: str, ports):
        """Claim input ports for one driver, rejecting conflicting owners."""
        return self.ports.claim_owner(owner, ports)

    def claim_channel_inputs(self, owner: str, channel: str, lane=None):
        """Claim all input ports of a channel (or one lane) for one driver."""
        return self.ports.claim_channel_inputs(owner, channel, lane=lane)

    def release_owner(self, owner: str) -> None:
        """Release all input-port claims held by one owner."""
        self.ports.release_owner(owner)

    def validate_request(self, channel: str, payload, *, lane=None) -> Request:
        """Validate channel, required/unknown fields, types and legal bit range."""
        return validate_request(self.ports, channel, payload, lane=lane)

    def spec_widths(self, view: str) -> dict[str, int]:
        """Independent specification-precision widths for one view."""
        return self.ports.view_widths(view, spec=True)

    def sampled_widths(self, view: str) -> dict[str, int]:
        """Actual widths recorded from the current native binding."""
        return self.ports.view_widths(view, spec=False)

    async def issue_request(
        self, channel=None, payload=None, *, lane=None, request=None
    ) -> IssuedRequest:
        """Emit one request edge; this is not an acceptance or response claim."""
        if request is not None:
            if channel is not None or payload is not None or lane is not None:
                raise TransactionValidationError(
                    "pass either a validated request or channel/payload, not both"
                )
            if not isinstance(request, Request):
                raise TransactionValidationError(
                    "request must be a validated Request instance"
                )
        else:
            request = self.validate_request(channel, payload, lane=lane)
        schema = self.ports.view_schema(request.view)
        handshake = handshake_for(request.channel, schema)
        if request.payload[handshake.valid_field] != 1:
            raise TransactionValidationError(
                f"{request.view}.{handshake.valid_field} must be 1 to issue a "
                "transaction request"
            )
        snapshot = await self.step({request.view: dict(request.payload)})
        return IssuedRequest(request=request, tick=self.tick, snapshot=snapshot)

    async def await_acceptance(
        self, issued: IssuedRequest, *, timeout_cycles: int = 1
    ) -> Acceptance:
        """Observe the actual handshake for an issued request within a bound."""
        if not isinstance(issued, IssuedRequest):
            raise TransactionValidationError(
                "await_acceptance requires an IssuedRequest from issue_request"
            )
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        request = issued.request
        schema = self.ports.view_schema(request.view)
        handshake = handshake_for(request.channel, schema)
        valid_value = request.payload[handshake.valid_field]
        ready_view = format_view(handshake.ready_view_template, request.lane)
        current = issued
        last_ready = None
        for attempt in range(timeout_cycles):
            if ready_view is None:
                return Acceptance(
                    request=request,
                    accepted=valid_value == 1,
                    tick=current.tick,
                    handshake="valid_only",
                    ready_view=None,
                    ready_field=None,
                    ready_value=None,
                    snapshot=current.snapshot,
                )
            decoded = self.checker.decode_output_view(current.snapshot, ready_view)
            last_ready = decoded[handshake.ready_field]
            if valid_value == 1 and last_ready == 1:
                return Acceptance(
                    request=request,
                    accepted=True,
                    tick=current.tick,
                    handshake="valid_ready",
                    ready_view=ready_view,
                    ready_field=handshake.ready_field,
                    ready_value=last_ready,
                    snapshot=current.snapshot,
                )
            if attempt + 1 < timeout_cycles:
                current = await self.issue_request(request=request)
        raise AcceptanceTimeout(
            f"request {request.view} was not accepted within {timeout_cycles} "
            f"cycles (valid={valid_value}, ready_view={ready_view}, "
            f"ready={last_ready})"
        )

    async def send_request(
        self,
        channel: str,
        payload,
        *,
        lane=None,
        uid=None,
        timeout_cycles: int = 1,
    ) -> AcceptedRequest:
        """Validate, issue and wait for actual acceptance of one request."""
        request = self.validate_request(channel, payload, lane=lane)
        schema = self.ports.view_schema(request.view)
        handshake = handshake_for(request.channel, schema)
        response_view = format_view(handshake.response_view_template, request.lane)
        if response_view is not None:
            response_schema = self.ports.view_schema(response_view)
            if handshake.response_valid_field not in response_schema:
                raise TransactionValidationError(
                    f"{response_view} has no response valid field "
                    f"{handshake.response_valid_field!r}"
                )
            missing = [
                field
                for field in handshake.response_fields
                if field not in response_schema
            ]
            if missing:
                raise TransactionValidationError(
                    f"{response_view} response fields missing: {missing}"
                )
        if uid is None:
            self._transaction_counter += 1
            uid = f"{request.view}#{self._transaction_counter}"
        self.ledger.offer(uid)
        try:
            issued = await self.issue_request(request=request)
            acceptance = await self.await_acceptance(
                issued, timeout_cycles=timeout_cycles
            )
        except Exception:
            self.ledger.cancel(uid)
            raise
        self.ledger.accept(uid)
        if response_view is not None:
            self._response_watch[response_view] = (
                self._response_watch.get(response_view, 0) + 1
            )
            self._response_valid_fields[response_view] = (
                handshake.response_valid_field
            )
        return AcceptedRequest(
            uid=uid,
            request=request,
            acceptance=acceptance,
            response_view=response_view,
        )

    async def receive_response(
        self, accepted: AcceptedRequest, *, timeout_cycles: int = 8
    ) -> Response:
        """Capture the first contract response event as an immutable snapshot."""
        if not isinstance(accepted, AcceptedRequest):
            raise TransactionValidationError(
                "receive_response requires an AcceptedRequest from send_request"
            )
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        request = accepted.request
        schema = self.ports.view_schema(request.view)
        handshake = handshake_for(request.channel, schema)
        view = accepted.response_view
        valid_field = handshake.response_valid_field
        if view is None or valid_field is None or not handshake.response_fields:
            raise TransactionValidationError(
                f"channel {request.channel!r} has no defined response terminal "
                "contract; record the contract before waiting for a response"
            )
        fields = tuple(handshake.response_fields)
        for _ in range(timeout_cycles):
            snapshot = await self.step({})
            decoded = self.checker.decode_output_view(snapshot, view)
            if decoded[valid_field] != 1:
                continue
            values = {field: decoded[field] for field in fields}
            spec_w = self.ports.view_widths(view, spec=True)
            sampled_w = self.ports.view_widths(view, spec=False)
            response = Response(
                request=request,
                view=view,
                tick=self.tick,
                fields=MappingProxyType(values),
                sampled_widths=MappingProxyType(
                    {field: sampled_w[field] for field in fields}
                ),
                spec_widths=MappingProxyType(
                    {field: spec_w[field] for field in fields}
                ),
            )
            self.ledger.complete(accepted.uid)
            remaining = self._response_watch.get(view, 0) - 1
            if remaining < 0:
                raise CompletionError(
                    f"unexpected response on {view} with no outstanding obligation"
                )
            self._response_watch[view] = remaining
            return response
        raise ResponseTimeout(
            f"no {view}.{valid_field}=1 within {timeout_cycles} cycles for "
            f"{accepted.uid}"
        )

    def check_response(self, ut_check, matrix_id: str, response: Response, expected):
        """Compare a decoded response against independent expected fields."""
        if not isinstance(response, Response):
            raise TransactionValidationError("check_response requires a Response")
        if set(expected) != set(response.fields):
            raise TransactionValidationError(
                f"expected fields {sorted(expected)} do not match response "
                f"fields {sorted(response.fields)}"
            )
        return self.checker.check_value(
            ut_check,
            matrix_id,
            expected=dict(expected),
            actual=dict(response.fields),
        )

    def _assert_no_extra_responses(self, snapshot) -> None:
        for view, remaining in self._response_watch.items():
            if remaining != 0:
                continue
            valid_field = self._response_valid_fields[view]
            decoded = self.checker.decode_output_view(snapshot, view)
            if decoded[valid_field] == 1:
                raise CompletionError(
                    f"unexpected extra {view}.{valid_field}=1 after all "
                    "response obligations were settled"
                )

    async def finish(self, *, timeout_cycles: int = 8, observe_cycles: int = 1):
        """Bounded finish: settle obligations, then observe for extra responses."""
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        if self.ledger.outstanding():
            for _ in range(timeout_cycles):
                snapshot = await self.step({})
                self._assert_no_extra_responses(snapshot)
                if not self.ledger.outstanding():
                    break
        for _ in range(observe_cycles):
            snapshot = await self.step({})
            self._assert_no_extra_responses(snapshot)
        return self.ledger.assert_settled()

    def check_output_view(self, ut_check, matrix_id, view, expected, snapshot):
        """Compare one complete output view against independent expected values."""
        return self.checker.check_output_view(
            ut_check, matrix_id, view, expected, snapshot
        )
