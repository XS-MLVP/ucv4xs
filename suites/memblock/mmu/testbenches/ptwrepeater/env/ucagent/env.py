"""PTWRepeaterNB test environment.

Owns the cycle engine, single pin driver, immutable output monitor, independent
reference slots and matrix comparison calls. Tests describe transactions and
scenarios; the environment alone drives or samples physical pins.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass

from toffee import CombStable, Execution, XCommClockBackend

from suites.memblock.mmu.testbenches.ptwrepeater.transactions import (
    Request,
    RequestSample,
    Response,
    ResponseSample,
)
from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.coverage import (
    classify_inv_source,
    classify_response_fault,
    sample_clear_event,
    sample_completed_transfer,
    sample_stability_observation,
    sample_wait_observation,
)

from .bundle import RESPONSE_FIELDS, PinMap, input_values
from .checker import (
    ReferenceSlots,
    StepPrediction,
    compare_qo,
    compare_ro,
    request_record,
    response_record,
)
from .driver import PTWRepeaterDriver
from .monitor import Observation, PTWRepeaterMonitor


@dataclass
class Edge:
    index: int
    inputs: dict
    pre: Observation
    post: Observation
    prediction: StepPrediction
    qi_fire: bool
    qo_fire: bool
    ri_fire: bool
    ro_fire: bool

    def actual_pre_state(self) -> dict[str, int]:
        return self.pre.state()

    def actual_post_state(self) -> dict[str, int]:
        return self.post.state()

    def qi_fire_map(self) -> dict[str, bool]:
        return {
            "qi_fire": self.qi_fire,
            "qo_fire": self.qo_fire,
            "ri_fire": self.ri_fire,
            "ro_fire": self.ro_fire,
        }

    def accepted_request(self) -> Request | None:
        """The QI transaction accepted on this edge, or None if not accepted."""
        if not self.qi_fire:
            return None
        qi = self.inputs["qi"]
        return Request(vpn=qi["vpn"], s2xlate=qi["s2xlate"])

    def accepted_response(self) -> Response | None:
        """The RI transaction accepted on this edge, or None if not accepted."""
        if not self.ri_fire:
            return None
        ri = self.inputs["ri"]
        return Response.from_mapping({name: ri[name] for name, _ in RESPONSE_FIELDS})

    def request_sample(self) -> RequestSample:
        """Pre-edge QO payload plus the widths actually sampled on this read."""
        payload = self.pre.qo_payload()
        return RequestSample(
            Request(vpn=payload["vpn"], s2xlate=payload["s2xlate"]),
            self.pre.qo_valid,
            self.pre.qo_widths(),
        )

    def response_sample(self) -> ResponseSample:
        """Pre-edge RO payload plus the widths actually sampled on this read."""
        return ResponseSample(
            Response.from_mapping(self.pre.ro_payload()),
            self.pre.ro_valid,
            self.pre.ro_widths(),
        )


@dataclass(frozen=True)
class OfferOutcome:
    """Result of offering a transaction until input acceptance or timeout."""

    kind: str
    transaction: Request | Response
    offered_edges: tuple[int, ...]
    accepted: bool
    accepted_edge: int | None
    edge: Edge | None


@dataclass(frozen=True)
class FinishReport:
    """Counts and observations gathered by the bounded end-of-test check."""

    accepted_requests: int
    delivered_requests: int
    cancelled_requests: int
    accepted_responses: int
    delivered_responses: int
    cancelled_responses: int
    outstanding: dict[str, bool]
    quiet_edges: tuple[int, ...]
    width_gaps: dict[str, tuple[int, int]]


class PTWRepeaterEnv:
    def __init__(self, dut, ut_check):
        self.dut = dut
        self.check = ut_check
        self.pins = None
        self.driver = None
        self.monitor = None
        self.backend = None
        self.model = ReferenceSlots()
        self.edges: list[Edge] = []
        self.offered_requests: list[Request] = []
        self.offered_responses: list[Response] = []
        self.accepted_requests: list[tuple[int, Request]] = []
        self.accepted_responses: list[tuple[int, Response]] = []
        self.delivered_requests: list[tuple[int, RequestSample]] = []
        self.delivered_responses: list[tuple[int, ResponseSample]] = []
        self.cancelled_requests: list[tuple[int, Request]] = []
        self.cancelled_responses: list[tuple[int, Response]] = []

    @asynccontextmanager
    async def session(self):
        self.dut.InitClock("clock")
        self.pins = PinMap(self.dut)
        self.pins.use_immediate_writes()
        self.driver = PTWRepeaterDriver(self.pins)
        self.monitor = PTWRepeaterMonitor(self.pins)
        self.backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(self.backend):
                yield self
        finally:
            self.backend.close()

    def _finish_edge(self, edge: Edge, pred: StepPrediction) -> Edge:
        if edge.qi_fire:
            self.accepted_requests.append((edge.index, edge.accepted_request()))
        if edge.ri_fire:
            self.accepted_responses.append((edge.index, edge.accepted_response()))
        if edge.qo_fire:
            self.delivered_requests.append((edge.index, edge.request_sample()))
        if edge.ro_fire:
            self.delivered_responses.append((edge.index, edge.response_sample()))
        for item in pred.cancelled_items:
            if item.kind == "request":
                self.cancelled_requests.append((edge.index, item.payload))
            elif item.kind == "response":
                self.cancelled_responses.append((edge.index, item.payload))
        self.edges.append(edge)
        return edge

    async def step_probe_sink(
        self,
        *,
        reset: int = 0,
        inv: dict[str, int] | int = 0,
        qi: dict[str, int] | Request | None = None,
        ri: dict[str, int] | Response | None = None,
        qo_ready: int = 0,
        ro_ready: int = 0,
        probe_qo_ready: int = 1,
        probe_ro_ready: int = 1,
    ) -> tuple[Edge, Observation]:
        """Drive one edge while probing mid-cycle exit-ready changes.

        The probe changes only the two sink-ready inputs at the low phase and
        restores the intended baseline before the rising edge, so the clock
        protocol and model update are unchanged. The returned observation is
        taken without advancing the clock.
        """
        qi_payload = qi.as_payload() if isinstance(qi, Request) else qi
        ri_payload = ri.as_payload() if isinstance(ri, Response) else ri
        payload = input_values(
            reset=reset,
            inv=inv,
            qi=qi_payload,
            ri=ri_payload,
            qo_ready=qo_ready,
            ro_ready=ro_ready,
        )
        probe_payload = input_values(
            reset=reset,
            inv=inv,
            qi=qi_payload,
            ri=ri_payload,
            qo_ready=probe_qo_ready,
            ro_ready=probe_ro_ready,
        )
        await self.driver.drive_for_edge(payload)
        await CombStable()
        pre = self.monitor.sample()
        self.pins.inputs.drive(probe_payload)
        await CombStable()
        probed = self.monitor.sample()
        self.pins.inputs.drive(payload)
        await CombStable()
        pred = self.model.predict_edge(payload, len(self.edges))
        actual = {
            "qi_fire": bool(payload["qi"]["valid"] and pre.qi_ready),
            "qo_fire": bool(pre.qo_valid and payload["sink"]["qo_ready"]),
            "ri_fire": bool(payload["ri"]["valid"] and pre.ri_ready),
            "ro_fire": bool(pre.ro_valid and payload["sink"]["ro_ready"]),
        }
        await self.driver.advance_edge()
        post = self.monitor.sample()
        edge = Edge(
            index=len(self.edges),
            inputs=payload,
            pre=pre,
            post=post,
            prediction=pred,
            qi_fire=actual["qi_fire"],
            qo_fire=actual["qo_fire"],
            ri_fire=actual["ri_fire"],
            ro_fire=actual["ro_fire"],
        )
        self._finish_edge(edge, pred)
        return edge, probed

    async def step(
        self,
        *,
        reset: int = 0,
        inv: dict[str, int] | int = 0,
        qi: dict[str, int] | Request | None = None,
        ri: dict[str, int] | Response | None = None,
        qo_ready: int = 0,
        ro_ready: int = 0,
    ) -> Edge:
        if isinstance(qi, Request):
            qi_payload = qi.as_payload()
        else:
            qi_payload = qi
        if isinstance(ri, Response):
            ri_payload = ri.as_payload()
        else:
            ri_payload = ri
        payload = input_values(
            reset=reset,
            inv=inv,
            qi=qi_payload,
            ri=ri_payload,
            qo_ready=qo_ready,
            ro_ready=ro_ready,
        )
        await self.driver.drive_for_edge(payload)
        await CombStable()
        pre = self.monitor.sample()
        pred = self.model.predict_edge(payload, len(self.edges))
        actual = {
            "qi_fire": bool(payload["qi"]["valid"] and pre.qi_ready),
            "qo_fire": bool(pre.qo_valid and payload["sink"]["qo_ready"]),
            "ri_fire": bool(payload["ri"]["valid"] and pre.ri_ready),
            "ro_fire": bool(pre.ro_valid and payload["sink"]["ro_ready"]),
        }
        await self.driver.advance_edge()
        post = self.monitor.sample()
        edge = Edge(
            index=len(self.edges),
            inputs=payload,
            pre=pre,
            post=post,
            prediction=pred,
            qi_fire=actual["qi_fire"],
            qo_fire=actual["qo_fire"],
            ri_fire=actual["ri_fire"],
            ro_fire=actual["ro_fire"],
        )
        return self._finish_edge(edge, pred)

    async def reset(self) -> Edge:
        """Establish known history with reset high and two low-INV edges, then release."""
        await self.step(reset=1, inv=0)
        await self.step(reset=1, inv=0)
        self.model.mark_history_known()
        self.model.clear_all()
        self.offered_requests.clear()
        self.offered_responses.clear()
        self.accepted_requests.clear()
        self.accepted_responses.clear()
        self.delivered_requests.clear()
        self.delivered_responses.clear()
        self.cancelled_requests.clear()
        self.cancelled_responses.clear()
        return await self.step(reset=0, inv=0)

    async def offer_request(
        self,
        request: Request,
        *,
        qo_ready: int = 0,
        ro_ready: int = 0,
        inv: dict[str, int] | int = 0,
        max_cycles: int = 8,
    ) -> OfferOutcome:
        """Offer a request until accepted, holding it while blocked (legal producer)."""
        if not isinstance(request, Request):
            raise TypeError("offer_request requires a Request transaction")
        if type(max_cycles) is not int or max_cycles < 1:
            raise ValueError(f"max_cycles must be a positive int, got {max_cycles!r}")
        self.offered_requests.append(request)
        offered: list[int] = []
        last_edge: Edge | None = None
        for _ in range(max_cycles):
            edge = await self.step(
                qi=request, qo_ready=qo_ready, ro_ready=ro_ready, inv=inv
            )
            offered.append(edge.index)
            last_edge = edge
            if edge.qi_fire:
                return OfferOutcome(
                    "request", request, tuple(offered), True, edge.index, edge
                )
        return OfferOutcome("request", request, tuple(offered), False, None, last_edge)

    async def send_request(
        self,
        request: Request,
        *,
        qo_ready: int = 0,
        ro_ready: int = 0,
        inv: dict[str, int] | int = 0,
        max_cycles: int = 8,
    ) -> Edge:
        outcome = await self.offer_request(
            request,
            qo_ready=qo_ready,
            ro_ready=ro_ready,
            inv=inv,
            max_cycles=max_cycles,
        )
        if not outcome.accepted:
            raise TimeoutError(
                f"request was not accepted within {max_cycles} cycles: {request!r}"
            )
        return outcome.edge

    async def offer_response(
        self,
        response: Response,
        *,
        qo_ready: int = 0,
        ro_ready: int = 0,
        inv: dict[str, int] | int = 0,
        max_cycles: int = 8,
    ) -> OfferOutcome:
        """Offer a response until accepted, holding it while blocked (legal producer)."""
        if not isinstance(response, Response):
            raise TypeError("offer_response requires a Response transaction")
        if type(max_cycles) is not int or max_cycles < 1:
            raise ValueError(f"max_cycles must be a positive int, got {max_cycles!r}")
        self.offered_responses.append(response)
        offered: list[int] = []
        last_edge: Edge | None = None
        for _ in range(max_cycles):
            edge = await self.step(
                ri=response, qo_ready=qo_ready, ro_ready=ro_ready, inv=inv
            )
            offered.append(edge.index)
            last_edge = edge
            if edge.ri_fire:
                return OfferOutcome(
                    "response", response, tuple(offered), True, edge.index, edge
                )
        return OfferOutcome("response", response, tuple(offered), False, None, last_edge)

    async def send_response(
        self,
        response: Response,
        *,
        qo_ready: int = 0,
        ro_ready: int = 0,
        inv: dict[str, int] | int = 0,
        max_cycles: int = 8,
    ) -> Edge:
        outcome = await self.offer_response(
            response,
            qo_ready=qo_ready,
            ro_ready=ro_ready,
            inv=inv,
            max_cycles=max_cycles,
        )
        if not outcome.accepted:
            raise TimeoutError(
                f"response was not accepted within {max_cycles} cycles"
            )
        return outcome.edge

    def check_pre_state(self, edge: Edge, matrix_id: str) -> None:
        self.check(
            matrix_id,
            expected=edge.prediction.expected_pre_state,
            actual=edge.actual_pre_state(),
        )

    def check_post_state(self, edge: Edge, matrix_id: str) -> None:
        self.check(
            matrix_id,
            expected=edge.prediction.expected_post_state,
            actual=edge.actual_post_state(),
        )

    def check_fires(self, edge: Edge, matrix_id: str) -> None:
        expected = {
            "qi_fire": edge.prediction.expected_qi_fire,
            "qo_fire": edge.prediction.expected_qo_fire,
            "ri_fire": edge.prediction.expected_ri_fire,
            "ro_fire": edge.prediction.expected_ro_fire,
        }
        self.check(matrix_id, expected=expected, actual=edge.qi_fire_map())

    def check_qo_payload(self, edge: Edge, matrix_id: str) -> None:
        expected = edge.prediction.expected_qo_payload
        if expected is None or not edge.qo_fire:
            raise AssertionError("check_qo_payload requires a QO handshake with an accepted item")
        sample = edge.request_sample()
        compare_qo(self.check, matrix_id, expected, sample.as_record())

    def check_ro_payload(self, edge: Edge, matrix_id: str) -> None:
        expected = edge.prediction.expected_ro_payload
        if expected is None or not edge.ro_fire:
            raise AssertionError("check_ro_payload requires an RO handshake with an accepted item")
        sample = edge.response_sample()
        compare_ro(self.check, matrix_id, expected, sample.as_record())

    def check_request_sample(
        self, matrix_id: str, expected: Request, sample: RequestSample
    ) -> None:
        """Compare a sampled QO payload with a fixed-answer request expectation."""
        if not isinstance(expected, Request):
            raise TypeError("expected must be a Request transaction")
        if not isinstance(sample, RequestSample):
            raise TypeError("sample must be a RequestSample")
        self.check(
            matrix_id,
            expected=expected.expected_delivery(),
            actual=sample.as_record(),
        )

    def check_response_sample(
        self, matrix_id: str, expected: Response, sample: ResponseSample
    ) -> None:
        """Compare a sampled RO payload at spec width with a fixed-answer response."""
        if not isinstance(expected, Response):
            raise TypeError("expected must be a Response transaction")
        if not isinstance(sample, ResponseSample):
            raise TypeError("sample must be a ResponseSample")
        self.check(
            matrix_id,
            expected=expected.expected_delivery(),
            actual=sample.as_record(),
        )

    def check_qo_held(self, matrix_id: str, edge: Edge, expected: Request) -> None:
        """Compare a non-handshake QO snapshot against the held accepted request."""
        if not isinstance(expected, Request):
            raise TypeError("expected must be a Request transaction")
        self.check(
            matrix_id,
            expected={"valid": 1, **expected.payload_fields()},
            actual=request_record(edge.pre.qo_valid, edge.pre.qo_payload()),
        )

    def check_ro_held(self, matrix_id: str, edge: Edge, expected: Response) -> None:
        """Compare a non-handshake RO snapshot against the held accepted response."""
        if not isinstance(expected, Response):
            raise TypeError("expected must be a Response transaction")
        self.check(
            matrix_id,
            expected={"valid": 1, **expected.as_mapping()},
            actual=response_record(edge.pre.ro_valid, edge.pre.ro_payload()),
        )

    def compare_qo_delivery(
        self, matrix_id: str, edge: Edge, expected: Request
    ) -> None:
        """Compare a real QO handshake payload and sample COV-DATA on success."""
        if not edge.qo_fire:
            raise AssertionError("compare_qo_delivery requires an actual QO handshake")
        sample = edge.request_sample()
        self.check_request_sample(matrix_id, expected, sample)
        item = edge.prediction.delivered_request
        if item is None:
            raise AssertionError("model has no delivered request for this QO handshake")
        waited = edge.index > item.accepted_edge + 1
        sample_completed_transfer(
            direction="request", s2xlate=expected.s2xlate, waited=waited
        )

    def compare_ro_delivery(
        self, matrix_id: str, edge: Edge, expected: Response
    ) -> None:
        """Compare a real RO handshake payload and sample COV-DATA on success."""
        if not edge.ro_fire:
            raise AssertionError("compare_ro_delivery requires an actual RO handshake")
        sample = edge.response_sample()
        self.check_response_sample(matrix_id, expected, sample)
        item = edge.prediction.delivered_response
        if item is None:
            raise AssertionError("model has no delivered response for this RO handshake")
        waited = edge.index > item.accepted_edge + 1
        sample_completed_transfer(
            direction="response",
            s2xlate=expected.as_mapping()["s2xlate"],
            waited=waited,
            response_fault=classify_response_fault(*expected.fault_flags()),
        )

    def record_wait_edge(
        self,
        edge: Edge,
        *,
        request_streak: int = 0,
        response_streak: int = 0,
        release_direction: str = "none",
    ) -> None:
        """Sample COV-WAIT for one checked blocked edge (never on reset/clear)."""
        if edge.prediction.reset_now or edge.prediction.clear_due:
            return
        blocked_request = bool(edge.inputs["qi"]["valid"] and not edge.pre.qi_ready)
        blocked_response = bool(edge.inputs["ri"]["valid"] and not edge.pre.ri_ready)
        if not (blocked_request or blocked_response):
            return
        sample_wait_observation(
            blocked_request=blocked_request,
            blocked_response=blocked_response,
            request_streak=request_streak,
            response_streak=response_streak,
            release_direction=release_direction,
        )

    def record_stability_edge(
        self, edge: Edge, *, direction: str, streak: int
    ) -> None:
        """Sample COV-STABLE for one checked blocked entrance."""
        if direction == "request":
            blocked = bool(edge.inputs["qi"]["valid"] and not edge.pre.qi_ready)
        elif direction == "response":
            blocked = bool(edge.inputs["ri"]["valid"] and not edge.pre.ri_ready)
        else:
            raise ValueError(f"unsupported direction: {direction!r}")
        sample_stability_observation(
            direction=direction, blocked=blocked, streak=streak
        )

    def record_clear_event(
        self, *, trigger_source: str, trigger_pattern: str, collision: str
    ) -> None:
        sample_clear_event(
            trigger_source=trigger_source,
            trigger_pattern=trigger_pattern,
            collision=collision,
        )

    async def receive_request(
        self,
        matrix_id: str,
        *,
        qo_ready: int = 1,
        ro_ready: int = 0,
        inv: dict[str, int] | int = 0,
        timeout_cycles: int = 8,
    ) -> Edge:
        for _ in range(timeout_cycles):
            edge = await self.step(qo_ready=qo_ready, ro_ready=ro_ready, inv=inv)
            if edge.qo_fire:
                if matrix_id:
                    self.check_qo_payload(edge, matrix_id)
                return edge
            if edge.pre.qo_valid and not qo_ready:
                return edge
        raise TimeoutError(
            f"no QO handshake within {timeout_cycles} cycles; state={self.edges[-1].actual_pre_state()}"
        )

    async def receive_response(
        self,
        matrix_id: str,
        *,
        qo_ready: int = 0,
        ro_ready: int = 1,
        inv: dict[str, int] | int = 0,
        timeout_cycles: int = 8,
    ) -> Edge:
        for _ in range(timeout_cycles):
            edge = await self.step(qo_ready=qo_ready, ro_ready=ro_ready, inv=inv)
            if edge.ro_fire:
                if matrix_id:
                    self.check_ro_payload(edge, matrix_id)
                return edge
            if edge.pre.ro_valid and not ro_ready:
                return edge
        raise TimeoutError(
            f"no RO handshake within {timeout_cycles} cycles; state={self.edges[-1].actual_pre_state()}"
        )

    async def exchange_request(self, request: Request, matrix_id: str) -> Edge:
        await self.send_request(request)
        return await self.receive_request(matrix_id)

    async def exchange_response(self, response: Response, matrix_id: str) -> Edge:
        await self.send_response(response)
        return await self.receive_response(matrix_id)

    def width_gaps(self) -> dict[str, tuple[int, int]]:
        return self.monitor.width_mismatches()

    def outstanding(self) -> dict[str, bool]:
        return {"request": self.model.req is not None, "response": self.model.resp is not None}

    def _conservation(self) -> dict[str, int]:
        return {
            "accepted_requests": len(self.accepted_requests),
            "delivered_requests": len(self.delivered_requests),
            "cancelled_requests": len(self.cancelled_requests),
            "accepted_responses": len(self.accepted_responses),
            "delivered_responses": len(self.delivered_responses),
            "cancelled_responses": len(self.cancelled_responses),
        }

    def _require_settled(self, context: str) -> None:
        outstanding = self.outstanding()
        if any(outstanding.values()):
            raise AssertionError(
                f"cannot finish{context} with outstanding accepted transactions: {outstanding}"
            )
        counts = self._conservation()
        if (
            counts["accepted_requests"]
            != counts["delivered_requests"] + counts["cancelled_requests"]
        ):
            raise AssertionError(f"request conservation failed{context}: {counts}")
        if (
            counts["accepted_responses"]
            != counts["delivered_responses"] + counts["cancelled_responses"]
        ):
            raise AssertionError(f"response conservation failed{context}: {counts}")

    async def finish(
        self,
        matrix_id: str = "",
        *,
        observe_cycles: int = 1,
        qo_ready: int = 1,
        ro_ready: int = 1,
    ) -> FinishReport:
        """Check settled obligations and observe a bounded quiet window.

        finish never drains, retries or invents transactions: it fails when an
        accepted item is still outstanding or when accepted/delivered/cancelled
        counts disagree. During the quiet window it drives no new valid input and
        checks the independent idle state from the contract.
        """
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(
                f"observe_cycles must be a non-negative int, got {observe_cycles!r}"
            )
        self._require_settled(" before quiet window")
        quiet: list[int] = []
        idle_state = {"qi_ready": 1, "qo_valid": 0, "ri_ready": 1, "ro_valid": 0}
        for _ in range(observe_cycles):
            edge = await self.step(qo_ready=qo_ready, ro_ready=ro_ready, inv=0)
            quiet.append(edge.index)
            if matrix_id:
                self.check_pre_state(edge, matrix_id)
                self.check_post_state(edge, matrix_id)
                self.check_fires(edge, matrix_id)
            else:
                if edge.actual_pre_state() != idle_state or edge.actual_post_state() != idle_state:
                    raise AssertionError(
                        f"non-idle state during finish quiet edge {edge.index}: "
                        f"pre={edge.actual_pre_state()} post={edge.actual_post_state()}"
                    )
                if any(edge.qi_fire_map().values()):
                    raise AssertionError(
                        f"unexpected handshake during finish quiet edge {edge.index}: "
                        f"{edge.qi_fire_map()}"
                    )
        self._require_settled(" after quiet window")
        counts = self._conservation()
        return FinishReport(
            accepted_requests=counts["accepted_requests"],
            delivered_requests=counts["delivered_requests"],
            cancelled_requests=counts["cancelled_requests"],
            accepted_responses=counts["accepted_responses"],
            delivered_responses=counts["delivered_responses"],
            cancelled_responses=counts["cancelled_responses"],
            outstanding=self.outstanding(),
            quiet_edges=tuple(quiet),
            width_gaps=self.width_gaps(),
        )
