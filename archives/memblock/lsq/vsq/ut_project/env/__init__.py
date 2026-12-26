"""VirtualStoreQueue Toffee UT environment.

Port bundle contract (stage 8.2):
- Every exported port of the real DUTVirtualStoreQueue is mapped explicitly to a
  logical channel with its actual name, direction and width. Nothing is silently
  zero-filled or dropped.
- Ownership is unique: the dispatch producer owns io_enq_req_0..7_*, the ROB
  producer owns io_redirect_* and io_fromRob_robHeadPtr_*, the PSQ consumer owns
  io_fromPhysicalQueue_deqPtr_*, the env reset controller owns reset, the
  Execution clock backend owns clock, and the output monitor observes the 19
  public outputs. Missing, extra, width-mismatched, direction-mismatched or
  doubly-claimed ports raise BundleContractError / OwnershipError.
- Design source: ut_project/docs/spec/design/VirtualStoreQueue.md sections 2.1
  and 2.2 (85 inputs + 19 outputs). Basis remains inferred (derive mode); the
  port list is verified against the generated native package at runtime.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Iterator, Mapping

from toffee import (
    Bundle,
    ClockCycles,
    CombStable,
    Execution,
    Field,
    RisingEdge,
    SamplingMonitor,
    SignalDriver,
    SyncSingleCycleDriver,
    XCommClockBackend,
)


class BundleContractError(ValueError):
    """Raised when the DUT port contract and the Bundle binding disagree."""


class MissingPortError(BundleContractError):
    """Raised when a required DUT port is absent from the generated package."""


class WidthMismatchError(BundleContractError):
    """Raised when a DUT port width differs from the declared contract."""


class DirectionError(BundleContractError):
    """Raised when a DUT port direction differs from the declared contract."""


class OwnershipError(BundleContractError):
    """Raised when a signal is claimed twice or left unclaimed."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One physical DUT port with logical location, direction, width and owner."""

    name: str
    direction: str  # "input" or "output"
    width: int
    owner: str
    channel: str
    logical_path: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DUTBundles:
    """Explicit live Bundles over the real DUT ports plus their ownership proof."""

    control: Bundle
    dispatch: Bundle
    rob_head: Bundle
    redirect: Bundle
    deq_ptr: Bundle
    outputs: Bundle
    ownership: "PortOwnership"
    inventory: Mapping[str, tuple[str, int]]


# ---------------------------------------------------------------------------
# Explicit channel schemas. Field names are logical; sources are real ports.
# ---------------------------------------------------------------------------

CONTROL_SCHEMA = {
    "clock": Field("clock", 1),
    "reset": Field("reset", 1),
}


def _dispatch_lane_schema(lane: int) -> dict[str, Any]:
    prefix = f"io_enq_req_{lane}_"
    return {
        "valid": Field(prefix + "valid", 1),
        "needAlloc": Field(prefix + "bits_needAlloc", 1),
        "robIdx": {
            "flag": Field(prefix + "bits_uop_robIdx_flag", 1),
            "value": Field(prefix + "bits_uop_robIdx_value", 8),
            "isFormer": Field(prefix + "bits_uop_robIdx_isFormer", 1),
        },
        "numLsElem": Field(prefix + "bits_uop_numLsElem", 5),
        "reqEndPtr": {
            "first_flag": Field(prefix + "bits_reqEndPtr_sqIdx_first_flag", 1),
            "second_flag": Field(prefix + "bits_reqEndPtr_sqIdx_second_flag", 1),
            "value": Field(prefix + "bits_reqEndPtr_sqIdx_value", 6),
        },
    }


DISPATCH_SCHEMA = {
    f"lane_{lane}": _dispatch_lane_schema(lane) for lane in range(8)
}

ROB_HEAD_SCHEMA = {
    "flag": Field("io_fromRob_robHeadPtr_flag", 1),
    "value": Field("io_fromRob_robHeadPtr_value", 8),
    "isFormer": Field("io_fromRob_robHeadPtr_isFormer", 1),
}

REDIRECT_SCHEMA = {
    "valid": Field("io_redirect_valid", 1),
    "level": Field("io_redirect_bits_level", 1),
    "robIdx": {
        "flag": Field("io_redirect_bits_robIdx_flag", 1),
        "value": Field("io_redirect_bits_robIdx_value", 8),
        "isFormer": Field("io_redirect_bits_robIdx_isFormer", 1),
    },
}

DEQ_PTR_SCHEMA = {
    "first_flag": Field("io_fromPhysicalQueue_deqPtr_first_flag", 1),
    "second_flag": Field("io_fromPhysicalQueue_deqPtr_second_flag", 1),
    "value": Field("io_fromPhysicalQueue_deqPtr_value", 6),
}

OUTPUT_SCHEMA = {
    "redirectPtr": {
        "valid": Field("io_toPhysicalQueue_redirectPtr_valid", 1),
        "bits": {
            "first_flag": Field("io_toPhysicalQueue_redirectPtr_bits_first_flag", 1),
            "second_flag": Field("io_toPhysicalQueue_redirectPtr_bits_second_flag", 1),
            "value": Field("io_toPhysicalQueue_redirectPtr_bits_value", 6),
        },
    },
    "preCommitPtr": {
        "valid": Field("io_toPhysicalQueue_preCommitPtr_valid", 1),
        "bits": {
            "first_flag": Field("io_toPhysicalQueue_preCommitPtr_bits_first_flag", 1),
            "second_flag": Field("io_toPhysicalQueue_preCommitPtr_bits_second_flag", 1),
            "value": Field("io_toPhysicalQueue_preCommitPtr_bits_value", 6),
        },
    },
    "retiredPtr": {
        "first_flag": Field("io_toPhysicalQueue_retiredPtr_first_flag", 1),
        "second_flag": Field("io_toPhysicalQueue_retiredPtr_second_flag", 1),
        "value": Field("io_toPhysicalQueue_retiredPtr_value", 6),
    },
    "physicalQueueEnqPtr": {
        "first_flag": Field("io_toPhysicalQueue_physicalQueueEnqPtr_first_flag", 1),
        "second_flag": Field("io_toPhysicalQueue_physicalQueueEnqPtr_second_flag", 1),
        "value": Field("io_toPhysicalQueue_physicalQueueEnqPtr_value", 6),
    },
    "headRobIdx": {
        "flag": Field("io_toPhysicalQueue_headRobIdx_flag", 1),
        "value": Field("io_toPhysicalQueue_headRobIdx_value", 8),
        "isFormer": Field("io_toPhysicalQueue_headRobIdx_isFormer", 1),
    },
    "sqRecoverStall": Field("io_sqRecoverStall", 1),
    "empty": Field("io_empty", 1),
}

CHANNEL_SCHEMAS: Mapping[str, Mapping[str, Any]] = MappingProxyType(
    {
        "control": CONTROL_SCHEMA,
        "dispatch": DISPATCH_SCHEMA,
        "rob_head": ROB_HEAD_SCHEMA,
        "redirect": REDIRECT_SCHEMA,
        "deq_ptr": DEQ_PTR_SCHEMA,
        "outputs": OUTPUT_SCHEMA,
    }
)

# Channel-level direction and default owner. Control is split below because the
# clock belongs to the Execution backend while reset belongs to the env driver.
CHANNEL_DIRECTION = MappingProxyType(
    {
        "control": "input",
        "dispatch": "input",
        "rob_head": "input",
        "redirect": "input",
        "deq_ptr": "input",
        "outputs": "output",
    }
)

CHANNEL_OWNER = MappingProxyType(
    {
        "control": "env_reset_controller",
        "dispatch": "dispatch_producer",
        "rob_head": "rob_producer",
        "redirect": "rob_producer",
        "deq_ptr": "psq_consumer",
        "outputs": "output_monitor",
    }
)

CONTROL_OWNER_BY_PATH = MappingProxyType(
    {
        ("clock",): "execution_backend",
        ("reset",): "env_reset_controller",
    }
)


def _iter_schema_fields(
    node: Any, path: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], Field]]:
    if isinstance(node, Field):
        yield path, node
    elif isinstance(node, Mapping):
        for key, child in node.items():
            yield from _iter_schema_fields(child, path + (key,))
    else:
        raise TypeError(f"unsupported schema node at {'.'.join(path)}: {node!r}")


def _build_port_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = []
    for channel, schema in CHANNEL_SCHEMAS.items():
        direction = CHANNEL_DIRECTION[channel]
        default_owner = CHANNEL_OWNER[channel]
        for logical_path, field in _iter_schema_fields(schema):
            source = field.source
            if not isinstance(source, str) or not source:
                raise BundleContractError(
                    f"{channel}.{'.'.join(logical_path)} must bind a real port name"
                )
            if field.width is None or field.width <= 0:
                raise BundleContractError(
                    f"{channel}.{'.'.join(logical_path)} must declare a positive width"
                )
            owner = (
                CONTROL_OWNER_BY_PATH.get(logical_path, default_owner)
                if channel == "control"
                else default_owner
            )
            specs.append(
                PortSpec(
                    name=source,
                    direction=direction,
                    width=field.width,
                    owner=owner,
                    channel=channel,
                    logical_path=logical_path,
                )
            )
    names = [spec.name for spec in specs]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise BundleContractError(f"duplicate port bindings in schema: {duplicates}")
    if len(specs) != 104:
        raise BundleContractError(
            f"VirtualStoreQueue contract requires 104 ports, got {len(specs)}"
        )
    return tuple(specs)


PORT_SPECS: tuple[PortSpec, ...] = _build_port_specs()
PORT_SPECS_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in PORT_SPECS}
)


def actual_dut_port_inventory(dut: Any) -> dict[str, tuple[str, int]]:
    """Read the generated native port leaves (name -> (direction, width)).

    Composite XPort helper attributes are ignored; only leaf XData pins expose
    IsOutIO() and W(). A 1-bit pin reports W() == 0 in this Picker wrapper, so
    the logical width is normalized to 1 exactly like Toffee's signal_width().
    """

    inventory: dict[str, tuple[str, int]] = {}
    for name in dir(dut):
        if name.startswith("__"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        is_out = getattr(value, "IsOutIO", None)
        width_getter = getattr(value, "W", None)
        if not callable(is_out) or not callable(width_getter):
            continue
        try:
            direction = "output" if bool(is_out()) else "input"
            raw_width = int(width_getter())
        except Exception as exc:
            raise BundleContractError(f"cannot inspect DUT port {name}: {exc}") from exc
        inventory[name] = (direction, 1 if raw_width == 0 else raw_width)
    return inventory


def verify_dut_port_inventory(
    dut: Any, specs: Iterable[PortSpec] = PORT_SPECS
) -> dict[str, tuple[str, int]]:
    """Check presence, direction and width of every real DUT port."""

    actual = actual_dut_port_inventory(dut)
    expected = {spec.name: spec for spec in specs}
    missing = sorted(set(expected) - set(actual))
    if missing:
        raise MissingPortError(f"missing DUT ports required by contract: {missing}")
    extra = sorted(set(actual) - set(expected))
    if extra:
        raise BundleContractError(
            f"generated DUT exposes ports absent from the declared contract: {extra}"
        )
    for name, spec in expected.items():
        direction, width = actual[name]
        if direction != spec.direction:
            raise DirectionError(
                f"DUT port {name} direction mismatch: expected={spec.direction}, actual={direction}"
            )
        if width != spec.width:
            raise WidthMismatchError(
                f"DUT port {name} width mismatch: expected={spec.width}, actual={width}"
            )
    return actual


class PortOwnership:
    """Single-owner registry for physical DUT ports.

    Each claim is keyed by the real port name. Re-claiming an already claimed
    port (even from the same owner) is rejected so accidental double bindings
    cannot be hidden.
    """

    def __init__(self, specs: Iterable[PortSpec] = PORT_SPECS) -> None:
        self._specs = {spec.name: spec for spec in specs}
        self._owners: dict[str, str] = {}

    @property
    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))

    def owner_of(self, port_name: str) -> str:
        try:
            return self._owners[port_name]
        except KeyError as exc:
            raise OwnershipError(f"port {port_name!r} has no declared owner") from exc

    def claim(self, owner: str, port_names: Iterable[str]) -> None:
        if not isinstance(owner, str) or not owner:
            raise OwnershipError("owner must be a nonempty string")
        names = list(port_names)
        if not names:
            raise OwnershipError(f"owner {owner!r} must claim at least one port")
        staged: list[str] = []
        for name in names:
            if name not in self._specs:
                raise OwnershipError(f"unknown DUT port claimed by {owner}: {name}")
            if name in self._owners:
                raise OwnershipError(
                    f"port {name} already claimed by {self._owners[name]}; "
                    f"conflicting claim by {owner}"
                )
            if name in staged:
                raise OwnershipError(
                    f"port {name} claimed twice in one request by {owner}"
                )
            staged.append(name)
        for name in staged:
            self._owners[name] = owner

    def verify_complete(self, port_names: Iterable[str] | None = None) -> None:
        expected = set(self._specs if port_names is None else port_names)
        actual = set(self._owners)
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        if missing:
            raise OwnershipError(f"ports without an owner: {missing}")
        if extra:
            raise OwnershipError(f"claims for unknown ports: {extra}")
        for name in expected:
            expected_owner = self._specs[name].owner
            if self._owners[name] != expected_owner:
                raise OwnershipError(
                    f"port {name} owner mismatch: expected={expected_owner}, "
                    f"actual={self._owners[name]}"
                )

    @classmethod
    def from_contract(cls) -> "PortOwnership":
        ownership = cls(PORT_SPECS)
        grouped: dict[str, list[str]] = {}
        for spec in PORT_SPECS:
            grouped.setdefault(spec.owner, []).append(spec.name)
        for owner in sorted(grouped):
            ownership.claim(owner, grouped[owner])
        ownership.verify_complete()
        return ownership


def _schema_leaves_with_specs(
    channel: str, schema: Mapping[str, Any]
) -> list[tuple[tuple[str, ...], Field]]:
    return list(_iter_schema_fields(schema))


def _verify_bound_bundle(
    dut: Any,
    bundle: Bundle,
    channel: str,
    schema: Mapping[str, Any],
) -> None:
    expected_leaves = _schema_leaves_with_specs(channel, schema)
    bound_leaves = {}
    prefix = f"{channel}."
    for path, signal in bundle.leaves():
        logical_path = path[len(prefix):] if path.startswith(prefix) else path
        bound_leaves[logical_path] = signal
    expected_paths = [".".join(path) for path, _ in expected_leaves]
    actual_paths = sorted(bound_leaves)
    if sorted(expected_paths) != actual_paths:
        raise BundleContractError(
            f"{channel} bundle leaf mismatch: expected={sorted(expected_paths)}, "
            f"actual={actual_paths}"
        )
    direction = CHANNEL_DIRECTION[channel]
    for path, field in expected_leaves:
        logical = ".".join(path)
        signal = bound_leaves[logical]
        source = field.source
        actual_signal = getattr(dut, source)
        if signal is not actual_signal:
            raise BundleContractError(
                f"{channel}.{logical} bound a different signal than DUT port {source}"
            )
        is_out = getattr(signal, "IsOutIO", None)
        if not callable(is_out):
            raise BundleContractError(f"{channel}.{logical} is not a DUT port leaf")
        actual_direction = "output" if bool(is_out()) else "input"
        if actual_direction != direction:
            raise DirectionError(
                f"{channel}.{logical} ({source}) direction mismatch: "
                f"expected={direction}, actual={actual_direction}"
            )


def bind_dut_bundles(dut: Any) -> DUTBundles:
    """Validate the full DUT port contract and bind every channel Bundle."""

    inventory = verify_dut_port_inventory(dut)
    ownership = PortOwnership.from_contract()
    ownership.verify_complete(inventory.keys())

    control = Bundle.bind(dut, CONTROL_SCHEMA, path="control")
    dispatch = Bundle.bind(dut, DISPATCH_SCHEMA, path="dispatch")
    rob_head = Bundle.bind(dut, ROB_HEAD_SCHEMA, path="rob_head")
    redirect = Bundle.bind(dut, REDIRECT_SCHEMA, path="redirect")
    deq_ptr = Bundle.bind(dut, DEQ_PTR_SCHEMA, path="deq_ptr")
    outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="outputs")

    for channel, bundle in (
        ("control", control),
        ("dispatch", dispatch),
        ("rob_head", rob_head),
        ("redirect", redirect),
        ("deq_ptr", deq_ptr),
        ("outputs", outputs),
    ):
        _verify_bound_bundle(dut, bundle, channel, CHANNEL_SCHEMAS[channel])

    return DUTBundles(
        control=control,
        dispatch=dispatch,
        rob_head=rob_head,
        redirect=redirect,
        deq_ptr=deq_ptr,
        outputs=outputs,
        ownership=ownership,
        inventory=MappingProxyType(inventory),
    )


def drive_channel_exact(bundle: Bundle, payload: Mapping[str, Any]) -> None:
    """Drive a channel Bundle; Toffee rejects missing or extra keys."""

    try:
        bundle.drive(payload)
    except (TypeError, ValueError) as exc:
        raise BundleContractError(
            f"cannot drive bundle {bundle.fields.keys()}: {exc}"
        ) from exc


class IllegalStimulusError(ValueError):
    """Raised when a caller attempts an inferred out-of-domain input sequence."""


# ---------------------------------------------------------------------------
# Drivers, monitor and transaction environment
# ---------------------------------------------------------------------------

from transactions import (  # noqa: E402  (kept after port contract for clarity)
    DispatchOutcome,
    DispatchRequest,
    OutputSnapshot,
    PhysicalPtr,
    RedirectRequest,
    RobIdx,
    decode_output_snapshot,
    deq_ptr_payload,
    rob_head_payload,
)
from model import StoreQueueReferenceModel  # noqa: E402
from checker import (  # noqa: E402
    DISPATCH_CHECK_PLAN,
    IDLE_CHECK_PLAN,
    RESET_CHECK_PLAN,
    EnvironmentChecker,
)
import coverage as coverage_model  # noqa: E402


class DispatchProducerDriver(SyncSingleCycleDriver):
    """Toffee single-cycle driver for the eight dispatch lanes.

    The DUT has no ready/accept port; the driver holds the request for one
    rising edge and returns to the all-idle payload. Claiming all lane leaves
    through SignalDriver prevents another component from driving them.
    """

    def __init__(self, clock: Any, dispatch_bundle: Bundle) -> None:
        super().__init__(
            clock,
            dispatch_bundle,
            idle=DispatchRequest.idle().as_dict(),
            name="dispatch_producer",
            encoder=self._encode,
        )

    @staticmethod
    def _encode(request: Any) -> dict[str, Any]:
        if not isinstance(request, DispatchRequest):
            raise IllegalStimulusError(
                f"dispatch driver requires DispatchRequest, got {type(request).__name__}"
            )
        return request.as_dict()


class RedirectProducerDriver(SyncSingleCycleDriver):
    """Toffee single-cycle driver for the ROB redirect channel."""

    def __init__(self, clock: Any, redirect_bundle: Bundle) -> None:
        super().__init__(
            clock,
            redirect_bundle,
            idle=RedirectRequest.idle().as_dict(),
            name="rob_redirect_producer",
            encoder=self._encode,
        )

    @staticmethod
    def _encode(request: Any) -> dict[str, Any]:
        if not isinstance(request, RedirectRequest):
            raise IllegalStimulusError(
                f"redirect driver requires RedirectRequest, got {type(request).__name__}"
            )
        return request.as_dict()


class LevelDriver(SignalDriver):
    """Persistent level driver for robHeadPtr/deqPtr.

    SyncSingleCycleDriver always reverts to idle after one cycle, which is wrong
    for level-held inputs. This small SignalDriver subclass keeps its claimed
    level until the next send; it still reuses Toffee's ownership claim and
    exact Bundle.drive shape validation.
    """

    def __init__(
        self,
        clock: Any,
        bundle: Bundle,
        *,
        name: str,
        encoder: Any,
        initial: Any,
    ) -> None:
        self.clock = clock
        self.bundle = bundle
        self.encoder = encoder
        self._initial = initial
        signals = [signal for _, signal in bundle.leaves()]
        super().__init__(signals, name=name)

    def drive(self, request: Any) -> None:
        payload = self.encoder(request)
        drive_channel_exact(self.bundle, payload)

    async def __aenter__(self) -> "LevelDriver":
        await super().__aenter__()
        self.drive(self._initial)
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await super().__aexit__(exc_type, exc, traceback)

    async def send(self, request: Any) -> Any:
        self._claim()
        self.drive(request)
        return await ClockCycles(self.clock, 1)


class ResetControllerDriver(SignalDriver):
    """Owns the asynchronous active-high reset pin."""

    def __init__(self, reset_signal: Any) -> None:
        self.reset_signal = reset_signal
        super().__init__([reset_signal], name="env_reset_controller")

    def set(self, value: int) -> None:
        if value not in (0, 1):
            raise IllegalStimulusError(f"reset must be 0 or 1, got {value}")
        self.reset_signal.value = int(value)

    async def __aenter__(self) -> "ResetControllerDriver":
        await super().__aenter__()
        self.set(0)
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await super().__aexit__(exc_type, exc, traceback)

    async def send(self, value: int) -> Any:
        self._claim()
        self.set(value)
        return await CombStable()


def _build_empty_group() -> Any:
    """Create the G-EMPTY formal group for snapshot-path sampling.

    All formal groups, including G-EMPTY, are sampled from the immutable
    public-output snapshot in the single comparison consumption path. A
    per-test passive backend-clock binding would carry a different clock object
    identity in every test and fail coverage-snapshot merge, so G-EMPTY uses the
    same stable snapshot sampling contract as the other groups.
    """

    return coverage_model.EMPTY_GROUP.instantiate(
        coverage_model.FORMAL_INSTANCE_NAMES["G-EMPTY"]
    )


_COVERAGE_SAMPLERS = {
    "G-ADMIT": coverage_model.sample_admit,
    "G-ENDPTR": coverage_model.sample_endptr,
    "G-RETIRE": coverage_model.sample_retire,
    "G-PRECOMMIT": coverage_model.sample_precommit,
    "G-RELEASE": coverage_model.sample_release,
    "G-REDIRECT": coverage_model.sample_redirect,
    "G-RESET": coverage_model.sample_reset,
    "G-CAPACITY": coverage_model.sample_capacity,
}


class VirtualStoreQueueEnv:
    """Transaction-level environment over one real native DUT.

    One Execution owns XCommClockBackend(dut.GetXClock()), all drivers and the
    output SamplingMonitor. Tests call only the public transaction methods; they
    never call Step or write raw pins.
    """

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundles = bind_dut_bundles(dut)
        self.dispatch_driver = DispatchProducerDriver(dut.clock, self.bundles.dispatch)
        self.redirect_driver = RedirectProducerDriver(dut.clock, self.bundles.redirect)
        self.rob_head_driver = LevelDriver(
            dut.clock,
            self.bundles.rob_head,
            name="rob_head_producer",
            encoder=rob_head_payload,
            initial=RobIdx(0, 0, 0),
        )
        self.deq_ptr_driver = LevelDriver(
            dut.clock,
            self.bundles.deq_ptr,
            name="psq_deq_consumer",
            encoder=deq_ptr_payload,
            initial=PhysicalPtr(0, 0, 0),
        )
        self.reset_driver = ResetControllerDriver(self.bundles.control.reset)
        self.model = StoreQueueReferenceModel()
        self.checker = EnvironmentChecker()
        self.coverage_groups = {
            group_id: group
            for group_id, group in coverage_model.instantiate_formal_groups().items()
            if group_id != "G-EMPTY"
        }
        self.empty_coverage_group = _build_empty_group()
        self.output_monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture_outputs,
            delivery="latest",
            capacity=1,
        )
        self.backend = None
        self.execution = None
        self._entered = False
        self._last_snapshot: OutputSnapshot | None = None
        self._last_event_tick: int | None = None

    # -- lifecycle ---------------------------------------------------------

    def _capture_outputs(self, event: Any) -> OutputSnapshot:
        # Synchronous, immutable snapshot of all 19 public outputs only.
        return decode_output_snapshot(self.bundles.outputs.sample())

    def _sample_outputs_direct(self) -> OutputSnapshot:
        return decode_output_snapshot(self.bundles.outputs.sample())

    async def __aenter__(self) -> "VirtualStoreQueueEnv":
        if self._entered:
            raise RuntimeError("VirtualStoreQueueEnv cannot be entered twice")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[
                self.dispatch_driver,
                self.redirect_driver,
                self.rob_head_driver,
                self.deq_ptr_driver,
                self.reset_driver,
            ],
            monitors=[self.output_monitor],
        )
        try:
            await self.execution.__aenter__()
        except BaseException:
            self.execution = None
            self.backend.close()
            self.backend = None
            raise
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        execution = self.execution
        backend = self.backend
        self.execution = None
        self.backend = None
        self._entered = False
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            if backend is not None:
                backend.close()

    def _require_entered(self) -> None:
        if not self._entered:
            raise RuntimeError("VirtualStoreQueueEnv must be used inside async with")

    async def _recv_snapshot(self) -> OutputSnapshot:
        transfer = await self.output_monitor.recv()
        event = getattr(transfer, "event", None)
        self._last_event_tick = getattr(event, "tick", None)
        snapshot = transfer.value
        if not isinstance(snapshot, OutputSnapshot):
            raise RuntimeError("output monitor delivered a non-snapshot value")
        self._last_snapshot = snapshot
        return snapshot

    # -- coverage sampling in the unique comparison consumption path -------

    @staticmethod
    def _empty_payload(snapshot: OutputSnapshot) -> dict[str, int]:
        return {
            "empty_state": snapshot.empty,
            "recover_stall": snapshot.sq_recover_stall,
            "redirect_valid": snapshot.redirect_ptr_valid,
        }

    def _sample_groups(self, payloads: Mapping[str, Mapping[str, int]]) -> None:
        for group_id, payload in payloads.items():
            if group_id == "G-EMPTY":
                self.empty_coverage_group.sample(dict(payload))
                continue
            sampler = _COVERAGE_SAMPLERS[group_id]
            group = self.coverage_groups[group_id]
            sampler(group, dict(payload))

    @staticmethod
    def _reset_cleared_mask(snapshot: OutputSnapshot) -> int:
        return (
            (1 if snapshot.empty == 1 else 0)
            | ((1 - snapshot.sq_recover_stall) << 1)
            | ((1 - snapshot.redirect_ptr_valid) << 2)
            | ((1 if snapshot.enq_ptr.as_int() == 0 else 0) << 3)
        )

    @staticmethod
    def _dispatch_kind(request: DispatchRequest) -> int:
        valid_lanes = [(i, lane) for i, lane in enumerate(request.lanes) if lane.valid]
        accepted = request.accepted_lanes()
        gated = [(i, lane) for i, lane in valid_lanes if not lane.need_alloc]
        if not accepted:
            return 4 if valid_lanes else 0  # gated_only / empty_hold
        if len(accepted) == 1:
            return 1  # single_accept
        indices = [i for i, _ in accepted]
        dense = not gated and indices == list(range(len(indices)))
        return 2 if dense else 3  # dense_accept / sparse_gated

    @staticmethod
    def _tail_event(request: DispatchRequest) -> int:
        accepted = request.accepted_lanes()
        if not accepted:
            return 0  # hold_no_accept
        indices = [i for i, _ in accepted]
        dense = indices == list(range(len(indices)))
        return 1 if dense and len(accepted) > 1 else 2  # dense/sparse last update

    def _sample_dispatch_coverage(
        self,
        request: DispatchRequest,
        snapshot: OutputSnapshot,
    ) -> None:
        accepted = request.accepted_lanes()
        num_ls_elem = accepted[0][1].num_ls_elem if accepted else coverage_model.NO_EVENT
        self._sample_groups(
            {
                "G-ADMIT": {
                    "dispatch_kind": self._dispatch_kind(request),
                    "snapshot_exposure": coverage_model.NO_EVENT,
                    "num_ls_elem": num_ls_elem,
                    "redirect_guard": 0,  # legal dispatch has no raw redirect
                },
                "G-ENDPTR": {
                    "end_exposure": coverage_model.NO_EVENT,
                    "tail_event": self._tail_event(request),
                },
                "G-CAPACITY": {
                    "capacity_kind": 3,  # legal_domain
                    "capacity_domain_kind": 0,  # legal_producer_observed
                },
                "G-EMPTY": self._empty_payload(snapshot),
            }
        )

    def _sample_idle_coverage(self, snapshot: OutputSnapshot) -> None:
        self._sample_groups(
            {
                "G-ADMIT": {
                    "dispatch_kind": 0,  # empty_hold
                    "snapshot_exposure": coverage_model.NO_EVENT,
                    "num_ls_elem": coverage_model.NO_EVENT,
                    "redirect_guard": 0,
                },
                "G-ENDPTR": {
                    "end_exposure": coverage_model.NO_EVENT,
                    "tail_event": 0,  # hold_no_accept
                },
                "G-EMPTY": self._empty_payload(snapshot),
            }
        )

    def _sample_reset_coverage(
        self,
        snapshot: OutputSnapshot,
        *,
        post_release: bool,
        was_active: bool = False,
        was_recovering: bool = False,
    ) -> None:
        if post_release:
            payload = {
                "reset_kind": coverage_model.NO_EVENT,
                "reset_outputs_cleared": coverage_model.NO_EVENT,
                "converge_kind": 0,  # idle_edge_converged
            }
        else:
            if was_recovering:
                reset_kind = 2  # recovering_async_assert
            elif was_active:
                reset_kind = 1  # active_async_assert
            else:
                reset_kind = 0  # idle_async_assert
            payload = {
                "reset_kind": reset_kind,
                "reset_outputs_cleared": self._reset_cleared_mask(snapshot),
                "converge_kind": coverage_model.NO_EVENT,
            }
        self._sample_groups(
            {"G-RESET": payload, "G-EMPTY": self._empty_payload(snapshot)}
        )

    # -- public transaction API -------------------------------------------

    async def reset(self) -> OutputSnapshot:
        """Emit the async reset request and return its public output responses.

        Semantics: reset assertion is an emitted level request; the immediate
        combinational response is recorded and compared, then release/converge
        is observed on the next rising edge. This method does not check in-flight
        requests for completion; that is finish()'s role.
        """

        self._require_entered()
        was_active = self.model.outstanding > 0
        was_recovering = bool(
            self._last_snapshot is not None
            and (
                self._last_snapshot.sq_recover_stall
                or self._last_snapshot.redirect_ptr_valid
            )
        )
        self.reset_driver.set(1)
        # Pin writes in the clock backend take effect on the next simulation
        # step, so the reset response is observed after the reset-high rising
        # edge rather than fabricating a sub-step immediate sample.
        await ClockCycles(self.dut.clock, 1)
        await self.output_monitor.recv()  # consume reset-high edge snapshot
        reset_snapshot = self._sample_outputs_direct()
        expected = self.model.reset()
        self.checker.check_plan(RESET_CHECK_PLAN, expected, reset_snapshot)
        self._sample_reset_coverage(
            reset_snapshot,
            post_release=False,
            was_active=was_active,
            was_recovering=was_recovering,
        )
        self.reset_driver.set(0)
        await ClockCycles(self.dut.clock, 1)
        post_release = await self._recv_snapshot()
        self.checker.check_plan(RESET_CHECK_PLAN, self.model.apply_idle(), post_release)
        self._sample_reset_coverage(post_release, post_release=True)
        return post_release

    def _validate_dispatch_request(self, request: DispatchRequest) -> None:
        self._require_entered()
        if not isinstance(request, DispatchRequest):
            raise IllegalStimulusError("dispatch requires a DispatchRequest")
        if self._last_snapshot is not None and (
            self._last_snapshot.sq_recover_stall
            or self._last_snapshot.redirect_ptr_valid
        ):
            raise IllegalStimulusError(
                "dispatch is out of the inferred legal producer domain while "
                "io_sqRecoverStall or redirectPtr.valid is high"
            )

    async def dispatch_with_outcome(
        self, request: DispatchRequest
    ) -> DispatchOutcome:
        """Emit a dispatch request and return emission/acceptance/response views.

        Emission: the request is driven for one rising edge (valid-only, no
        ready port). Acceptance: lanes with valid=1 and needAlloc=1 at that edge
        under the inferred legal producer contract, in ascending lane order.
        Response: the settled public-output snapshot compared against the
        independent input-history ledger. Finish is a separate terminal check.
        """

        self._validate_dispatch_request(request)
        await self.dispatch_driver.send(request)
        # One further rising edge observes the settled registered state from the
        # acceptance edge (RisingEdge capture reports stable pre-edge values).
        await ClockCycles(self.dut.clock, 1)
        snapshot = await self._recv_snapshot()
        expected = self.model.apply_dispatch(request)
        self.checker.check_plan(DISPATCH_CHECK_PLAN, expected, snapshot)
        self._sample_dispatch_coverage(request, snapshot)
        return DispatchOutcome(
            request=request,
            accepted_lanes=request.accepted_lanes(),
            response=snapshot,
            event_tick=self._last_event_tick,
        )

    async def dispatch(self, request: DispatchRequest) -> OutputSnapshot:
        """Emit one legal dispatch request and return its response snapshot.

        This convenience wrapper returns the response view of
        dispatch_with_outcome(); it performs the same independent comparison.
        """

        return (await self.dispatch_with_outcome(request)).response

    async def idle(self, cycles: int = 1) -> OutputSnapshot:
        """Emit no request; advance idle cycles and compare hold responses.

        Every cycle returns the public output response compared against the
        independent ledger; no request is offered or accepted during idle.
        """

        self._require_entered()
        if not isinstance(cycles, int) or cycles <= 0:
            raise IllegalStimulusError("idle cycles must be a positive integer")
        snapshot = self._last_snapshot
        for _ in range(cycles):
            await ClockCycles(self.dut.clock, 1)
            snapshot = await self._recv_snapshot()
            expected = self.model.apply_idle()
            self.checker.check_plan(IDLE_CHECK_PLAN, expected, snapshot)
            self._sample_idle_coverage(snapshot)
        assert snapshot is not None
        return snapshot

    async def redirect(self, request: RedirectRequest) -> OutputSnapshot:
        """Emit one single-cycle redirect request and return its response snapshot.

        Emission is the driven redirect request; acceptance/response are the
        observed public snapshot after the edge. Recovery phase contracts
        remain open in derive mode, so this method does not fabricate expected
        phase outputs here. Tests that need redirect consequences must extend
        the spec/oracle first.
        """

        self._require_entered()
        if not isinstance(request, RedirectRequest):
            raise IllegalStimulusError("redirect requires a RedirectRequest")
        await self.redirect_driver.send(request)
        await ClockCycles(self.dut.clock, 1)
        snapshot = await self._recv_snapshot()
        return snapshot

    async def set_rob_head(self, rob_idx: RobIdx) -> OutputSnapshot:
        """Emit a persistent ROB head level request and return its response.

        The level remains driven until the next set_rob_head call. Open
        precommit/retire contracts are not compared here.
        """

        self._require_entered()
        if not isinstance(rob_idx, RobIdx):
            raise IllegalStimulusError("set_rob_head requires a RobIdx")
        await self.rob_head_driver.send(rob_idx)
        await ClockCycles(self.dut.clock, 1)
        return await self._recv_snapshot()

    async def set_deq_ptr(self, ptr: PhysicalPtr) -> OutputSnapshot:
        """Emit a persistent PSQ deqPtr level request and return its response.

        The level remains driven until the next set_deq_ptr call. The open
        release/deqCount contract is not compared here; the pointer is only
        recorded in the independent ledger.
        """

        self._require_entered()
        if not isinstance(ptr, PhysicalPtr):
            raise IllegalStimulusError("set_deq_ptr requires a PhysicalPtr")
        await self.deq_ptr_driver.send(ptr)
        await ClockCycles(self.dut.clock, 1)
        snapshot = await self._recv_snapshot()
        self.model.apply_deq_advance(ptr)
        return snapshot

    async def advance(self, cycles: int = 1) -> list[OutputSnapshot]:
        """Advance declared idle cycles, returning one public snapshot per cycle.

        Used by scenarios whose independent lifecycle ledger predicts
        retirement/precommit/redirect phase outputs; the caller performs the
        checkpoint comparison against that ledger. Inputs held by the level
        drivers (robHeadPtr, deqPtr) stay at their last declared values.
        """

        self._require_entered()
        if not isinstance(cycles, int) or cycles <= 0:
            raise IllegalStimulusError("advance cycles must be a positive integer")
        snapshots: list[OutputSnapshot] = []
        for _ in range(cycles):
            await ClockCycles(self.dut.clock, 1)
            snapshots.append(await self._recv_snapshot())
        return snapshots

    def check_outputs(
        self,
        checkpoint: str,
        expected_fields: Mapping[str, Any],
        snapshot: OutputSnapshot,
    ) -> None:
        """Record one checkpoint-labelled public-output comparison."""

        self.checker.check(checkpoint, expected_fields, snapshot)

    def sample_coverage(self, payloads: Mapping[str, Mapping[str, int]]) -> None:
        """Sample declared formal groups after the caller's comparison."""

        self._sample_groups(payloads)

    async def finish(self, timeout_cycles: int = 20, observe_cycles: int = 2) -> dict[str, Any]:
        """Terminal check: bounded idle hold and outstanding obligation audit.

        This does not emit a new request, reset the DUT, fabricate responses or
        clear the independent ledger. It requires zero unchecked checker
        obligations and reports accepted-but-unretired model entries as
        outstanding because retire/release/redirect contracts remain open.
        """

        self._require_entered()
        if not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
            raise IllegalStimulusError("timeout_cycles must be a positive integer")
        if not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise IllegalStimulusError("observe_cycles must be non-negative")
        if self.checker.outstanding != 0:
            raise RuntimeError(
                f"unchecked obligations remain: {self.checker.outstanding}"
            )
        if observe_cycles:
            await self.idle(observe_cycles)
        return {
            "checker": self.checker.summary(),
            "model": {
                "outstanding_entries": self.model.outstanding,
                "accepted": self.model.accepted,
                "flow_total": self.model.flow_total,
            },
            "last_snapshot": (
                None if self._last_snapshot is None else self._last_snapshot.as_dict()
            ),
            "last_event_tick": self._last_event_tick,
        }


__all__ = [
    "BundleContractError",
    "MissingPortError",
    "WidthMismatchError",
    "DirectionError",
    "OwnershipError",
    "IllegalStimulusError",
    "PortSpec",
    "PortOwnership",
    "DUTBundles",
    "CONTROL_SCHEMA",
    "DISPATCH_SCHEMA",
    "ROB_HEAD_SCHEMA",
    "REDIRECT_SCHEMA",
    "DEQ_PTR_SCHEMA",
    "OUTPUT_SCHEMA",
    "CHANNEL_SCHEMAS",
    "PORT_SPECS",
    "PORT_SPECS_BY_NAME",
    "actual_dut_port_inventory",
    "verify_dut_port_inventory",
    "bind_dut_bundles",
    "drive_channel_exact",
    "DispatchOutcome",
    "DispatchProducerDriver",
    "RedirectProducerDriver",
    "LevelDriver",
    "ResetControllerDriver",
    "VirtualStoreQueueEnv",
]
