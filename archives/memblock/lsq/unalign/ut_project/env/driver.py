"""Single-owner transaction driver for all controllable UnalignQueue inputs.

Why a custom driver instead of `SyncSingleCycleDriver`/`AsyncSingleCycleDriver`:
those Toffee drivers own one homogeneous payload channel with a single valid/
ready pair.  UnalignQueue has five independent producer/consumer roles that must
be driven atomically on the same cycle (two fromStaS1 lanes, passive
fromSQ.addrReadyPtr, redirect ValidIO, toDeqModule.ready, plus reset) and the
header must be held stable under backpressure while another channel changes.
The custom driver still reuses Toffee `SignalDriver` for unique signal
ownership, claim/release lifecycle and placement inside the one Execution; it
adds only the multi-channel legal-domain driving policy.

All output pins are configured as immediate writes in the falling-stable phase,
then `backend.refresh_comb()` propagates combinational outputs before the next
DriveStable snapshot.  The driver never steps the clock itself: the single
Execution/XCommClockBackend owns time advancement.
"""

from __future__ import annotations

from toffee import FallingEdge, RisingEdge, SignalDriver, XPhase

from .transactions import InputState, LaneSample


# Bundle leaf paths (without the "unalignqueue." prefix) driven by this driver.
DRIVEN_LEAF_PATHS = (
    "reset",
    "redirect.valid",
    "redirect.bits.first_flag",
    "redirect.bits.second_flag",
    "redirect.bits.value",
    "fromStaS1[0].valid",
    "fromStaS1[0].bits.sqIdx.first_flag",
    "fromStaS1[0].bits.sqIdx.second_flag",
    "fromStaS1[0].bits.sqIdx.value",
    "fromStaS1[0].bits.paddr",
    "fromStaS1[1].valid",
    "fromStaS1[1].bits.sqIdx.first_flag",
    "fromStaS1[1].bits.sqIdx.second_flag",
    "fromStaS1[1].bits.sqIdx.value",
    "fromStaS1[1].bits.paddr",
    "fromSQ.addrReadyPtr.first_flag",
    "fromSQ.addrReadyPtr.second_flag",
    "fromSQ.addrReadyPtr.value",
    "toDeqModule.ready",
)


class UnalignQueueDriver(SignalDriver[InputState]):
    """Unique input driver owning every controllable input leaf exactly once."""

    def __init__(self, leaves: dict[str, object], backend: object) -> None:
        missing = [path for path in DRIVEN_LEAF_PATHS if path not in leaves]
        if missing:
            raise KeyError(f"driver input leaves missing from bundle: {missing}")
        signals = [leaves[path] for path in DRIVEN_LEAF_PATHS]
        super().__init__(signals, name="unalignqueue_driver")
        self._leaves = leaves
        self._backend = backend
        self._clock = leaves["clock"]
        self.state = InputState()

    async def __aenter__(self) -> "UnalignQueueDriver":
        await super().__aenter__()
        for signal in self._driven_signals:
            configure = getattr(signal, "AsImmWrite", None)
            if callable(configure):
                configure()
        # Deterministic empty DUT state before the first sampled cycle: assert
        # asynchronous reset through the contract pin, never via dut.Step().
        self._write_state(InputState(reset=1))
        return self

    async def apply_at_falling(self, state: InputState) -> None:
        """Drive all inputs at the next/current falling-stable phase.

        The Execution pump is paused while this coroutine runs synchronously
        between awaits, so chaining calls started at the same falling phase
        composes same-cycle input combinations atomically.
        """

        if self._backend.phase is not XPhase.FALLING_STABLE:
            await FallingEdge(self._clock)
        self._write_state(state)

    async def send(self, transaction: InputState):
        """Drive one InputState and return the next rising-edge event.

        The transaction-level env API uses apply_at_falling()/advance_one_cycle()
        directly; this method only satisfies the generic Driver contract.
        """

        await self.apply_at_falling(transaction)
        return await RisingEdge(self._clock)

    async def advance_one_cycle(self) -> None:
        """Advance exactly one rising edge and pause at the next falling.

        The caller writes the next input state synchronously after this returns
        so a pulse is held for exactly the requested rising edge(s) and never
        repeats because of Python-side consumer lag.
        """

        await RisingEdge(self._clock)
        await FallingEdge(self._clock)

    def write_state_now(self, state: InputState) -> None:
        """Write inputs synchronously; caller must be at falling-stable phase."""

        if self._backend.phase is not XPhase.FALLING_STABLE:
            raise RuntimeError("write_state_now requires falling-stable phase")
        self._write_state(state)

    def read_ready(self, lane: int) -> int:
        """Read one combinational fromStaS1 ready output at the current phase."""

        path = f"fromStaS1[{lane}].ready"
        return int(self._leaves[path].value)

    def _write_state(self, state: InputState) -> None:
        values = self._values_for(state)
        for path, value in values.items():
            self._leaves[path].value = int(value)
        self.state = state
        refresh = getattr(self._backend, "refresh_comb", None)
        if callable(refresh):
            refresh()

    @staticmethod
    def _values_for(state: InputState) -> dict[str, int]:
        lane0 = state.lane0
        lane1 = state.lane1
        redirect = state.redirect_sq
        ready_ptr = state.addr_ready_ptr
        return {
            "reset": state.reset,
            "redirect.valid": state.redirect_valid,
            "redirect.bits.first_flag": redirect.first_flag,
            "redirect.bits.second_flag": redirect.second_flag,
            "redirect.bits.value": redirect.value,
            "fromStaS1[0].valid": lane0.valid,
            "fromStaS1[0].bits.sqIdx.first_flag": lane0.sq.first_flag,
            "fromStaS1[0].bits.sqIdx.second_flag": lane0.sq.second_flag,
            "fromStaS1[0].bits.sqIdx.value": lane0.sq.value,
            "fromStaS1[0].bits.paddr": lane0.paddr,
            "fromStaS1[1].valid": lane1.valid,
            "fromStaS1[1].bits.sqIdx.first_flag": lane1.sq.first_flag,
            "fromStaS1[1].bits.sqIdx.second_flag": lane1.sq.second_flag,
            "fromStaS1[1].bits.sqIdx.value": lane1.sq.value,
            "fromStaS1[1].bits.paddr": lane1.paddr,
            "fromSQ.addrReadyPtr.first_flag": ready_ptr.first_flag,
            "fromSQ.addrReadyPtr.second_flag": ready_ptr.second_flag,
            "fromSQ.addrReadyPtr.value": ready_ptr.value,
            "toDeqModule.ready": state.deq_ready,
        }

    @property
    def lane_uids(self) -> tuple[int | None, int | None]:
        """Producer UID metadata aligned with the currently driven pins."""

        return (
            self.state.lane0.uid if self.state.lane0.valid else None,
            self.state.lane1.uid if self.state.lane1.valid else None,
        )
