"""DCacheEccCorrect testbench environment package.

The native DUT fixture is registered in the project root `conftest.py`.
This package exposes the validated port Bundle/ownership table, the single
input driver, the output SamplingMonitors, the direct Scoreboard checker, the
minimal independent input-history oracle and the typed transaction API.
"""

from __future__ import annotations

from collections.abc import Mapping

from toffee import Execution, XCommClockBackend

from coverage import DCacheEccCorrectCoverage, classify_mask
from .bundle import (
    DATA_BITS,
    INPUT,
    N_BANKS,
    N_WAYS,
    OUTPUT,
    OWNER_CLOCK,
    OWNER_MONITOR,
    OWNER_STIMULUS,
    PORT_SPECS,
    TAG_BITS,
    PortMappingError,
    PortOwnership,
    PortOwnershipError,
    PortSpec,
    actual_port_table,
    bind_dut_bundle,
    build_schema,
    declared_specs_map,
    schema_port_table,
    validate_dut_binding,
)
from .checker import DCacheEccChecker
from .driver import DCacheEccInputDriver
from .monitor import DCacheEccOutputMonitor, OutputSnapshot
from .oracle import DCacheEccReference
from .transactions import (
    ControlOutcome,
    ControlRequest,
    DataOutcome,
    DataRequest,
    ResetOutcome,
    ResetRequest,
    TagOutcome,
    TagRequest,
    TransactionValidationError,
)


class DCacheEccEnv:
    """Transaction-level environment around one real DCacheEccCorrect DUT."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.bundle = bind_dut_bundle(dut)
        self.ownership = PortOwnership()
        self.ownership.claim_defaults()
        self.ownership.validate_complete()
        self.driver = DCacheEccInputDriver(self.bundle, clock=dut.clock)
        self.monitor = DCacheEccOutputMonitor(self.bundle, clock=dut.clock)
        self.checker = DCacheEccChecker()
        self.reference = DCacheEccReference()
        self.coverage = DCacheEccCorrectCoverage()
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[
                self.monitor.tag_sampling,
                self.monitor.comb_sampling,
            ],
        )
        self._started = False
        self._reset_value = 0
        self._tag_enable_value = 0
        self._tag_inputs = (0,) * N_WAYS
        self._tag_masks = (0,) * N_WAYS
        self._data_inputs = (0,) * N_BANKS
        self._data_masks = (0,) * N_BANKS
        self._last_accepted_tags: tuple[int, ...] | None = None
        self._last_accepted_masks: tuple[int, ...] | None = None
        self._observed_tag_inputs: tuple[int, ...] | None = None
        self._observed_tag_masks: tuple[int, ...] | None = None
        self._observed_data_inputs: tuple[int, ...] | None = None
        self._observed_data_masks: tuple[int, ...] | None = None
        self._open_outcomes: dict[int, str] = {}
        self._coverage_context: dict[int, dict[str, list[dict]]] = {}
        self.stats = {
            "emitted": 0,
            "accepted": 0,
            "responded": 0,
            "completed": 0,
        }

    async def start(self) -> "DCacheEccEnv":
        if self._started:
            raise RuntimeError("DCacheEccEnv is already started")
        await self.execution.__aenter__()
        self._started = True
        return self

    async def close(self, exc_type=None, exc=None, traceback=None) -> None:
        if not self._started:
            return
        self._started = False
        await self.execution.__aexit__(exc_type, exc, traceback)

    async def __aenter__(self) -> "DCacheEccEnv":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close(exc_type, exc, traceback)

    def _clock_level(self) -> int:
        try:
            return int(bool(self.bundle["control"]["clock"].value))
        except Exception:
            return 0

    def clock_level(self) -> int:
        """Return the currently observed clock pin level (0 or 1)."""
        return self._clock_level()

    def _apply_reset_shadow(self, reset: int) -> None:
        self._reset_value = int(bool(reset))
        if self._reset_value:
            self.reference.clear_async_reset()
        else:
            self.reference.release_reset()

    async def reset(self, *, enable: int = 0):
        """Assert asynchronous reset, settle, release reset, settle."""

        await self.driver.control_cycle(reset=1, tag_enable=enable)
        self._reset_value = 1
        self._tag_enable_value = int(bool(enable))
        self.reference.clear_async_reset()
        asserted = await self.monitor.next_comb_snapshot()
        await self.driver.control_cycle(reset=0)
        self._reset_value = 0
        self.reference.release_reset()
        released = await self.monitor.next_comb_snapshot()
        return asserted, released

    async def tag_cycle(
        self,
        tags,
        masks,
        *,
        enable: int = 1,
        reset: int = 0,
    ) -> OutputSnapshot:
        """Drive one tag input set and sample the post-edge output snapshot."""

        await self.driver.tag_cycle(tags, masks, enable=enable, reset=reset)
        self._tag_inputs = tuple(int(value) for value in tags)
        self._tag_masks = tuple(int(value) for value in masks)
        self._tag_enable_value = int(bool(enable))
        self._reset_value = int(bool(reset))
        self.reference.on_tag_edge(
            tags=self._tag_inputs,
            masks=self._tag_masks,
            enable=self._tag_enable_value,
            reset=self._reset_value,
        )
        return await self.monitor.next_tag_snapshot()

    async def data_cycle(
        self,
        data,
        masks,
        *,
        reset=None,
        tag_enable=None,
        tags=None,
        tag_masks=None,
    ) -> OutputSnapshot:
        """Drive combinational data inputs and sample the same-tick snapshot."""

        await self.driver.data_cycle(
            data,
            masks,
            reset=reset,
            tag_enable=tag_enable,
            tags=tags,
            tag_masks=tag_masks,
        )
        self._data_inputs = tuple(int(value) for value in data)
        self._data_masks = tuple(int(value) for value in masks)
        if reset is not None:
            self._apply_reset_shadow(reset)
        if tag_enable is not None:
            self._tag_enable_value = int(bool(tag_enable))
        if tags is not None:
            self._tag_inputs = tuple(int(value) for value in tags)
        if tag_masks is not None:
            self._tag_masks = tuple(int(value) for value in tag_masks)
        return await self.monitor.next_comb_snapshot()

    async def control_cycle(
        self, *, reset=None, tag_enable=None, clock_level=None
    ) -> OutputSnapshot:
        """Drive reset/tag_enable/clock phase and return the comb-stable snapshot."""

        prev_clock = self._clock_level()
        await self.driver.control_cycle(
            reset=reset, tag_enable=tag_enable, clock_level=clock_level
        )
        if reset is not None:
            self._apply_reset_shadow(reset)
        if tag_enable is not None:
            self._tag_enable_value = int(bool(tag_enable))
        if clock_level == 1 and prev_clock == 0:
            await self.monitor.next_tag_snapshot()
            self.reference.on_tag_edge(
                tags=self._tag_inputs,
                masks=self._tag_masks,
                enable=self._tag_enable_value,
                reset=self._reset_value,
            )
        return await self.monitor.next_comb_snapshot()

    @staticmethod
    def _coerce_request(kind: str, request, cls):
        if isinstance(request, Mapping):
            return cls.from_mapping(request)
        if not isinstance(request, cls):
            raise TransactionValidationError(
                f"{kind}: expected {cls.__name__} or mapping, got {type(request).__name__}"
            )
        return request

    def _changed_way(self, tags, masks) -> int:
        if self._last_accepted_tags is None or self._last_accepted_masks is None:
            return -1
        diffs = [
            way
            for way in range(N_WAYS)
            if tags[way] != self._last_accepted_tags[way]
            or masks[way] != self._last_accepted_masks[way]
        ]
        return diffs[0] if len(diffs) == 1 else -1

    def _tag_context(
        self,
        *,
        tags,
        masks,
        enable: int,
        reset: int,
        prev_enable: int,
        prev_reset: int,
        captured_valid: bool,
        changed_way: int,
    ) -> dict:
        return {
            "tags": tuple(tags),
            "masks": tuple(masks),
            "tag_enable": int(bool(enable)),
            "reset": int(bool(reset)),
            "prev_enable": int(bool(prev_enable)),
            "reset_prev": int(bool(prev_reset)),
            "captured_valid": bool(captured_valid),
            "changed_way": int(changed_way),
        }

    def _data_context(
        self,
        *,
        data,
        masks,
        reset: int,
        tag_enable: int,
        clock_level: int,
        tag_input_changed: int,
        changed_bank: int,
    ) -> dict:
        return {
            "data": tuple(data),
            "masks": tuple(masks),
            "reset": int(bool(reset)),
            "tag_enable": int(bool(tag_enable)),
            "clock_level": int(bool(clock_level)),
            "tag_input_changed": int(bool(tag_input_changed)),
            "changed_bank": int(changed_bank),
        }

    async def submit(self, request):
        """Dispatch a typed transaction request (or mapping) through the API."""

        if isinstance(request, (TagRequest, Mapping)) and not isinstance(
            request, (DataRequest, ControlRequest, ResetRequest)
        ):
            if isinstance(request, Mapping):
                if "tags" in request or "enable" in request:
                    return await self.submit_tag(request)
                if "data" in request:
                    return await self.submit_data(request)
                if "tag_enable" in request and "reset" in request:
                    return await self.submit_control(request)
                if "tag_enable" in request:
                    return await self.submit_reset(request)
                raise TransactionValidationError(
                    "submit: mapping does not match TagRequest, DataRequest, "
                    "ControlRequest or ResetRequest fields"
                )
            return await self.submit_tag(request)
        if isinstance(request, DataRequest):
            return await self.submit_data(request)
        if isinstance(request, ControlRequest):
            return await self.submit_control(request)
        if isinstance(request, ResetRequest):
            return await self.submit_reset(request)
        raise TransactionValidationError(
            f"submit: unsupported request type {type(request).__name__}"
        )

    async def submit_tag(self, request) -> TagOutcome:
        """Emit one tag transaction and return its acceptance/response outcome."""

        req = self._coerce_request("tag", request, TagRequest)
        prev_enable = self._tag_enable_value
        prev_reset = self._reset_value
        self.stats["emitted"] += 1
        await self.driver.tag_cycle(
            req.tags, req.masks, enable=req.enable, reset=req.reset
        )
        self._tag_inputs = req.tags
        self._tag_masks = req.masks
        self._tag_enable_value = req.enable
        self._reset_value = req.reset
        expectation = self.reference.on_tag_edge(
            tags=req.tags,
            masks=req.masks,
            enable=req.enable,
            reset=req.reset,
        )
        response = await self.monitor.next_tag_snapshot()
        self.stats["responded"] += 1
        if expectation.accepted:
            self.stats["accepted"] += 1
        changed_way = self._changed_way(req.tags, req.masks) if expectation.accepted else -1
        if expectation.accepted:
            self._last_accepted_tags = req.tags
            self._last_accepted_masks = req.masks
        self._observed_tag_inputs = req.tags
        self._observed_tag_masks = req.masks
        mask_domains = tuple(
            classify_mask(mask, TAG_BITS)[0] for mask in req.masks
        )
        outcome = TagOutcome(
            request=req,
            emitted=True,
            accepted=expectation.accepted,
            acceptance=expectation.acceptance,
            response=response,
            expected_tags=expectation.corrected_tags,
            mask_domains=mask_domains,
            completed=True,
        )
        key = id(outcome)
        self._open_outcomes[key] = "tag"
        self._coverage_context[key] = {
            "tag": [
                self._tag_context(
                    tags=req.tags,
                    masks=req.masks,
                    enable=req.enable,
                    reset=req.reset,
                    prev_enable=prev_enable,
                    prev_reset=prev_reset,
                    captured_valid=self.reference.captured_valid,
                    changed_way=changed_way,
                )
            ],
            "data": [],
        }
        return outcome

    async def submit_data(self, request) -> DataOutcome:
        """Emit one combinational data transaction and return its response."""

        req = self._coerce_request("data", request, DataRequest)
        prev_reset = self._reset_value
        prev_enable = self._tag_enable_value
        prev_observed_tags = self._observed_tag_inputs
        prev_observed_tag_masks = self._observed_tag_masks
        prev_observed_data = self._observed_data_inputs
        prev_observed_data_masks = self._observed_data_masks
        self.stats["emitted"] += 1
        await self.driver.data_cycle(
            req.data,
            req.masks,
            reset=req.reset,
            tag_enable=req.tag_enable,
            tags=req.tags,
            tag_masks=req.tag_masks,
        )
        self._data_inputs = req.data
        self._data_masks = req.masks
        if req.reset is not None:
            self._apply_reset_shadow(req.reset)
        if req.tag_enable is not None:
            self._tag_enable_value = req.tag_enable
        if req.tags is not None:
            self._tag_inputs = req.tags
        if req.tag_masks is not None:
            self._tag_masks = req.tag_masks
        response = await self.monitor.next_comb_snapshot()
        self.stats["responded"] += 1
        expected_data = self.reference.expected_data(
            self._data_inputs, self._data_masks
        )
        baseline_tags = prev_observed_tags or (0,) * N_WAYS
        baseline_tag_masks = prev_observed_tag_masks or (0,) * N_WAYS
        tag_input_changed = int(
            self._tag_inputs != baseline_tags
            or self._tag_masks != baseline_tag_masks
        )
        changed_bank = -1
        if prev_observed_data is not None and prev_observed_data_masks is not None:
            diffs = [
                bank
                for bank in range(N_BANKS)
                if self._data_inputs[bank] != prev_observed_data[bank]
                or self._data_masks[bank] != prev_observed_data_masks[bank]
            ]
            if len(diffs) == 1:
                changed_bank = diffs[0]
        self._observed_tag_inputs = self._tag_inputs
        self._observed_tag_masks = self._tag_masks
        self._observed_data_inputs = self._data_inputs
        self._observed_data_masks = self._data_masks
        mask_domains = tuple(
            classify_mask(mask, DATA_BITS)[0] for mask in req.masks
        )
        outcome = DataOutcome(
            request=req,
            emitted=True,
            accepted=None,
            acceptance="combinational_settled",
            response=response,
            expected_data=expected_data,
            mask_domains=mask_domains,
            completed=True,
        )
        key = id(outcome)
        self._open_outcomes[key] = "data"
        tag_contexts = []
        if req.reset is not None:
            tag_contexts.append(
                self._tag_context(
                    tags=self._tag_inputs,
                    masks=self._tag_masks,
                    enable=self._tag_enable_value,
                    reset=req.reset,
                    prev_enable=prev_enable,
                    prev_reset=prev_reset,
                    captured_valid=self.reference.captured_valid,
                    changed_way=-1,
                )
            )
        self._coverage_context[key] = {
            "tag": tag_contexts,
            "data": [
                self._data_context(
                    data=self._data_inputs,
                    masks=self._data_masks,
                    reset=self._reset_value,
                    tag_enable=self._tag_enable_value,
                    clock_level=self._clock_level(),
                    tag_input_changed=tag_input_changed,
                    changed_bank=changed_bank,
                )
            ],
        }
        return outcome

    async def submit_control(self, request) -> ControlOutcome:
        """Emit one asynchronous control transaction and return its response."""

        req = self._coerce_request("control", request, ControlRequest)
        prev_reset = self._reset_value
        prev_enable = self._tag_enable_value
        prev_clock = self._clock_level()
        self.stats["emitted"] += 1
        await self.driver.control_cycle(
            reset=req.reset, tag_enable=req.tag_enable, clock_level=req.clock_level
        )
        if req.reset is not None:
            self._apply_reset_shadow(req.reset)
        if req.tag_enable is not None:
            self._tag_enable_value = req.tag_enable
        if req.clock_level == 1 and prev_clock == 0:
            await self.monitor.next_tag_snapshot()
            self.reference.on_tag_edge(
                tags=self._tag_inputs,
                masks=self._tag_masks,
                enable=self._tag_enable_value,
                reset=self._reset_value,
            )
        response = await self.monitor.next_comb_snapshot()
        self.stats["responded"] += 1
        if req.reset == 1:
            acceptance = "async_reset_asserted"
        elif req.reset == 0:
            acceptance = "async_reset_released"
        else:
            acceptance = "control_settled"
        expected_tags = self.reference.expected_tags()
        expected_data = self.reference.expected_data(
            self._data_inputs, self._data_masks
        )
        outcome = ControlOutcome(
            request=req,
            emitted=True,
            accepted=None,
            acceptance=acceptance,
            response=response,
            expected_tags=expected_tags,
            expected_data=expected_data,
            completed=True,
        )
        key = id(outcome)
        self._open_outcomes[key] = "control"
        tag_contexts = []
        if req.reset is not None:
            tag_contexts.append(
                self._tag_context(
                    tags=self._tag_inputs,
                    masks=self._tag_masks,
                    enable=self._tag_enable_value,
                    reset=req.reset,
                    prev_enable=prev_enable,
                    prev_reset=prev_reset,
                    captured_valid=self.reference.captured_valid,
                    changed_way=-1,
                )
            )
        self._coverage_context[key] = {
            "tag": tag_contexts,
            "data": [
                self._data_context(
                    data=self._data_inputs,
                    masks=self._data_masks,
                    reset=self._reset_value,
                    tag_enable=self._tag_enable_value,
                    clock_level=self._clock_level(),
                    tag_input_changed=0,
                    changed_bank=-1,
                )
            ],
        }
        return outcome

    async def submit_reset(self, request) -> ResetOutcome:
        """Assert async reset with the requested enable level, then release idle."""

        req = self._coerce_request("reset", request, ResetRequest)
        prev_enable = self._tag_enable_value
        prev_reset = self._reset_value
        self.stats["emitted"] += 1
        await self.driver.control_cycle(reset=1, tag_enable=req.tag_enable)
        self._reset_value = 1
        self._tag_enable_value = req.tag_enable
        self.reference.clear_async_reset()
        asserted = await self.monitor.next_comb_snapshot()
        self.stats["responded"] += 1
        expected_data = self.reference.expected_data(
            self._data_inputs, self._data_masks
        )
        await self.driver.control_cycle(reset=0, tag_enable=0)
        self._reset_value = 0
        self._tag_enable_value = 0
        self.reference.release_reset()
        released = await self.monitor.next_comb_snapshot()
        self.stats["responded"] += 1
        outcome = ResetOutcome(
            request=req,
            emitted=True,
            accepted=True,
            acceptance="async_reset_asserted_then_released_idle",
            asserted_response=asserted,
            released_response=released,
            expected_tags_asserted=self.reference.expected_tags(),
            expected_tags_released=self.reference.expected_tags(),
            expected_data=expected_data,
            completed=True,
        )
        key = id(outcome)
        self._open_outcomes[key] = "reset"
        self._coverage_context[key] = {
            "tag": [
                self._tag_context(
                    tags=self._tag_inputs,
                    masks=self._tag_masks,
                    enable=req.tag_enable,
                    reset=1,
                    prev_enable=prev_enable,
                    prev_reset=prev_reset,
                    captured_valid=False,
                    changed_way=-1,
                ),
                self._tag_context(
                    tags=self._tag_inputs,
                    masks=self._tag_masks,
                    enable=0,
                    reset=0,
                    prev_enable=req.tag_enable,
                    prev_reset=1,
                    captured_valid=False,
                    changed_way=-1,
                ),
            ],
            "data": [
                self._data_context(
                    data=self._data_inputs,
                    masks=self._data_masks,
                    reset=1,
                    tag_enable=req.tag_enable,
                    clock_level=self._clock_level(),
                    tag_input_changed=0,
                    changed_bank=-1,
                ),
                self._data_context(
                    data=self._data_inputs,
                    masks=self._data_masks,
                    reset=0,
                    tag_enable=0,
                    clock_level=self._clock_level(),
                    tag_input_changed=0,
                    changed_bank=-1,
                ),
            ],
        }
        return outcome

    def _sample_tag_context(self, context: dict) -> None:
        for way in range(N_WAYS):
            changed = context["changed_way"] if context["changed_way"] == way else -1
            self.coverage.sample_tag_way(
                way=way,
                reset=context["reset"],
                tag_enable=context["tag_enable"],
                captured_valid=context["captured_valid"],
                prev_enable=context["prev_enable"],
                reset_prev=context["reset_prev"],
                tag_value=context["tags"][way],
                mask_value=context["masks"][way],
                changed_way=changed,
            )

    def _sample_data_context(self, context: dict) -> None:
        for bank in range(N_BANKS):
            changed = context["changed_bank"] if context["changed_bank"] == bank else -1
            self.coverage.sample_data_bank(
                bank=bank,
                reset=context["reset"],
                tag_enable=context["tag_enable"],
                clock_level=context["clock_level"],
                tag_input_changed=context["tag_input_changed"],
                data_value=context["data"][bank],
                mask_value=context["masks"][bank],
                changed_bank=changed,
            )

    def check_outcome(self, outcome):
        """Compare a submitted outcome against its independent expected values."""

        key = id(outcome)
        if key not in self._open_outcomes:
            raise AssertionError(
                "outcome is not an open transaction submitted by this environment"
            )
        if isinstance(outcome, TagOutcome):
            self.checker.check_tags(
                outcome.expected_tags, outcome.response.corrected_tags
            )
        elif isinstance(outcome, DataOutcome):
            self.checker.check_data(
                outcome.expected_data, outcome.response.corrected_data
            )
        elif isinstance(outcome, ControlOutcome):
            self.checker.check_tags(
                outcome.expected_tags, outcome.response.corrected_tags
            )
            self.checker.check_data(
                outcome.expected_data, outcome.response.corrected_data
            )
        elif isinstance(outcome, ResetOutcome):
            self.checker.check_tags(
                outcome.expected_tags_asserted,
                outcome.asserted_response.corrected_tags,
            )
            self.checker.check_data(
                outcome.expected_data,
                outcome.asserted_response.corrected_data,
            )
            self.checker.check_tags(
                outcome.expected_tags_released,
                outcome.released_response.corrected_tags,
            )
            self.checker.check_data(
                outcome.expected_data,
                outcome.released_response.corrected_data,
            )
        else:
            raise TransactionValidationError(
                f"check_outcome: unsupported outcome type {type(outcome).__name__}"
            )
        context = self._coverage_context.pop(key, {"tag": [], "data": []})
        for tag_context in context.get("tag", []):
            self._sample_tag_context(tag_context)
        for data_context in context.get("data", []):
            self._sample_data_context(data_context)
        self._open_outcomes.pop(key)
        self.stats["completed"] += 1
        return outcome

    def finish(self) -> None:
        """Check that no snapshot or submitted transaction is left open."""

        pending = self.monitor.pending()
        if any(pending.values()):
            raise AssertionError(f"unconsumed monitor snapshots remain: {pending}")
        if self._open_outcomes:
            kinds = sorted(self._open_outcomes.values())
            raise AssertionError(
                f"unchecked transaction outcomes remain: {len(kinds)} "
                f"({', '.join(kinds)})"
            )


__all__ = [
    "DATA_BITS",
    "INPUT",
    "N_BANKS",
    "N_WAYS",
    "OUTPUT",
    "OWNER_CLOCK",
    "OWNER_MONITOR",
    "OWNER_STIMULUS",
    "PORT_SPECS",
    "TAG_BITS",
    "ControlOutcome",
    "ControlRequest",
    "DCacheEccChecker",
    "DCacheEccEnv",
    "DCacheEccInputDriver",
    "DCacheEccOutputMonitor",
    "DCacheEccReference",
    "DataOutcome",
    "DataRequest",
    "OutputSnapshot",
    "PortMappingError",
    "PortOwnership",
    "PortOwnershipError",
    "PortSpec",
    "ResetOutcome",
    "ResetRequest",
    "TagOutcome",
    "TagRequest",
    "TransactionValidationError",
    "actual_port_table",
    "bind_dut_bundle",
    "build_schema",
    "declared_specs_map",
    "schema_port_table",
    "validate_dut_binding",
]
