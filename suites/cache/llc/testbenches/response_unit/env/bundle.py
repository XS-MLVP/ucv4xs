"""Port schemas and validated Bundle wiring for the ResponseUnit DUT.

Binding rules (guide_doc/ut_environment.md and docs/spec/design/response_unit.md):

* every field in the schema must resolve to a real generated port;
* inputs must be DUT input pins (``IsInIO``) and outputs must be output pins
  (``IsOutIO``);
* one physical pin may be owned by a single bundle/component, otherwise binding
  raises a drive-conflict error;
* widths are compared against the specification separately so a truncated or
  restored output port does not become an initialization prerequisite.  The
  independent port check reports ``spec`` vs ``actual`` widths.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bundle

from .transactions import DATA_WIDTH, TASK_WIDTHS


@dataclass(frozen=True)
class LeafSpec:
    pin: str
    width: int
    direction: str


class PortBindingError(RuntimeError):
    """Raised when a port is missing, has the wrong direction or is driven twice."""


def _task_schema(prefix: str, direction: str) -> dict[str, LeafSpec]:
    return {
        name: LeafSpec(f"{prefix}{name}", width, direction)
        for name, width in TASK_WIDTHS.items()
    }


def _alloc_common(prefix: str) -> dict[str, Any]:
    return {}


def _build_schemas() -> tuple[dict[str, Any], dict[str, Any]]:
    s4_prefix = "io_fromMainPipe_alloc_s4_bits_task_"
    s6_prefix = "io_fromMainPipe_alloc_s6_bits_task_"

    s4 = {
        "valid": LeafSpec("io_fromMainPipe_alloc_s4_valid", 1, "in"),
        "state_w_datRsp": LeafSpec("io_fromMainPipe_alloc_s4_bits_state_w_datRsp", 1, "in"),
        "state_w_snpRsp": LeafSpec("io_fromMainPipe_alloc_s4_bits_state_w_snpRsp", 1, "in"),
        "state_w_compack": LeafSpec("io_fromMainPipe_alloc_s4_bits_state_w_compack", 1, "in"),
        "state_w_comp": LeafSpec("io_fromMainPipe_alloc_s4_bits_state_w_comp", 1, "in"),
        "is_miss": LeafSpec("io_fromMainPipe_alloc_s4_bits_is_miss", 1, "in"),
        "task": _task_schema(s4_prefix, "in"),
    }
    s6 = {
        "valid": LeafSpec("io_fromMainPipe_alloc_s6_valid", 1, "in"),
        "state_w_snpRsp": LeafSpec("io_fromMainPipe_alloc_s6_bits_state_w_snpRsp", 1, "in"),
        "data_0": LeafSpec("io_fromMainPipe_alloc_s6_bits_data_data_0_data", DATA_WIDTH, "in"),
        "data_1": LeafSpec("io_fromMainPipe_alloc_s6_bits_data_data_1_data", DATA_WIDTH, "in"),
        "task": _task_schema(s6_prefix, "in"),
    }
    snrxdat = {
        "valid": LeafSpec("io_snRxdat_valid", 1, "in"),
        "txnID": LeafSpec("io_snRxdat_bits_txnID", 12, "in"),
        "opcode": LeafSpec("io_snRxdat_bits_opcode", 7, "in"),
        "dataID": LeafSpec("io_snRxdat_bits_dataID", 2, "in"),
        "data": LeafSpec("io_snRxdat_bits_data_data", DATA_WIDTH, "in"),
    }
    snrxrsp = {
        "valid": LeafSpec("io_snRxrsp_valid", 1, "in"),
        "txnID": LeafSpec("io_snRxrsp_bits_txnID", 12, "in"),
        "opcode": LeafSpec("io_snRxrsp_bits_opcode", 7, "in"),
    }
    bypass0 = {
        "valid": LeafSpec("io_bypassData_0_valid", 1, "in"),
        "txnID": LeafSpec("io_bypassData_0_bits_txnID", 12, "in"),
        "opcode": LeafSpec("io_bypassData_0_bits_opcode", 7, "in"),
        "data": LeafSpec("io_bypassData_0_bits_data_data", DATA_WIDTH, "in"),
    }
    bypass1 = {
        "valid": LeafSpec("io_bypassData_1_valid", 1, "in"),
        "txnID": LeafSpec("io_bypassData_1_bits_txnID", 12, "in"),
        "opcode": LeafSpec("io_bypassData_1_bits_opcode", 7, "in"),
        "dataID": LeafSpec("io_bypassData_1_bits_dataID", 2, "in"),
        "data": LeafSpec("io_bypassData_1_bits_data_data", DATA_WIDTH, "in"),
    }
    rnrxdat = {
        "valid": LeafSpec("io_rnRxdat_valid", 1, "in"),
        "txnID": LeafSpec("io_rnRxdat_bits_txnID", 12, "in"),
        "opcode": LeafSpec("io_rnRxdat_bits_opcode", 7, "in"),
        "resp": LeafSpec("io_rnRxdat_bits_resp", 3, "in"),
        "srcID": LeafSpec("io_rnRxdat_bits_srcID", 11, "in"),
        "dataID": LeafSpec("io_rnRxdat_bits_dataID", 2, "in"),
        "data": LeafSpec("io_rnRxdat_bits_data_data", DATA_WIDTH, "in"),
    }
    rnrxrsp = {
        "valid": LeafSpec("io_rnRxrsp_valid", 1, "in"),
        "txnID": LeafSpec("io_rnRxrsp_bits_txnID", 12, "in"),
        "opcode": LeafSpec("io_rnRxrsp_bits_opcode", 7, "in"),
        "srcID": LeafSpec("io_rnRxrsp_bits_srcID", 11, "in"),
    }
    ready = {
        "txrsp": LeafSpec("io_txrsp_ready", 1, "in"),
        "txdat": LeafSpec("io_txdat_ready", 1, "in"),
        "urgentRead": LeafSpec("io_urgentRead_ready", 1, "in"),
    }

    txrsp = {
        "valid": LeafSpec("io_txrsp_valid", 1, "out"),
        "tgtID": LeafSpec("io_txrsp_bits_tgtID", 11, "out"),
        "srcID": LeafSpec("io_txrsp_bits_srcID", 11, "out"),
        "txnID": LeafSpec("io_txrsp_bits_txnID", 12, "out"),
        "dbID": LeafSpec("io_txrsp_bits_dbID", 12, "out"),
        "chiOpcode": LeafSpec("io_txrsp_bits_chiOpcode", 7, "out"),
        "resp": LeafSpec("io_txrsp_bits_resp", 3, "out"),
        "fwdState": LeafSpec("io_txrsp_bits_fwdState", 3, "out"),
        "pCrdType": LeafSpec("io_txrsp_bits_pCrdType", 4, "out"),
    }
    txdat = {
        "valid": LeafSpec("io_txdat_valid", 1, "out"),
        "tgtID": LeafSpec("io_txdat_bits_task_tgtID", 11, "out"),
        "srcID": LeafSpec("io_txdat_bits_task_srcID", 11, "out"),
        "txnID": LeafSpec("io_txdat_bits_task_txnID", 12, "out"),
        "homeNID": LeafSpec("io_txdat_bits_task_homeNID", 11, "out"),
        "dbID": LeafSpec("io_txdat_bits_task_dbID", 12, "out"),
        "resp": LeafSpec("io_txdat_bits_task_resp", 3, "out"),
        "fwdState": LeafSpec("io_txdat_bits_task_fwdState", 3, "out"),
        "data_0": LeafSpec("io_txdat_bits_data_data_0_data", DATA_WIDTH, "out"),
        "data_1": LeafSpec("io_txdat_bits_data_data_1_data", DATA_WIDTH, "out"),
    }
    urgent = {
        "valid": LeafSpec("io_urgentRead_valid", 1, "out"),
        "set": LeafSpec("io_urgentRead_bits_set", 13, "out"),
        "bank": LeafSpec("io_urgentRead_bits_bank", 2, "out"),
        "tag": LeafSpec("io_urgentRead_bits_tag", 27, "out"),
        "tgtID": LeafSpec("io_urgentRead_bits_tgtID", 11, "out"),
        "srcID": LeafSpec("io_urgentRead_bits_srcID", 11, "out"),
        "txnID": LeafSpec("io_urgentRead_bits_txnID", 12, "out"),
        "pCrdType": LeafSpec("io_urgentRead_bits_pCrdType", 4, "out"),
    }

    def respinfo(prefix: str) -> dict[str, LeafSpec]:
        return {
            "valid": LeafSpec(f"{prefix}valid", 1, "out"),
            "set": LeafSpec(f"{prefix}bits_set", 13, "out"),
            "tag": LeafSpec(f"{prefix}bits_tag", 27, "out"),
            "opcode": LeafSpec(f"{prefix}bits_opcode", 7, "out"),
            "reqID": LeafSpec(f"{prefix}bits_reqID", 12, "out"),
            "w_snpRsp": LeafSpec(f"{prefix}bits_w_snpRsp", 1, "out"),
            "w_compdata": LeafSpec(f"{prefix}bits_w_compdata", 1, "out"),
            "w_compack": LeafSpec(f"{prefix}bits_w_compack", 1, "out"),
            "is_miss": LeafSpec(f"{prefix}bits_is_miss", 1, "out"),
        }

    inputs = {
        "s4": s4,
        "s6": s6,
        "snRxdat": snrxdat,
        "snRxrsp": snrxrsp,
        "bypass0": bypass0,
        "bypass1": bypass1,
        "rnRxdat": rnrxdat,
        "rnRxrsp": rnrxrsp,
        "ready": ready,
    }
    outputs: dict[str, Any] = {
        "txrsp": txrsp,
        "txdat": txdat,
        "urgentRead": urgent,
    }
    for index in range(16):
        outputs[f"respinfo_{index}"] = respinfo(f"io_respInfo_{index}_")
    return inputs, outputs


INPUT_SCHEMAS, OUTPUT_SCHEMAS = _build_schemas()


def iter_leaves(schema: Mapping[str, Any], prefix: str = ""):
    """Yield ``(dotted_name, LeafSpec)`` for every leaf in a nested schema."""
    for field_name, spec in schema.items():
        dotted = f"{prefix}{field_name}"
        if isinstance(spec, Mapping):
            yield from iter_leaves(spec, dotted + ".")
        else:
            yield dotted, spec


def spec_widths(schemas: Mapping[str, Any]) -> dict[str, int]:
    widths: dict[str, int] = {}
    for group, schema in schemas.items():
        for dotted, spec in iter_leaves(schema):
            widths[f"{group}.{dotted}"] = spec.width
    return widths


class _SignalWidths:
    """Read per-port widths from the DUT's generated signal configuration.

    Picker emits ``XData(0)`` for one-bit ports, so ``pin.mWidth``/``pin.W()``
    cannot distinguish a 1-bit port from a missing one.  The DUT's own signal
    metadata (``dut.xcfg``) carries the real RTL width for every top-level
    port.  When that metadata is unavailable the raw pin width is used and
    flagged via ``width_source`` instead of guessing.
    """

    def __init__(self, dut: Any):
        self._cfg = getattr(dut, "xcfg", None)
        self._leaf_to_full: dict[str, str] = {}
        if self._cfg is not None:
            try:
                names = list(self._cfg.GetSignalNames())
            except Exception:  # pragma: no cover - defensive for stub DUTs
                names = []
            for name in names:
                if name.count(".") == 1:
                    leaf = name.split(".", 1)[1]
                    self._leaf_to_full.setdefault(leaf, name)

    def full_name(self, pin_name: str) -> str | None:
        return self._leaf_to_full.get(pin_name)

    def width(self, pin_name: str, pin: Any) -> tuple[int, str]:
        full = self._leaf_to_full.get(pin_name)
        if full is not None and self._cfg is not None:
            cfg = self._cfg.At(full)
            if cfg is not None:
                return int(cfg.rtl_width), "xcfg.rtl_width"
        return int(pin.mWidth), "pin.mWidth"


class PortBinder:
    """Resolve schema fields to live pins and verify direction and ownership."""

    def __init__(self, dut: Any):
        self.dut = dut
        self._owners: dict[int, str] = {}
        self._widths = _SignalWidths(dut)
        self.width_review: dict[str, dict[str, Any]] = {}

    def _resolve(self, owner: str, dotted: str, spec: LeafSpec):
        try:
            pin = getattr(self.dut, spec.pin)
        except AttributeError as exc:  # pragma: no cover - defensive
            raise PortBindingError(
                f"{owner}.{dotted}: DUT pin {spec.pin!r} is missing"
            ) from exc
        if spec.direction == "in":
            if not pin.IsInIO():
                raise PortBindingError(
                    f"{owner}.{dotted}: pin {spec.pin!r} is not an input (IsInIO=False)"
                )
            expected_io = getattr(pin, "In", None)
        elif spec.direction == "out":
            if not pin.IsOutIO():
                raise PortBindingError(
                    f"{owner}.{dotted}: pin {spec.pin!r} is not an output (IsOutIO=False)"
                )
            expected_io = getattr(pin, "Out", None)
        else:  # pragma: no cover - schema error
            raise PortBindingError(f"unknown direction {spec.direction!r}")
        if expected_io is not None and int(pin.mIOType) != int(expected_io):
            raise PortBindingError(
                f"{owner}.{dotted}: pin {spec.pin!r} mIOType={int(pin.mIOType)} "
                f"does not match declared {spec.direction} direction"
            )

        key = id(pin)
        previous = self._owners.get(key)
        if previous is not None:
            raise PortBindingError(
                f"drive conflict: pin {spec.pin!r} claimed by {previous} and "
                f"{owner}.{dotted}"
            )
        self._owners[key] = f"{owner}.{dotted}"

        actual_width, width_source = self._widths.width(spec.pin, pin)
        self.width_review[f"{owner}.{dotted}"] = {
            "pin": spec.pin,
            "full_name": self._widths.full_name(spec.pin),
            "direction": spec.direction,
            "io_type": int(pin.mIOType),
            "spec_width": spec.width,
            "actual_width": actual_width,
            "width_source": width_source,
            "match": actual_width == spec.width,
        }
        return pin

    def _build(self, owner: str, schema: Mapping[str, Any], prefix: str = "") -> Any:
        built: dict[str, Any] = {}
        for field_name, spec in schema.items():
            dotted = f"{prefix}{field_name}"
            if isinstance(spec, Mapping):
                built[field_name] = self._build(owner, spec, dotted + ".")
            else:
                built[field_name] = self._resolve(owner, dotted, spec)
        return Bundle(**built)

    def bind_input(self, channel: str) -> Bundle:
        return self._build(channel, INPUT_SCHEMAS[channel])

    def bind_output(self, channel: str) -> Bundle:
        return self._build(channel, OUTPUT_SCHEMAS[channel])

    def width_mismatches(self) -> list[dict[str, Any]]:
        return [entry for entry in self.width_review.values() if not entry["match"]]

    def actual_widths(self, channel: str) -> dict[str, int]:
        """Actual port widths for one channel keyed by dotted field name."""
        prefix = f"{channel}."
        return {
            key[len(prefix):]: entry["actual_width"]
            for key, entry in self.width_review.items()
            if key.startswith(prefix)
        }

    def spec_widths(self, channel: str) -> dict[str, int]:
        """Specification widths for one channel keyed by dotted field name."""
        schemas = {**INPUT_SCHEMAS, **OUTPUT_SCHEMAS}
        return {
            dotted: spec.width
            for dotted, spec in iter_leaves(schemas[channel])
        }


def width_check_bundles(dut: Any) -> dict[str, Bundle]:
    """Independently bind every port with its specification width via Field.

    ``Bundle.bind`` raises immediately when an actual port width differs from
    the specification.  This path is used only by the independent port check;
    the functional path binds by pin identity so a truncated output never
    blocks every transaction.
    """
    from toffee import Field

    bundles: dict[str, Bundle] = {}
    for group, schema in list(INPUT_SCHEMAS.items()) + list(OUTPUT_SCHEMAS.items()):
        flat: dict[str, Any] = {}
        for dotted, spec in iter_leaves(schema):
            flat[dotted.replace(".", "__")] = Field(spec.pin, width=spec.width)
        bundles[group] = Bundle.bind(dut, flat)
    return bundles
