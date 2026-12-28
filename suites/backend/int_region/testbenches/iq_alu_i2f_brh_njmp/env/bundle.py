"""Port bundles and ownership checks for IssueQueueAluI2fBrhNjmp.

Every exported DUT port is placed in exactly one input or output bundle.  The
runtime check compares the bound set with the actual generated DUT attributes
so a renamed, missing, or unexpected port fails immediately at setup.
"""

from dataclasses import dataclass
from typing import Dict, Mapping

from toffee import Bundle


ENQ_BIT_SUFFIXES = (
    "isRVC",
    "predTaken",
    "ftqPtr_flag",
    "ftqPtr_value",
    "ftqOffset",
    "srcType_0",
    "srcType_1",
    "fuType",
    "fuOpType",
    "rfWen",
    "fpWen",
    "selImm",
    "imm",
    "frm",
    "fflagsWen",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "psrc_0",
    "psrc_1",
    "pdest",
    "rasAction",
    "srcState_0",
    "srcState_1",
    "srcLoadDependency_0_0",
    "srcLoadDependency_0_1",
    "srcLoadDependency_0_2",
    "srcLoadDependency_1_0",
    "srcLoadDependency_1_1",
    "srcLoadDependency_1_2",
    "useRegCache_0",
    "useRegCache_1",
    "regCacheIdx_0",
    "regCacheIdx_1",
)

IQ_WAKEUP_FULL_SUFFIXES = (
    "rfWen",
    "pdest",
    "loadDependency_0",
    "loadDependency_1",
    "loadDependency_2",
    "is0Lat",
    "rcDest",
)
IQ_WAKEUP_REDUCED_SUFFIXES = ("rfWen", "pdest", "rcDest")

DEQ0_BIT_SUFFIXES = (
    "rcIdx_0",
    "rcIdx_1",
    "fuType",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "rfBankRen_0_0",
    "rfBankRen_0_1",
    "rfBankRen_0_2",
    "rfBankRen_0_3",
    "rfBankRen_1_0",
    "rfBankRen_1_1",
    "rfBankRen_1_2",
    "rfBankRen_1_3",
    "rfWen",
    "fpWen",
    "pdest",
    "dataSources_0_value",
    "dataSources_1_value",
    "exuSources_0_value",
    "exuSources_1_value",
    "loadDependency_0",
    "loadDependency_1",
    "loadDependency_2",
)

DEQ1_BIT_SUFFIXES = (
    "rcIdx_0",
    "rcIdx_1",
    "fuType",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "rfBankRen_0_0",
    "rfBankRen_0_1",
    "rfBankRen_0_2",
    "rfBankRen_0_3",
    "rfBankRen_1_0",
    "rfBankRen_1_1",
    "rfBankRen_1_2",
    "rfBankRen_1_3",
    "ftqIdx_flag",
    "ftqIdx_value",
    "ftqOffset",
    "dataSources_0_value",
    "dataSources_1_value",
    "exuSources_0_value",
    "exuSources_1_value",
    "loadDependency_0",
    "loadDependency_1",
    "loadDependency_2",
)

OG1_0_SUFFIXES = (
    "fuOpType",
    "selImm",
    "imm",
    "frm",
    "fflagsWen",
    "psrc_0",
    "psrc_1",
)

OG1_1_SUFFIXES = (
    "isRVC",
    "predTaken",
    "fuOpType",
    "selImm",
    "imm",
    "rasAction",
    "psrc_0",
    "psrc_1",
)


def _enq_schema(port: int) -> Dict[str, str]:
    schema = {"valid": f"io_enq_{port}_valid"}
    for suffix in ENQ_BIT_SUFFIXES:
        schema[suffix] = f"io_enq_{port}_bits_{suffix}"
    return schema


def _iq_wakeup_schema(prefix: str, sources) -> Dict[str, str]:
    schema: Dict[str, str] = {}
    for source in sources:
        suffixes = (
            IQ_WAKEUP_FULL_SUFFIXES
            if source <= 5
            else IQ_WAKEUP_REDUCED_SUFFIXES
        )
        for suffix in suffixes:
            schema[f"src{source}_{suffix}"] = f"{prefix}_{source}_bits_{suffix}"
    return schema


def _deq_schema(port: int, suffixes) -> Dict[str, str]:
    schema = {"valid": f"io_deqDelay_{port}_valid"}
    for suffix in suffixes:
        schema[suffix] = f"io_deqDelay_{port}_bits_{suffix}"
    return schema


def _og1_schema(port: int, suffixes) -> Dict[str, str]:
    schema = {}
    for suffix in suffixes:
        schema[suffix] = f"io_deqOg1Payload_{port}_{suffix}"
    return schema


def _mapping() -> Dict[str, Dict[str, str]]:
    return {
        "clock_pin": {
            "clock": "clock",
        },
        "control": {
            "reset": "reset",
            "flush_valid": "io_flush_valid",
            "flush_level": "io_flush_bits_level",
            "flush_robIdx_flag": "io_flush_bits_robIdx_flag",
            "flush_robIdx_value": "io_flush_bits_robIdx_value",
            "flush_robIdx_isFormer": "io_flush_bits_robIdx_isFormer",
        },
        "enq0": _enq_schema(0),
        "enq1": _enq_schema(1),
        "responses": {
            "og0Resp_0_failed": "io_og0Resp_0_failed",
            "og0Resp_0_fuType": "io_og0Resp_0_fuType",
            "og0Resp_1_failed": "io_og0Resp_1_failed",
            "og1Resp_0_finalSuccess": "io_og1Resp_0_finalSuccess",
            "og1Resp_1_finalSuccess": "io_og1Resp_1_finalSuccess",
        },
        "busy_read": {
            "fpWbBusyTable": "io_wbBusyTableRead_0_fpWbBusyTable",
        },
        "wakeup_from_wb": {
            "valid": "io_wakeupFromWB_1_valid",
            "rfWen": "io_wakeupFromWB_1_bits_rfWen",
            "pdest": "io_wakeupFromWB_1_bits_pdest",
        },
        "wakeup_from_iq": _iq_wakeup_schema("io_wakeupFromIQ", range(9)),
        "wakeup_from_wb_delayed": {
            "valid": "io_wakeupFromWBDelayed_1_valid",
            "rfWen": "io_wakeupFromWBDelayed_1_bits_rfWen",
            "pdest": "io_wakeupFromWBDelayed_1_bits_pdest",
        },
        "wakeup_from_iq_delayed": _iq_wakeup_schema(
            "io_wakeupFromIQDelayed", range(9)
        ),
        "cancel": {
            "og0Cancel_0": "io_og0Cancel_0",
            "og0Cancel_2": "io_og0Cancel_2",
            "og0Cancel_4": "io_og0Cancel_4",
            "og0Cancel_6": "io_og0Cancel_6",
            "og0Cancel_7": "io_og0Cancel_7",
            "og0Cancel_8": "io_og0Cancel_8",
            "ldCancel_0_ld2Cancel": "io_ldCancel_0_ld2Cancel",
            "ldCancel_1_ld2Cancel": "io_ldCancel_1_ld2Cancel",
            "ldCancel_2_ld2Cancel": "io_ldCancel_2_ld2Cancel",
            "replaceRCIdx_0": "io_replaceRCIdx_0",
        },
        "enq_status": {
            "enq_0_ready": "io_enq_0_ready",
        },
        "busy_outputs": {
            "fpWbBusyTableWrite": "io_wbBusyTableWrite_0_fpWbBusyTable",
            "busyTableI2F": "io_busyTableI2F",
        },
        "wakeup_to_iq": {
            "valid": "io_wakeupToIQ_0_valid",
            "rfWen": "io_wakeupToIQ_0_bits_rfWen",
            "fpWen": "io_wakeupToIQ_0_bits_fpWen",
            "pdest": "io_wakeupToIQ_0_bits_pdest",
            "is0Lat": "io_wakeupToIQ_0_bits_is0Lat",
            "rcDest": "io_wakeupToIQ_0_bits_rcDest",
            **{
                f"loadDependency_{i}": f"io_wakeupToIQ_0_bits_loadDependency_{i}"
                for i in range(3)
            },
            **{
                f"pdestCopy_{i}": f"io_wakeupToIQ_0_bits_pdestCopy_{i}"
                for i in range(7)
            },
            **{
                f"rfWenCopy_{i}": f"io_wakeupToIQ_0_bits_rfWenCopy_{i}"
                for i in range(7)
            },
            "fpWenCopy_5": "io_wakeupToIQ_0_bits_fpWenCopy_5",
            "fpWenCopy_6": "io_wakeupToIQ_0_bits_fpWenCopy_6",
            **{
                f"loadDependencyCopy_{i}_{j}": (
                    f"io_wakeupToIQ_0_bits_loadDependencyCopy_{i}_{j}"
                )
                for i in range(7)
                for j in range(3)
            },
        },
        "valid_counters": {
            "validCntDeqVec_0": "io_validCntDeqVec_0",
            "validCntDeqVec_1": "io_validCntDeqVec_1",
        },
        "deq0": _deq_schema(0, DEQ0_BIT_SUFFIXES),
        "deq1": _deq_schema(1, DEQ1_BIT_SUFFIXES),
        "deq_og1_0": _og1_schema(0, OG1_0_SUFFIXES),
        "deq_og1_1": _og1_schema(1, OG1_1_SUFFIXES),
    }


PORT_SCHEMAS: Mapping[str, Mapping[str, str]] = _mapping()

INPUT_GROUPS = (
    "control",
    "enq0",
    "enq1",
    "responses",
    "busy_read",
    "wakeup_from_wb",
    "wakeup_from_iq",
    "wakeup_from_wb_delayed",
    "wakeup_from_iq_delayed",
    "cancel",
)

OUTPUT_GROUPS = (
    "enq_status",
    "busy_outputs",
    "wakeup_to_iq",
    "valid_counters",
    "deq0",
    "deq1",
    "deq_og1_0",
    "deq_og1_1",
)


@dataclass(frozen=True)
class DutBundles:
    clock_pin: Bundle
    control: Bundle
    enq0: Bundle
    enq1: Bundle
    responses: Bundle
    busy_read: Bundle
    wakeup_from_wb: Bundle
    wakeup_from_iq: Bundle
    wakeup_from_wb_delayed: Bundle
    wakeup_from_iq_delayed: Bundle
    cancel: Bundle
    enq_status: Bundle
    busy_outputs: Bundle
    wakeup_to_iq: Bundle
    valid_counters: Bundle
    deq0: Bundle
    deq1: Bundle
    deq_og1_0: Bundle
    deq_og1_1: Bundle

    def as_dict(self) -> Dict[str, Bundle]:
        return {
            name: getattr(self, name) for name in PORT_SCHEMAS
        }


def _validate_port_ownership(dut) -> None:
    input_ports = [
        port
        for group in INPUT_GROUPS
        for port in PORT_SCHEMAS[group].values()
    ]
    output_ports = [
        port
        for group in OUTPUT_GROUPS
        for port in PORT_SCHEMAS[group].values()
    ]
    clock_ports = list(PORT_SCHEMAS["clock_pin"].values())
    duplicates = {
        port
        for port in input_ports + output_ports + clock_ports
        if (input_ports + output_ports + clock_ports).count(port) > 1
    }
    if duplicates:
        raise ValueError(f"duplicate port ownership: {sorted(duplicates)}")

    actual = {
        name
        for name in dir(dut)
        if name.startswith("io_") and type(getattr(dut, name)).__name__ == "XData"
    }
    bound = {port for port in input_ports + output_ports if port.startswith("io_")}
    missing = actual - bound
    unknown = bound - actual
    if missing or unknown:
        raise ValueError(
            "DUT port binding mismatch: "
            f"unbound={sorted(missing)}, unknown={sorted(unknown)}"
        )
    for name in ("clock", "reset"):
        if not hasattr(dut, name):
            raise AttributeError(f"DUT is missing required pin {name!r}")


def bind_dut(dut) -> DutBundles:
    """Bind every current DUT port into its ownership group."""
    _validate_port_ownership(dut)
    bundles = {
        group: Bundle.bind(dut, schema, path=f"dut.{group}")
        for group, schema in PORT_SCHEMAS.items()
    }
    return DutBundles(**bundles)
