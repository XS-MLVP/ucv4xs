"""Channel-oriented Toffee Bundle bindings for the slice2 DUT.

The binding layer owns the mapping from transaction-facing field names to the
generated physical pins.  It validates the generated pin metadata at runtime
instead of assuming that a missing or changed port is benign.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from toffee import Bundle


Direction = Literal["in", "out"]


class PortBindingError(RuntimeError):
    """Raised when generated DUT pins do not match the declared binding."""


@dataclass(frozen=True)
class PortSpec:
    """One physical DUT pin and the channel that owns it."""

    field: str
    port: str
    direction: Direction
    width: int
    owner: str


@dataclass(frozen=True)
class ChannelSpec:
    """One transaction channel split into input and output bundles."""

    name: str
    inputs: tuple[PortSpec, ...]
    outputs: tuple[PortSpec, ...]


@dataclass(frozen=True)
class BoundChannel:
    """Input and output Bundles for one channel."""

    name: str
    inputs: Bundle | None
    outputs: Bundle | None


def _channel(
    name: str,
    *,
    input_fields: tuple[tuple[str, str, int], ...] = (),
    output_fields: tuple[tuple[str, str, int], ...] = (),
) -> ChannelSpec:
    """Build one channel specification from ``(field, suffix, width)`` rows."""
    owner = f"channel:{name}"
    inputs = tuple(
        PortSpec(field, port, "in", width, owner)
        for field, port, width in input_fields
    )
    outputs = tuple(
        PortSpec(field, port, "out", width, owner)
        for field, port, width in output_fields
    )
    return ChannelSpec(name, inputs, outputs)


def _field_rows(
    prefix: str,
    fields: tuple[tuple[str, str, int], ...],
) -> tuple[tuple[str, str, int], ...]:
    return tuple((field, f"{prefix}_{suffix}", width) for field, suffix, width in fields)


def _channel_with_prefix(
    name: str,
    prefix: str,
    *,
    input_fields: tuple[tuple[str, str, int], ...] = (),
    output_fields: tuple[tuple[str, str, int], ...] = (),
) -> ChannelSpec:
    return _channel(
        name,
        input_fields=_field_rows(prefix, input_fields),
        output_fields=_field_rows(prefix, output_fields),
    )


def _build_channel_specs() -> tuple[ChannelSpec, ...]:
    """Declare every exported slice2 pin exactly once."""
    channels: list[ChannelSpec] = [
        _channel(
            "clock_reset",
            input_fields=(
                ("clock", "clock", 1),
                ("reset", "reset", 1),
            ),
        ),
        _channel_with_prefix(
            "in_a",
            "io_in_a",
            input_fields=(
                ("valid", "valid", 1),
                ("opcode", "bits_opcode", 4),
                ("param", "bits_param", 3),
                ("size", "bits_size", 3),
                ("source", "bits_source", 8),
                ("address", "bits_address", 48),
                ("user_reqSource", "bits_user_reqSource", 5),
                ("user_alias", "bits_user_alias", 2),
                ("user_vaddr", "bits_user_vaddr", 44),
                ("user_needHint", "bits_user_needHint", 1),
                ("echo_isKeyword", "bits_echo_isKeyword", 1),
                ("corrupt", "bits_corrupt", 1),
            ),
            output_fields=(("ready", "ready", 1),),
        ),
        _channel_with_prefix(
            "in_b",
            "io_in_b",
            input_fields=(("ready", "ready", 1),),
            output_fields=(
                ("valid", "valid", 1),
                ("opcode", "bits_opcode", 3),
                ("param", "bits_param", 2),
                ("address", "bits_address", 48),
                ("data", "bits_data", 256),
            ),
        ),
        _channel_with_prefix(
            "in_c",
            "io_in_c",
            input_fields=(
                ("valid", "valid", 1),
                ("opcode", "bits_opcode", 3),
                ("param", "bits_param", 3),
                ("size", "bits_size", 3),
                ("source", "bits_source", 8),
                ("address", "bits_address", 48),
                ("data", "bits_data", 256),
                ("corrupt", "bits_corrupt", 1),
            ),
            output_fields=(("ready", "ready", 1),),
        ),
        _channel_with_prefix(
            "in_d",
            "io_in_d",
            input_fields=(("ready", "ready", 1),),
            output_fields=(
                ("valid", "valid", 1),
                ("opcode", "bits_opcode", 4),
                ("param", "bits_param", 2),
                ("source", "bits_source", 8),
                ("sink", "bits_sink", 8),
                ("denied", "bits_denied", 1),
                ("echo_isKeyword", "bits_echo_isKeyword", 1),
                ("data", "bits_data", 256),
                ("corrupt", "bits_corrupt", 1),
            ),
        ),
        _channel_with_prefix(
            "in_e",
            "io_in_e",
            input_fields=(
                ("valid", "valid", 1),
                ("sink", "bits_sink", 8),
            ),
        ),
        _channel_with_prefix(
            "l1_hint",
            "io_l1Hint",
            input_fields=(("ready", "ready", 1),),
            output_fields=(
                ("valid", "valid", 1),
                ("sourceId", "bits_sourceId", 8),
                ("isKeyword", "bits_isKeyword", 1),
                ("hasData", "bits_hasData", 1),
                ("isDcache", "bits_isDcache", 1),
            ),
        ),
        _channel_with_prefix(
            "prefetch_train",
            "io_prefetch_train",
            output_fields=(
                ("valid", "valid", 1),
                ("tag", "bits_tag", 32),
                ("set", "bits_set", 10),
                ("needT", "bits_needT", 1),
                ("source", "bits_source", 8),
                ("vaddr", "bits_vaddr", 44),
                ("hit", "bits_hit", 1),
                ("prefetched", "bits_prefetched", 1),
                ("pfsource", "bits_pfsource", 4),
                ("reqsource", "bits_reqsource", 5),
                ("evict_tag", "bits_evict_tag", 32),
                ("evict_set", "bits_evict_set", 10),
                ("cdp_vpn_train_valid", "bits_cdp_vpn_train_valid", 1),
                ("cdp_filter_train_hit", "bits_cdp_filter_train_hit", 1),
                ("cdp_filter_train_evict", "bits_cdp_filter_train_evict", 1),
                ("is_cdp_train", "bits_is_cdp_train", 1),
                ("is_other_train", "bits_is_other_train", 1),
            ),
        ),
        _channel_with_prefix(
            "prefetch_req",
            "io_prefetch_req",
            input_fields=(
                ("valid", "valid", 1),
                ("tag", "bits_tag", 32),
                ("set", "bits_set", 10),
                ("vaddr", "bits_vaddr", 44),
                ("needT", "bits_needT", 1),
                ("source", "bits_source", 8),
                ("pfSource", "bits_pfSource", 5),
                ("cdpPfDepth", "bits_cdpPfDepth", 2),
            ),
            output_fields=(("ready", "ready", 1),),
        ),
        _channel_with_prefix(
            "prefetch_resp",
            "io_prefetch_resp",
            input_fields=(("ready", "ready", 1),),
            output_fields=(("valid", "valid", 1),),
        ),
        _channel_with_prefix(
            "status",
            "io",
            output_fields=(
                ("dataRefill_valid", "dataRefill_valid", 1),
                ("dataRefill_latency", "dataRefill_bits_latency", 16),
                ("error_valid", "error_valid", 1),
                ("error_bits_valid", "error_bits_valid", 1),
                ("error_address", "error_bits_address", 46),
                ("l2Miss", "l2Miss", 1),
            ),
        ),
        _channel_with_prefix(
            "out_tx_req",
            "io_out_tx_req",
            input_fields=(("ready", "ready", 1),),
            output_fields=(
                ("valid", "valid", 1),
                ("qos", "bits_qos", 4),
                ("txnID", "bits_txnID", 12),
                ("returnNID", "bits_returnNID", 11),
                ("stashNIDValid", "bits_stashNIDValid", 1),
                ("returnTxnID", "bits_returnTxnID", 12),
                ("opcode", "bits_opcode", 7),
                ("addr", "bits_addr", 48),
                ("ns", "bits_ns", 1),
                ("likelyshared", "bits_likelyshared", 1),
                ("allowRetry", "bits_allowRetry", 1),
                ("order", "bits_order", 2),
                ("pCrdType", "bits_pCrdType", 4),
                ("memAttr_allocate", "bits_memAttr_allocate", 1),
                ("memAttr_cacheable", "bits_memAttr_cacheable", 1),
                ("memAttr_device", "bits_memAttr_device", 1),
                ("memAttr_ewa", "bits_memAttr_ewa", 1),
                ("snpAttr", "bits_snpAttr", 1),
                ("lpIDWithPadding", "bits_lpIDWithPadding", 8),
                ("snoopMe", "bits_snoopMe", 1),
                ("expCompAck", "bits_expCompAck", 1),
                ("tagOp", "bits_tagOp", 2),
                ("traceTag", "bits_traceTag", 1),
                ("mpam_perfMonGroup", "bits_mpam_perfMonGroup", 1),
                ("mpam_partID", "bits_mpam_partID", 9),
                ("mpam_mpamNS", "bits_mpam_mpamNS", 1),
                ("rsvdc", "bits_rsvdc", 4),
            ),
        ),
        _channel_with_prefix(
            "out_tx_rsp",
            "io_out_tx_rsp",
            input_fields=(("ready", "ready", 1),),
            output_fields=(
                ("valid", "valid", 1),
                ("qos", "bits_qos", 4),
                ("tgtID", "bits_tgtID", 11),
                ("txnID", "bits_txnID", 12),
                ("opcode", "bits_opcode", 5),
                ("respErr", "bits_respErr", 2),
                ("resp", "bits_resp", 3),
                ("fwdState", "bits_fwdState", 3),
                ("cBusy", "bits_cBusy", 3),
                ("dbID", "bits_dbID", 12),
                ("pCrdType", "bits_pCrdType", 4),
                ("tagOp", "bits_tagOp", 2),
                ("traceTag", "bits_traceTag", 1),
            ),
        ),
        _channel_with_prefix(
            "out_tx_dat",
            "io_out_tx_dat",
            input_fields=(("ready", "ready", 1),),
            output_fields=(
                ("valid", "valid", 1),
                ("tgtID", "bits_tgtID", 11),
                ("txnID", "bits_txnID", 12),
                ("homeNID", "bits_homeNID", 11),
                ("opcode", "bits_opcode", 4),
                ("respErr", "bits_respErr", 2),
                ("resp", "bits_resp", 3),
                ("dataSource", "bits_dataSource", 4),
                ("dbID", "bits_dbID", 12),
                ("ccID", "bits_ccID", 2),
                ("dataID", "bits_dataID", 2),
                ("traceTag", "bits_traceTag", 1),
                ("be", "bits_be", 32),
                ("data", "bits_data", 256),
                ("dataCheck", "bits_dataCheck", 32),
                ("poison", "bits_poison", 4),
            ),
        ),
        _channel_with_prefix(
            "out_rx_rsp",
            "io_out_rx_rsp",
            input_fields=(
                ("valid", "valid", 1),
                ("srcID", "bits_srcID", 11),
                ("txnID", "bits_txnID", 12),
                ("opcode", "bits_opcode", 5),
                ("respErr", "bits_respErr", 2),
                ("resp", "bits_resp", 3),
                ("dbID", "bits_dbID", 12),
                ("pCrdType", "bits_pCrdType", 4),
                ("traceTag", "bits_traceTag", 1),
            ),
        ),
        _channel_with_prefix(
            "out_rx_dat",
            "io_out_rx_dat",
            input_fields=(
                ("valid", "valid", 1),
                ("txnID", "bits_txnID", 12),
                ("homeNID", "bits_homeNID", 11),
                ("opcode", "bits_opcode", 4),
                ("respErr", "bits_respErr", 2),
                ("resp", "bits_resp", 3),
                ("dbID", "bits_dbID", 12),
                ("dataID", "bits_dataID", 2),
                ("traceTag", "bits_traceTag", 1),
                ("data", "bits_data", 256),
                ("dataCheck", "bits_dataCheck", 32),
                ("poison", "bits_poison", 4),
            ),
        ),
        _channel_with_prefix(
            "out_rx_snp",
            "io_out_rx_snp",
            input_fields=(
                ("valid", "valid", 1),
                ("qos", "bits_qos", 4),
                ("srcID", "bits_srcID", 11),
                ("txnID", "bits_txnID", 12),
                ("fwdNID", "bits_fwdNID", 11),
                ("fwdTxnID", "bits_fwdTxnID", 12),
                ("opcode", "bits_opcode", 5),
                ("addr", "bits_addr", 45),
                ("ns", "bits_ns", 1),
                ("doNotGoToSD", "bits_doNotGoToSD", 1),
                ("retToSrc", "bits_retToSrc", 1),
                ("traceTag", "bits_traceTag", 1),
                ("mpam_perfMonGroup", "bits_mpam_perfMonGroup", 1),
                ("mpam_partID", "bits_mpam_partID", 9),
                ("mpam_mpamNS", "bits_mpam_mpamNS", 1),
            ),
            output_fields=(("ready", "ready", 1),),
        ),
        _channel_with_prefix(
            "cdp_triggers",
            "io_cdp_triggers",
            output_fields=(
                ("valid", "valid", 1),
                ("data", "bits_data", 512),
                ("pfDepth", "bits_pfDepth", 2),
                ("pfSource", "bits_pfSource", 4),
                ("isHit", "bits_isHit", 1),
            ),
        ),
    ]

    for index in range(16):
        prefix = f"io_pCrd_{index}"
        channels.append(
            _channel_with_prefix(
                f"pCrd_{index}",
                prefix,
                input_fields=(("grant", "grant", 1),),
                output_fields=(
                    ("query_valid", "query_valid", 1),
                    ("query_pCrdType", "query_bits_pCrdType", 4),
                    ("query_srcID", "query_bits_srcID", 11),
                ),
            )
        )

    perf_fields = tuple(
        (f"perf_{index}", f"perf_{index}_value", 6)
        for index in (0, 1, *range(3, 17))
    )
    channels.append(_channel_with_prefix("perf", "io", output_fields=perf_fields))

    sram_fields: list[tuple[str, str, int]] = []
    for bank in range(18):
        bank_prefix = "sigFromSrams_bore" if bank == 0 else f"sigFromSrams_bore_{bank}"
        for suffix in (
            "ram_hold",
            "ram_bypass",
            "ram_bp_clken",
            "ram_aux_clk",
            "ram_aux_ckbp",
            "ram_mcp_hold",
            "cgen",
        ):
            sram_fields.append((f"bank{bank}_{suffix}", f"{bank_prefix}_{suffix}", 1))
    channels.append(
        _channel("sram_control", input_fields=tuple(sram_fields))
    )

    channels.append(
        _channel_with_prefix(
            "bore",
            "boreChildrenBd_bore",
            input_fields=(
                ("array", "array", 7),
                ("all", "all", 1),
                ("req", "req", 1),
                ("writeen", "writeen", 1),
                ("be", "be", 8),
                ("addr", "addr", 13),
                ("indata", "indata", 148),
                ("readen", "readen", 1),
                ("addr_rd", "addr_rd", 13),
            ),
            output_fields=(
                ("ack", "ack", 1),
                ("outdata", "outdata", 148),
            ),
        )
    )
    return tuple(channels)


CHANNEL_SPECS: tuple[ChannelSpec, ...] = _build_channel_specs()
PORT_SPECS: tuple[PortSpec, ...] = tuple(
    spec for channel in CHANNEL_SPECS for spec in (*channel.inputs, *channel.outputs)
)
PORT_BY_NAME = {spec.port: spec for spec in PORT_SPECS}


def _validate_declared_ownership() -> None:
    if len(PORT_BY_NAME) != len(PORT_SPECS):
        duplicates = sorted(
            port for port in PORT_BY_NAME if sum(p.port == port for p in PORT_SPECS) > 1
        )
        raise PortBindingError(f"physical ports have multiple owners: {duplicates}")


_validate_declared_ownership()


def _actual_direction(pin: object) -> Direction:
    is_in = bool(getattr(pin, "IsInIO")())
    is_out = bool(getattr(pin, "IsOutIO")())
    if is_in == is_out:
        raise PortBindingError(
            f"pin direction is not a unique input/output: {pin!r} "
            f"(is_in={is_in}, is_out={is_out})"
        )
    return "in" if is_in else "out"


def _actual_width(pin: object) -> int:
    # Picker represents scalar XData pins with width 0; Bundle exposes them as
    # one-bit LogicValue values.
    width = int(getattr(pin, "W")())
    if width == 0:
        return 1
    if width < 0:
        raise PortBindingError(f"pin reports invalid width {width}: {pin!r}")
    return width


def _validate_pin(dut: object, spec: PortSpec) -> object:
    if not hasattr(dut, spec.port):
        raise PortBindingError(
            f"{spec.owner} requires missing physical port {spec.port!r}"
        )
    pin = getattr(dut, spec.port)
    actual_direction = _actual_direction(pin)
    if actual_direction != spec.direction:
        raise PortBindingError(
            f"{spec.owner} expects {spec.port} as {spec.direction}, "
            f"generated metadata reports {actual_direction}"
        )
    actual_width = _actual_width(pin)
    if actual_width != spec.width:
        raise PortBindingError(
            f"{spec.owner} expects {spec.port} width {spec.width}, "
            f"generated metadata reports {actual_width}"
        )
    return pin


def _validate_complete_port_set(dut: object) -> None:
    """Reject unbound generated XData pins as well as missing declared pins."""
    actual: set[str] = set()
    for name, value in vars(dut).items():
        if (
            name.startswith("_")
            or not hasattr(value, "W")
            or not hasattr(value, "IsInIO")
            or not hasattr(value, "IsOutIO")
        ):
            continue
        actual.add(name)
    declared = set(PORT_BY_NAME)
    missing = sorted(declared - actual)
    extra = sorted(actual - declared)
    if missing or extra:
        raise PortBindingError(
            f"generated port set differs from binding (missing={missing}, extra={extra})"
        )


def _bind_direction(
    dut: object,
    channel: ChannelSpec,
    direction: Direction,
    specs: tuple[PortSpec, ...],
) -> Bundle | None:
    if not specs:
        return None
    schema = {spec.field: spec.port for spec in specs}
    return Bundle.bind(
        dut,
        schema,
        path=f"slice2.{channel.name}.{direction}",
    )


class Slice2Bundles:
    """Own the complete, validated physical pin mapping for one DUT instance."""

    def __init__(self, dut: object) -> None:
        _validate_complete_port_set(dut)
        pins: dict[str, object] = {}
        for spec in PORT_SPECS:
            pins[spec.port] = _validate_pin(dut, spec)

        bound: dict[str, BoundChannel] = {}
        for channel in CHANNEL_SPECS:
            bound[channel.name] = BoundChannel(
                name=channel.name,
                inputs=_bind_direction(dut, channel, "in", channel.inputs),
                outputs=_bind_direction(dut, channel, "out", channel.outputs),
            )
        self._channels = bound
        self._pins = pins

    def pin(self, port: str) -> object:
        """Return a validated generated pin for environment-only wiring."""
        try:
            return self._pins[port]
        except KeyError as exc:
            raise KeyError(f"unknown slice2 physical port {port!r}") from exc

    def channel(self, name: str) -> BoundChannel:
        """Return the one validated binding for ``name``."""
        try:
            return self._channels[name]
        except KeyError as exc:
            raise KeyError(f"unknown slice2 channel {name!r}") from exc

    @property
    def channel_names(self) -> tuple[str, ...]:
        return tuple(self._channels)

    def summary(self) -> tuple[tuple[str, int, int], ...]:
        """Return ``(channel, input_count, output_count)`` for audits."""
        return tuple(
            (
                channel.name,
                len(channel.inputs),
                len(channel.outputs),
            )
            for channel in CHANNEL_SPECS
        )
