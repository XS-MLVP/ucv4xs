"""Rising-edge snapshot monitor for TLBFA.

A Toffee SamplingMonitor captures immutable Bundle snapshots at every stable
rising edge; the unique env consumer decodes them and uses the same snapshot
for model comparison and functional coverage classification.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from toffee import RisingEdge, SamplingMonitor

from .bundle import PORT_SPECS, SAMPLE_GROUPS


def _field_widths(group: str) -> dict[str, int]:
    return {
        spec.field: spec.width
        for spec in PORT_SPECS
        if spec.group == group
    }


RESULT_FIELDS = tuple(_field_widths("result").keys())
RESULT_WIDTHS = _field_widths("result")
TOUCH_WIDTHS = {"valid": 1, "bits": 6}


class ObservationDecodeError(RuntimeError):
    """Raised when a sampled value has X/Z or a mismatched width."""


@dataclass(frozen=True)
class RawSnapshot:
    tick: int | None
    result: object
    touch: object
    inputs: dict[str, object]


@dataclass(frozen=True)
class DecodedSnapshot:
    tick: int | None
    outputs: dict[str, int]
    inputs: dict[str, dict[str, int]]
    widths: dict[str, int] = field(default_factory=dict)


def _int_field(
    bundle_value,
    field: str,
    width: int,
    widths: dict[str, int] | None = None,
    *,
    strict_width: bool = True,
    width_key: str | None = None,
) -> int:
    try:
        logic = bundle_value[field]
    except Exception as exc:
        raise ObservationDecodeError(f"snapshot missing field {field!r}: {exc}") from exc
    actual_width = getattr(logic, "width", None)
    if actual_width is not None:
        sampled_width = int(actual_width)
        if widths is not None:
            widths[width_key or field] = sampled_width
        if strict_width and sampled_width != width:
            raise ObservationDecodeError(
                f"field {field!r} sampled width {sampled_width}, expected {width}"
            )
    elif strict_width:
        raise ObservationDecodeError(f"field {field!r} exposes no sampled width")
    try:
        return int(logic.as_int())
    except Exception as exc:  # X/Z is never silently converted to zero.
        raise ObservationDecodeError(f"field {field!r} is not a known 0/1 value: {exc}") from exc


def decode_snapshot(raw: RawSnapshot) -> DecodedSnapshot:
    outputs: dict[str, int] = {}
    sampled_widths: dict[str, int] = {}
    for field, width in RESULT_WIDTHS.items():
        outputs[field] = _int_field(
            raw.result, field, width, sampled_widths, strict_width=False
        )
    outputs["touch_valid"] = _int_field(
        raw.touch,
        "valid",
        TOUCH_WIDTHS["valid"],
        sampled_widths,
        strict_width=False,
        width_key="touch_valid",
    )
    outputs["touch_bits"] = _int_field(
        raw.touch,
        "bits",
        TOUCH_WIDTHS["bits"],
        sampled_widths,
        strict_width=False,
        width_key="touch_bits",
    )

    inputs: dict[str, dict[str, int]] = {}
    for group in SAMPLE_GROUPS:
        input_widths = _field_widths(group) if group != "pfclear" else {"pf_clear": 1}
        if group == "context":
            from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import Context
            input_widths = Context._WIDTHS
        elif group == "lookup":
            input_widths = {"valid": 1, "vpn": 38, "s2xlate": 2}
        elif group == "sfence":
            from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import SfenceRequest
            input_widths = SfenceRequest._WIDTHS
        elif group == "fill":
            from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import FILL_SCALAR_WIDTHS, FillRequest
            input_widths = {"valid": 1, "wayIdx": 6, "s2xlate": 2, **FILL_SCALAR_WIDTHS}
            for i in range(8):
                input_widths[f"s1_ppn_low_{i}"] = 3
                input_widths[f"s1_valididx_{i}"] = 1
                input_widths[f"s1_pteidx_{i}"] = 1
        snap = raw.inputs[group]
        values = {}
        for field, width in input_widths.items():
            if field in snap:
                values[field] = _int_field(snap, field, width)
        inputs[group] = values
    return DecodedSnapshot(
        tick=raw.tick, outputs=outputs, inputs=inputs, widths=sampled_widths
    )


class TLBFAMonitor(SamplingMonitor):
    """Toffee SamplingMonitor specialized for TLBFA snapshot capture/decoding."""

    def __init__(self, dut, ports):
        self.dut = dut
        self.ports = ports
        super().__init__(
            RisingEdge(dut.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=256,
        )

    def _capture(self, event) -> RawSnapshot:
        return RawSnapshot(
            tick=getattr(event, "tick", None),
            result=self.ports.result.sample(),
            touch=self.ports.touch.sample(),
            inputs={
                group: getattr(self.ports, group).sample()
                for group in SAMPLE_GROUPS
            },
        )

    async def recv_decoded(self) -> DecodedSnapshot:
        transfer = await self.recv()
        decoded = decode_snapshot(transfer.value)
        if decoded.tick is None:
            decoded = DecodedSnapshot(
                tick=getattr(transfer.event, "tick", None),
                outputs=decoded.outputs,
                inputs=decoded.inputs,
                widths=decoded.widths,
            )
        return decoded
