"""Real-port bindings and metadata validation for the Slice native DUT."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Bundle

from suites.cache.l2.dut.slice0 import xsp


class PortContractError(RuntimeError):
    """The compiled DUT metadata disagrees with the staged RTL port contract."""


@dataclass(frozen=True)
class PortSpec:
    """One physical DUT pin and its staged-RTL direction/width."""

    port: str
    width: int
    direction: str


@dataclass(frozen=True)
class ChannelBinding:
    """One logical Bundle over a non-overlapping set of physical pins."""

    name: str
    bundle: Bundle
    specs: Mapping[str, PortSpec]


def _single(port: str, width: int, direction: str) -> dict[str, PortSpec]:
    return {"value": PortSpec(port, width, direction)}


def _group(
    prefix: str,
    direction: str,
    fields: Mapping[str, int],
) -> dict[str, PortSpec]:
    return {
        local_name: PortSpec(f"{prefix}{local_name}", int(width), direction)
        for local_name, width in fields.items()
    }


def _channel_specs() -> dict[str, dict[str, PortSpec]]:
    channels: dict[str, dict[str, PortSpec]] = {
        "clock_reset": {
            "clock": PortSpec("clock", 1, "in"),
            "reset": PortSpec("reset", 1, "in"),
        },
        "a_input": _group(
            "io_in_a_",
            "in",
            {
                "valid": 1,
                "bits_opcode": 4,
                "bits_param": 3,
                "bits_size": 3,
                "bits_source": 8,
                "bits_address": 48,
                "bits_user_reqSource": 5,
                "bits_user_alias": 2,
                "bits_user_vaddr": 44,
                "bits_user_needHint": 1,
                "bits_echo_isKeyword": 1,
                "bits_corrupt": 1,
            },
        ),
        "a_ready": _single("io_in_a_ready", 1, "out"),
        "b_ready": _single("io_in_b_ready", 1, "in"),
        "b_output": _group(
            "io_in_b_",
            "out",
            {
                "valid": 1,
                "bits_opcode": 3,
                "bits_param": 2,
                "bits_address": 48,
                "bits_data": 256,
            },
        ),
        "c_input": _group(
            "io_in_c_",
            "in",
            {
                "valid": 1,
                "bits_opcode": 3,
                "bits_param": 3,
                "bits_size": 3,
                "bits_source": 8,
                "bits_address": 48,
                "bits_data": 256,
                "bits_corrupt": 1,
            },
        ),
        "c_ready": _single("io_in_c_ready", 1, "out"),
        "d_ready": _single("io_in_d_ready", 1, "in"),
        "d_output": _group(
            "io_in_d_",
            "out",
            {
                "valid": 1,
                "bits_opcode": 4,
                "bits_param": 2,
                "bits_source": 8,
                "bits_sink": 8,
                "bits_denied": 1,
                "bits_echo_isKeyword": 1,
                "bits_data": 256,
                "bits_corrupt": 1,
            },
        ),
        "e_input": _group(
            "io_in_e_",
            "in",
            {"valid": 1, "bits_sink": 8},
        ),
        "l1hint_ready": _single("io_l1Hint_ready", 1, "in"),
        "l1hint_output": _group(
            "io_l1Hint_",
            "out",
            {
                "valid": 1,
                "bits_sourceId": 8,
                "bits_isKeyword": 1,
                "bits_hasData": 1,
                "bits_isDcache": 1,
            },
        ),
        "prefetch_train": _group(
            "io_prefetch_train_",
            "out",
            {
                "valid": 1,
                "bits_tag": 32,
                "bits_set": 10,
                "bits_needT": 1,
                "bits_source": 8,
                "bits_vaddr": 44,
                "bits_hit": 1,
                "bits_prefetched": 1,
                "bits_pfsource": 4,
                "bits_reqsource": 5,
                "bits_evict_tag": 32,
                "bits_evict_set": 10,
                "bits_cdp_vpn_train_valid": 1,
                "bits_cdp_filter_train_hit": 1,
                "bits_cdp_filter_train_evict": 1,
                "bits_is_cdp_train": 1,
                "bits_is_other_train": 1,
            },
        ),
        "prefetch_req_ready": _single("io_prefetch_req_ready", 1, "out"),
        "prefetch_req": _group(
            "io_prefetch_req_",
            "in",
            {
                "valid": 1,
                "bits_tag": 32,
                "bits_set": 10,
                "bits_vaddr": 44,
                "bits_needT": 1,
                "bits_source": 8,
                "bits_pfSource": 5,
                "bits_cdpPfDepth": 2,
            },
        ),
        "prefetch_resp_ready": _single("io_prefetch_resp_ready", 1, "in"),
        "prefetch_resp": _group(
            "io_prefetch_resp_",
            "out",
            {"valid": 1},
        ),
        "status_output": {
            "datarefill_valid": PortSpec("io_dataRefill_valid", 1, "out"),
            "datarefill_latency": PortSpec("io_dataRefill_bits_latency", 16, "out"),
            "error_valid": PortSpec("io_error_valid", 1, "out"),
            "error_bits_valid": PortSpec("io_error_bits_valid", 1, "out"),
            "error_bits_address": PortSpec("io_error_bits_address", 46, "out"),
            "l2miss": PortSpec("io_l2Miss", 1, "out"),
        },
        "tx_req_ready": _single("io_out_tx_req_ready", 1, "in"),
        "tx_req": _group(
            "io_out_tx_req_",
            "out",
            {
                "valid": 1,
                "bits_qos": 4,
                "bits_txnID": 12,
                "bits_returnNID": 11,
                "bits_stashNIDValid": 1,
                "bits_returnTxnID": 12,
                "bits_opcode": 7,
                "bits_addr": 48,
                "bits_ns": 1,
                "bits_likelyshared": 1,
                "bits_allowRetry": 1,
                "bits_order": 2,
                "bits_pCrdType": 4,
                "bits_memAttr_allocate": 1,
                "bits_memAttr_cacheable": 1,
                "bits_memAttr_device": 1,
                "bits_memAttr_ewa": 1,
                "bits_snpAttr": 1,
                "bits_lpIDWithPadding": 8,
                "bits_snoopMe": 1,
                "bits_expCompAck": 1,
                "bits_tagOp": 2,
                "bits_traceTag": 1,
                "bits_mpam_perfMonGroup": 1,
                "bits_mpam_partID": 9,
                "bits_mpam_mpamNS": 1,
                "bits_rsvdc": 4,
            },
        ),
        "tx_rsp_ready": _single("io_out_tx_rsp_ready", 1, "in"),
        "tx_rsp": _group(
            "io_out_tx_rsp_",
            "out",
            {
                "valid": 1,
                "bits_qos": 4,
                "bits_tgtID": 11,
                "bits_txnID": 12,
                "bits_opcode": 5,
                "bits_respErr": 2,
                "bits_resp": 3,
                "bits_fwdState": 3,
                "bits_cBusy": 3,
                "bits_dbID": 12,
                "bits_pCrdType": 4,
                "bits_tagOp": 2,
                "bits_traceTag": 1,
            },
        ),
        "tx_dat_ready": _single("io_out_tx_dat_ready", 1, "in"),
        "tx_dat": _group(
            "io_out_tx_dat_",
            "out",
            {
                "valid": 1,
                "bits_tgtID": 11,
                "bits_txnID": 12,
                "bits_homeNID": 11,
                "bits_opcode": 4,
                "bits_respErr": 2,
                "bits_resp": 3,
                "bits_dataSource": 4,
                "bits_dbID": 12,
                "bits_ccID": 2,
                "bits_dataID": 2,
                "bits_traceTag": 1,
                "bits_be": 32,
                "bits_data": 256,
                "bits_dataCheck": 32,
                "bits_poison": 4,
            },
        ),
        "rx_rsp": _group(
            "io_out_rx_rsp_",
            "in",
            {
                "valid": 1,
                "bits_srcID": 11,
                "bits_txnID": 12,
                "bits_opcode": 5,
                "bits_respErr": 2,
                "bits_resp": 3,
                "bits_dbID": 12,
                "bits_pCrdType": 4,
                "bits_traceTag": 1,
            },
        ),
        "rx_dat": _group(
            "io_out_rx_dat_",
            "in",
            {
                "valid": 1,
                "bits_txnID": 12,
                "bits_homeNID": 11,
                "bits_opcode": 4,
                "bits_respErr": 2,
                "bits_resp": 3,
                "bits_dbID": 12,
                "bits_dataID": 2,
                "bits_traceTag": 1,
                "bits_data": 256,
                "bits_dataCheck": 32,
                "bits_poison": 4,
            },
        ),
        "rx_snp_ready": _single("io_out_rx_snp_ready", 1, "out"),
        "rx_snp": _group(
            "io_out_rx_snp_",
            "in",
            {
                "valid": 1,
                "bits_qos": 4,
                "bits_srcID": 11,
                "bits_txnID": 12,
                "bits_fwdNID": 11,
                "bits_fwdTxnID": 12,
                "bits_opcode": 5,
                "bits_addr": 45,
                "bits_ns": 1,
                "bits_doNotGoToSD": 1,
                "bits_retToSrc": 1,
                "bits_traceTag": 1,
                "bits_mpam_perfMonGroup": 1,
                "bits_mpam_partID": 9,
                "bits_mpam_mpamNS": 1,
            },
        ),
        "cdp_triggers": _group(
            "io_cdp_triggers_",
            "out",
            {
                "valid": 1,
                "bits_data": 512,
                "bits_pfDepth": 2,
                "bits_pfSource": 4,
                "bits_isHit": 1,
            },
        ),
        "perf": {
            f"perf_{index}": PortSpec(f"io_perf_{index}_value", 6, "out")
            for index in (0, 1, *range(3, 17))
        },
        "bore_children_input": {
            "array": PortSpec("boreChildrenBd_bore_array", 6, "in"),
            "all": PortSpec("boreChildrenBd_bore_all", 1, "in"),
            "req": PortSpec("boreChildrenBd_bore_req", 1, "in"),
            "writeen": PortSpec("boreChildrenBd_bore_writeen", 1, "in"),
            "be": PortSpec("boreChildrenBd_bore_be", 8, "in"),
            "addr": PortSpec("boreChildrenBd_bore_addr", 13, "in"),
            "indata": PortSpec("boreChildrenBd_bore_indata", 148, "in"),
            "readen": PortSpec("boreChildrenBd_bore_readen", 1, "in"),
            "addr_rd": PortSpec("boreChildrenBd_bore_addr_rd", 13, "in"),
        },
        "bore_children_output": {
            "ack": PortSpec("boreChildrenBd_bore_ack", 1, "out"),
            "outdata": PortSpec("boreChildrenBd_bore_outdata", 148, "out"),
        },
    }

    bore_fields = {
        "ram_hold": 1,
        "ram_bypass": 1,
        "ram_bp_clken": 1,
        "ram_aux_clk": 1,
        "ram_aux_ckbp": 1,
        "ram_mcp_hold": 1,
        "cgen": 1,
    }
    for index in range(18):
        bank = "" if index == 0 else f"_{index}"
        channels[f"sram_bore_{index}"] = _group(
            f"sigFromSrams_bore{bank}_",
            "in",
            bore_fields,
        )

    for index in range(16):
        channels[f"pcrd_{index}_query"] = {
            "valid": PortSpec(f"io_pCrd_{index}_query_valid", 1, "out"),
            "bits_pCrdType": PortSpec(
                f"io_pCrd_{index}_query_bits_pCrdType", 4, "out"
            ),
            "bits_srcID": PortSpec(f"io_pCrd_{index}_query_bits_srcID", 11, "out"),
        }
        channels[f"pcrd_{index}_grant"] = _single(
            f"io_pCrd_{index}_grant", 1, "in"
        )

    return channels


CHANNEL_SPECS = MappingProxyType(_channel_specs())


def _all_port_specs() -> Mapping[str, PortSpec]:
    by_port: dict[str, PortSpec] = {}
    for channel_name, fields in CHANNEL_SPECS.items():
        for local_name, spec in fields.items():
            if spec.port in by_port:
                raise RuntimeError(
                    f"physical pin {spec.port!r} is mapped more than once; "
                    f"second mapping is {channel_name}.{local_name}"
                )
            by_port[spec.port] = spec
    return MappingProxyType(by_port)


PORT_SPECS = _all_port_specs()


def _expected_direction(spec: PortSpec) -> int:
    return xsp.XData.In if spec.direction == "in" else xsp.XData.Out


class SlicePorts:
    """Bind every declared top-level pin once and validate the live metadata."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self._channels: dict[str, ChannelBinding] = {}
        self.port_widths: dict[str, int] = {}
        self.port_directions: dict[str, int] = {}
        self._validate_contract()
        self._bind_all()

    @staticmethod
    def _pin_bits(pin: Any) -> int:
        width = getattr(pin, "W", None)
        if not callable(width):
            raise PortContractError(f"pin {pin!r} has no callable W() width metadata")
        raw_width = int(width())
        # Picker encodes scalar one-bit pins as width zero.
        return 1 if raw_width == 0 else raw_width

    def _validate_pin(self, spec: PortSpec) -> None:
        try:
            pin = getattr(self.dut, spec.port)
        except AttributeError as exc:
            raise PortContractError(f"missing declared DUT port {spec.port}") from exc
        if not hasattr(pin, "mIOType"):
            raise PortContractError(f"DUT attribute {spec.port} is not a native pin")
        actual_width = self._pin_bits(pin)
        actual_direction = int(pin.mIOType)
        expected_direction = int(_expected_direction(spec))
        if actual_width != spec.width:
            raise PortContractError(
                f"port {spec.port} width mismatch: spec={spec.width}, metadata={actual_width}"
            )
        if actual_direction != expected_direction:
            expected_name = spec.direction
            actual_name = "in" if actual_direction == int(xsp.XData.In) else "out/other"
            raise PortContractError(
                f"port {spec.port} direction mismatch: spec={expected_name}, metadata={actual_name}"
            )
        self.port_widths[spec.port] = actual_width
        self.port_directions[spec.port] = actual_direction

    def _validate_contract(self) -> None:
        for spec in PORT_SPECS.values():
            self._validate_pin(spec)

        declared = set(PORT_SPECS)
        actual = {
            name
            for name in dir(self.dut)
            if hasattr(getattr(self.dut, name, None), "mIOType")
        }
        missing_from_contract = sorted(actual - declared)
        missing_from_dut = sorted(declared - actual)
        if missing_from_contract or missing_from_dut:
            details: list[str] = []
            if missing_from_contract:
                details.append(f"unmapped metadata pins={missing_from_contract}")
            if missing_from_dut:
                details.append(f"missing runtime pins={missing_from_dut}")
            raise PortContractError("; ".join(details))

    def _bind_all(self) -> None:
        for name, specs in CHANNEL_SPECS.items():
            schema = {local: spec.port for local, spec in specs.items()}
            self._channels[name] = ChannelBinding(
                name=name,
                bundle=Bundle.bind(self.dut, schema, path=f"slice.{name}"),
                specs=MappingProxyType(dict(specs)),
            )

    def names(self) -> tuple[str, ...]:
        return tuple(self._channels)

    def channel(self, name: str) -> ChannelBinding:
        return self._channels[name]

    def bundle(self, name: str) -> Bundle:
        return self._channels[name].bundle

    def snapshot(self, name: str) -> Any:
        """Return one immutable snapshot, retaining four-state LogicValues."""
        return self._channels[name].bundle.sample()

    def widths(self, name: str | None = None) -> Mapping[str, int]:
        """Return metadata widths, optionally limited to one logical channel."""
        if name is None:
            return MappingProxyType(dict(self.port_widths))
        specs = CHANNEL_SPECS[name]
        return MappingProxyType(
            {local: self.port_widths[spec.port] for local, spec in specs.items()}
        )

    def validate_values(
        self,
        channel: str,
        values: Mapping[str, int],
        *,
        omitted: Mapping[str, int] | None = None,
    ) -> None:
        """Reject unknown, missing, non-integer, or out-of-range channel fields."""
        specs = CHANNEL_SPECS[channel]
        supplied = dict(values)
        if omitted:
            supplied.update(omitted)
        unknown = set(supplied) - set(specs)
        missing = set(specs) - set(supplied)
        if unknown:
            raise KeyError(f"{channel} has unknown fields: {sorted(unknown)}")
        if missing:
            raise KeyError(f"{channel} is missing fields: {sorted(missing)}")
        for field, value in supplied.items():
            width = specs[field].width
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(
                    f"{channel}.{field}={value!r} does not fit {width} bits"
                )

    def pin(self, port_name: str) -> Any:
        """Expose a native object only to infrastructure classes, never tests."""
        if port_name not in PORT_SPECS:
            raise KeyError(f"undeclared physical pin {port_name!r}")
        return getattr(self.dut, port_name)


__all__ = [
    "CHANNEL_SPECS",
    "ChannelBinding",
    "PORT_SPECS",
    "PortContractError",
    "PortSpec",
    "SlicePorts",
]
