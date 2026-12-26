"""DeqModule testbench environment package.

Stage 8.2 provides the strict port map for the real exported DeqModule native
DUT (66 inputs / 55 outputs).  Every physical pin is bound exactly once through
a Toffee Bundle with an explicit Field(pin, width) declaration; the channel
partition, direction, width and claim ledger below reject missing fields,
direction/width mismatches, duplicate port entries and driver/claim conflicts
instead of silently defaulting to zero.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import (
    Bundle,
    ClockCycles,
    Execution,
    Field,
    RisingEdge,
    SamplingMonitor,
    SignalDriver,
    XCommClockBackend,
)
from toffee.signals import signal_width, write_signal

import coverage
from checker import DeqChecker, LedgerEvent
from transactions import (
    ENV_CONTROL_FIELDS,
    INPUT_WIDTHS,
    TRANSACTION_DEQ_FIELDS,
    TRANSACTION_RDATA_FIELDS,
    CacheableStoreTxn,
    CboRequestTxn,
    DeqInputs,
    DeqTransaction,
    EnvControls,
    UncacheRequestTxn,
)

__all__ = [
    "PortSpec",
    "PortMapError",
    "OwnershipError",
    "TransactionApiError",
    "OfferTimeoutError",
    "AcceptanceTimeoutError",
    "ResponseTimeoutError",
    "CompletionTimeoutError",
    "TransactionCancelledError",
    "TransactionOrderError",
    "PortOwnership",
    "DUTPortMap",
    "CHANNEL_PORTS",
    "EXPECTED_INPUT_COUNT",
    "EXPECTED_OUTPUT_COUNT",
    "discover_dut_pins",
    "validate_port_schema",
    "bind_port_map",
    "CycleSnapshot",
    "DeqInputDriver",
    "DeqMonitor",
    "TransactionHandle",
    "DeqModuleEnv",
]

EXPECTED_INPUT_COUNT = 66
EXPECTED_OUTPUT_COUNT = 55


class PortMapError(ValueError):
    """Raised when the declared port map does not match the real DUT ports."""


class OwnershipError(RuntimeError):
    """Raised when a driver/monitor claim is unknown, invalid or conflicting."""


class TransactionApiError(RuntimeError):
    """Base class for transaction API lifecycle/ordering failures."""


class OfferTimeoutError(TransactionApiError):
    """A legal request transaction was not offered within the bounded window."""


class AcceptanceTimeoutError(TransactionApiError):
    """An offered transaction was not accepted within the bounded window."""


class ResponseTimeoutError(TransactionApiError):
    """No response/completion event arrived within the bounded window."""


class CompletionTimeoutError(TransactionApiError):
    """An accepted transaction did not complete within the bounded window."""


class TransactionCancelledError(TransactionApiError):
    """The transaction was cancelled (for example by reset) before settling."""


class TransactionOrderError(TransactionApiError):
    """A transaction was offered while incompatible inputs were still held."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One real exported DUT pin with its direction and bit width."""

    pin: str
    direction: str
    width: int

    def __post_init__(self) -> None:
        if self.direction not in ("in", "out"):
            raise ValueError(f"invalid port direction: {self.direction!r}")
        if self.width <= 0:
            raise ValueError(f"port width must be positive: {self.pin}")


def _spec(pin: str, direction: str, width: int) -> PortSpec:
    return PortSpec(pin, direction, width)


# Channel-oriented partition of all 66 inputs and 55 outputs.  Each physical
# pin appears in exactly one channel; the field names are the transaction-level
# names used by the environment and tests, never raw pin strings in tests.
CHANNEL_PORTS: Mapping[str, Mapping[str, PortSpec]] = MappingProxyType({
    "clock_reset": MappingProxyType({
        "clock": _spec("clock", "in", 1),
        "reset": _spec("reset", "in", 1),
    }),
    "rdata_lane0": MappingProxyType({
        "vaddr": _spec("io_rdataDataEntries_0_vaddr", "in", 50),
        "paddr_high": _spec("io_rdataDataEntries_0_paddrHigh", "in", 36),
        "byte_mask": _spec("io_rdataDataEntries_0_byteMask", "in", 16),
        "data": _spec("io_rdataDataEntries_0_data", "in", 128),
        "memory_type": _spec("io_rdataDataEntries_0_memoryType", "in", 3),
        "cbo_type": _spec("io_rdataDataEntries_0_cboType", "in", 2),
        "is_hyper": _spec("io_rdataDataEntries_0_isHyper", "in", 1),
        "data_valid": _spec("io_rdataCtrlEntries_0_dataValid", "in", 1),
        "addr_valid": _spec("io_rdataCtrlEntries_0_addrValid", "in", 1),
        "vec_inactive": _spec("io_rdataCtrlEntries_0_vecInactive", "in", 1),
        "cross16_byte": _spec("io_rdataCtrlEntries_0_cross16Byte", "in", 1),
        "has_exception": _spec("io_rdataCtrlEntries_0_hasException", "in", 1),
        "committed": _spec("io_rdataCtrlEntries_0_committed", "in", 1),
        "is_cbo": _spec("io_rdataCtrlEntries_0_isCbo", "in", 1),
    }),
    "rdata_lane1": MappingProxyType({
        "vaddr": _spec("io_rdataDataEntries_1_vaddr", "in", 50),
        "paddr_high": _spec("io_rdataDataEntries_1_paddrHigh", "in", 36),
        "byte_mask": _spec("io_rdataDataEntries_1_byteMask", "in", 16),
        "data": _spec("io_rdataDataEntries_1_data", "in", 128),
        "memory_type": _spec("io_rdataDataEntries_1_memoryType", "in", 3),
        "cbo_type": _spec("io_rdataDataEntries_1_cboType", "in", 2),
        "vec_inactive": _spec("io_rdataCtrlEntries_1_vecInactive", "in", 1),
        "cross16_byte": _spec("io_rdataCtrlEntries_1_cross16Byte", "in", 1),
        "committed": _spec("io_rdataCtrlEntries_1_committed", "in", 1),
        "is_cbo": _spec("io_rdataCtrlEntries_1_isCbo", "in", 1),
    }),
    "deq_lane0": MappingProxyType({
        "vec_inactive": _spec("io_deqCtrlEntries_0_vecInactive", "in", 1),
        "committed": _spec("io_deqCtrlEntries_0_committed", "in", 1),
        "handle_finish": _spec("io_deqCtrlEntries_0_handleFinish", "in", 1),
        "is_cbo": _spec("io_deqCtrlEntries_0_isCbo", "in", 1),
        "memory_type": _spec("io_deqDataEntries_0_memoryType", "in", 3),
    }),
    "deq_lane1": MappingProxyType({
        "vec_inactive": _spec("io_deqCtrlEntries_1_vecInactive", "in", 1),
        "committed": _spec("io_deqCtrlEntries_1_committed", "in", 1),
        "handle_finish": _spec("io_deqCtrlEntries_1_handleFinish", "in", 1),
        "is_cbo": _spec("io_deqCtrlEntries_1_isCbo", "in", 1),
        "memory_type": _spec("io_deqDataEntries_1_memoryType", "in", 3),
    }),
    "uncache_req": MappingProxyType({
        "ready": _spec("io_toUncacheBuffer_req_ready", "in", 1),
        "valid": _spec("io_toUncacheBuffer_req_valid", "out", 1),
        "rob_idx_flag": _spec("io_toUncacheBuffer_req_bits_robIdx_flag", "out", 1),
        "rob_idx_value": _spec("io_toUncacheBuffer_req_bits_robIdx_value", "out", 8),
        "rob_idx_is_former": _spec("io_toUncacheBuffer_req_bits_robIdx_isFormer", "out", 1),
        "addr": _spec("io_toUncacheBuffer_req_bits_addr", "out", 48),
        "vaddr": _spec("io_toUncacheBuffer_req_bits_vaddr", "out", 50),
        "data": _spec("io_toUncacheBuffer_req_bits_data", "out", 64),
        "mask": _spec("io_toUncacheBuffer_req_bits_mask", "out", 8),
        "id": _spec("io_toUncacheBuffer_req_bits_id", "out", 7),
        "nc": _spec("io_toUncacheBuffer_req_bits_nc", "out", 1),
        "mem_back_type_mm": _spec("io_toUncacheBuffer_req_bits_memBackTypeMM", "out", 1),
    }),
    "uncache_resp": MappingProxyType({
        "id_resp_valid": _spec("io_toUncacheBuffer_idResp_valid", "in", 1),
        "id_resp_is2lq": _spec("io_toUncacheBuffer_idResp_bits_is2lq", "in", 1),
        "resp_valid": _spec("io_toUncacheBuffer_resp_valid", "in", 1),
    }),
    "dcache": MappingProxyType({
        "req_ready": _spec("io_toDCache_req_ready", "in", 1),
        "req_valid": _spec("io_toDCache_req_valid", "out", 1),
        "req_opcode": _spec("io_toDCache_req_bits_opcode", "out", 3),
        "req_address": _spec("io_toDCache_req_bits_address", "out", 64),
        "resp_ready": _spec("io_toDCache_resp_ready", "out", 1),
        "resp_valid": _spec("io_toDCache_resp_valid", "in", 1),
        "resp_denied": _spec("io_toDCache_resp_bits_denied", "in", 1),
        "resp_corrupt": _spec("io_toDCache_resp_bits_corrupt", "in", 1),
    }),
    "mmio_busy": MappingProxyType({
        "mmio_busy": _spec("io_toRob_mmioBusy", "out", 1),
    }),
    "sbuffer_req0": MappingProxyType({
        "ready": _spec("io_writeToSbuffer_req_0_ready", "in", 1),
        "valid": _spec("io_writeToSbuffer_req_0_valid", "out", 1),
        "vaddr": _spec("io_writeToSbuffer_req_0_bits_vaddr", "out", 50),
        "data": _spec("io_writeToSbuffer_req_0_bits_data", "out", 128),
        "mask": _spec("io_writeToSbuffer_req_0_bits_mask", "out", 16),
        "addr": _spec("io_writeToSbuffer_req_0_bits_addr", "out", 48),
        "wline": _spec("io_writeToSbuffer_req_0_bits_wline", "out", 1),
    }),
    "sbuffer_req1": MappingProxyType({
        "ready": _spec("io_writeToSbuffer_req_1_ready", "in", 1),
        "valid": _spec("io_writeToSbuffer_req_1_valid", "out", 1),
        "vaddr": _spec("io_writeToSbuffer_req_1_bits_vaddr", "out", 50),
        "data": _spec("io_writeToSbuffer_req_1_bits_data", "out", 128),
        "mask": _spec("io_writeToSbuffer_req_1_bits_mask", "out", 16),
        "addr": _spec("io_writeToSbuffer_req_1_bits_addr", "out", 48),
        "wline": _spec("io_writeToSbuffer_req_1_bits_wline", "out", 1),
    }),
    "writeback": MappingProxyType({
        "ready": _spec("io_writeBack_ready", "in", 1),
        "valid": _spec("io_writeBack_valid", "out", 1),
        "rob_idx_flag": _spec("io_writeBack_bits_robIdx_flag", "out", 1),
        "rob_idx_value": _spec("io_writeBack_bits_robIdx_value", "out", 8),
        "rob_idx_is_former": _spec("io_writeBack_bits_robIdx_isFormer", "out", 1),
        "exc_19": _spec("io_writeBack_bits_exceptionVec_19", "out", 1),
        "exc_7": _spec("io_writeBack_bits_exceptionVec_7", "out", 1),
        "debug_is_mmio": _spec("io_writeBack_bits_debugInfo_isMMIO", "out", 1),
        "debug_is_ncio": _spec("io_writeBack_bits_debugInfo_isNCIO", "out", 1),
    }),
    "exception_info": MappingProxyType({
        "valid": _spec("io_exceptionInfo_valid", "out", 1),
        "rob_idx_flag": _spec("io_exceptionInfo_bits_robIdx_flag", "out", 1),
        "rob_idx_value": _spec("io_exceptionInfo_bits_robIdx_value", "out", 8),
        "rob_idx_is_former": _spec("io_exceptionInfo_bits_robIdx_isFormer", "out", 1),
        "exc_19": _spec("io_exceptionInfo_bits_exceptionVec_19", "out", 1),
        "exc_7": _spec("io_exceptionInfo_bits_exceptionVec_7", "out", 1),
        "vaddr": _spec("io_exceptionInfo_bits_vaddr", "out", 64),
        "is_hyper": _spec("io_exceptionInfo_bits_isHyper", "out", 1),
    }),
    "sbuffer_ctrl": MappingProxyType({
        "flush": _spec("io_sbufferCtrl_req_flush", "out", 1),
        "force_write": _spec("io_sbufferCtrl_req_forceWrite", "out", 1),
        "resp_empty": _spec("io_sbufferCtrl_resp_empty", "in", 1),
    }),
    "ptr_ext": MappingProxyType({
        "rdata_ptr0_first_flag": _spec("io_rdataPtrExt_0_first_flag", "in", 1),
        "rdata_ptr0_second_flag": _spec("io_rdataPtrExt_0_second_flag", "in", 1),
        "rdata_ptr0_value": _spec("io_rdataPtrExt_0_value", "in", 6),
        "deq_ptr0_first_flag": _spec("io_deqPtrExt_0_first_flag", "in", 1),
        "deq_ptr0_second_flag": _spec("io_deqPtrExt_0_second_flag", "in", 1),
        "deq_ptr0_value": _spec("io_deqPtrExt_0_value", "in", 6),
        "deq_ptr1_first_flag": _spec("io_deqPtrExt_1_first_flag", "in", 1),
        "deq_ptr1_second_flag": _spec("io_deqPtrExt_1_second_flag", "in", 1),
        "deq_ptr1_value": _spec("io_deqPtrExt_1_value", "in", 6),
        "deq_next0_first_flag": _spec("io_deqPtrExtNext_0_first_flag", "out", 1),
        "deq_next0_second_flag": _spec("io_deqPtrExtNext_0_second_flag", "out", 1),
        "deq_next0_value": _spec("io_deqPtrExtNext_0_value", "out", 6),
        "deq_next1_first_flag": _spec("io_deqPtrExtNext_1_first_flag", "out", 1),
        "deq_next1_second_flag": _spec("io_deqPtrExtNext_1_second_flag", "out", 1),
        "deq_next1_value": _spec("io_deqPtrExtNext_1_value", "out", 6),
    }),
    "counts": MappingProxyType({
        "valid_cnt": _spec("io_validCnt", "in", 8),
        "rdata_move_cnt": _spec("io_rdataPtrMoveCnt", "out", 2),
        "sq_deq_cnt": _spec("io_sqDeqCnt", "out", 2),
    }),
    "vsq_head_rob": MappingProxyType({
        "head_rob_flag": _spec("io_fromVirtualStoreQueue_headRobIdx_flag", "in", 1),
        "head_rob_value": _spec("io_fromVirtualStoreQueue_headRobIdx_value", "in", 8),
        "head_rob_is_former": _spec("io_fromVirtualStoreQueue_headRobIdx_isFormer", "in", 1),
    }),
    "unalign_queue": MappingProxyType({
        "ready": _spec("io_fromUnalignQueue_ready", "out", 1),
        "valid": _spec("io_fromUnalignQueue_valid", "in", 1),
        "paddr": _spec("io_fromUnalignQueue_bits_paddr", "in", 48),
        "sq_idx_first_flag": _spec("io_fromUnalignQueue_bits_sqIdx_first_flag", "in", 1),
        "sq_idx_second_flag": _spec("io_fromUnalignQueue_bits_sqIdx_second_flag", "in", 1),
        "sq_idx_value": _spec("io_fromUnalignQueue_bits_sqIdx_value", "in", 6),
    }),
})


def discover_dut_pins(dut: Any) -> dict[str, tuple[str, int]]:
    """Discover real exported scalar/vector pins and their direction/width."""
    discovered: dict[str, tuple[str, int]] = {}
    for name, value in vars(dut).items():
        if name.startswith("_"):
            continue
        is_out = getattr(value, "IsOutIO", None)
        is_in = getattr(value, "IsInIO", None)
        width_getter = getattr(value, "W", None)
        if not (callable(is_out) and callable(is_in) and callable(width_getter)):
            continue
        if is_out():
            direction = "out"
        elif is_in():
            direction = "in"
        else:
            continue
        discovered[name] = (direction, signal_width(value))
    return discovered


def _flatten_schema(
    channels: Mapping[str, Mapping[str, PortSpec]] = CHANNEL_PORTS,
) -> tuple[dict[str, PortSpec], dict[str, str], list[str]]:
    pin_specs: dict[str, PortSpec] = {}
    pin_channel: dict[str, str] = {}
    errors: list[str] = []
    for channel, fields in channels.items():
        if not fields:
            errors.append(f"channel {channel} has no ports")
        for field_name, spec in fields.items():
            if spec.pin in pin_specs:
                errors.append(
                    f"duplicate port mapping: {spec.pin} in channel {channel} "
                    f"and {pin_channel[spec.pin]}"
                )
                continue
            pin_specs[spec.pin] = spec
            pin_channel[spec.pin] = channel
    return pin_specs, pin_channel, errors


def validate_port_schema(
    dut: Any,
    channels: Mapping[str, Mapping[str, PortSpec]] = CHANNEL_PORTS,
) -> tuple[dict[str, PortSpec], dict[str, str]]:
    """Validate declared schema against the real DUT ports and directions."""
    pin_specs, pin_channel, errors = _flatten_schema(channels)
    discovered = discover_dut_pins(dut)
    if not discovered:
        errors.append("no exported DUT pins discovered from native DUT object")

    declared = set(pin_specs)
    actual = set(discovered)
    missing = sorted(actual - declared)
    unexpected = sorted(declared - actual)
    if missing:
        errors.append("missing port mapping for exported DUT pins: " + ", ".join(missing))
    if unexpected:
        errors.append("mapped pins not exported by DUT: " + ", ".join(unexpected))

    for pin in sorted(declared & actual):
        spec = pin_specs[pin]
        actual_direction, actual_width = discovered[pin]
        if spec.direction != actual_direction:
            errors.append(
                f"direction mismatch for {pin}: declared={spec.direction}, "
                f"actual={actual_direction}"
            )
        if spec.width != actual_width:
            errors.append(
                f"width mismatch for {pin}: declared={spec.width}, "
                f"actual={actual_width}"
            )

    input_count = sum(1 for spec in pin_specs.values() if spec.direction == "in")
    output_count = sum(1 for spec in pin_specs.values() if spec.direction == "out")
    if input_count != EXPECTED_INPUT_COUNT:
        errors.append(
            f"input port count mismatch: declared={input_count}, "
            f"expected={EXPECTED_INPUT_COUNT}"
        )
    if output_count != EXPECTED_OUTPUT_COUNT:
        errors.append(
            f"output port count mismatch: declared={output_count}, "
            f"expected={EXPECTED_OUTPUT_COUNT}"
        )
    if errors:
        raise PortMapError("; ".join(errors))
    return pin_specs, pin_channel


class PortOwnership:
    """Unique-owner ledger for physical DUT pins.

    A pin can be claimed by exactly one owner across drivers, monitors and
    coverage bindings.  A driver claim is only legal on an input pin.  Claims
    are validated atomically before any state changes so a failed claim never
    leaves a partially owned channel behind.
    """

    ROLES = frozenset({"driver", "monitor", "coverage"})

    def __init__(self, pin_specs: Mapping[str, PortSpec]):
        self._pin_specs = MappingProxyType(dict(pin_specs))
        self._claims: dict[str, tuple[str, str]] = {}

    def claim(self, owner: str, pins: Iterable[str], *, role: str = "driver") -> None:
        if not isinstance(owner, str) or not owner:
            raise OwnershipError("claim owner must be a nonempty string")
        if role not in self.ROLES:
            raise OwnershipError(f"invalid claim role: {role!r}")
        pins = tuple(pins)
        if not pins:
            raise OwnershipError(f"{owner} claim requires at least one pin")
        if len(set(pins)) != len(pins):
            raise OwnershipError(f"{owner} claim contains duplicate pins")

        for pin in pins:
            spec = self._pin_specs.get(pin)
            if spec is None:
                raise OwnershipError(f"{owner} claimed unknown pin: {pin}")
            if role == "driver" and spec.direction != "in":
                raise OwnershipError(
                    f"driver {owner} cannot claim output pin {pin}"
                )
            existing = self._claims.get(pin)
            if existing is not None:
                existing_owner, existing_role = existing
                if existing_owner != owner:
                    raise OwnershipError(
                        f"claim conflict on {pin}: already owned by "
                        f"{existing_owner} ({existing_role}), rejected "
                        f"{owner} ({role})"
                    )
                if existing_role != role:
                    raise OwnershipError(
                        f"claim role conflict on {pin} for {owner}: "
                        f"already {existing_role}, rejected {role}"
                    )
        for pin in pins:
            self._claims[pin] = (owner, role)

    def release(self, owner: str) -> None:
        for pin in [p for p, (o, _) in self._claims.items() if o == owner]:
            del self._claims[pin]

    def owner_of(self, pin: str) -> tuple[str, str] | None:
        return self._claims.get(pin)

    @property
    def claims(self) -> Mapping[str, tuple[str, str]]:
        return MappingProxyType(dict(self._claims))

    def unclaimed(self, *, direction: str | None = None) -> tuple[str, ...]:
        return tuple(
            sorted(
                pin
                for pin, spec in self._pin_specs.items()
                if pin not in self._claims
                and (direction is None or spec.direction == direction)
            )
        )

    def assert_all_inputs_driven(self) -> None:
        missing = self.unclaimed(direction="in")
        if missing:
            raise OwnershipError(
                "unclaimed input pins: " + ", ".join(missing)
            )


class DUTPortMap:
    """Validated channel Bundles and ownership ledger for one DUT instance."""

    def __init__(
        self,
        dut: Any,
        bundles: Mapping[str, Bundle],
        pin_specs: Mapping[str, PortSpec],
        pin_channel: Mapping[str, str],
    ):
        self.dut = dut
        self._bundles = MappingProxyType(dict(bundles))
        self._pin_specs = MappingProxyType(dict(pin_specs))
        self._pin_channel = MappingProxyType(dict(pin_channel))
        self.ownership = PortOwnership(self._pin_specs)

    @property
    def channels(self) -> tuple[str, ...]:
        return tuple(self._bundles)

    @property
    def bundles(self) -> Mapping[str, Bundle]:
        return self._bundles

    @property
    def pin_specs(self) -> Mapping[str, PortSpec]:
        return self._pin_specs

    def bundle(self, channel: str) -> Bundle:
        return self._bundles[channel]

    def channel_of(self, pin: str) -> str:
        return self._pin_channel[pin]

    def spec(self, pin: str) -> PortSpec:
        return self._pin_specs[pin]

    def field_signal(self, channel: str, field: str) -> Any:
        return self._bundles[channel][field]

    def input_pins(self, channel: str | None = None) -> tuple[str, ...]:
        return tuple(
            spec.pin
            for spec in self._pin_specs.values()
            if spec.direction == "in"
            and (channel is None or self._pin_channel[spec.pin] == channel)
        )

    def output_pins(self, channel: str | None = None) -> tuple[str, ...]:
        return tuple(
            spec.pin
            for spec in self._pin_specs.values()
            if spec.direction == "out"
            and (channel is None or self._pin_channel[spec.pin] == channel)
        )

    def sample_channel(self, channel: str):
        return self._bundles[channel].sample()

    def sample_all(self) -> dict[str, dict[str, Any]]:
        return {
            channel: bundle.sample().as_dict()
            for channel, bundle in self._bundles.items()
        }


def bind_port_map(
    dut: Any,
    channels: Mapping[str, Mapping[str, PortSpec]] = CHANNEL_PORTS,
) -> DUTPortMap:
    """Validate and bind every exported DUT pin through Toffee Bundles."""
    pin_specs, pin_channel = validate_port_schema(dut, channels)
    bundles: dict[str, Bundle] = {}
    for channel, fields in channels.items():
        schema = {
            field_name: Field(spec.pin, spec.width)
            for field_name, spec in fields.items()
        }
        try:
            bundles[channel] = Bundle.bind(
                dut, schema, path=f"deqmodule.{channel}"
            )
        except Exception as exc:  # preserve explicit failure, never default zero
            raise PortMapError(
                f"Bundle.bind failed for channel {channel}: {exc}"
            ) from exc
    return DUTPortMap(dut, bundles, pin_specs, pin_channel)


# ---------------------------------------------------------------------------
# Transaction environment: snapshot, driver, monitor consumer and reset API
# ---------------------------------------------------------------------------


def _input_attr(channel: str, field_name: str) -> str | None:
    """Map a channel input field to its DeqInputs attribute name."""
    if channel == "clock_reset":
        return "reset" if field_name == "reset" else None
    if channel in ("rdata_lane0", "rdata_lane1", "deq_lane0", "deq_lane1"):
        prefix = {
            "rdata_lane0": "rdata0_",
            "rdata_lane1": "rdata1_",
            "deq_lane0": "deq0_",
            "deq_lane1": "deq1_",
        }[channel]
        return prefix + field_name
    if channel == "uncache_req":
        return "uncache_req_ready" if field_name == "ready" else None
    if channel == "uncache_resp":
        return "uncache_" + field_name
    if channel == "dcache":
        return "dcache_" + field_name
    if channel == "sbuffer_req0":
        return "sbuffer_req0_" + field_name
    if channel == "sbuffer_req1":
        return "sbuffer_req1_" + field_name
    if channel == "writeback":
        return "writeback_" + field_name
    if channel == "sbuffer_ctrl":
        return "sbuffer_resp_empty" if field_name == "resp_empty" else None
    if channel == "ptr_ext":
        return field_name if field_name.startswith(("rdata_ptr", "deq_ptr")) else None
    if channel == "counts":
        return "valid_cnt" if field_name == "valid_cnt" else None
    if channel == "vsq_head_rob":
        return field_name
    if channel == "unalign_queue":
        return "uq_" + field_name
    return None


def _build_input_maps() -> tuple[
    dict[str, tuple[str, str]], dict[tuple[str, str], str]
]:
    attr_to_cf: dict[str, tuple[str, str]] = {}
    cf_to_attr: dict[tuple[str, str], str] = {}
    for channel, fields in CHANNEL_PORTS.items():
        for field_name, spec in fields.items():
            if spec.direction != "in" or spec.pin == "clock":
                continue
            attr = _input_attr(channel, field_name)
            if attr is None or attr not in INPUT_WIDTHS:
                raise PortMapError(
                    f"input field {channel}.{field_name} ({spec.pin}) has no "
                    "DeqInputs attribute mapping"
                )
            attr_to_cf[attr] = (channel, field_name)
            cf_to_attr[(channel, field_name)] = attr
    missing = sorted(set(INPUT_WIDTHS) - set(attr_to_cf))
    if missing:
        raise PortMapError(
            "DeqInputs attributes not mapped to DUT pins: " + ", ".join(missing)
        )
    return attr_to_cf, cf_to_attr


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-cycle snapshot captured by the single monitor path."""

    tick: int
    raw: Mapping[str, int]
    channels: Mapping[str, Mapping[str, int]]
    inputs: DeqInputs
    outputs: Mapping[str, Mapping[str, int]]


class DeqInputDriver(SignalDriver[DeqInputs]):
    """Single owner driver for all DeqModule input pins (except clock).

    The DUT inputs are mostly level-driven upstream fields plus downstream
    ready/response inputs; there is no single request acceptance handshake.
    drive_state applies a fully validated DeqInputs snapshot atomically.
    send is the Toffee Driver entry point and awaits the next rising edge
    after applying the state.
    """

    def __init__(self, port_map: DUTPortMap, clock: Any):
        self.port_map = port_map
        self.clock = clock
        self._attr_to_signal: dict[str, Any] = {}
        self._attr_to_pin: dict[str, str] = {}
        for channel, fields in CHANNEL_PORTS.items():
            for field_name, spec in fields.items():
                if spec.direction != "in" or spec.pin == "clock":
                    continue
                attr = _input_attr(channel, field_name)
                if attr is None:
                    continue
                self._attr_to_signal[attr] = port_map.bundle(channel)[field_name]
                self._attr_to_pin[attr] = spec.pin
        missing = sorted(set(INPUT_WIDTHS) - set(self._attr_to_signal))
        if missing:
            raise PortMapError(
                "driver missing input fields: " + ", ".join(missing)
            )
        self.current_inputs: DeqInputs | None = None
        super().__init__(
            (self._attr_to_signal[attr] for attr in sorted(self._attr_to_signal)),
            name="deq_input_driver",
        )

    def drive_state(self, request: DeqInputs) -> None:
        if not isinstance(request, DeqInputs):
            raise TypeError("DeqInputDriver expects a DeqInputs transaction")
        request.validate()
        values = request.as_pin_values()
        for attr, value in values.items():
            width = INPUT_WIDTHS[attr]
            if not 0 <= value < (1 << width):
                raise ValueError(
                    f"driver value for {attr} does not fit {width} bits"
                )
        for attr in sorted(values):
            write_signal(
                self._attr_to_signal[attr],
                values[attr],
                f"deq_inputs.{attr}",
            )
        self.current_inputs = request

    async def send(self, request: DeqInputs):
        self.drive_state(request)
        return await RisingEdge(self.clock)


class DeqMonitor(SamplingMonitor):
    """Single-owner monitor capturing an immutable same-cycle snapshot.

    Wraps Toffee SamplingMonitor on RisingEdge(clock); capture reads all
    channels through the validated Bundle port map synchronously and returns
    a CycleSnapshot.  The environment consumes this one stream for comparison
    and coverage sampling so no second consumer competes for monitor data.
    """

    def __init__(self, trigger: Any, *, capture: Any, delivery: str = "lossless",
                 capacity: int = 1024):
        super().__init__(trigger, capture=capture, delivery=delivery,
                         capacity=capacity)


class TransactionHandle:
    """Handle for one offered transaction with distinct lifecycle waits.

    The obligation ledger is updated from the independent reference model's
    event stream after every same-cycle snapshot comparison.  This handle
    never fabricates expected values or completions:

    * offered  - the request entered the DUT (model offer event).
    * accepted - the handshake edge occurred (explicit accept event, or a
      completion event that implies acceptance for single-fire paths).
    * response - the first explicit response or completion event; for CBO a
      dcache response precedes writeback completion, while for NC/MMIO/Sbuffer
      the completion (idResp/writeback/fire) is the response event.
    * completed - the completion event was observed.
    * finish   - env.finish() settles all offered/accepted/completed/
      cancelled/outstanding counts and rejects outstanding obligations.
    """

    def __init__(
        self,
        env: "DeqModuleEnv",
        uid: str,
        kind: str,
        txn: Any,
        offer_event: LedgerEvent,
    ) -> None:
        self.env = env
        self.uid = uid
        self.kind = kind
        self.txn = txn
        self.offer_event = offer_event
        self._auto_cleared = False

    @property
    def state(self) -> str:
        return self.env.checker.ledger.state_of(self.uid)

    @property
    def events(self) -> tuple[LedgerEvent, ...]:
        return self.env.checker.ledger.history_for(self.uid)

    @property
    def record(self):
        return self.env.checker.ledger.record(self.uid)

    @property
    def cancelled(self) -> bool:
        return self.state == "cancelled"

    @property
    def acceptance_event(self) -> LedgerEvent | None:
        events = self.events
        for event in events:
            if event.action == "accept":
                return event
        for event in events:
            if event.action == "complete":
                # Single-fire paths record completion directly from offered;
                # the completion edge is also the acceptance handshake.
                return event
        return None

    @property
    def response_event(self) -> LedgerEvent | None:
        for event in self.events:
            if event.action in ("response", "complete"):
                return event
        return None

    @property
    def completion_event(self) -> LedgerEvent | None:
        for event in self.events:
            if event.action == "complete":
                return event
        return None

    @property
    def accepted(self) -> bool:
        return self.acceptance_event is not None

    @property
    def completed(self) -> bool:
        return self.completion_event is not None

    def _check_cycle_budget(self, timeout_cycles: int) -> None:
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")

    async def wait_accepted(self, timeout_cycles: int = 20) -> LedgerEvent:
        """Advance the DUT until the acceptance handshake edge is recorded."""
        self._check_cycle_budget(timeout_cycles)
        for attempt in range(timeout_cycles + 1):
            event = self.acceptance_event
            if event is not None:
                return event
            if self.cancelled:
                raise TransactionCancelledError(
                    f"transaction {self.uid} ({self.kind}) was cancelled "
                    "before acceptance"
                )
            if attempt == timeout_cycles:
                break
            await self.env.step(1)
        raise AcceptanceTimeoutError(
            f"transaction {self.uid} ({self.kind}) was not accepted within "
            f"{timeout_cycles} cycles; state={self.state}"
        )

    async def wait_response(self, timeout_cycles: int = 20) -> LedgerEvent:
        """Advance until a response or completion event is recorded."""
        self._check_cycle_budget(timeout_cycles)
        for attempt in range(timeout_cycles + 1):
            event = self.response_event
            if event is not None:
                return event
            if self.cancelled:
                raise TransactionCancelledError(
                    f"transaction {self.uid} ({self.kind}) was cancelled "
                    "before a response"
                )
            if attempt == timeout_cycles:
                break
            await self.env.step(1)
        raise ResponseTimeoutError(
            f"transaction {self.uid} ({self.kind}) had no response/completion "
            f"within {timeout_cycles} cycles; state={self.state}"
        )

    async def wait_completed(self, timeout_cycles: int = 20) -> LedgerEvent:
        """Advance until the completion event is recorded."""
        self._check_cycle_budget(timeout_cycles)
        for attempt in range(timeout_cycles + 1):
            event = self.completion_event
            if event is not None:
                return event
            if self.cancelled:
                raise TransactionCancelledError(
                    f"transaction {self.uid} ({self.kind}) was cancelled "
                    "before completion"
                )
            if attempt == timeout_cycles:
                break
            await self.env.step(1)
        raise CompletionTimeoutError(
            f"transaction {self.uid} ({self.kind}) did not complete within "
            f"{timeout_cycles} cycles; state={self.state}"
        )


class DeqModuleEnv:
    """Transaction environment bound to one real native DeqModule DUT."""

    def __init__(
        self,
        dut: Any,
        *,
        backend: Any | None = None,
        checker: DeqChecker | None = None,
        name: str = "DeqModule",
    ) -> None:
        self.dut = dut
        self.name = name
        self.port_map = bind_port_map(dut)
        self._attr_to_cf, self._cf_to_attr = _build_input_maps()
        self._pin_to_cf = {
            spec.pin: (channel, field_name)
            for channel, fields in CHANNEL_PORTS.items()
            for field_name, spec in fields.items()
        }
        self._raw_map: dict[str, tuple[str, str]] = {}
        for raw_key, pin in coverage.RAW_PIN_SPECS.items():
            if pin not in self._pin_to_cf:
                raise PortMapError(
                    f"coverage raw pin {pin!r} is not present in CHANNEL_PORTS"
                )
            self._raw_map[raw_key] = self._pin_to_cf[pin]

        self.backend = backend
        self._owns_backend = backend is None
        self.checker = checker or DeqChecker(name=name)
        self._inputs = DeqInputs()
        self.driver = DeqInputDriver(self.port_map, dut.clock)
        self.monitor = DeqMonitor(
            RisingEdge(dut.clock),
            capture=self._capture_snapshot,
            delivery="lossless",
            capacity=1024,
        )
        reset_clock = (
            self.backend.clock if self.backend is not None else dut.GetXClock()
        )
        self.reset_group = coverage.bind_reset_group(dut, clock=reset_clock)
        self.snapshot_groups = coverage.create_snapshot_groups(prefix=name)
        self.aux_group = coverage.create_auxiliary_group()
        self.execution: Execution | None = None
        self._consumer_task: asyncio.Task[None] | None = None
        self._consumer_error: BaseException | None = None
        self._processed_tick = -1
        self._processed_event = asyncio.Event()
        self._checker_enabled = False
        self._last_snapshot: CycleSnapshot | None = None
        self._handles: dict[str, TransactionHandle] = {}
        self._active = False

    async def __aenter__(self) -> "DeqModuleEnv":
        """Enter and start this environment as an async context manager."""
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        """Release components, Execution and any owned backend on exit."""
        await self.aclose(close_execution=True)

    def make_execution(self) -> Execution:
        """Create the single Execution that owns timing and all components."""
        if self.backend is None:
            self.dut.InitClock("clock")
            self.backend = XCommClockBackend(self.dut.GetXClock())
        return Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=[self.reset_group],
        )

    async def start(self) -> "DeqModuleEnv":
        """Convenience entry: create, enter and initialize the Execution."""
        if self._active:
            raise RuntimeError("DeqModuleEnv is already started")
        execution = self.make_execution()
        await execution.__aenter__()
        try:
            await self.start_in(execution)
        except BaseException:
            await self.aclose(close_execution=True)
            raise
        return self

    async def start_in(self, execution: Execution) -> "DeqModuleEnv":
        """Initialize an already-entered Execution owned by the fixture."""
        if self._active:
            raise RuntimeError("DeqModuleEnv is already started")
        self.execution = execution
        try:
            input_pins = [
                pin
                for pin, spec in self.port_map.pin_specs.items()
                if spec.direction == "in"
            ]
            output_pins = [
                pin
                for pin, spec in self.port_map.pin_specs.items()
                if spec.direction == "out"
            ]
            non_clock_inputs = [pin for pin in input_pins if pin != "clock"]
            self.port_map.ownership.claim(
                "xclock_backend", ["clock"], role="driver"
            )
            self.port_map.ownership.claim(
                "deq_input_driver", non_clock_inputs, role="driver"
            )
            self.port_map.ownership.claim(
                "deq_monitor", output_pins, role="monitor"
            )
            self.port_map.ownership.assert_all_inputs_driven()

            self._consumer_task = asyncio.create_task(
                self._consume(), name="deqmodule-monitor-consumer"
            )
            self._inputs = DeqInputs(reset=1)
            self.driver.drive_state(self._inputs)
            await self._step_raw(2)
            self._inputs = self._inputs.updated(reset=0)
            self.driver.drive_state(self._inputs)
            await self._step_raw(1)
            self.checker.reset_model()
            self._checker_enabled = True
            self._active = True
            return self
        except BaseException:
            await self._stop_consumer()
            self.execution = None
            raise

    async def _stop_consumer(self) -> None:
        if self._consumer_task is not None:
            task = self._consumer_task
            self._consumer_task = None
            if not task.done():
                task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except BaseException:
                pass

    async def aclose(self, *, close_execution: bool = True) -> None:
        self._active = False
        self._checker_enabled = False
        await self._stop_consumer()
        if close_execution and self.execution is not None:
            execution = self.execution
            self.execution = None
            await execution.__aexit__(None, None, None)
        else:
            self.execution = None
        if self._owns_backend and self.backend is not None:
            self.backend.close()
        if self._consumer_error is not None:
            error = self._consumer_error
            self._consumer_error = None
            raise error

    def _capture_snapshot(self, event: Any) -> CycleSnapshot:
        channels = self.port_map.sample_all()
        raw = {
            key: channels[channel][field_name]
            for key, (channel, field_name) in self._raw_map.items()
        }
        input_values = {
            attr: channels[channel][field_name]
            for attr, (channel, field_name) in self._attr_to_cf.items()
        }
        inputs = DeqInputs(**input_values)
        outputs = {
            channel: {
                field_name: channels[channel][field_name]
                for field_name, spec in fields.items()
                if spec.direction == "out"
            }
            for channel, fields in CHANNEL_PORTS.items()
        }
        return CycleSnapshot(
            tick=int(getattr(event, "tick", 0)),
            raw=raw,
            channels=channels,
            inputs=inputs,
            outputs=outputs,
        )

    async def _consume(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                snapshot: CycleSnapshot = transfer.value
                self._last_snapshot = snapshot
                if self._checker_enabled:
                    self.checker.check_cycle(snapshot)
                    coverage.sample_formal_snapshot(
                        self.snapshot_groups,
                        snapshot.raw,
                        metadata={"tick": snapshot.tick},
                    )
                self._processed_tick = snapshot.tick
                self._processed_event.set()
        except asyncio.CancelledError:
            raise
        except BaseException as exc:
            self._consumer_error = exc
            self._processed_event.set()


    async def _wait_processed(self, target_tick: int) -> None:
        while True:
            if self._consumer_error is not None:
                error = self._consumer_error
                self._consumer_error = None
                raise error
            if self._processed_tick >= target_tick:
                return
            self._processed_event.clear()
            if self._processed_tick >= target_tick:
                return
            if self._consumer_error is not None:
                error = self._consumer_error
                self._consumer_error = None
                raise error
            await self._processed_event.wait()

    async def _step_raw(self, cycles: int) -> None:
        event = await ClockCycles(self.dut.clock, cycles)
        await self._wait_processed(int(getattr(event, "tick", 0)))
        self._apply_transaction_lifecycle()

    async def step(self, cycles: int = 1) -> None:
        """Advance the DUT by explicit rising clock cycles via Execution."""
        if not self._active or self.execution is None:
            raise RuntimeError("DeqModuleEnv is not active")
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        await self._step_raw(cycles)

    async def reset(self, cycles: int = 2) -> None:
        """Apply asynchronous reset, release it, and observe the result.

        Upstream rdata/deq transaction fields are cleared to idle while
        validated environment controls are preserved, so reset does not leave
        a stale committed entry that would immediately re-offer after release.
        Outstanding obligations receive model cancel events through the same
        snapshot/checker path.
        """
        if cycles <= 0:
            raise ValueError("reset cycles must be positive")
        idle_txn = {name: 0 for name in TRANSACTION_RDATA_FIELDS}
        idle_txn.update({name: 0 for name in TRANSACTION_DEQ_FIELDS})
        self.drive(self._inputs.updated(reset=1, **idle_txn))
        await self.step(cycles)
        self.drive(self._inputs.updated(reset=0, **idle_txn))
        await self.step(1)

    def drive(self, inputs: DeqInputs) -> None:
        """Apply a complete validated input state without advancing time."""
        self.driver.drive_state(inputs)
        self._inputs = inputs

    async def drive_and_step(self, inputs: DeqInputs, cycles: int = 1) -> None:
        self.drive(inputs)
        await self.step(cycles)

    async def update_inputs(self, cycles: int = 1, **changes: Any) -> None:
        """Update selected input fields, then advance the given cycles."""
        self.drive(self._inputs.updated(**changes))
        await self.step(cycles)

    @property
    def inputs(self) -> DeqInputs:
        return self._inputs

    @property
    def last_snapshot(self) -> CycleSnapshot | None:
        return self._last_snapshot

    @property
    def handles(self) -> Mapping[str, TransactionHandle]:
        """Read-only view of transaction handles created through offer()."""
        return MappingProxyType(dict(self._handles))

    @property
    def controls(self) -> EnvControls:
        """Current validated downstream/context input state."""
        return EnvControls.from_inputs(self._inputs)

    def set_controls(
        self, controls: EnvControls | None = None, **changes: Any
    ) -> EnvControls:
        """Apply validated environment controls without advancing time.

        Unknown keys or out-of-width values raise instead of defaulting to
        zero.  Passing a complete EnvControls replaces all control fields;
        keyword changes update only the named fields.
        """
        if controls is not None:
            if not isinstance(controls, EnvControls):
                raise TypeError("controls must be an EnvControls instance")
            controls.validate()
            if changes:
                controls = controls.updated(**changes)
            result = controls
        else:
            if not changes:
                raise ValueError("set_controls requires controls or changes")
            result = self.controls.updated(**changes)
        result.validate()
        self.drive(self._inputs.updated(**result.as_dict()))
        return result

    async def pulse_controls(self, cycles: int = 1, **changes: Any) -> CycleSnapshot | None:
        """Hold changed controls for the given cycles, then restore them.

        The pulse is driven and advanced only through the environment's single
        Execution; tests do not touch physical pins or call Execution directly.
        """
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        current = self.controls
        self.set_controls(**changes)
        try:
            await self.step(cycles)
        finally:
            restore = {name: getattr(current, name) for name in changes}
            self.set_controls(**restore)
        return self._last_snapshot

    def _rdata_idle_fields(self) -> dict[str, int]:
        return {name: 0 for name in TRANSACTION_RDATA_FIELDS}

    def _inputs_match_txn(self, txn: Any) -> bool:
        txn_fields = txn.input_fields()
        return all(
            getattr(self._inputs, name) == value
            for name, value in txn_fields.items()
            if name in TRANSACTION_RDATA_FIELDS
        )

    def _apply_transaction_lifecycle(self) -> None:
        """Release upstream request fields once a transaction is consumed.

        Stores are consumed into EnterSbufferQueue at the offer edge, so their
        rdata fields are returned to idle right after the offer is recorded.
        Uncache/CBO payloads are combinational from rdata during their flow and
        are released only after completion/cancel.  This prevents finish() or
        later waits from re-offering the same still-driven entry.
        """
        if not self._handles:
            return
        rdata_idle = self._rdata_idle_fields()
        for handle in list(self._handles.values()):
            if handle._auto_cleared:
                continue
            release = False
            if handle.kind == "sbuffer_req":
                release = handle.offer_event is not None
            elif handle.kind in ("uncache", "cbo"):
                release = handle.completed or handle.cancelled
            if not release:
                continue
            if self._inputs_match_txn(handle.txn):
                self.drive(self._inputs.updated(**rdata_idle))
            handle._auto_cleared = True

    def _check_rdata_offer_order(self, txn: Any) -> None:
        fsm_outstanding = [
            record
            for record in self.checker.ledger.outstanding()
            if record.kind in ("uncache", "cbo")
        ]
        if fsm_outstanding:
            detail = ", ".join(
                f"{record.uid}({record.kind},{record.state})"
                for record in fsm_outstanding
            )
            raise TransactionOrderError(
                "cannot offer rdata transaction while uncache/CBO input is "
                f"still held for outstanding obligation(s): {detail}; "
                "complete or cancel them first"
            )

    async def offer(
        self, txn: Any, *, timeout_cycles: int = 4
    ) -> TransactionHandle:
        """Offer one validated request transaction and return its handle.

        Only advances through the environment's single Execution until the
        independent model records the offer event (the request entering the
        DUT).  It does not wait for acceptance/completion; use the returned
        handle's wait_accepted/wait_response/wait_completed methods.
        """
        if not self._active or self.execution is None:
            raise RuntimeError("DeqModuleEnv is not active")
        if not isinstance(
            txn, (CacheableStoreTxn, UncacheRequestTxn, CboRequestTxn)
        ):
            raise TypeError(
                "offer expects CacheableStoreTxn, UncacheRequestTxn or "
                f"CboRequestTxn, got {type(txn).__name__}"
            )
        txn.validate()
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        self._check_rdata_offer_order(txn)
        ledger = self.checker.ledger
        before_uids = set(ledger.uids())
        before_index = len(ledger.history)
        new_inputs = self._inputs.updated(reset=0, **txn.input_fields())
        self.drive(new_inputs)
        for _ in range(timeout_cycles):
            await self.step(1)
            for event in ledger.history_since(before_index):
                if (
                    event.action == "offer"
                    and event.kind == txn.kind
                    and event.uid not in before_uids
                ):
                    handle = TransactionHandle(
                        self, event.uid, txn.kind, txn, event
                    )
                    self._handles[event.uid] = handle
                    self._apply_transaction_lifecycle()
                    return handle
        raise OfferTimeoutError(
            f"transaction {txn.kind} was not offered within {timeout_cycles} "
            f"cycles; inputs={txn.input_fields()}; "
            f"ledger={ledger.counts()}"
        )

    async def apply_deq(
        self,
        txn: DeqTransaction,
        *,
        cycles: int = 1,
        hold: bool = False,
    ) -> CycleSnapshot | None:
        """Drive deq-side credit entries and advance via the environment.

        Deq entries are combinational inputs whose observable effects include
        io_sqDeqCnt/io_deqPtrExtNext/io_fromUnalignQueue_ready and the credit
        update at the next edge.  By default the deq fields return to idle
        after the requested cycles so the same entry is not consumed twice;
        pass hold=True to keep them driven.
        """
        if not self._active or self.execution is None:
            raise RuntimeError("DeqModuleEnv is not active")
        if not isinstance(txn, DeqTransaction):
            raise TypeError(
                f"apply_deq expects DeqTransaction, got {type(txn).__name__}"
            )
        txn.validate()
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        self.drive(self._inputs.updated(reset=0, **txn.input_fields()))
        try:
            await self.step(cycles)
            return self._last_snapshot
        finally:
            if not hold:
                idle_deq = {name: 0 for name in TRANSACTION_DEQ_FIELDS}
                self.drive(self._inputs.updated(**idle_deq))

    async def finish(
        self,
        *,
        timeout_cycles: int = 20,
        observe_cycles: int = 2,
        require_offer: bool = False,
        require_accept: bool = False,
    ) -> dict[str, int]:
        """Settle outstanding obligations without inventing responses.

        Only autonomous DUT progress is observed (no input, reset or response
        changes).  If obligations remain after the bounded timeout/observation
        window, the checker raises OutstandingObligationError.
        """
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        remaining = timeout_cycles
        while self.checker.ledger.outstanding() and remaining > 0:
            await self.step(1)
            remaining -= 1
        if observe_cycles:
            await self.step(observe_cycles)
        return self.checker.finish(
            timeout_cycles=timeout_cycles,
            observe_cycles=observe_cycles,
            require_offer=require_offer,
            require_accept=require_accept,
        )
