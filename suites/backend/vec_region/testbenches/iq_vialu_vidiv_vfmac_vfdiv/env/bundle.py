"""Toffee Bundle port layer for IssueQueueVialuVidivVfmacVfdiv.

This module binds the *actual* exported pins of the native DUT to named Toffee
``Bundle`` groups.  It owns four design checks that the environment stage
depends on:

* every declared leaf resolves to a real pin (a missing pin raises);
* every declared leaf width matches the real pin width (``Field`` enforces it);
* the schema covers every exported port exactly once (an uncovered or repeated
  pin raises);
* each leaf is claimed by exactly one driver/monitor owner, so a second claim
  is a hard error instead of a silent double drive.

The bundle is a live view only: it does not model the DUT, does not read
internal state, and does not invent fields that the frozen export does not
have.  Widths and names mirror ``dut/IssueQueueVialuVidivVfmacVfdiv/__init__.py``
and the port/observation tables in
``docs/spec/design/IssueQueueVialuVidivVfmacVfdiv.md`` (OP-01..OP-08 govern the
deliberately cropped observation fields; they are bound at their real width and
never widened here).
"""

from collections.abc import Iterator, Mapping

from toffee import Bundle, Field

__all__ = [
    "EXPECTED_PIN_COUNT",
    "PORT_SCHEMA",
    "PortMapError",
    "PortOwnership",
    "build_port_bundles",
    "build_validated_ports",
    "flat_bus",
    "flat_fields",
    "flat_schema",
    "scan_actual_pins",
]

# The frozen top has 173 input + 55 output = 228 flat pins.
EXPECTED_PIN_COUNT = 228


class PortMapError(RuntimeError):
    """Raised when the Bundle schema and the real export disagree."""


def _enq_fields(index: int) -> dict[str, Field]:
    """Real 40-pin enqueue channel for entry ``index`` (valid + payload)."""
    prefix = f"in_enq_{index}_"
    return {
        "valid": Field(prefix + "valid", 1),
        "fuType": Field(prefix + "bits_fuType", 32),
        "opcode": Field(prefix + "bits_opcode", 12),
        "vm": Field(prefix + "bits_vm", 1),
        "src12Rev": Field(prefix + "bits_src12Rev", 1),
        "vtype_illegal": Field(prefix + "bits_vtype_illegal", 1),
        "vtype_vma": Field(prefix + "bits_vtype_vma", 1),
        "vtype_vta": Field(prefix + "bits_vtype_vta", 1),
        "vtype_vsew": Field(prefix + "bits_vtype_vsew", 3),
        "vtype_vlmul": Field(prefix + "bits_vtype_vlmul", 3),
        "srcType_0": Field(prefix + "bits_srcType_0", 4),
        "srcType_1": Field(prefix + "bits_srcType_1", 4),
        "srcType_2": Field(prefix + "bits_srcType_2", 4),
        "v0Ren": Field(prefix + "bits_v0Ren", 1),
        "vlRen": Field(prefix + "bits_vlRen", 1),
        "uopIdx": Field(prefix + "bits_uopIdx", 3),
        "vpWen": Field(prefix + "bits_vpWen", 1),
        "v0Wen": Field(prefix + "bits_v0Wen", 1),
        "selImm": Field(prefix + "bits_selImm", 4),
        "imm": Field(prefix + "bits_imm", 32),
        "frm": Field(prefix + "bits_frm", 3),
        "fflagsWen": Field(prefix + "bits_fflagsWen", 1),
        "vxsatWen": Field(prefix + "bits_vxsatWen", 1),
        "latency": Field(prefix + "bits_latency", 3),
        "robIdx_flag": Field(prefix + "bits_robIdx_flag", 1),
        "robIdx_value": Field(prefix + "bits_robIdx_value", 8),
        "robIdx_isFormer": Field(prefix + "bits_robIdx_isFormer", 1),
        "chanelIdx": Field(prefix + "bits_chanelIdx", 3),
        "psrc_0": Field(prefix + "bits_psrc_0", 8),
        "psrc_1": Field(prefix + "bits_psrc_1", 8),
        "psrc_2": Field(prefix + "bits_psrc_2", 8),
        "psrcV0": Field(prefix + "bits_psrcV0", 5),
        "psrcVl": Field(prefix + "bits_psrcVl", 5),
        "pdest": Field(prefix + "bits_pdest", 8),
        "pdestV0": Field(prefix + "bits_pdestV0", 5),
        "srcState_0": Field(prefix + "bits_srcState_0", 1),
        "srcState_1": Field(prefix + "bits_srcState_1", 1),
        "srcState_2": Field(prefix + "bits_srcState_2", 1),
        "srcStateV0": Field(prefix + "bits_srcStateV0", 1),
        "srcStateVl": Field(prefix + "bits_srcStateVl", 1),
    }


def _wakeup_gp_fields() -> dict[str, dict[str, Field]]:
    return {
        f"wakeup{index}": {
            "wen": Field(f"in_wakeup_gpWbVec_{index}_wen", 1),
            "pdest": Field(f"in_wakeup_gpWbVec_{index}_pdest", 8),
        }
        for index in range(9)
    }


def _wakeup_fp_fields() -> dict[str, dict[str, Field]]:
    return {
        f"wakeup{index}": {
            "wen": Field(f"in_wakeup_fpWbVec_{index}_wen", 1),
            "pdest": Field(f"in_wakeup_fpWbVec_{index}_pdest", 8),
            "delay": Field(f"in_wakeup_fpWbVec_{index}_delay", 2),
        }
        for index in range(7)
    }


def _wakeup_v0_fields() -> dict[str, dict[str, Field]]:
    return {
        f"wakeup{index}": {
            "wen": Field(f"in_wakeup_v0WbVec_{index}_wen", 1),
            "pdest": Field(f"in_wakeup_v0WbVec_{index}_pdest", 5),
        }
        for index in range(7)
    }


def _wakeup_vl_fields() -> dict[str, dict[str, Field]]:
    return {
        "wakeup0": {
            "wen": Field("in_wakeup_vlWb0Vec_0_wen", 1),
            "pdest": Field("in_wakeup_vlWb0Vec_0_pdest", 5),
        }
    }


def _wakeup_vp_fields() -> dict[str, dict[str, Field]]:
    return {
        f"wakeup{index}": {
            "wen": Field(f"in_wakeup_vpWbM3Vec_{index}_wen", 1),
            "pdest": Field(f"in_wakeup_vpWbM3Vec_{index}_pdest", 7),
            "delay": Field(f"in_wakeup_vpWbM3Vec_{index}_delay", 2),
        }
        for index in range(7)
    }


# Ordered channel -> {direction, owner, fields}. ``owner`` names the single
# component allowed to claim the channel; the driver/monitor stages reuse the
# same names.  Nested mappings become nested Bundles at bind time.
PORT_SCHEMA: tuple[tuple[str, dict], ...] = (
    (
        "clock_reset",
        {
            "direction": "input",
            "owner": "harness.clock_reset",
            "fields": {"clock": Field("clock", 1), "reset": Field("reset", 1)},
        },
    ),
    (
        "flush",
        {
            "direction": "input",
            "owner": "driver.flush",
            "fields": {
                "valid": Field("in_flush_valid", 1),
                "level": Field("in_flush_bits_level", 1),
                "robIdx_flag": Field("in_flush_bits_robIdx_flag", 1),
                "robIdx_value": Field("in_flush_bits_robIdx_value", 8),
                "robIdx_isFormer": Field("in_flush_bits_robIdx_isFormer", 1),
            },
        },
    ),
    (
        "enq0",
        {"direction": "input", "owner": "driver.enq0", "fields": _enq_fields(0)},
    ),
    (
        "enq1",
        {"direction": "input", "owner": "driver.enq1", "fields": _enq_fields(1)},
    ),
    (
        "response",
        {
            "direction": "input",
            "owner": "driver.response",
            "fields": {
                "is0_fail": Field("in_resps_is0_0_fail", 1),
                "is0_success": Field("in_resps_is0_0_success", 1),
                "is1_fail": Field("in_resps_is1_0_fail", 1),
                "is1_success": Field("in_resps_is1_0_success", 1),
            },
        },
    ),
    (
        "busy_in",
        {
            "direction": "input",
            "owner": "driver.busy_in",
            "fields": {
                "vp_read": Field(
                    "in_fromWbFuBusyTable_vpWbFuBusyTableRead_0", 12
                ),
                "v0_read": Field(
                    "in_fromWbFuBusyTable_v0WbFuBusyTableRead_0", 12
                ),
                "vp_normal_block": Field(
                    "in_fromWbFuBusyTable_vpCtrlBlockRead_0_normalFuBlock", 1
                ),
                "vp_nonfixed_block": Field(
                    "in_fromWbFuBusyTable_vpCtrlBlockRead_0_nonFixedLatFuBlock", 1
                ),
                "v0_normal_block": Field(
                    "in_fromWbFuBusyTable_v0CtrlBlockRead_0_normalFuBlock", 1
                ),
                "v0_nonfixed_block": Field(
                    "in_fromWbFuBusyTable_v0CtrlBlockRead_0_nonFixedLatFuBlock", 1
                ),
            },
        },
    ),
    (
        "wakeup_gp",
        {"direction": "input", "owner": "driver.wakeup", "fields": _wakeup_gp_fields()},
    ),
    (
        "wakeup_fp",
        {"direction": "input", "owner": "driver.wakeup", "fields": _wakeup_fp_fields()},
    ),
    (
        "wakeup_v0",
        {"direction": "input", "owner": "driver.wakeup", "fields": _wakeup_v0_fields()},
    ),
    (
        "wakeup_vl",
        {"direction": "input", "owner": "driver.wakeup", "fields": _wakeup_vl_fields()},
    ),
    (
        "wakeup_vp",
        {"direction": "input", "owner": "driver.wakeup", "fields": _wakeup_vp_fields()},
    ),
    (
        "issue",
        {
            "direction": "output",
            "owner": "monitor.issue",
            "fields": {
                "valid": Field("out_deq_0_valid", 1),
                "fuType": Field("out_deq_0_bits_fuType", 32),
                "opcode": Field("out_deq_0_bits_opcode", 12),
                "robIdx_flag": Field("out_deq_0_bits_robIdx_flag", 1),
                "robIdx_value": Field("out_deq_0_bits_robIdx_value", 8),
                "robIdx_isFormer": Field("out_deq_0_bits_robIdx_isFormer", 1),
                "chanelIdx": Field("out_deq_0_bits_chanelIdx", 3),
                "uopIdx": Field("out_deq_0_bits_uopIdx", 3),
                "gpRen_0": Field("out_deq_0_bits_gpRen_0", 1),
                "gpRen_1": Field("out_deq_0_bits_gpRen_1", 1),
                "gpRen_2": Field("out_deq_0_bits_gpRen_2", 1),
                "fpRen_0": Field("out_deq_0_bits_fpRen_0", 1),
                "fpRen_1": Field("out_deq_0_bits_fpRen_1", 1),
                "fpRen_2": Field("out_deq_0_bits_fpRen_2", 1),
                "vpRen_0": Field("out_deq_0_bits_vpRen_0", 1),
                "vpRen_1": Field("out_deq_0_bits_vpRen_1", 1),
                "vpRen_2": Field("out_deq_0_bits_vpRen_2", 1),
                "psrc_0": Field("out_deq_0_bits_psrc_0", 8),
                "psrc_1": Field("out_deq_0_bits_psrc_1", 8),
                "psrc_2": Field("out_deq_0_bits_psrc_2", 8),
                "psrcV0_valid": Field("out_deq_0_bits_psrcV0_valid", 1),
                "psrcV0_bits": Field("out_deq_0_bits_psrcV0_bits", 5),
                "psrcVl_valid": Field("out_deq_0_bits_psrcVl_valid", 1),
                "psrcVl_bits": Field("out_deq_0_bits_psrcVl_bits", 5),
                "imm": Field("out_deq_0_bits_imm", 5),
                "immType": Field("out_deq_0_bits_immType", 4),
                "bypassDelay_0": Field("out_deq_0_bits_bypassDelay_0", 2),
                "bypassDelay_1": Field("out_deq_0_bits_bypassDelay_1", 2),
                "bypassDelay_2": Field("out_deq_0_bits_bypassDelay_2", 2),
                "bypassSource_0_idx": Field(
                    "out_deq_0_bits_bypassSource_0_idx", 4
                ),
                "bypassSource_1_idx": Field(
                    "out_deq_0_bits_bypassSource_1_idx", 4
                ),
                "bypassSource_2_idx": Field(
                    "out_deq_0_bits_bypassSource_2_idx", 4
                ),
                "vpWen": Field("out_deq_0_bits_vpWen", 1),
                "pdest": Field("out_deq_0_bits_pdest", 8),
                "v0Wen": Field("out_deq_0_bits_v0Wen", 1),
                "pdestV0": Field("out_deq_0_bits_pdestV0", 5),
                "fflagsWen": Field("out_deq_0_bits_fflagsWen", 1),
                "vxsatWen": Field("out_deq_0_bits_vxsatWen", 1),
                "latency": Field("out_deq_0_bits_latency", 3),
                "vm": Field("out_deq_0_bits_vm", 1),
                "src12Rev": Field("out_deq_0_bits_src12Rev", 1),
                "frm": Field("out_deq_0_bits_frm", 3),
                "vtype_illegal": Field("out_deq_0_bits_vtype_illegal", 1),
                "vtype_vma": Field("out_deq_0_bits_vtype_vma", 1),
                "vtype_vta": Field("out_deq_0_bits_vtype_vta", 1),
                "vtype_vsew": Field("out_deq_0_bits_vtype_vsew", 3),
                "vtype_vlmul": Field("out_deq_0_bits_vtype_vlmul", 3),
            },
        },
    ),
    (
        "busy_out",
        {
            "direction": "output",
            "owner": "monitor.busy_out",
            "fields": {
                "vp_valid": Field(
                    "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid", 1
                ),
                "vp_bits": Field(
                    "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_bits", 4
                ),
                "vp_nonfixed": Field(
                    "out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0",
                    1,
                ),
                "v0_valid": Field(
                    "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_valid", 1
                ),
                "v0_bits": Field(
                    "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_bits", 4
                ),
                "v0_nonfixed": Field(
                    "out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0",
                    1,
                ),
            },
        },
    ),
    (
        "capacity",
        {
            "direction": "output",
            "owner": "monitor.capacity",
            "fields": {
                "canAccept": Field("out_canAccept", 1),
                "validNum": Field("out_validNum", 5),
            },
        },
    ),
)


def flat_fields(
    fields: Mapping, prefix: str = ""
) -> Iterator[tuple[str, Field]]:
    """Yield ``(dotted_name, Field)`` for every leaf in a (possibly nested) schema."""
    for name, value in fields.items():
        path = f"{prefix}{name}"
        if isinstance(value, Field):
            yield path, value
        elif isinstance(value, Mapping):
            yield from flat_fields(value, f"{path}.")
        else:  # pragma: no cover - schema authoring guard
            raise PortMapError(
                f"{path}: schema leaf must be Field or mapping, got {type(value)!r}"
            )


class PortOwnership:
    """Single-owner claim bookkeeping for the Bundle leaves."""

    def __init__(self) -> None:
        self._claims: dict[str, str] = {}

    def claim(self, owner: str, sources) -> None:
        for source in sources:
            previous = self._claims.get(source)
            if previous is not None:
                raise PortMapError(
                    f"port {source!r} already claimed by {previous!r}; "
                    f"{owner!r} would duplicate the drive"
                )
            self._claims[source] = owner

    def owner_of(self, source: str) -> str:
        return self._claims[source]

    @property
    def claims(self) -> Mapping[str, str]:
        return dict(self._claims)


def scan_actual_pins(dut) -> dict[str, bool]:
    """Return ``{pin_name: is_output}`` for the real DUT export."""
    pins: dict[str, bool] = {}
    for name, value in vars(dut).items():
        if not (name == "clock" or name == "reset" or name.startswith("in_") or name.startswith("out_")):
            continue
        if callable(getattr(value, "IsOutIO", None)):
            pins[name] = bool(value.IsOutIO())
    return pins


def _verify_schema_covers_export(dut, schema_leaves: dict[str, str]) -> None:
    actual = scan_actual_pins(dut)
    missing = sorted(set(schema_leaves) - set(actual))
    extra = sorted(set(actual) - set(schema_leaves))
    if missing:
        raise PortMapError(
            f"Bundle schema references pins missing from the DUT export: {missing}"
        )
    if extra:
        raise PortMapError(
            f"DUT export has pins not covered by the Bundle schema: {extra}"
        )
    if len(actual) != EXPECTED_PIN_COUNT:
        raise PortMapError(
            f"expected {EXPECTED_PIN_COUNT} flat pins, export exposes {len(actual)}"
        )


def _verify_direction(dut, schema_direction: dict[str, str]) -> None:
    actual = scan_actual_pins(dut)
    for source, direction in schema_direction.items():
        is_output = actual[source]
        if (direction == "output") != is_output:
            raise PortMapError(
                f"port {source!r} is declared {direction} but export direction is "
                f"{'output' if is_output else 'input'}"
            )


def flat_schema(direction: str, *, exclude=()) -> dict[str, Field]:
    """Return a flat ``{group__field: Field}`` schema for a pin direction.

    Nested Bundle leaves are flattened with ``__`` between group and field and
    ``_`` inside the leaf path.  ``exclude`` removes specific flat names (the
    clock is driven by XClock, not by the transaction driver).
    """
    schema: dict[str, Field] = {}
    for group, spec in PORT_SCHEMA:
        if spec["direction"] != direction:
            continue
        for path, field in flat_fields(spec["fields"], group + "__"):
            name = path.replace(".", "_")
            if name in exclude:
                continue
            schema[name] = field
    return schema


def flat_bus(
    dut, direction: str, *, path: str | None = None, exclude=()
) -> tuple[Bundle, dict[str, Field]]:
    """Bind a flat Bundle over all pins of one direction (clock excluded aside)."""
    schema = flat_schema(direction, exclude=exclude)
    return Bundle.bind(dut, schema, path=path or f"{direction}_bus"), schema


def build_port_bundles(dut) -> dict[str, Bundle]:
    """Bind every channel to the real pins, rejecting duplicates/missing pins."""
    bundles: dict[str, Bundle] = {}
    seen: dict[str, str] = {}
    for group, spec in PORT_SCHEMA:
        bundle = Bundle.bind(dut, spec["fields"], path=group)
        bundles[group] = bundle
        for path, field in flat_fields(spec["fields"]):
            source = field.source
            if source in seen:
                raise PortMapError(
                    f"port {source!r} appears in both {seen[source]!r} and {group!r}"
                )
            seen[source] = group
    return bundles


def build_validated_ports(dut) -> tuple[dict[str, Bundle], PortOwnership]:
    """Build, direction-check, completeness-check and claim the port layer."""
    schema_leaves: dict[str, str] = {}
    schema_direction: dict[str, str] = {}
    for group, spec in PORT_SCHEMA:
        for path, field in flat_fields(spec["fields"]):
            source = field.source
            if source in schema_leaves:
                raise PortMapError(
                    f"port {source!r} declared twice ({schema_leaves[source]!r}, {group!r})"
                )
            schema_leaves[source] = group
            schema_direction[source] = spec["direction"]

    if len(schema_leaves) != EXPECTED_PIN_COUNT:
        raise PortMapError(
            f"schema declares {len(schema_leaves)} pins, expected {EXPECTED_PIN_COUNT}"
        )

    _verify_schema_covers_export(dut, schema_leaves)
    _verify_direction(dut, schema_direction)

    bundles = build_port_bundles(dut)

    ownership = PortOwnership()
    for group, spec in PORT_SCHEMA:
        ownership.claim(
            spec["owner"], [field.source for _, field in flat_fields(spec["fields"])]
        )

    return bundles, ownership
