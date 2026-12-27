"""Port bundles for the ``mem_unit`` DUT.

Every field is declared with the port name and width derived from the staged
RTL (``inputs/rtl/MemUnit.sv`` and the design spec
``ut_project/docs/spec/design/mem_unit.md``; basis ``inferred`` because the
task runs in ``document_mode=derive`` with no independent interface document).
``Bundle.bind`` therefore fails immediately when a port is missing or its
width drifts from the derived specification.

Inputs and outputs are bound separately.  A physical pin belongs to exactly one
bundle (one owner); :func:`bind_mem_unit` validates direction, width,
uniqueness and completeness against the live Picker metadata before any
stimulus or sampling occurs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator, Mapping

from toffee import Bundle, Field

# ---------------------------------------------------------------------------
# Widths derived from inputs/rtl/MemUnit.sv port declarations.
# ---------------------------------------------------------------------------

W_SET = 13
W_BANK = 2
W_TAG = 27
W_OFF = 6
W_SIZE = 3
W_BUFID = 4
W_REQID = 12
W_TXNID = 12
W_DBID = 12
W_FWD_TXNID = 12
W_NODE_ID = 11
W_CHI_OPCODE = 7
W_RESP = 3
W_FWD_STATE = 3
W_PCRD_TYPE = 4
W_ORDER = 2
W_DATA = 256
W_BIT = 1

# Common task-field widths (union of s4 and s6 payloads).
TASK_WIDTHS: dict[str, int] = {
    "set": W_SET,
    "bank": W_BANK,
    "tag": W_TAG,
    "off": W_OFF,
    "size": W_SIZE,
    "refillTask": W_BIT,
    "bufID": W_BUFID,
    "reqID": W_REQID,
    "replSnp": W_BIT,
    "snpVec_0": W_BIT,
    "tgtID": W_NODE_ID,
    "srcID": W_NODE_ID,
    "txnID": W_TXNID,
    "homeNID": W_NODE_ID,
    "dbID": W_DBID,
    "fwdNID": W_NODE_ID,
    "fwdTxnID": W_FWD_TXNID,
    "chiOpcode": W_CHI_OPCODE,
    "resp": W_RESP,
    "fwdState": W_FWD_STATE,
    "pCrdType": W_PCRD_TYPE,
    "retToSrc": W_BIT,
    "doNotGoToSD": W_BIT,
    "expCompAck": W_BIT,
    "allowRetry": W_BIT,
    "order": W_ORDER,
    "memAttr_allocate": W_BIT,
    "memAttr_cacheable": W_BIT,
    "memAttr_device": W_BIT,
    "memAttr_ewa": W_BIT,
    "snpAttr": W_BIT,
}

S4_TASK_FIELDS: tuple[str, ...] = (
    "set", "bank", "tag", "off", "refillTask", "bufID", "reqID", "replSnp",
    "snpVec_0", "tgtID", "srcID", "txnID", "homeNID", "dbID", "fwdNID",
    "fwdTxnID", "chiOpcode", "resp", "fwdState", "pCrdType", "retToSrc",
    "doNotGoToSD",
)

S6_TASK_FIELDS: tuple[str, ...] = (
    "set", "bank", "tag", "off", "size", "refillTask", "bufID", "reqID",
    "replSnp", "snpVec_0", "tgtID", "srcID", "txnID", "homeNID", "dbID",
    "fwdNID", "fwdTxnID", "chiOpcode", "resp", "fwdState", "pCrdType",
    "retToSrc", "doNotGoToSD", "expCompAck", "allowRetry", "order",
    "memAttr_allocate", "memAttr_cacheable", "memAttr_device", "memAttr_ewa",
    "snpAttr",
)


def _f(port: str, width: int) -> "PortField":
    return PortField(port=port, width=width)


@dataclass(frozen=True)
class PortField:
    """Declarative port reference: DUT pin name plus derived spec width."""

    port: str
    width: int


def _alloc_s4_schema() -> dict[str, Any]:
    p = "io_fromMainPipe_alloc_s4_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "state": {
            "s_issueDat": _f(p + "bits_state_s_issueDat", W_BIT),
            "w_datRsp": _f(p + "bits_state_w_datRsp", W_BIT),
            "w_dbid": _f(p + "bits_state_w_dbid", W_BIT),
            "w_comp": _f(p + "bits_state_w_comp", W_BIT),
        },
        "task": {
            "set": _f(p + "bits_task_set", W_SET),
            "bank": _f(p + "bits_task_bank", W_BANK),
            "tag": _f(p + "bits_task_tag", W_TAG),
            "off": _f(p + "bits_task_off", W_OFF),
            "refillTask": _f(p + "bits_task_refillTask", W_BIT),
            "bufID": _f(p + "bits_task_bufID", W_BUFID),
            "reqID": _f(p + "bits_task_reqID", W_REQID),
            "replSnp": _f(p + "bits_task_replSnp", W_BIT),
            "snpVec_0": _f(p + "bits_task_snpVec_0", W_BIT),
            "tgtID": _f(p + "bits_task_tgtID", W_NODE_ID),
            "srcID": _f(p + "bits_task_srcID", W_NODE_ID),
            "txnID": _f(p + "bits_task_txnID", W_TXNID),
            "homeNID": _f(p + "bits_task_homeNID", W_NODE_ID),
            "dbID": _f(p + "bits_task_dbID", W_DBID),
            "fwdNID": _f(p + "bits_task_fwdNID", W_NODE_ID),
            "fwdTxnID": _f(p + "bits_task_fwdTxnID", W_FWD_TXNID),
            "chiOpcode": _f(p + "bits_task_chiOpcode", W_CHI_OPCODE),
            "resp": _f(p + "bits_task_resp", W_RESP),
            "fwdState": _f(p + "bits_task_fwdState", W_FWD_STATE),
            "pCrdType": _f(p + "bits_task_pCrdType", W_PCRD_TYPE),
            "retToSrc": _f(p + "bits_task_retToSrc", W_BIT),
            "doNotGoToSD": _f(p + "bits_task_doNotGoToSD", W_BIT),
        },
    }


def _alloc_s6_schema() -> dict[str, Any]:
    p = "io_fromMainPipe_alloc_s6_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "task": {
            "set": _f(p + "bits_task_set", W_SET),
            "bank": _f(p + "bits_task_bank", W_BANK),
            "tag": _f(p + "bits_task_tag", W_TAG),
            "off": _f(p + "bits_task_off", W_OFF),
            "size": _f(p + "bits_task_size", W_SIZE),
            "refillTask": _f(p + "bits_task_refillTask", W_BIT),
            "bufID": _f(p + "bits_task_bufID", W_BUFID),
            "reqID": _f(p + "bits_task_reqID", W_REQID),
            "replSnp": _f(p + "bits_task_replSnp", W_BIT),
            "snpVec_0": _f(p + "bits_task_snpVec_0", W_BIT),
            "tgtID": _f(p + "bits_task_tgtID", W_NODE_ID),
            "srcID": _f(p + "bits_task_srcID", W_NODE_ID),
            "txnID": _f(p + "bits_task_txnID", W_TXNID),
            "homeNID": _f(p + "bits_task_homeNID", W_NODE_ID),
            "dbID": _f(p + "bits_task_dbID", W_DBID),
            "fwdNID": _f(p + "bits_task_fwdNID", W_NODE_ID),
            "fwdTxnID": _f(p + "bits_task_fwdTxnID", W_FWD_TXNID),
            "chiOpcode": _f(p + "bits_task_chiOpcode", W_CHI_OPCODE),
            "resp": _f(p + "bits_task_resp", W_RESP),
            "fwdState": _f(p + "bits_task_fwdState", W_FWD_STATE),
            "pCrdType": _f(p + "bits_task_pCrdType", W_PCRD_TYPE),
            "retToSrc": _f(p + "bits_task_retToSrc", W_BIT),
            "doNotGoToSD": _f(p + "bits_task_doNotGoToSD", W_BIT),
            "expCompAck": _f(p + "bits_task_expCompAck", W_BIT),
            "allowRetry": _f(p + "bits_task_allowRetry", W_BIT),
            "order": _f(p + "bits_task_order", W_ORDER),
            "memAttr_allocate": _f(p + "bits_task_memAttr_allocate", W_BIT),
            "memAttr_cacheable": _f(p + "bits_task_memAttr_cacheable", W_BIT),
            "memAttr_device": _f(p + "bits_task_memAttr_device", W_BIT),
            "memAttr_ewa": _f(p + "bits_task_memAttr_ewa", W_BIT),
            "snpAttr": _f(p + "bits_task_snpAttr", W_BIT),
        },
        "data": {
            "data_0": _f(p + "bits_data_data_0_data", W_DATA),
            "data_1": _f(p + "bits_data_data_1_data", W_DATA),
        },
    }


def _urgent_read_req_schema() -> dict[str, Any]:
    p = "io_urgentRead_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "set": _f(p + "bits_set", W_SET),
        "bank": _f(p + "bits_bank", W_BANK),
        "tag": _f(p + "bits_tag", W_TAG),
        "tgtID": _f(p + "bits_tgtID", W_NODE_ID),
        "srcID": _f(p + "bits_srcID", W_NODE_ID),
        "txnID": _f(p + "bits_txnID", W_TXNID),
        "pCrdType": _f(p + "bits_pCrdType", W_PCRD_TYPE),
    }


def _sn_rxrsp_schema() -> dict[str, Any]:
    p = "io_snRxrsp_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "txnID": _f(p + "bits_txnID", W_TXNID),
        "dbID": _f(p + "bits_dbID", W_DBID),
        "opcode": _f(p + "bits_opcode", W_CHI_OPCODE),
    }


def _rn_rxdat_schema() -> dict[str, Any]:
    p = "io_rnRxdat_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "txnID": _f(p + "bits_txnID", W_TXNID),
        "resp": _f(p + "bits_resp", W_RESP),
        "dataID": _f(p + "bits_dataID", 2),
        "data": _f(p + "bits_data_data", W_DATA),
    }


def _rn_rxrsp_schema() -> dict[str, Any]:
    p = "io_rnRxrsp_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "txnID": _f(p + "bits_txnID", W_TXNID),
    }


def _txreq_ready_schema() -> dict[str, Any]:
    return {"ready": _f("io_txreq_ready", W_BIT)}


def _txdat_ready_schema() -> dict[str, Any]:
    return {"ready": _f("io_txdat_ready", W_BIT)}


def _resp_info_schema() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for i in range(16):
        p = f"io_respInfo_{i}_"
        out[f"m{i}"] = {
            "valid": _f(p + "valid", W_BIT),
            "opcode": _f(p + "bits_opcode", W_CHI_OPCODE),
            "reqID": _f(p + "bits_reqID", W_REQID),
            "w_snpRsp": _f(p + "bits_w_snpRsp", W_BIT),
            "w_compdata": _f(p + "bits_w_compdata", W_BIT),
        }
    return out


def _urgent_read_rsp_schema() -> dict[str, Any]:
    return {"ready": _f("io_urgentRead_ready", W_BIT)}


def _txreq_schema() -> dict[str, Any]:
    p = "io_txreq_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "set": _f(p + "bits_set", W_SET),
        "bank": _f(p + "bits_bank", W_BANK),
        "tag": _f(p + "bits_tag", W_TAG),
        "size": _f(p + "bits_size", W_SIZE),
        "tgtID": _f(p + "bits_tgtID", W_NODE_ID),
        "srcID": _f(p + "bits_srcID", W_NODE_ID),
        "txnID": _f(p + "bits_txnID", W_TXNID),
        "chiOpcode": _f(p + "bits_chiOpcode", W_CHI_OPCODE),
        "pCrdType": _f(p + "bits_pCrdType", W_PCRD_TYPE),
        "expCompAck": _f(p + "bits_expCompAck", W_BIT),
        "allowRetry": _f(p + "bits_allowRetry", W_BIT),
        "order": _f(p + "bits_order", W_ORDER),
        "memAttr_allocate": _f(p + "bits_memAttr_allocate", W_BIT),
        "memAttr_cacheable": _f(p + "bits_memAttr_cacheable", W_BIT),
        "memAttr_device": _f(p + "bits_memAttr_device", W_BIT),
        "memAttr_ewa": _f(p + "bits_memAttr_ewa", W_BIT),
        "snpAttr": _f(p + "bits_snpAttr", W_BIT),
    }


def _txdat_schema() -> dict[str, Any]:
    p = "io_txdat_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "tgtID": _f(p + "bits_task_tgtID", W_NODE_ID),
        "srcID": _f(p + "bits_task_srcID", W_NODE_ID),
        "txnID": _f(p + "bits_task_txnID", W_TXNID),
        "homeNID": _f(p + "bits_task_homeNID", W_NODE_ID),
        "dbID": _f(p + "bits_task_dbID", W_DBID),
        "resp": _f(p + "bits_task_resp", W_RESP),
        "fwdState": _f(p + "bits_task_fwdState", W_FWD_STATE),
        "data_0": _f(p + "bits_data_data_0_data", W_DATA),
        "data_1": _f(p + "bits_data_data_1_data", W_DATA),
    }


def _bypass_data_0_schema() -> dict[str, Any]:
    p = "io_bypassData_0_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "txnID": _f(p + "bits_txnID", W_TXNID),
        "opcode": _f(p + "bits_opcode", W_CHI_OPCODE),
        "data": _f(p + "bits_data_data", W_DATA),
    }


def _bypass_data_1_schema() -> dict[str, Any]:
    p = "io_bypassData_1_"
    return {
        "valid": _f(p + "valid", W_BIT),
        "txnID": _f(p + "bits_txnID", W_TXNID),
        "opcode": _f(p + "bits_opcode", W_CHI_OPCODE),
        "dataID": _f(p + "bits_dataID", 2),
        "data": _f(p + "bits_data_data", W_DATA),
    }


def _mem_info_schema() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for i in range(16):
        p = f"io_memInfo_{i}_"
        out[f"m{i}"] = {
            "valid": _f(p + "valid", W_BIT),
            "set": _f(p + "bits_set", W_SET),
            "tag": _f(p + "bits_tag", W_TAG),
            "opcode": _f(p + "bits_opcode", W_CHI_OPCODE),
            "reqID": _f(p + "bits_reqID", W_REQID),
            "w_datRsp": _f(p + "bits_w_datRsp", W_BIT),
        }
    return out


# Channel schemas: each physical pin appears in exactly one schema.
INPUT_SCHEMAS: dict[str, dict[str, Any]] = {
    "control": {
        "clock": _f("clock", W_BIT),
        "reset": _f("reset", W_BIT),
    },
    "alloc_s4": _alloc_s4_schema(),
    "alloc_s6": _alloc_s6_schema(),
    "urgent_read_req": _urgent_read_req_schema(),
    "sn_rxrsp": _sn_rxrsp_schema(),
    "rn_rxdat": _rn_rxdat_schema(),
    "rn_rxrsp": _rn_rxrsp_schema(),
    "txreq_ready": _txreq_ready_schema(),
    "txdat_ready": _txdat_ready_schema(),
    "resp_info": _resp_info_schema(),
}

OUTPUT_SCHEMAS: dict[str, dict[str, Any]] = {
    "urgent_read_rsp": _urgent_read_rsp_schema(),
    "txreq": _txreq_schema(),
    "txdat": _txdat_schema(),
    "bypass_data_0": _bypass_data_0_schema(),
    "bypass_data_1": _bypass_data_1_schema(),
    "mem_info": _mem_info_schema(),
}


def _iter_fields(
    schema: Mapping[str, Any], prefix: str = ""
) -> Iterator[tuple[str, "PortField"]]:
    """Yield ``(dotted_path, PortField)`` for every leaf in a nested schema."""
    for key, value in schema.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, Mapping):
            yield from _iter_fields(value, path)
        else:
            yield path, value


def expected_port_table() -> dict[str, tuple[int, str]]:
    """Return ``port_name -> (width, direction)`` derived from the schemas."""
    table: dict[str, tuple[int, str]] = {}
    for schema, direction in ((INPUT_SCHEMAS, "in"), (OUTPUT_SCHEMAS, "out")):
        for channel, channel_schema in schema.items():
            for path, field in _iter_fields(channel_schema):
                name = field.port
                width = field.width
                if name in table:
                    raise ValueError(f"port {name} bound twice in schema ({path})")
                if width is None:
                    raise ValueError(f"port {name} has no declared width")
                table[name] = (width, direction)
    return table


def output_width_table() -> dict[str, tuple[str, int]]:
    """Return ``channel.dotted_path -> (port_name, spec_width)`` for outputs."""
    out: dict[str, tuple[str, int]] = {}
    for channel, schema in OUTPUT_SCHEMAS.items():
        for path, field in _iter_fields(schema):
            out[f"{channel}.{path}"] = (field.port, field.width)
    return out


def _pin_names(dut: Any) -> list[str]:
    """Return the names of every pin exposed by the Picker DUT."""
    xport = getattr(dut, "xport", None)
    if xport is not None and hasattr(xport, "GetKeys"):
        return [str(name) for name in xport.GetKeys()]
    table = expected_port_table()
    return list(table)


def validate_port_contract(dut: Any) -> dict[str, int]:
    """Verify width, direction, uniqueness and completeness against the DUT.

    Raises ``ValueError`` with every mismatch so a missing port, an inverted
    direction, a width drift or an unbound physical pin is reported at the
    binding boundary instead of silently defaulting to zero.
    """
    table = expected_port_table()
    errors: list[str] = []
    for name, (width, direction) in sorted(table.items()):
        pin = getattr(dut, name, None)
        if pin is None:
            errors.append(f"missing DUT port {name}")
            continue
        raw_width = getattr(pin, "mWidth", None)
        if raw_width is None:
            errors.append(f"{name}: missing mWidth metadata")
            continue
        # Picker encodes a 1-bit scalar pin as mWidth=0; vectors carry their
        # exact width.  Normalize only the scalar encoding so a zero-width
        # vector still fails the declared-width comparison below.
        actual_width = 1 if int(raw_width) == 0 else int(raw_width)
        if actual_width != width:
            errors.append(f"{name}: width {actual_width} != declared {width}")
        is_in = bool(pin.IsInIO()) if hasattr(pin, "IsInIO") else None
        is_out = bool(pin.IsOutIO()) if hasattr(pin, "IsOutIO") else None
        if direction == "in" and not (is_in and not is_out):
            errors.append(f"{name}: expected input direction, got in={is_in} out={is_out}")
        if direction == "out" and not (is_out and not is_in):
            errors.append(f"{name}: expected output direction, got in={is_in} out={is_out}")
    live = set(_pin_names(dut))
    bound = set(table)
    missing = sorted(live - bound)
    extra = sorted(bound - live)
    if missing:
        errors.append(f"unbound DUT pins: {missing}")
    if extra:
        errors.append(f"declared pins absent from DUT: {extra}")
    if errors:
        raise ValueError("mem_unit port contract mismatch:\n" + "\n".join(errors))
    return {
        "inputs": sum(1 for _, (_, d) in table.items() if d == "in"),
        "outputs": sum(1 for _, (_, d) in table.items() if d == "out"),
        "total": len(table),
    }


@dataclass
class MemUnitBundles:
    """All channel bundles for one ``mem_unit`` instance.

    Inputs and outputs are separate; each pin is owned by exactly one bundle.
    """

    control: Bundle
    alloc_s4: Bundle
    alloc_s6: Bundle
    urgent_read_req: Bundle
    sn_rxrsp: Bundle
    rn_rxdat: Bundle
    rn_rxrsp: Bundle
    txreq_ready: Bundle
    txdat_ready: Bundle
    resp_info: Bundle
    urgent_read_rsp: Bundle
    txreq: Bundle
    txdat: Bundle
    bypass_data_0: Bundle
    bypass_data_1: Bundle
    mem_info: Bundle

    @property
    def inputs(self) -> dict[str, Bundle]:
        return {
            "control": self.control,
            "alloc_s4": self.alloc_s4,
            "alloc_s6": self.alloc_s6,
            "urgent_read_req": self.urgent_read_req,
            "sn_rxrsp": self.sn_rxrsp,
            "rn_rxdat": self.rn_rxdat,
            "rn_rxrsp": self.rn_rxrsp,
            "txreq_ready": self.txreq_ready,
            "txdat_ready": self.txdat_ready,
            "resp_info": self.resp_info,
        }

    @property
    def outputs(self) -> dict[str, Bundle]:
        return {
            "urgent_read_rsp": self.urgent_read_rsp,
            "txreq": self.txreq,
            "txdat": self.txdat,
            "bypass_data_0": self.bypass_data_0,
            "bypass_data_1": self.bypass_data_1,
            "mem_info": self.mem_info,
        }


def _to_toffee_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
    """Convert a declared schema into the ``toffee.Field`` tree for binding."""
    out: dict[str, Any] = {}
    for key, value in schema.items():
        if isinstance(value, Mapping):
            out[key] = _to_toffee_schema(value)
        else:
            out[key] = Field(value.port, width=value.width)
    return out


def bind_mem_unit(dut: Any) -> MemUnitBundles:
    """Bind every channel to the live DUT and validate its port metadata."""
    validate_port_contract(dut)
    return MemUnitBundles(
        **{
            channel: Bundle.bind(
                dut, _to_toffee_schema(schema), path=f"mem_unit.{channel}"
            )
            for channel, schema in {**INPUT_SCHEMAS, **OUTPUT_SCHEMAS}.items()
        }
    )
