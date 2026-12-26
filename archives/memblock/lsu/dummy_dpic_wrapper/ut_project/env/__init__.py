"""Transaction-level environment for DummyDPICWrapper_LrScEvent.

The environment binds all real input ports through a Toffee Bundle, gives each
input group a single owner, advances time only through one Execution holding an
XCommClockBackend(dut.GetXClock()), captures all input pins at each rising edge
via Toffee SamplingMonitor, and checks the stimulus-to-pin chain with a
Toffee Scoreboard. It does not invent output/DPI observations: the DUT has no
output ports and the current native build has no DPI observation path.

Stable transaction API (verification spec section 8):
- env.exchange()/env.offer() issue exactly one validated request edge through
  the single request driver and return the rising-edge input snapshot (or an
  EdgeExchange with explicit issue/sample/response/settled semantics).
- There is no ready/valid handshake: the DUT has no output ports and no
  response channel. "accepted" in EdgeExchange means rising-edge input
  sampling, not handshake acceptance, and creates no wait/response obligation.
- env.finish() only reconciles offered/observed/checked edge obligations; it
  never fabricates responses, resets, or extra clock cycles.
"""

from __future__ import annotations

from collections import deque
from types import MappingProxyType

from toffee import Bundle, Execution, XCommClockBackend
from toffee.coverage import register_capture

from checker import EnvironmentChainChecker
from coverage import instantiate_coverage_groups, make_edge_snapshot, sample_edge
from env.bundle import OWNER_GROUPS, PortOwnership, bind_dut_ports
from env.driver import (
    IDLE_REQUEST,
    REQUEST_PORT_NAMES,
    LrScRequestDriver,
    ResetDriver,
)
from env.monitor import INPUT_PORT_NAMES, InputEdgeMonitor
from transactions import EdgeExchange, InputEdgeObservation, LrScRequest

__all__ = [
    "DpiObservationUnavailable",
    "EnvironmentObligationError",
    "HANDSHAKE_SUPPORTED",
    "LrScEventEnv",
    "RESPONSE_CHANNEL_AVAILABLE",
    "TRANSACTION_API_SEMANTICS",
]

HANDSHAKE_SUPPORTED = False
"""False: the DUT has no ready/valid/backpressure or handshake ports."""

RESPONSE_CHANNEL_AVAILABLE = False
"""False: the DUT has no output ports and the DPI function returns void."""

TRANSACTION_API_SEMANTICS = MappingProxyType(
    {
        "request_issue": (
            "env.exchange/env.offer validate the exact LrScRequest fields and "
            "drive them before the rising edge through the single request driver"
        ),
        "acceptance": (
            "no ready/valid handshake; 'accepted' in EdgeExchange means the "
            "rising edge was reached and the input monitor sampled the six pins"
        ),
        "response": (
            "none; the DUT has no output port and void DPI; DPI observation is "
            "unavailable in the current build (require_dpi_observation raises)"
        ),
        "completion": (
            "env.finish reconciles offered/observed/checked edge obligations "
            "without extra cycles, reset, or fabricated responses"
        ),
    }
)


class DpiObservationUnavailable(RuntimeError):
    """Raised when a caller requests DPI-call observation from this build."""


class EnvironmentObligationError(RuntimeError):
    """Raised when offered edges and monitored observations do not reconcile."""


class LrScEventEnv:
    """Single-driver, single-monitor environment over the real DUT ports."""

    def __init__(self, dut: object) -> None:
        self.dut = dut
        self.ports = bind_dut_ports(dut)
        self.ownership = PortOwnership()
        self.ownership.claim_declared_owners(self.ports)

        self.request_ports = Bundle(
            {name: self.ports[name] for name in REQUEST_PORT_NAMES}
        )
        self.channel_bundles = {
            "request": self.request_ports,
            "reset": Bundle({"reset": self.ports["reset"]}),
        }

        self.request_driver = LrScRequestDriver(
            self.ports["clock"], self.request_ports
        )
        self.reset_driver = ResetDriver(self.ports["reset"])
        self.monitor = InputEdgeMonitor(self.ports, self.ports["clock"])
        self.checker = EnvironmentChainChecker()

        # Observable-domain functional coverage: instantiate the active groups and
        # attach them to the Toffee managed capture sink. Selftest items are gated
        # by the runner so their samples never enter the functional report.
        self.coverage_groups = instantiate_coverage_groups("lrscevent")
        for group in self.coverage_groups.values():
            register_capture(group)
        self._consecutive_enabled = 0
        self._prev_reset1_enabled = False
        self._prev_enabled_valid: int | None = None
        self._prev_enabled_args: tuple[int, int] | None = None

        self.backend = None
        self.execution = None
        self._started = False
        self._closed = False
        self._pending: deque[dict[str, int]] = deque()
        self._history: list[InputEdgeObservation] = []
        self._submitted = 0
        self._observed = 0

    @property
    def history(self) -> tuple[InputEdgeObservation, ...]:
        return tuple(self._history)

    @property
    def reset_level(self) -> int:
        return self.reset_driver.level

    @property
    def dpi_observation_available(self) -> bool:
        """No test-side v_difftest_LrScEvent stub is linked in this build."""

        return False

    @property
    def transaction_semantics(self):
        """Stable mapping of request issue/acceptance/response/completion."""

        return TRANSACTION_API_SEMANTICS

    def require_dpi_observation(self):
        """Fail loudly instead of returning a synthetic zero-call result."""

        raise DpiObservationUnavailable(
            "DPI-call observation is unavailable: the DUT has no output ports and "
            "the current native build was compiled without the DIFFTEST DPI branch "
            "(rtl_defines=[], Q1 open, no test-side v_difftest_LrScEvent stub). "
            "Do not treat this as zero DPI calls."
        )

    async def start(self):
        if self._started:
            return self
        if self._closed:
            raise RuntimeError("environment is closed and cannot be restarted")
        init_clock = getattr(self.dut, "InitClock", None)
        if callable(init_clock):
            init_clock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.reset_driver, self.request_driver],
            monitors=[self.monitor],
        )
        try:
            await self.execution.__aenter__()
        except BaseException:
            self._closed = True
            raise
        self._started = True
        return self

    async def __aenter__(self):
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._started = False
        execution = self.execution
        self.execution = None
        if execution is not None:
            await execution.__aexit__(None, None, None)

    def _sample_edge_coverage(
        self,
        observation: InputEdgeObservation,
        expected: dict[str, int],
        reset_level: int,
        transaction: LrScRequest,
    ) -> None:
        """Sample observed-domain coverage from the checked monitor snapshot.

        expected_enable is derived independently from the driven input history
        (candidate rule enable = io_valid & ~reset) and pins_match records the
        EnvironmentChainChecker acceptance already performed for this edge. No
        DPI call field is fabricated: DPI observation is unavailable in this
        build (Q1/Q6 open).
        """

        expected_enable = int(transaction.io_valid == 1 and reset_level == 0)
        pins_match = observation.pin_values() == expected
        phase_ok = observation.phase == "RISING_STABLE" and observation.clock == 1
        previous_run = self._consecutive_enabled
        consecutive_run_len = previous_run + 1 if expected_enable else 0
        withdrawn_after_run4 = expected_enable == 0 and previous_run >= 4
        reset_recovery_clean = bool(
            self._prev_reset1_enabled
            and expected_enable == 1
            and observation.reset == 0
        )
        current_args = (observation.io_bits_success, observation.io_bits_coreid)
        valid_pair_same_args = bool(
            expected_enable == 1
            and self._prev_enabled_valid is not None
            and self._prev_enabled_valid != observation.io_bits_valid
            and self._prev_enabled_args == current_args
        )
        snapshot = make_edge_snapshot(
            observation,
            expected_enable=expected_enable,
            phase_ok=phase_ok,
            pins_match=pins_match,
            consecutive_run_len=consecutive_run_len,
            withdrawn_after_run4=withdrawn_after_run4,
            reset_recovery_clean=reset_recovery_clean,
            valid_pair_same_args=valid_pair_same_args,
        )
        sample_edge(self.coverage_groups, snapshot)
        self._consecutive_enabled = consecutive_run_len
        self._prev_reset1_enabled = bool(observation.reset == 1 and observation.io_valid == 1)
        if expected_enable == 1:
            self._prev_enabled_valid = int(observation.io_bits_valid)
            self._prev_enabled_args = current_args
        else:
            self._prev_enabled_valid = None
            self._prev_enabled_args = None

    def _expected_edge(
        self, request: LrScRequest, reset_level: int
    ) -> dict[str, int]:
        return {
            "clock": 1,
            "reset": reset_level,
            **request.pin_values(),
        }

    async def exchange(
        self,
        request: LrScRequest | None = None,
        *,
        reset: int | None = None,
        **fields,
    ) -> EdgeExchange:
        """Issue one request edge and return explicit exchange semantics.

        Rejects unknown/missing/out-of-domain request fields and invalid reset
        before issuing or advancing the clock. issued/accepted/response/settled
        in the returned EdgeExchange separate request launch, rising-edge
        sampling, absent response channel, and obligation reconciliation; none
        of them is a ready/valid handshake.
        """

        if not self._started or self._closed:
            raise RuntimeError(
                "environment is not active; enter the fixture or async context first"
            )
        if request is not None:
            if fields:
                raise TypeError("pass either LrScRequest or keyword fields, not both")
            if not isinstance(request, LrScRequest):
                raise TypeError(
                    f"request must be LrScRequest, got {type(request).__name__}"
                )
            transaction = request
        else:
            transaction = LrScRequest.from_mapping(fields)
        if reset is not None:
            self.reset_driver.set(reset)

        reset_level = self.reset_driver.level
        expected = self._expected_edge(transaction, reset_level)
        self._pending.append(expected)
        self._submitted += 1
        await self.request_driver.send(transaction)
        observation = await self.monitor.recv_edge()
        self._pending.popleft()
        self._observed += 1
        self._history.append(observation)
        self.checker.check_edge(expected, observation)
        self._sample_edge_coverage(observation, expected, reset_level, transaction)
        return EdgeExchange(
            request=transaction,
            reset=reset_level,
            observation=observation,
        )

    async def offer(
        self,
        request: LrScRequest | None = None,
        *,
        reset: int | None = None,
        **fields,
    ) -> InputEdgeObservation:
        """Drive one input edge and return its immutable input snapshot.

        This is the convenience wrapper around exchange(): request issue occurs
        before the rising edge, the returned snapshot is the rising-edge
        input-pin capture (not a handshake response or DPI call), and the
        offered edge obligation is settled when the snapshot matches.
        """

        exchange = await self.exchange(request, reset=reset, **fields)
        return exchange.observation

    async def finish(self) -> dict[str, object]:
        """Check edge obligations without generating extra cycles or responses."""

        if self._pending:
            raise EnvironmentObligationError(
                f"{len(self._pending)} offered edge obligation(s) remain: "
                f"{list(self._pending)}"
            )
        if self._submitted != self._observed:
            raise EnvironmentObligationError(
                f"submitted={self._submitted} does not match observed={self._observed}"
            )
        return {
            "submitted": self._submitted,
            "observed": self._observed,
            "checked": self.checker.checked,
            "dpi_observation_available": self.dpi_observation_available,
            "limit": (
                "input pin monitor chain only; DPI-call/output observation is "
                "unavailable in the current build"
            ),
        }
