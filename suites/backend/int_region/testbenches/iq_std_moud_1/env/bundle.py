"""Port bindings for the real IssueQueueStdMoud_1 Picker DUT."""

from __future__ import annotations

import json
from typing import Any

from toffee import Bundle, Field


def _validate_metadata_leaves(
    dut: Any,
    node: dict[str, Any],
    source_parts: tuple[str, ...] = (),
) -> None:
    if node.get("_") is True:
        source = "_".join(source_parts)
        if not hasattr(dut, source):
            raise ValueError(f"port metadata leaf {source!r} is missing on DUT")
        return
    for name, child in node.items():
        if name in {"_", "Pin", "High", "Low"}:
            continue
        if isinstance(child, dict):
            _validate_metadata_leaves(dut, child, source_parts + (name,))


def validate_port_metadata(dut: Any) -> None:
    """Validate every metadata leaf, including sparse named-array indices."""
    metadata = json.loads(dut.xcfg.Metadata("ports"))
    _validate_metadata_leaves(dut, metadata)


INPUT_WIDTHS: dict[str, int] = {
    "reset": 1,
    "io_flush_valid": 1,
    "io_flush_bits_level": 1,
    "io_flush_bits_robIdx_flag": 1,
    "io_flush_bits_robIdx_value": 8,
    "io_flush_bits_robIdx_isFormer": 1,
    "io_og0Resp_0_failed": 1,
    "io_s0Resp_0_failed": 1,
    "io_s1Resp_0_failed": 1,
    "io_s1Resp_0_finalSuccess": 1,
    "io_wakeupFromWB_0_valid": 1,
    "io_wakeupFromWB_0_bits_rfWen": 1,
    "io_wakeupFromWB_0_bits_pdest": 8,
    "io_og0Cancel_0": 1,
    "io_og0Cancel_2": 1,
    "io_og0Cancel_4": 1,
    "io_og0Cancel_6": 1,
    "io_og0Cancel_7": 1,
    "io_og0Cancel_8": 1,
    "io_og0Cancel_16": 1,
    "io_og0Cancel_17": 1,
    "io_og0Cancel_18": 1,
    "io_og0Cancel_19": 1,
    "io_ldCancel_0_ld2Cancel": 1,
    "io_ldCancel_1_ld2Cancel": 1,
    "io_ldCancel_2_ld2Cancel": 1,
}

for _port in (0, 1):
    INPUT_WIDTHS.update(
        {
            f"io_enq_{_port}_valid": 1,
            f"io_enq_{_port}_bits_isRVC": 1,
            f"io_enq_{_port}_bits_srcType_0": 4,
            f"io_enq_{_port}_bits_fuType": 32,
            f"io_enq_{_port}_bits_fuOpType": 12,
            f"io_enq_{_port}_bits_robIdx_flag": 1,
            f"io_enq_{_port}_bits_robIdx_value": 8,
            f"io_enq_{_port}_bits_robIdx_isFormer": 1,
            f"io_enq_{_port}_bits_chanelIdx": 3,
            f"io_enq_{_port}_bits_psrc_0": 8,
            f"io_enq_{_port}_bits_srcState_0": 1,
            f"io_enq_{_port}_bits_srcLoadDependency_0_0": 2,
            f"io_enq_{_port}_bits_srcLoadDependency_0_1": 2,
            f"io_enq_{_port}_bits_srcLoadDependency_0_2": 2,
            f"io_enq_{_port}_bits_useRegCache_0": 1,
            f"io_enq_{_port}_bits_regCacheIdx_0": 6,
            f"io_enq_{_port}_bits_sqIdx_first_flag": 1,
            f"io_enq_{_port}_bits_sqIdx_second_flag": 1,
            f"io_enq_{_port}_bits_sqIdx_value": 6,
        }
    )

for _iq in range(9):
    INPUT_WIDTHS.update(
        {
            f"io_wakeupFromIQ_{_iq}_bits_rfWen": 1,
            f"io_wakeupFromIQ_{_iq}_bits_pdest": 8,
            f"io_wakeupFromIQ_{_iq}_bits_rcDest": 6,
        }
    )
for _iq in range(6):
    INPUT_WIDTHS[f"io_wakeupFromIQ_{_iq}_bits_is0Lat"] = 1

INPUT_WIDTHS.update(
    {
        "io_wakeupFromIQDelayed_0_bits_rfWen": 1,
        "io_wakeupFromIQDelayed_0_bits_pdest": 8,
        "io_wakeupFromIQDelayed_0_bits_is0Lat": 1,
        "io_wakeupFromIQDelayed_0_bits_rcDest": 6,
    }
)

OUTPUT_WIDTHS: dict[str, int] = {
    "io_enq_0_ready": 1,
    "io_wakeupToLRQ_0_valid": 1,
    "io_wakeupToLRQ_0_bits_sqIdx_first_flag": 1,
    "io_wakeupToLRQ_0_bits_sqIdx_second_flag": 1,
    "io_wakeupToLRQ_0_bits_sqIdx_value": 6,
    "io_deqDelay_0_valid": 1,
    "io_deqDelay_0_bits_rcIdx_0": 6,
    "io_deqDelay_0_bits_fuType": 32,
    "io_deqDelay_0_bits_robIdx_flag": 1,
    "io_deqDelay_0_bits_robIdx_value": 8,
    "io_deqDelay_0_bits_robIdx_isFormer": 1,
    "io_deqDelay_0_bits_chanelIdx": 3,
    "io_deqDelay_0_bits_rfBankRen_0_0": 1,
    "io_deqDelay_0_bits_rfBankRen_0_1": 1,
    "io_deqDelay_0_bits_rfBankRen_0_2": 1,
    "io_deqDelay_0_bits_rfBankRen_0_3": 1,
    "io_deqDelay_0_bits_fpRen_0": 1,
    "io_deqDelay_0_bits_dataSources_0_value": 4,
    "io_deqDelay_0_bits_exuSources_0_value": 4,
    "io_deqDelay_0_bits_loadDependency_0": 2,
    "io_deqDelay_0_bits_loadDependency_1": 2,
    "io_deqDelay_0_bits_loadDependency_2": 2,
    "io_deqOg1Payload_0_isRVC": 1,
    "io_deqOg1Payload_0_fuOpType": 12,
    "io_deqOg1Payload_0_psrc_0": 8,
    "io_deqOg1Payload_0_sqIdx_first_flag": 1,
    "io_deqOg1Payload_0_sqIdx_second_flag": 1,
    "io_deqOg1Payload_0_sqIdx_value": 6,
}


CONTROL_PREFIXES = (
    "io_wakeup",
    "io_og0Cancel",
    "io_ldCancel",
    "io_flush",
    "io_og0Resp",
    "io_s0Resp",
    "io_s1Resp",
)


class IssueQueueInputs:
    """Explicit input binding with zeroed defaults for every controlled pin."""

    def __init__(self, dut: Any):
        validate_port_metadata(dut)
        self._widths = dict(INPUT_WIDTHS)
        self.control_names: list[str] = []
        for name in dir(dut):
            if not name.startswith(CONTROL_PREFIXES) or name in self._widths:
                continue
            pin = getattr(dut, name)
            if callable(getattr(pin, "IsInIO", None)) and pin.IsInIO():
                self._widths[name] = max(1, int(pin.mWidth))
                self.control_names.append(name)
        self._bundle = Bundle.bind(
            dut,
            {
                name: Field(name, width=width)
                for name, width in self._widths.items()
            },
        )
        for name in self._widths:
            getattr(dut, name).AsImmWrite()
        self._values = {name: 0 for name in self._widths}

    def drive(self, **updates: int) -> None:
        unknown = set(updates) - set(self._widths)
        if unknown:
            raise KeyError(f"unknown input fields: {sorted(unknown)}")
        values = {name: 0 for name in self._widths}
        values.update(updates)
        self._bundle.drive(values)
        self._values = values

    def current(self) -> dict[str, int]:
        return dict(self._values)


class IssueQueueOutputs:
    """Explicit binding for every exported output field."""

    def __init__(self, dut: Any):
        validate_port_metadata(dut)
        self._bundle = Bundle.bind(
            dut,
            {
                name: Field(name, width=width)
                for name, width in OUTPUT_WIDTHS.items()
            },
        )

    def sample(self) -> dict[str, int]:
        snapshot = self._bundle.sample().as_dict()
        result: dict[str, int] = {}
        for name, value in snapshot.items():
            converted = value.as_int() if hasattr(value, "as_int") else value
            result[name] = int(converted)
        return result
