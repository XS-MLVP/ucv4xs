"""Transaction environment for the slice2 DUT."""

from __future__ import annotations

from dataclasses import dataclass

from toffee import (
    Bundle,
    ReadyValid,
    ReadyValidMonitor,
    Role,
    Scoreboard,
)

from suites.cache.l2.testbenches.slice2.transactions import (
    ARequest,
    BoreRequest,
    BoreResponse,
    DResponse,
    ResetPulse,
    compare_bore_response,
    compare_d_response,
    expect_bore_response,
    expect_d_response,
)

from .bundle import Slice2Bundles
from .driver import (
    ARequestDriver,
    BoreRequestDriver,
    ResetDriver,
    ready_level_driver,
)


@dataclass(frozen=True)
class EnvironmentStatus:
    """Final scoreboard statuses for one completed environment run."""

    a_to_d: object
    bore: object


def _bits_from_pins(bindings: Slice2Bundles, mapping: dict[str, str]) -> Bundle:
    return Bundle(**{field: bindings.pin(port) for field, port in mapping.items()})


class Slice2Env:
    """Own drivers, monitors, and scoreboards for one native DUT instance."""

    def __init__(
        self,
        dut: object,
        backend: object,
        *,
        coverage: object | None = None,
        ut_check: object | None = None,
    ) -> None:
        self._dut = dut
        self._backend = backend
        self._coverage = coverage
        self._ut_check = ut_check
        self._bindings = Slice2Bundles(dut)
        self.clock = self._bindings.pin("clock")

        self._a_bits = _bits_from_pins(
            self._bindings,
            {
                "opcode": "io_in_a_bits_opcode",
                "param": "io_in_a_bits_param",
                "size": "io_in_a_bits_size",
                "source": "io_in_a_bits_source",
                "address": "io_in_a_bits_address",
                "user_reqSource": "io_in_a_bits_user_reqSource",
                "user_alias": "io_in_a_bits_user_alias",
                "user_vaddr": "io_in_a_bits_user_vaddr",
                "user_needHint": "io_in_a_bits_user_needHint",
                "echo_isKeyword": "io_in_a_bits_echo_isKeyword",
                "corrupt": "io_in_a_bits_corrupt",
            },
        )
        self._d_bits = _bits_from_pins(
            self._bindings,
            {
                "opcode": "io_in_d_bits_opcode",
                "param": "io_in_d_bits_param",
                "source": "io_in_d_bits_source",
                "sink": "io_in_d_bits_sink",
                "denied": "io_in_d_bits_denied",
                "echo_isKeyword": "io_in_d_bits_echo_isKeyword",
                "data": "io_in_d_bits_data",
                "corrupt": "io_in_d_bits_corrupt",
            },
        )
        self._bore_bits = _bits_from_pins(
            self._bindings,
            {
                "array": "boreChildrenBd_bore_array",
                "all": "boreChildrenBd_bore_all",
                "writeen": "boreChildrenBd_bore_writeen",
                "be": "boreChildrenBd_bore_be",
                "addr": "boreChildrenBd_bore_addr",
                "indata": "boreChildrenBd_bore_indata",
                "readen": "boreChildrenBd_bore_readen",
                "addr_rd": "boreChildrenBd_bore_addr_rd",
            },
        )
        self._bore_response_bits = _bits_from_pins(
            self._bindings,
            {"outdata": "boreChildrenBd_bore_outdata"},
        )
        self._bore_ack_width = (
            self._bindings.channel("bore").outputs.sample()["ack"].width
        )

        self._reset_driver = ResetDriver(
            self.clock,
            self._bindings.pin("reset"),
        )
        self._a_driver = ARequestDriver(
            self.clock,
            self._bindings.pin("io_in_a_valid"),
            self._bindings.pin("io_in_a_ready"),
            self._a_bits,
        )
        self._bore_driver = BoreRequestDriver(
            self.clock,
            self._bindings.pin("boreChildrenBd_bore_req"),
            self._bindings.pin("boreChildrenBd_bore_ack"),
            self._bore_bits,
        )
        self._level_drivers = tuple(
            ready_level_driver(self.clock, self._bindings.pin(port), name)
            for name, port in (
                ("in_b", "io_in_b_ready"),
                ("in_d", "io_in_d_ready"),
                ("l1_hint", "io_l1Hint_ready"),
                ("prefetch_resp", "io_prefetch_resp_ready"),
                ("out_tx_req", "io_out_tx_req_ready"),
                ("out_tx_rsp", "io_out_tx_rsp_ready"),
                ("out_tx_dat", "io_out_tx_dat_ready"),
            )
        )

        self._d_interface = ReadyValid(
            clock=self.clock,
            valid=self._bindings.pin("io_in_d_valid"),
            ready=self._bindings.pin("io_in_d_ready"),
            bits=self._d_bits,
            role=Role.MONITOR,
            name="slice2-d-response",
        )
        self._d_monitor = ReadyValidMonitor(
            self._d_interface,
            decoder=DResponse.from_snapshot,
            capacity=64,
        )
        self._bore_interface = ReadyValid(
            clock=self.clock,
            valid=self._bindings.pin("boreChildrenBd_bore_req"),
            ready=self._bindings.pin("boreChildrenBd_bore_ack"),
            bits=self._bore_response_bits,
            role=Role.MONITOR,
            name="slice2-bore-response",
        )
        self._bore_monitor = ReadyValidMonitor(
            self._bore_interface,
            decoder=lambda snapshot: BoreResponse.from_snapshot(
                snapshot,
                ack_width=self._bore_ack_width,
            ),
            capacity=64,
        )

        self._execution = None
        self._a_scoreboard: Scoreboard | None = None
        self._bore_scoreboard: Scoreboard | None = None

    @property
    def drivers(self) -> tuple[object, ...]:
        """Drivers registered once with the shared Execution."""
        return (
            self._reset_driver,
            self._a_driver,
            self._bore_driver,
            *self._level_drivers,
        )

    @property
    def monitors(self) -> tuple[object, ...]:
        """Response monitors owned by their Scoreboards, not by Execution."""
        return ()

    def bind(self, execution: object) -> None:
        """Attach both response scoreboards to the active Execution."""
        if self._execution is not None:
            raise RuntimeError("slice2 environment is already bound")
        self._execution = execution
        self._a_scoreboard = Scoreboard(
            "slice2.a_to_d",
            compare=compare_d_response,
            expected=expect_d_response,
            max_differences=4,
        ).bind(
            execution,
            driver=self._a_driver,
            monitor=self._d_monitor,
            clock=self.clock,
            response_timeout_cycles=64,
        )
        self._bore_scoreboard = Scoreboard(
            "slice2.bore",
            compare=compare_bore_response,
            expected=expect_bore_response,
            max_differences=4,
        ).bind(
            execution,
            driver=self._bore_driver,
            monitor=self._bore_monitor,
            clock=self.clock,
            response_timeout_cycles=8,
        )

    def _require_bound(self) -> None:
        if self._a_scoreboard is None or self._bore_scoreboard is None:
            raise RuntimeError("slice2 environment is not bound to an Execution")

    def snapshot_control(self) -> dict[str, dict[str, int]]:
        """Capture immutable channel snapshots for environment self-checks."""
        bore = self._bindings.channel("bore")
        clock_reset = self._bindings.channel("clock_reset")
        reset_snapshot = clock_reset.inputs.sample()
        bore_input_snapshot = bore.inputs.sample()
        bore_output_snapshot = bore.outputs.sample()
        return {
            "clock_reset": {
                "clock": reset_snapshot["clock"].as_int(),
                "reset": reset_snapshot["reset"].as_int(),
            },
            "bore_inputs": {
                name: bore_input_snapshot[name].as_int()
                for name in (
                    "array",
                    "all",
                    "req",
                    "writeen",
                    "be",
                    "addr",
                    "indata",
                    "readen",
                    "addr_rd",
                )
            },
            "bore_outputs": {
                name: bore_output_snapshot[name].as_int()
                for name in ("ack", "outdata")
            },
        }

    async def reset(self, cycles: int = 2):
        """Apply an active-high reset pulse through the owning driver."""
        self._require_bound()
        return await self._reset_driver.send(ResetPulse(cycles=cycles))

    def submit_a(self, request: ARequest):
        """Offer an A request and return its pending/accepted transfer handle.

        Returning from ``submit_a`` is not evidence that the DUT accepted the
        request.  Acceptance occurs later when the driver advances the handle
        to PROCESSING and the scoreboard consumes its input history.
        """
        self._require_bound()
        if not isinstance(request, ARequest):
            raise TypeError(f"expected ARequest, got {type(request).__name__}")
        return self._a_scoreboard.submit(request)

    async def send_a(self, request: ARequest) -> DResponse:
        """Wait for acceptance and the first compared D response.

        A return value means the request was accepted and its response was
        sampled and compared.  It does not close the environment or prove
        that no extra response will arrive; call :meth:`finish` for that.
        """
        return await self.submit_a(request)

    def submit_bore(self, request: BoreRequest):
        """Offer a bore request and return its pending/accepted transfer handle.

        Submission alone does not claim acceptance.  The ack monitor and
        scoreboard complete the obligation only when the real handshake fires.
        """
        self._require_bound()
        if not isinstance(request, BoreRequest):
            raise TypeError(f"expected BoreRequest, got {type(request).__name__}")
        return self._bore_scoreboard.submit(request)

    async def send_bore(self, request: BoreRequest) -> BoreResponse:
        """Wait for acceptance and the first compared bore acknowledgement."""
        return await self.submit_bore(request)

    async def finish(
        self,
        *,
        timeout_cycles: int = 80,
        observe_cycles: int = 2,
    ) -> EnvironmentStatus:
        """Settle all obligations, reject extras/timeouts, and report counts.

        ``finish`` never repairs, fabricates, resets, or drains missing
        responses.  It is called only after the scenario finishes issuing its
        intended requests.
        """
        self._require_bound()
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        a_status = await self._a_scoreboard.finish(
            timeout_cycles=timeout_cycles,
            observe_cycles=observe_cycles,
        )
        bore_status = await self._bore_scoreboard.finish(
            timeout_cycles=timeout_cycles,
            observe_cycles=observe_cycles,
        )
        return EnvironmentStatus(a_to_d=a_status, bore=bore_status)
