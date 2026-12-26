"""Transaction environment for the L2TlbPrefetch DUT.

Responsibilities:
* ``L2TlbPrefetchDriver`` is the unique writer of every non-clock input pin.
  The DUT has no input ready/valid handshake, so a custom per-cycle driver is
  used instead of a SingleCycleDriver template.
* ``L2TlbPrefetchEnv`` owns the Bundle bindings, the single ``Execution``,
  reset/transaction APIs, pre/post-edge snapshots, the independent reference
  model, comparison, and the formal coverage sampling hooks.
* Public transaction API: ``send`` offers a validated source request,
  ``wait_response`` returns its sampled response record with sampled widths,
  ``accept`` drives target ready until the pending request handshakes, and
  ``finish`` verifies conservation and observes idle cycles. Offered, accepted,
  responded, and finished remain distinct states on ``TransactionHandle``.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from toffee import (
    Bundle,
    CombStable,
    DriveStable,
    Execution,
    RisingEdge,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.l2pf.checker import (
    check_outputs,
    decode_inputs_snapshot,
    decode_outputs,
)
from suites.memblock.mmu.testbenches.l2pf.coverage import (
    sample_history_event,
    sample_mode_event,
    sample_send_event,
)
from suites.memblock.mmu.testbenches.l2pf.model import L2TlbPrefetchModel, expected_s2xlate
from suites.memblock.mmu.testbenches.l2pf.transactions import (
    CycleInputs,
    ExpectedResponse,
    FinishReport,
    ModeConfig,
    ResponseRecord,
    S2XLATE_WIDTH,
    SPEC_WIDTHS,
    SourceRequest,
    TransactionHandle,
    TransactionStateError,
    TransactionValidationError,
    VPN_WIDTH,
    flush_fields,
)

_INPUT_PORTS = {
    "reset": "reset",
    "sfence_valid": "io_sfence_valid",
    "satp_changed": "io_csr_satp_changed",
    "vsatp_mode": "io_csr_vsatp_mode",
    "vsatp_changed": "io_csr_vsatp_changed",
    "hgatp_mode": "io_csr_hgatp_mode",
    "hgatp_changed": "io_csr_hgatp_changed",
    "priv_virt": "io_csr_priv_virt",
    "priv_virt_changed": "io_csr_priv_virtChanged",
    "in_valid": "io_in_valid",
    "in_vpn": "io_in_bits_vpn",
    "out_ready": "io_out_ready",
}

_OUTPUT_PORTS = {
    "out_valid": "io_out_valid",
    "out_vpn": "io_out_bits_req_info_vpn",
    "out_s2xlate": "io_out_bits_req_info_s2xlate",
}

_ACTIVE_DRIVER_PINS = {}


class L2TlbPrefetchDriver:
    """Unique owner of all L2TlbPrefetch non-clock input pins."""

    def __init__(self, inputs):
        self.inputs = inputs
        self._signals = tuple(inputs.values())
        self._claimed = False

    def claim(self):
        if self._claimed:
            raise RuntimeError("driver already owns the L2TlbPrefetch input pins")
        conflicts = [name for name in self._signals if id(name) in _ACTIVE_DRIVER_PINS]
        if conflicts:
            raise RuntimeError("duplicate driver claim on L2TlbPrefetch input pins")
        for signal in self._signals:
            _ACTIVE_DRIVER_PINS[id(signal)] = signal
        self._claimed = True

    def release(self):
        if not self._claimed:
            return
        for signal in self._signals:
            _ACTIVE_DRIVER_PINS.pop(id(signal), None)
        self._claimed = False

    def drive(self, inputs):
        if not self._claimed:
            raise RuntimeError("driver must claim input pins before driving")
        if not isinstance(inputs, CycleInputs):
            raise TypeError(f"expected CycleInputs, got {type(inputs).__name__}")
        self.inputs.drive(inputs.to_pins())


@dataclass(frozen=True)
class CycleResult:
    inputs: CycleInputs
    pre_snapshot: object
    post_snapshot: object
    pre: object
    post: object
    expectation: object
    edge: int = 0


class L2TlbPrefetchEnv:
    """Bound, clocked transaction environment for one native DUT instance."""

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self.clock = dut.clock
        self.inputs = Bundle.bind(dut, _INPUT_PORTS)
        self.outputs = Bundle.bind(dut, _OUTPUT_PORTS)
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.driver = L2TlbPrefetchDriver(self.inputs)
        self.model = L2TlbPrefetchModel()
        self._scoreboard = Scoreboard("L2TlbPrefetch.cycle")
        self._backend = None
        self._execution = None
        self._bound_widths = None
        self._edge_count = 0
        self._next_tx_id = 0
        self._transactions = []
        self._pending = None
        self._current_mode = ModeConfig(priv_virt=0, vsatp_mode=0, hgatp_mode=0)

    @property
    def bound_widths(self):
        return self._bound_widths

    def observed_widths(self):
        snapshot = self.outputs.sample()
        return (
            snapshot["out_valid"].width,
            snapshot["out_vpn"].width,
            snapshot["out_s2xlate"].width,
        )

    def check_spec_widths(self):
        widths = self.observed_widths()
        expected = (1, VPN_WIDTH, S2XLATE_WIDTH)
        if widths != expected:
            raise AssertionError(
                f"L2TlbPrefetch output widths {widths} differ from specification {expected}"
            )
        return widths

    def _remember_widths(self, decoded):
        widths = (decoded.valid_width, decoded.vpn_width, decoded.s2xlate_width)
        if self._bound_widths is None:
            self._bound_widths = widths
        elif widths != self._bound_widths:
            raise AssertionError(
                f"L2TlbPrefetch output widths changed during the run: "
                f"{self._bound_widths} -> {widths}"
            )

    async def __aenter__(self):
        self.dut.InitClock("clock")
        self.driver.claim()
        self._backend = XCommClockBackend(self.dut)
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        try:
            await DriveStable(self.clock)
            self.driver.drive(CycleInputs(reset=1))
            await CombStable()
            initial = self.outputs.sample()
            self._remember_widths(decode_outputs(initial))
        except BaseException:
            await self._shutdown()
            raise
        return self

    async def _shutdown(self):
        if self._execution is not None:
            execution, self._execution = self._execution, None
            await execution.__aexit__(None, None, None)
        if self._backend is not None:
            backend, self._backend = self._backend, None
            backend.close()
        self.driver.release()

    async def __aexit__(self, exc_type, exc, tb):
        await self._shutdown()
        return False

    def _sample_coverage(self, inputs, observed_inputs, pre, post, expectation):
        sample_mode_event(
            priv_virt=observed_inputs.priv_virt,
            vsatp_mode=observed_inputs.vsatp_mode,
            hgatp_mode=observed_inputs.hgatp_mode,
            out_ready=observed_inputs.out_ready,
            out_valid=pre.valid,
        )
        if expectation.is_reset:
            return
        valid_cycle = not inputs.flush
        if valid_cycle:
            if pre.valid and inputs.out_ready:
                event = "accept_edge"
            elif pre.valid and not inputs.out_ready:
                event = "wait_edge"
            elif not pre.valid and inputs.in_valid:
                event = "input_edge"
            else:
                event = None
            if event is not None:
                if event == "wait_edge":
                    if not inputs.in_valid:
                        wait_relation = "no_input"
                    elif expectation.hit:
                        wait_relation = "hit"
                    else:
                        wait_relation = "miss"
                else:
                    wait_relation = "no_input"
                if not expectation.pre_valid and post.valid:
                    load_kind = "empty_load"
                    has_load_kind = True
                elif expectation.handshake and post.valid:
                    load_kind = "same_edge_replace"
                    has_load_kind = True
                else:
                    load_kind = "empty_load"
                    has_load_kind = False
                sample_send_event(
                    event=event,
                    valid_cycle=True,
                    input_valid=bool(inputs.in_valid),
                    input_vpn=int(inputs.in_vpn),
                    wait_relation=wait_relation,
                    load_kind=load_kind,
                    has_load_kind=has_load_kind,
                )

        is_handshake = bool(expectation.handshake and not inputs.flush)
        is_flush = bool(inputs.flush and expectation.pre_valid)
        if is_flush:
            flush_phase = "handshake" if inputs.out_ready else "wait"
        else:
            flush_phase = "wait"
        if (
            is_handshake
            or expectation.special_event is not None
            or is_flush
        ):
            sample_history_event(
                is_handshake=is_handshake,
                handshake_ordinal=(
                    expectation.handshake_ordinal
                    if expectation.handshake_ordinal is not None
                    else 1
                ),
                has_special_event=expectation.special_event is not None,
                special_event=(
                    expectation.special_event
                    if expectation.special_event is not None
                    else "same_edge_repeat"
                ),
                is_flush=is_flush,
                flush_source=(
                    inputs.flush_source if inputs.flush_source is not None else "sfence"
                ),
                flush_phase=flush_phase,
            )

    def note_reset_observation(self, observation):
        allowed = {"async_clear", "priority", "no_replay", "resend"}
        if observation not in allowed:
            raise ValueError(f"unknown reset observation {observation!r}")
        sample_history_event(is_reset_observation=True, reset_observation=observation)

    async def reset(self):
        """Assert reset between edges, hold across one edge, release idle."""
        asserted = await self.cycle(CycleInputs(reset=1))
        released = await self.cycle(CycleInputs(reset=0))
        return asserted, released

    def _check_handle(self, handle):
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"expected TransactionHandle, got {type(handle).__name__}"
            )
        if not any(handle is item for item in self._transactions):
            raise TransactionStateError(
                f"transaction {handle.tx_id} does not belong to this environment"
            )

    def _response_record(self, result):
        expectation = result.expectation
        post = result.post
        expected_valid = int(expectation.post_valid)
        expected_vpn = expectation.post_vpn if expected_valid else None
        expected = ExpectedResponse(
            valid=expected_valid,
            vpn=expected_vpn,
            s2xlate=expectation.post_s2xlate,
        )
        return ResponseRecord(
            edge=result.edge,
            valid=post.valid,
            vpn=post.vpn if expected_valid else None,
            s2xlate=post.s2xlate,
            sampled_widths=(
                post.valid_width,
                post.vpn_width,
                post.s2xlate_width,
            ),
            expected=expected,
        )

    def _track_cycle(self, result, offered_handle):
        expectation = result.expectation
        edge = result.edge
        if offered_handle is not None:
            offered_handle.observe(self._response_record(result))
        if expectation.handshake and self._pending is not None:
            self._pending.mark_accepted(edge)
            self._pending = None
        if expectation.is_reset:
            if self._pending is not None:
                self._pending.mark_cancelled(edge, "reset")
                self._pending = None
            if offered_handle is not None:
                offered_handle.mark_cancelled(edge, "reset")
            return
        if expectation.flush:
            if self._pending is not None:
                self._pending.mark_cancelled(edge, "flush")
                self._pending = None
            if offered_handle is not None:
                offered_handle.mark_cancelled(edge, "flush")
            return
        if offered_handle is not None:
            if expectation.post_valid:
                if self._pending is not None:
                    self._pending.mark_cancelled(edge, "superseded")
                self._pending = offered_handle
            elif self._pending is not None:
                self._pending.mark_cancelled(edge, "cleared")
                self._pending = None
        elif not expectation.post_valid and self._pending is not None:
            self._pending.mark_cancelled(edge, "cleared")
            self._pending = None

    async def cycle(self, inputs=None, **kwargs):
        """Drive one complete input cycle and check pre/post-edge outputs."""
        return await self._cycle_impl(inputs, kwargs, offered_handle=None)

    async def _cycle_impl(self, inputs, kwargs, *, offered_handle=None):
        if inputs is None:
            inputs = CycleInputs(**kwargs)
        elif kwargs:
            raise TypeError("pass either CycleInputs or keyword values, not both")
        if not isinstance(inputs, CycleInputs):
            raise TypeError(f"expected CycleInputs, got {type(inputs).__name__}")

        await DriveStable(self.clock)
        self.driver.drive(inputs)
        await CombStable()

        pre_inputs_snapshot = self.inputs.sample()
        observed_inputs = decode_inputs_snapshot(pre_inputs_snapshot)
        if observed_inputs != inputs:
            raise AssertionError(
                f"driven inputs did not reach the pins: requested={inputs}, observed={observed_inputs}"
            )

        pre_snapshot = self.outputs.sample()
        pre = decode_outputs(pre_snapshot)
        self._remember_widths(pre)

        expectation = self.model.predict(inputs)
        check_outputs(
            self._scoreboard,
            expected_valid=expectation.pre_valid,
            expected_vpn=expectation.pre_vpn,
            expected_s2xlate=expectation.pre_s2xlate,
            actual=pre,
        )

        edge = self._edge_count + 1
        await RisingEdge(self.clock)
        self._edge_count = edge
        if offered_handle is not None:
            offered_handle.mark_offered(edge)
        post_snapshot = self.outputs.sample()
        post = decode_outputs(post_snapshot)
        self._remember_widths(post)

        self._sample_coverage(inputs, observed_inputs, pre, post, expectation)
        check_outputs(
            self._scoreboard,
            expected_valid=expectation.post_valid,
            expected_vpn=expectation.post_vpn,
            expected_s2xlate=expectation.post_s2xlate,
            actual=post,
        )
        self.model.commit(expectation.next_state)
        self._current_mode = ModeConfig(
            priv_virt=inputs.priv_virt,
            vsatp_mode=inputs.vsatp_mode,
            hgatp_mode=inputs.hgatp_mode,
        )
        result = CycleResult(
            inputs=inputs,
            pre_snapshot=pre_snapshot,
            post_snapshot=post_snapshot,
            pre=pre,
            post=post,
            expectation=expectation,
            edge=edge,
        )
        self._track_cycle(result, offered_handle)
        return result

    def _coerce_request(self, request):
        if request is None:
            raise TransactionValidationError("SourceRequest is required; missing request")
        if isinstance(request, Mapping):
            return SourceRequest.from_mapping(request)
        if isinstance(request, SourceRequest):
            return request
        raise TypeError(
            f"request must be SourceRequest or mapping, got {type(request).__name__}"
        )

    def _coerce_mode(self, mode):
        if mode is None:
            raise TransactionValidationError("ModeConfig is required; missing mode")
        if isinstance(mode, Mapping):
            return ModeConfig.from_mapping(mode)
        if isinstance(mode, ModeConfig):
            return mode
        raise TypeError(f"mode must be ModeConfig or mapping, got {type(mode).__name__}")

    async def send(self, request, *, mode, out_ready=0, flush_source=None):
        """Offer one validated source request on the next rising edge.

        The returned handle records ``offered`` after the edge; acceptance of a
        pending request is tracked separately and never inferred from offering.
        """
        parsed_request = self._coerce_request(request)
        parsed_mode = self._coerce_mode(mode)
        if type(out_ready) is not int or out_ready not in (0, 1):
            raise TransactionValidationError(
                f"out_ready must be 0 or 1, got {out_ready!r}"
            )
        pins = {}
        pins.update(flush_fields(flush_source))
        pins.update(parsed_mode.pins())
        pins.update(parsed_request.to_pins())
        pins["out_ready"] = out_ready
        inputs = CycleInputs(**pins)
        tx_id = self._next_tx_id + 1
        handle = TransactionHandle(tx_id=tx_id, request=parsed_request)
        self._next_tx_id = tx_id
        self._transactions.append(handle)
        await self._cycle_impl(inputs, {}, offered_handle=handle)
        return handle

    async def wait_response(self, handle, *, timeout_cycles=0):
        """Return the first sampled response record for an offered handle."""
        self._check_handle(handle)
        if not handle.offered:
            raise TransactionStateError(f"transaction {handle.tx_id} was not offered")
        if handle.finished:
            raise TransactionStateError(f"transaction {handle.tx_id} already finished")
        if handle.response is not None:
            raise TransactionStateError(
                f"transaction {handle.tx_id} response already returned"
            )
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise TransactionValidationError(
                "timeout_cycles must be a non-negative int"
            )
        for _ in range(timeout_cycles):
            if handle.observation is not None:
                break
            await self.cycle(CycleInputs(**self._current_mode.pins()))
        if handle.observation is None:
            raise TransactionStateError(
                f"transaction {handle.tx_id} produced no response observation"
            )
        return handle.mark_responded()

    async def accept(self, handle, *, timeout_cycles=1, mode=None):
        """Drive target ready until the pending request of ``handle`` is accepted."""
        self._check_handle(handle)
        if not handle.offered:
            raise TransactionStateError(f"transaction {handle.tx_id} was not offered")
        if handle.finished:
            raise TransactionStateError(f"transaction {handle.tx_id} already finished")
        if handle.cancelled:
            raise TransactionStateError(f"transaction {handle.tx_id} was cancelled")
        if handle.accepted:
            raise TransactionStateError(f"transaction {handle.tx_id} already accepted")
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise TransactionValidationError("timeout_cycles must be a positive int")
        parsed_mode = self._current_mode if mode is None else self._coerce_mode(mode)
        if self._pending is not handle:
            raise TransactionStateError(
                f"transaction {handle.tx_id} is not the currently pending request"
            )
        for _ in range(timeout_cycles):
            result = await self.cycle(CycleInputs(**parsed_mode.pins(), out_ready=1))
            if handle.accepted:
                return result
        raise TransactionStateError(
            f"transaction {handle.tx_id} was not accepted within {timeout_cycles} cycle(s)"
        )

    async def finish(self, handles=None, *, timeout_cycles=0, observe_cycles=1):
        """Verify transaction conservation and observe idle cycles."""
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise TransactionValidationError(
                "timeout_cycles must be a non-negative int"
            )
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise TransactionValidationError(
                "observe_cycles must be a non-negative int"
            )
        if handles is None:
            selected = list(self._transactions)
        elif isinstance(handles, TransactionHandle):
            self._check_handle(handles)
            selected = [handles]
        else:
            selected = list(handles)
            for handle in selected:
                self._check_handle(handle)
        if self._pending is not None:
            raise TransactionStateError(
                f"transaction {self._pending.tx_id} is still pending; "
                "accept or cancel it before finish"
            )
        width_mismatches = []
        outstanding = []
        for handle in selected:
            if not handle.offered:
                raise TransactionStateError(
                    f"transaction {handle.tx_id} was never offered"
                )
            if handle.observation is not None:
                if not handle.observation.widths_match_spec:
                    width_mismatches.append(
                        (handle.tx_id, handle.observation.sampled_widths)
                    )
            if handle.outstanding:
                outstanding.append(handle.tx_id)
        if width_mismatches:
            raise TransactionValidationError(
                f"sampled response widths differ from specification {SPEC_WIDTHS}: "
                f"{width_mismatches}"
            )
        if outstanding:
            raise TransactionStateError(
                f"outstanding transactions not accepted or cancelled: {outstanding}"
            )
        idle_edges = 0
        for _ in range(observe_cycles):
            result = await self.cycle(CycleInputs(**self._current_mode.pins()))
            if result.pre.valid or result.post.valid or result.expectation.handshake:
                raise TransactionStateError(
                    f"unexpected request activity during finish observation "
                    f"at edge {result.edge}"
                )
            idle_edges += 1
        finish_edge = self._edge_count
        for handle in selected:
            if not handle.finished:
                handle.mark_finished(finish_edge)
        return FinishReport(
            edge=finish_edge,
            offered=sum(1 for handle in selected if handle.offered),
            accepted=sum(1 for handle in selected if handle.accepted),
            responded=sum(1 for handle in selected if handle.responded),
            finished=sum(1 for handle in selected if handle.finished),
            cancelled=sum(1 for handle in selected if handle.cancelled),
            observed_idle_cycles=idle_edges,
            widths_match_spec=True,
        )
