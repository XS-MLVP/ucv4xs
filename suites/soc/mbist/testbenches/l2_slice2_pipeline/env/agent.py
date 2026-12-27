"""Plan and consume L2Slice_2 observations through one execution."""

from asyncio import timeout
from contextlib import asynccontextmanager

from suites.soc.mbist.testbenches.l2_slice2_pipeline.checker import WindowChecker, WindowPlan
from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import (
    CompletionReceipt,
    IDLE_INPUTS,
    Inputs,
    Outputs,
    RequestIssue,
    ResponseLevel,
    TransactionContractError,
    WindowObservation,
)
from .bundle import PORTS, PortBindingError, decode_window, input_levels, output_levels, owned_fields

_DRIVER_OWNERS = frozenset({"parent", "child0", "child1", "reset"})


class L2SliceAgent:
    """Coordinate level drives and explicit windows for the leaf MBIST interface."""

    def __init__(self, drivers, monitor, observations, scoreboard, coverage):
        if drivers.keys() != _DRIVER_OWNERS:
            raise PortBindingError(
                f"L2Slice_2 agent needs exactly drivers {sorted(_DRIVER_OWNERS)}"
            )
        self._observations = observations
        self._drivers = drivers
        self._monitor = monitor
        self._checker = WindowChecker(scoreboard, coverage)
        self._inputs = IDLE_INPUTS
        self._reset = 0
        self._busy = False

    @property
    def failed(self) -> bool:
        return self._checker.failed

    def _plan(self, phase, inputs: Inputs, reset: int, expected: Outputs) -> WindowPlan:
        """Validate a complete typed request before it can be planned or driven."""
        if not isinstance(inputs, Inputs) or not isinstance(expected, Outputs):
            raise TypeError("Each window needs typed Inputs and expected Outputs")

        planned_inputs = input_levels(inputs, reset)
        planned_outputs = output_levels(expected)
        input_names = {
            name
            for name, port in PORTS.items()
            if port.owner in {"reset", "parent", "child0", "child1"}
        }
        output_names = {name for name, port in PORTS.items() if port.owner is None}
        if planned_inputs.keys() != input_names:
            raise TransactionContractError(
                "A window request must specify every driven input exactly once"
            )
        if planned_outputs.keys() != output_names:
            raise TransactionContractError(
                "A window expectation must specify every leaf output exactly once"
            )

        for name, value in planned_inputs.items():
            width = PORTS[name].width
            if type(value) is not int or not 0 <= value < 1 << width:
                raise TransactionContractError(f"{name}={value!r} does not fit {width} bits")
        for name, value in planned_outputs.items():
            width = PORTS[name].width
            if value is None and name == "mbist_outdata":
                continue
            if type(value) is not int or not 0 <= value < 1 << width:
                raise TransactionContractError(f"{name}={value!r} does not fit {width} bits")

        for owner in ("parent", "child0", "child1", "reset"):
            if not set(owned_fields(owner)).issubset(planned_inputs):
                raise TransactionContractError(
                    f"Window request is missing the {owner} drive group"
                )
        return WindowPlan(phase, planned_inputs, planned_outputs)

    def _drive_inputs(self, inputs, levels):
        for owner in ("child0", "child1"):
            self._drivers[owner].drive({name: levels[name] for name in owned_fields(owner)})
        self._inputs = inputs
        return self._drivers["parent"].send({name: levels[name] for name in owned_fields("parent")})

    @asynccontextmanager
    async def _operation(self, *windows):
        if self._busy:
            raise RuntimeError("Only one L2Slice_2 observation operation can run at a time")
        self._checker.plan(*windows)
        self._busy = True
        try:
            # Guard an unusable trigger/backend. Phase checks additionally
            # require POST at the first eligible native half-tick.
            async with timeout(10):
                yield
        except BaseException:
            self._checker.failed = True
            raise
        finally:
            self._busy = False

    def _consume(self, frame) -> WindowObservation:
        self._checker.consume(frame)
        return decode_window(frame)

    async def issue_request(
        self,
        inputs: Inputs,
        *,
        before: Outputs,
        after: Outputs,
    ) -> RequestIssue:
        """Emit one complete typed request level and compare its sampled edge.

        This is the stable lifecycle entry point.  It proves emission and
        observation of a complete request level, not target acceptance,
        response validity, or product transaction completion.
        """
        pre, post = await self.cycle(inputs, before=before, after=after)
        return RequestIssue(pre, post)

    async def cycle(
        self,
        inputs: Inputs,
        *,
        before: Outputs,
        after: Outputs,
    ) -> tuple[WindowObservation, WindowObservation]:
        """Drive one request, then return its actual PRE and POST leaf observations.

        Completion means both planned windows were captured and compared. It does
        not report target acceptance, ACK identity, parent consumption, or product
        transaction completion.
        """
        pre = self._plan("PRE", inputs, self._reset, before)
        post = self._plan("POST", inputs, self._reset, after)
        async with self._operation(pre, post):
            settled = await self._drive_inputs(inputs, pre.inputs)
            before_frame = self._consume(self._monitor.capture_low(settled, "PRE"))
            post_transfer = await self._observations.recv("post")
            after_frame = self._consume(post_transfer.value)
            await self._monitor.falling()
            return before_frame, after_frame

    async def inter_edge(self, inputs: Inputs, *, expected: Outputs) -> WindowObservation:
        """Drive a new request level and return its actual stable MID observation.

        The call settles one observation window. It does not imply a sampled
        request, target acceptance, or response completion.
        """
        mid = self._plan("MID", inputs, self._reset, expected)
        async with self._operation(mid):
            settled = await self._drive_inputs(inputs, mid.inputs)
            return self._consume(self._monitor.capture_low(settled, "MID"))

    async def observe_response_level(
        self, inputs: Inputs, *, expected: Outputs
    ) -> ResponseLevel:
        """Drive one typed level and expose only its settled ACK/word level.

        The returned object deliberately has no valid or identity field value:
        those facts are not observable on L2Slice_2 (OPEN-ACK-01/OPEN-DATA-01).
        """
        observation = await self.inter_edge(inputs, expected=expected)
        return ResponseLevel.from_observation(observation)

    async def set_reset(self, asserted: bool, *, expected: Outputs) -> WindowObservation:
        """Drive one reset transition and return its actual stable observation.

        The call settles one reset observation window. Product cancellation,
        preservation, and recovery outcomes remain outside this API contract.
        """
        if type(asserted) is not bool or asserted == self._reset:
            raise TransactionContractError("set_reset requires one actual transition")
        phase = "ASSERT" if asserted else "RELEASE"
        plan = self._plan(phase, self._inputs, int(asserted), expected)
        async with self._operation(plan):
            settled = await self._drivers["reset"].send({"reset": int(asserted)})
            self._reset = int(asserted)
            return self._consume(self._monitor.capture_low(settled, phase))

    def finish(self) -> CompletionReceipt:
        """Verify and settle the planned observation ledger.

        The receipt covers compared simulator windows only. Product transaction
        acceptance, response identity, and terminal state remain outside the
        observable contract and are not synthesized here.
        """
        if self._busy:
            raise AssertionError("An L2Slice_2 observation operation is still active")
        checked_windows = self._checker.finish()
        return CompletionReceipt(checked_windows)
