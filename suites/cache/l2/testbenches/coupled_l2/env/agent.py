"""Orchestrate native CoupledL2 transactions without handing pins to tests."""

from toffee import Agent

from asyncio import timeout
from types import MappingProxyType

from toffee import CombStable, Execution, FallingEdge, RisingEdge, SamplingMonitor

from ..checker import IdleChecker
from ..coverage import (
    CoupledL2Coverage, Observation, SamplePhase, sample_marker_change, sample_quiescent_edge,
)
from ..model import CoupledL2IdleModel
from ..transactions import (
    EdgeSnapshot,
    FinishResult,
    IdleObservation,
    IdlePlan,
    IdleResult,
    L1Request,
    L1Response,
    MMIORequest,
    MMIOResponse,
    RequestAcceptance,
    RequestOffer,
)
from .backend import CoupledL2ClockBackend
from .bundle import CoupledL2Bundle
from .chi_peer import BasicChiReadPeer
from .driver import IdleDriver
from .monitor import decode_edge, ready_markers


_L1_A_FIELDS = (
    "opcode", "param", "size", "source", "address", "user_reqSource",
    "user_alias", "user_vaddr", "user_needHint", "corrupt",
)
_MMIO_A_FIELDS = (
    "opcode", "param", "size", "source", "address", "user_memBackType_MM",
    "user_memPageType_NC", "mask", "data", "corrupt",
)


class CoupledL2Env:
    """One Execution owns the functional clock after native fixture startup."""

    def __init__(self, dut, *, capture=True, model=None):
        self._model = CoupledL2IdleModel() if model is None else model
        self._bundle = CoupledL2Bundle(dut)
        self._driver = IdleDriver(self._bundle)
        self._coverage = CoupledL2Coverage(capture=capture)
        self._settle = CombStable()
        self._monitor = SamplingMonitor(self._settle, capture=self._capture)
        self._clock = dut.GetXClock()
        self._backend = CoupledL2ClockBackend(self._clock)
        self._execution = Execution(
            self._backend, agents=[Agent("coupled_l2", driver=self._driver, monitors={"bus": self._monitor})],
        )
        self._active = False
        self._used = False
        self._idle_checker = None
        self._chi_peer = None
        self._next_uid = 1
        self._cycle = 0
        self._offers = {}
        self._accepted = {}
        self._pending_acceptances = {}
        self._responses = {}
        self._delivered_counts = {}
        self._remaining_responses = {}
        self._offered_count = 0
        self._accepted_count = 0
        self._responded_count = 0
        self._response_beat_count = 0

    async def __aenter__(self):
        if self._used:
            raise RuntimeError("CoupledL2 environment is single-use")
        self._used = True
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._backend.close()
            raise
        self._active = True
        return self

    async def __aexit__(self, *exc):
        self._active = False
        try:
            await self._execution.__aexit__(*exc)
        finally:
            self._backend.close()

    def close(self):
        if self._active:
            raise RuntimeError("exit the CoupledL2 Execution before closing the fixture")
        self._backend.close()

    def _capture(self, event):
        return MappingProxyType(self._bundle.capture_values())

    def _require_active(self):
        if not self._active:
            raise RuntimeError("enter the CoupledL2 environment before executing transactions")

    async def _receive_sample(self, expected_tick, operation="sample"):
        # An absent monitor delivery is a facility error. Waiting for it must
        # never issue another clock edge that could conceal a lost sample.
        async with timeout(5):
            sample = await self._monitor.recv()
        if sample.event.tick != expected_tick:
            raise AssertionError(
                f"{operation} sample at tick {sample.event.tick}, expected tick {expected_tick}"
            )
        return sample.value

    def binding_metadata(self):
        for field in self._bundle.metadata.values():
            # CoupledL2Bundle validates names, direction, width and physical identity.
            yield field

    def sample_binding(self):
        self._coverage.sample(Observation(
            "SC-BIND", "exact_port_metadata", 0, SamplePhase.BIND, "native XPort / Bundle",
        ))

    def coverage_report(self, family):
        return self._coverage.groups[family].report()

    @property
    def pending_idle_cycles(self):
        """Cycle indices still awaiting a checked observation for the current plan."""
        if self._idle_checker is None:
            return ()
        return self._idle_checker.pending_cycles

    @property
    def pending_offers(self):
        return tuple(sorted(self._offers))

    @property
    def pending_acceptances(self):
        return tuple(sorted(self._pending_acceptances))

    @property
    def responded(self):
        return tuple(sorted(
            uid for uid, remaining in self._remaining_responses.items()
            if remaining == 0
        ))

    @property
    def response_beats(self):
        return self._response_beat_count

    def enable_basic_chi_read_peer(self, *, payload):
        """Attach one live CHI peer for a single basic MMIO read."""
        self._require_active()
        if self._chi_peer is not None:
            raise RuntimeError("a CHI peer is already attached")
        self._chi_peer = BasicChiReadPeer(
            self._driver.write_inputs, self._bundle.read, payload=payload,
        )
        return self._chi_peer

    def _prepare_chi_peer_cycle(self):
        if self._chi_peer is not None:
            self._driver.write_inputs(self._chi_peer.prepare_cycle())

    async def run_idle(self, plan):
        """Apply an idle schedule and return its observations."""
        result = await self.execute_idle(IdlePlan(cycles=tuple(plan)))
        return result.observations

    async def execute_idle(self, plan: IdlePlan) -> IdleResult:
        """Execute a quiescent control plan through the last checked falling edge."""
        self._require_active()
        if self._chi_peer is not None:
            raise RuntimeError("idle execution cannot service an attached CHI peer")
        if not isinstance(plan, IdlePlan):
            raise TypeError("execute_idle requires an IdlePlan")
        if self.pending_idle_cycles:
            raise RuntimeError("an idle plan still has pending observations")

        checker = IdleChecker(plan.cycles, model=self._model)
        self._idle_checker = checker
        observations = []
        first_tick = self._clock.GetHalfTick()
        for cycle, stimulus in enumerate(plan.cycles):
            low_tick = first_tick + 2 * cycle
            await self._driver.send(stimulus)
            pins = await self._receive_sample(low_tick, "idle")
            edge = decode_edge(pins, cycle)
            rise = await RisingEdge(self._clock)
            if rise.tick != low_tick + 1:
                raise AssertionError(f"unexpected CoupledL2 rising tick {rise.tick}")
            if not sample_quiescent_edge(self._coverage, pins, cycle):
                raise AssertionError(f"cycle {cycle}: unexpected input activity during idle schedule")
            after_rise = None
            if stimulus.after_rise is not None:
                self._driver.set_ready(stimulus.after_rise)
                await self._settle
                later = await self._receive_sample(rise.tick, "idle high phase")
                if later["clock"] != 1:
                    raise AssertionError("post-rise controls were sampled outside the high phase")
                sample_marker_change(self._coverage, pins, later, cycle)
                after_rise = ready_markers(later)
            observation = IdleObservation(edge, after_rise, rise_tick=rise.tick)
            fall = await FallingEdge(self._clock)
            if fall.tick != low_tick + 2:
                raise AssertionError(f"unexpected CoupledL2 falling tick {fall.tick}")
            checker.observe(observation)
            observations.append(observation)

        checker.finish()
        self._cycle += len(plan.cycles)
        return IdleResult(plan, tuple(observations), finish_tick=fall.tick)

    @staticmethod
    def _validate_timeout(timeout_cycles, name="timeout_cycles"):
        if type(timeout_cycles) is not int or timeout_cycles <= 0:
            raise ValueError(f"{name} requires a positive integer")

    @staticmethod
    def _request_channel(request):
        if isinstance(request, L1Request):
            return f"l1.{request.lane}.a"
        if isinstance(request, MMIORequest):
            return "mmio.a"
        raise TypeError(f"unsupported request type: {type(request).__name__}")

    @staticmethod
    def _response_channel(request):
        if isinstance(request, L1Request):
            return f"l1.{request.lane}.d"
        if isinstance(request, MMIORequest):
            return "mmio.d"
        raise TypeError(f"unsupported request type: {type(request).__name__}")

    @staticmethod
    def _request_identity(request):
        if isinstance(request, L1Request):
            return "l1", request.lane
        if isinstance(request, MMIORequest):
            return "mmio", None
        raise TypeError(f"unsupported request type: {type(request).__name__}")

    @staticmethod
    def _find_channel(edge, name):
        for channel in (*edge.tl, *edge.notices):
            if channel.name == name:
                return channel
        return None

    @staticmethod
    def _channel_value(channel, name):
        return dict(channel.payload)[name]

    def _assert_offer_reached(self, edge, request):
        name = self._request_channel(request)
        channel = self._find_channel(edge, name)
        if channel is None or channel.valid != 1:
            raise AssertionError(f"{name}: request offer did not reach the DUT")
        fields = _L1_A_FIELDS if isinstance(request, L1Request) else _MMIO_A_FIELDS
        values = {field: self._channel_value(channel, field) for field in fields}
        expected = {field: getattr(request, field) for field in fields}
        if values != expected:
            raise AssertionError(
                f"{name}: sampled offer differs: observed={values!r}, expected={expected!r}"
            )
        return channel

    def _identity_in_use(self, request):
        identity = self._request_identity(request)
        for offer in self._offers.values():
            if self._request_identity(offer.request) == identity:
                return f"offer uid={offer.uid}"
        for acceptance in self._pending_acceptances.values():
            if self._request_identity(acceptance.request) == identity:
                return f"accepted uid={acceptance.uid}"
        return None

    async def offer(self, request) -> RequestOffer:
        """Drive and sample an offer without advancing a rising edge."""
        self._require_active()
        if not isinstance(request, (L1Request, MMIORequest)):
            raise TypeError("offer requires an L1Request or MMIORequest")
        conflict = self._identity_in_use(request)
        if conflict is not None:
            raise ValueError(
                f"{self._request_channel(request)} already has an active {conflict}"
            )

        low_tick = self._clock.GetHalfTick()
        extra_writes = None
        if self._chi_peer is not None:
            if not isinstance(request, MMIORequest):
                raise TypeError("the attached basic CHI peer only services MMIORequest")
            extra_writes = self._chi_peer.start_writes()
        await self._driver.offer_request(request, extra_writes=extra_writes)
        pins = await self._receive_sample(low_tick, "offer")
        edge = decode_edge(pins, self._cycle)
        channel = self._assert_offer_reached(edge, request)
        uid = self._next_uid
        self._next_uid += 1
        record = RequestOffer(
            uid=uid,
            request=request,
            cycle=self._cycle,
            low_tick=low_tick,
            ready=channel.ready,
            pre_edge=edge,
        )
        self._offers[uid] = record
        self._offered_count += 1
        return record

    def _record_acceptances(self, edge, rise_tick):
        accepted_now = []
        for uid, offer in tuple(self._offers.items()):
            channel = self._find_channel(edge, self._request_channel(offer.request))
            if channel is None or channel.valid != 1 or channel.ready != 1:
                continue
            acceptance = RequestAcceptance(
                uid=uid,
                request=offer.request,
                offered_cycle=offer.cycle,
                accepted_cycle=edge.cycle,
                rise_tick=rise_tick,
            )
            self._offers.pop(uid)
            self._accepted[uid] = acceptance
            self._pending_acceptances[uid] = acceptance
            expected_beats = (
                offer.request.response_beats
                if isinstance(offer.request, L1Request)
                else 1
            )
            self._responses[uid] = []
            self._delivered_counts[uid] = 0
            self._remaining_responses[uid] = expected_beats
            self._accepted_count += 1
            self._driver.clear_request(offer.request)
            accepted_now.append(acceptance)
        return tuple(accepted_now)

    async def wait_accepted(self, offer: RequestOffer, *, timeout_cycles):
        """Advance bounded cycles until the offer's actual rising-edge acceptance."""
        self._require_active()
        self._validate_timeout(timeout_cycles)
        if not isinstance(offer, RequestOffer):
            raise TypeError("wait_accepted requires a RequestOffer")
        if offer.uid in self._accepted:
            return self._accepted[offer.uid]
        if offer.uid not in self._offers:
            raise ValueError(f"offer uid={offer.uid} is not pending")

        current_offer = self._offers[offer.uid]
        low_tick = current_offer.low_tick
        edge = current_offer.pre_edge
        for _ in range(timeout_cycles):
            rise = await RisingEdge(self._clock)
            if rise.tick != low_tick + 1:
                raise AssertionError(f"unexpected CoupledL2 rising tick {rise.tick}")
            self._record_acceptances(edge, rise.tick)
            self._cycle += 1
            fall = await FallingEdge(self._clock)
            if fall.tick != low_tick + 2:
                raise AssertionError(f"unexpected CoupledL2 falling tick {fall.tick}")
            if offer.uid in self._accepted:
                return self._accepted[offer.uid]

            self._prepare_chi_peer_cycle()
            low_tick = fall.tick
            await self._settle
            pins = await self._receive_sample(low_tick, "acceptance")
            edge = decode_edge(pins, self._cycle)

        raise TimeoutError(
            f"{self._request_channel(current_offer.request)} uid={offer.uid} "
            f"was not accepted within {timeout_cycles} cycles"
        )

    async def send(self, request, *, timeout_cycles) -> RequestAcceptance:
        """Convenience offer/accept pair; a returned value is not a response."""
        offer = await self.offer(request)
        return await self.wait_accepted(offer, timeout_cycles=timeout_cycles)

    def _response_handshakes(self, edge):
        pending = {
            (*self._request_identity(acceptance.request),
             acceptance.request.source): acceptance
            for acceptance in self._pending_acceptances.values()
        }
        handshakes = []
        for channel in edge.tl:
            if channel.valid != 1:
                continue
            if channel.name == "mmio.d":
                kind, lane = "mmio", None
            elif channel.name.startswith("l1.") and channel.name.endswith(".d"):
                kind, lane = "l1", int(channel.name.split(".")[1])
            else:
                continue
            if channel.ready != 1:
                raise AssertionError(
                    f"{channel.name}: response offer observed while ready is not enabled"
                )
            source = self._channel_value(channel, "source")
            if source is None:
                raise AssertionError(f"{channel.name}: unknown response source")
            identity = (kind, lane, source)
            acceptance = pending.get(identity)
            if acceptance is None:
                raise AssertionError(
                    f"{channel.name}: unexpected response source={source} at cycle {edge.cycle}"
                )
            handshakes.append((acceptance, channel))
        return tuple(handshakes)

    def _record_response(self, acceptance, channel, cycle, rise_tick):
        if not channel.payload_widths:
            raise AssertionError(
                f"{channel.name}: response lacks sampled width metadata"
            )
        beat_index = len(self._responses[acceptance.uid])
        if isinstance(acceptance.request, L1Request):
            response = L1Response(
                uid=acceptance.uid,
                lane=acceptance.request.lane,
                cycle=cycle,
                rise_tick=rise_tick,
                payload=channel.payload,
                sampled_widths=channel.payload_widths,
                beat_index=beat_index,
            )
        else:
            response = MMIOResponse(
                uid=acceptance.uid,
                cycle=cycle,
                rise_tick=rise_tick,
                payload=channel.payload,
                sampled_widths=channel.payload_widths,
                beat_index=beat_index,
            )
        self._responses[acceptance.uid].append(response)
        self._response_beat_count += 1
        remaining = self._remaining_responses[acceptance.uid] - 1
        self._remaining_responses[acceptance.uid] = remaining
        if remaining == 0:
            self._pending_acceptances.pop(acceptance.uid)
            self._responded_count += 1
        return response

    def _take_unread_response(self, uid):
        queue = self._responses.get(uid, ())
        delivered = self._delivered_counts.get(uid, 0)
        if delivered < len(queue):
            response = queue[delivered]
            self._delivered_counts[uid] = delivered + 1
            return response
        return None

    async def _wait_for_response(self, uid, timeout_cycles):
        unread = self._take_unread_response(uid)
        if unread is not None:
            return unread, 0
        if uid not in self._accepted:
            raise ValueError(f"accepted uid={uid} does not exist")
        if uid not in self._pending_acceptances:
            queue = self._responses.get(uid, ())
            if queue:
                return queue[-1], 0
            raise AssertionError(f"accepted uid={uid} has no response obligation")

        acceptance = self._pending_acceptances[uid]
        self._driver.enable_response(acceptance.request)
        for used in range(1, timeout_cycles + 1):
            self._prepare_chi_peer_cycle()
            low_tick = self._clock.GetHalfTick()
            await self._settle
            pins = await self._receive_sample(low_tick, "response")
            edge = decode_edge(pins, self._cycle)
            handshakes = self._response_handshakes(edge)

            rise = await RisingEdge(self._clock)
            if rise.tick != low_tick + 1:
                raise AssertionError(f"unexpected CoupledL2 rising tick {rise.tick}")
            self._cycle += 1
            for response_acceptance, channel in handshakes:
                self._record_response(response_acceptance, channel, edge.cycle, rise.tick)
            fall = await FallingEdge(self._clock)
            if fall.tick != low_tick + 2:
                raise AssertionError(f"unexpected CoupledL2 falling tick {fall.tick}")

            unread = self._take_unread_response(uid)
            if unread is not None:
                return unread, used

        raise TimeoutError(
            f"{self._response_channel(acceptance.request)} uid={uid} "
            f"did not complete within {timeout_cycles} cycles"
        )

    async def wait_response(self, accepted: RequestAcceptance, *, timeout_cycles):
        """Return the first real D handshake matching an accepted request."""
        self._require_active()
        self._validate_timeout(timeout_cycles)
        if not isinstance(accepted, RequestAcceptance):
            raise TypeError("wait_response requires a RequestAcceptance")
        response, _ = await self._wait_for_response(accepted.uid, timeout_cycles)
        return response

    async def receive(self, accepted: RequestAcceptance, *, timeout_cycles):
        """Alias for wait_response that keeps accepted and completed distinct."""
        return await self.wait_response(accepted, timeout_cycles=timeout_cycles)

    @staticmethod
    def _assert_quiet(edge):
        unexpected = []
        for channel in edge.tl:
            if channel.valid == 1 and channel.name.endswith((".b", ".d")):
                unexpected.append(channel.name)
        for channel in edge.notices:
            if channel.valid == 1:
                unexpected.append(channel.name)
        for channel in edge.chi:
            if channel.valid == 1 and channel.name.startswith("tx."):
                unexpected.append(channel.name)
        if unexpected:
            raise AssertionError(
                f"unexpected post-transaction output at cycle {edge.cycle}: "
                f"{tuple(unexpected)!r}"
            )

    async def finish(self, *, timeout_cycles, observe_cycles=1) -> FinishResult:
        """Drain accepted obligations and verify quiet conservation."""
        self._require_active()
        self._validate_timeout(timeout_cycles)
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles requires a nonnegative integer")
        if self._offers:
            raise AssertionError(
                f"unaccepted offers remain at finish: {self.pending_offers}"
            )

        remaining = timeout_cycles
        while self._pending_acceptances:
            if remaining <= 0:
                raise TimeoutError(
                    f"finish budget exhausted with pending acceptances "
                    f"{self.pending_acceptances}"
                )
            uid = self.pending_acceptances[0]
            _, used = await self._wait_for_response(uid, remaining)
            remaining -= used

        expected_beats = sum(
            acceptance.request.response_beats
            if isinstance(acceptance.request, L1Request)
            else 1
            for acceptance in self._accepted.values()
        )
        for uid in tuple(self._responses):
            while self._take_unread_response(uid) is not None:
                pass
        if not (
            self._offered_count == self._accepted_count == self._responded_count
            and self._response_beat_count == expected_beats
        ):
            raise AssertionError(
                "transaction conservation mismatch: "
                f"offered={self._offered_count}, accepted={self._accepted_count}, "
                f"responded={self._responded_count}, "
                f"response_beats={self._response_beat_count}, expected_beats={expected_beats}"
            )

        finish_tick = self._clock.GetHalfTick()
        for _ in range(observe_cycles):
            self._prepare_chi_peer_cycle()
            low_tick = finish_tick
            await self._settle
            pins = await self._receive_sample(low_tick, "finish")
            edge = decode_edge(pins, self._cycle)
            self._assert_quiet(edge)
            rise = await RisingEdge(self._clock)
            if rise.tick != low_tick + 1:
                raise AssertionError(f"unexpected CoupledL2 rising tick {rise.tick}")
            self._cycle += 1
            fall = await FallingEdge(self._clock)
            if fall.tick != low_tick + 2:
                raise AssertionError(f"unexpected CoupledL2 falling tick {fall.tick}")
            finish_tick = fall.tick

        return FinishResult(
            offered=self._offered_count,
            accepted=self._accepted_count,
            responded=self._responded_count,
            response_beats=self._response_beat_count,
            observe_cycles=observe_cycles,
            finish_tick=finish_tick,
        )
