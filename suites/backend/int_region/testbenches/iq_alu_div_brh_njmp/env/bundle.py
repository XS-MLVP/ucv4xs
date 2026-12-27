"""Port binding for the generated IssueQueueAluDivBrhNjmp native DUT."""

from dataclasses import dataclass

from toffee import Bundle


def _enq_schema(index):
    prefix = f"io_enq_{index}"
    schema = {
        "valid": f"{prefix}_valid",
        "isRVC": f"{prefix}_bits_isRVC",
        "predTaken": f"{prefix}_bits_predTaken",
        "ftqPtr_flag": f"{prefix}_bits_ftqPtr_flag",
        "ftqPtr_value": f"{prefix}_bits_ftqPtr_value",
        "ftqOffset": f"{prefix}_bits_ftqOffset",
        "srcType_0": f"{prefix}_bits_srcType_0",
        "srcType_1": f"{prefix}_bits_srcType_1",
        "fuType": f"{prefix}_bits_fuType",
        "fuOpType": f"{prefix}_bits_fuOpType",
        "rfWen": f"{prefix}_bits_rfWen",
        "selImm": f"{prefix}_bits_selImm",
        "imm": f"{prefix}_bits_imm",
        "robIdx_flag": f"{prefix}_bits_robIdx_flag",
        "robIdx_value": f"{prefix}_bits_robIdx_value",
        "robIdx_isFormer": f"{prefix}_bits_robIdx_isFormer",
        "chanelIdx": f"{prefix}_bits_chanelIdx",
        "psrc_0": f"{prefix}_bits_psrc_0",
        "psrc_1": f"{prefix}_bits_psrc_1",
        "pdest": f"{prefix}_bits_pdest",
        "rasAction": f"{prefix}_bits_rasAction",
        "srcState_0": f"{prefix}_bits_srcState_0",
        "srcState_1": f"{prefix}_bits_srcState_1",
        "useRegCache_0": f"{prefix}_bits_useRegCache_0",
        "useRegCache_1": f"{prefix}_bits_useRegCache_1",
        "regCacheIdx_0": f"{prefix}_bits_regCacheIdx_0",
        "regCacheIdx_1": f"{prefix}_bits_regCacheIdx_1",
    }
    for src in range(2):
        for dep in range(3):
            schema[f"srcLoadDependency_{src}_{dep}"] = (
                f"{prefix}_bits_srcLoadDependency_{src}_{dep}"
            )
    return schema


ENQ_IDLE = {
    "valid": 0,
    "isRVC": 0,
    "predTaken": 0,
    "ftqPtr_flag": 0,
    "ftqPtr_value": 0,
    "ftqOffset": 0,
    "srcType_0": 0,
    "srcType_1": 0,
    "fuType": 0,
    "fuOpType": 0,
    "rfWen": 0,
    "selImm": 0,
    "imm": 0,
    "robIdx_flag": 0,
    "robIdx_value": 0,
    "robIdx_isFormer": 0,
    "chanelIdx": 0,
    "psrc_0": 0,
    "psrc_1": 0,
    "pdest": 0,
    "rasAction": 0,
    "srcState_0": 0,
    "srcState_1": 0,
    "useRegCache_0": 0,
    "useRegCache_1": 0,
    "regCacheIdx_0": 0,
    "regCacheIdx_1": 0,
    "srcLoadDependency_0_0": 0,
    "srcLoadDependency_0_1": 0,
    "srcLoadDependency_0_2": 0,
    "srcLoadDependency_1_0": 0,
    "srcLoadDependency_1_1": 0,
    "srcLoadDependency_1_2": 0,
}


def _deq_schema(port):
    prefix = f"io_deqDelay_{port}_bits_"
    schema = {
        "valid": f"io_deqDelay_{port}_valid",
        "rcIdx_0": f"{prefix}rcIdx_0",
        "rcIdx_1": f"{prefix}rcIdx_1",
        "fuType": f"{prefix}fuType",
        "robIdx_flag": f"{prefix}robIdx_flag",
        "robIdx_value": f"{prefix}robIdx_value",
        "robIdx_isFormer": f"{prefix}robIdx_isFormer",
        "chanelIdx": f"{prefix}chanelIdx",
        "dataSources_0_value": f"{prefix}dataSources_0_value",
        "dataSources_1_value": f"{prefix}dataSources_1_value",
        "exuSources_0_value": f"{prefix}exuSources_0_value",
        "exuSources_1_value": f"{prefix}exuSources_1_value",
        "loadDependency_0": f"{prefix}loadDependency_0",
        "loadDependency_1": f"{prefix}loadDependency_1",
        "loadDependency_2": f"{prefix}loadDependency_2",
    }
    if port == 0:
        schema.update(
            {
                "rfWen": f"{prefix}rfWen",
                "pdest": f"{prefix}pdest",
            }
        )
    else:
        schema.update(
            {
                "ftqIdx_flag": f"{prefix}ftqIdx_flag",
                "ftqIdx_value": f"{prefix}ftqIdx_value",
                "ftqOffset": f"{prefix}ftqOffset",
            }
        )
        for src in range(2):
            for bank in range(4):
                schema[f"rfBankRen_{src}_{bank}"] = f"{prefix}rfBankRen_{src}_{bank}"
    return schema


def _og1_schema(port):
    prefix = f"io_deqOg1Payload_{port}_"
    fields = [
        "fuOpType",
        "selImm",
        "imm",
        "psrc_0",
        "psrc_1",
    ]
    if port == 1:
        fields = ["isRVC", "predTaken", "rasAction", *fields]
    return {name: f"{prefix}{name}" for name in fields}


@dataclass
class IssueQueueBundles:
    """Flat, checked handles for all transaction-relevant DUT ports."""

    enq: tuple
    flush: Bundle
    responses: Bundle
    wakeup_from_wb: Bundle
    wakeup_from_iq: tuple
    wakeup_from_wb_delayed: Bundle
    wakeup_from_iq_delayed: tuple
    wakeup_from_exu: Bundle
    cancels: Bundle
    outputs: Bundle

    @classmethod
    def bind(cls, dut):
        flush = Bundle.bind(
            dut,
            {
                "valid": "io_flush_valid",
                "level": "io_flush_bits_level",
                "robIdx_flag": "io_flush_bits_robIdx_flag",
                "robIdx_value": "io_flush_bits_robIdx_value",
                "robIdx_isFormer": "io_flush_bits_robIdx_isFormer",
            },
        )
        responses = Bundle.bind(
            dut,
            {
                "og0_0_failed": "io_og0Resp_0_failed",
                "og0_1_failed": "io_og0Resp_1_failed",
                "og1_0_failed": "io_og1Resp_0_failed",
                "og1_0_finalSuccess": "io_og1Resp_0_finalSuccess",
                "og1_1_finalSuccess": "io_og1Resp_1_finalSuccess",
            },
        )
        wakeup_from_wb = Bundle.bind(
            dut,
            {
                "valid": "io_wakeupFromWB_1_valid",
                "rfWen": "io_wakeupFromWB_1_bits_rfWen",
                "pdest": "io_wakeupFromWB_1_bits_pdest",
            },
        )
        wakeup_from_wb_delayed = Bundle.bind(
            dut,
            {
                "valid": "io_wakeupFromWBDelayed_1_valid",
                "rfWen": "io_wakeupFromWBDelayed_1_bits_rfWen",
                "pdest": "io_wakeupFromWBDelayed_1_bits_pdest",
            },
        )
        iq_schemas = []
        iq_delayed_schemas = []
        for index in range(9):
            prefix = f"io_wakeupFromIQ_{index}_bits_"
            fields = {
                "rfWen": f"{prefix}rfWen",
                "pdest": f"{prefix}pdest",
                "rcDest": f"{prefix}rcDest",
            }
            if index <= 5:
                for dep in range(3):
                    fields[f"loadDependency_{dep}"] = f"{prefix}loadDependency_{dep}"
                fields["is0Lat"] = f"{prefix}is0Lat"
            iq_schemas.append(Bundle.bind(dut, fields))

            delayed_prefix = f"io_wakeupFromIQDelayed_{index}_bits_"
            delayed_fields = {
                "rfWen": f"{delayed_prefix}rfWen",
                "pdest": f"{delayed_prefix}pdest",
                "rcDest": f"{delayed_prefix}rcDest",
            }
            if index <= 5:
                for dep in range(3):
                    delayed_fields[f"loadDependency_{dep}"] = (
                        f"{delayed_prefix}loadDependency_{dep}"
                    )
                delayed_fields["is0Lat"] = f"{delayed_prefix}is0Lat"
            iq_delayed_schemas.append(Bundle.bind(dut, delayed_fields))
        wakeup_from_exu = Bundle.bind(
            dut,
            {
                "valid": "io_wakeupFromExu_0_valid",
                "rfWen": "io_wakeupFromExu_0_bits_rfWen",
                "pdest": "io_wakeupFromExu_0_bits_pdest",
            },
        )
        cancels = Bundle.bind(
            dut,
            {
                **{f"og0Cancel_{idx}": f"io_og0Cancel_{idx}" for idx in (0, 2, 4, 6, 7, 8)},
                **{
                    f"ldCancel_{idx}": f"io_ldCancel_{idx}_ld2Cancel"
                    for idx in range(3)
                },
                "replaceRCIdx_0": "io_replaceRCIdx_0",
            },
        )

        outputs_schema = {
            "enq_0_ready": "io_enq_0_ready",
            "validCntDeqVec_0": "io_validCntDeqVec_0",
            "validCntDeqVec_1": "io_validCntDeqVec_1",
            "wakeupToIQ_0_valid": "io_wakeupToIQ_0_valid",
            "wakeupToIQ_0_rfWen": "io_wakeupToIQ_0_bits_rfWen",
            "wakeupToIQ_0_pdest": "io_wakeupToIQ_0_bits_pdest",
            "wakeupToIQ_0_is0Lat": "io_wakeupToIQ_0_bits_is0Lat",
            "wakeupToIQ_0_rcDest": "io_wakeupToIQ_0_bits_rcDest",
            "wakeupToIQ_0_loadDependency_0": "io_wakeupToIQ_0_bits_loadDependency_0",
            "wakeupToIQ_0_loadDependency_1": "io_wakeupToIQ_0_bits_loadDependency_1",
            "wakeupToIQ_0_loadDependency_2": "io_wakeupToIQ_0_bits_loadDependency_2",
        }
        for port in (0, 1):
            outputs_schema[f"deq_{port}"] = Bundle.bind(dut, _deq_schema(port))
            outputs_schema[f"og1_{port}"] = Bundle.bind(dut, _og1_schema(port))
        for copy in range(7):
            outputs_schema[f"wakeupToIQ_0_pdestCopy_{copy}"] = (
                f"io_wakeupToIQ_0_bits_pdestCopy_{copy}"
            )
            outputs_schema[f"wakeupToIQ_0_rfWenCopy_{copy}"] = (
                f"io_wakeupToIQ_0_bits_rfWenCopy_{copy}"
            )
            for dep in range(3):
                outputs_schema[f"wakeupToIQ_0_loadDependencyCopy_{copy}_{dep}"] = (
                    f"io_wakeupToIQ_0_bits_loadDependencyCopy_{copy}_{dep}"
                )

        # Bundle.bind only accepts port names, so output deq/og1 bundles stay
        # separate in a small holder while scalar outputs use one flat bundle.
        leaf_outputs = {
            key: value
            for key, value in outputs_schema.items()
            if isinstance(value, str)
        }
        nested_outputs = {
            key: value
            for key, value in outputs_schema.items()
            if isinstance(value, Bundle)
        }
        outputs = _OutputBundles(Bundle.bind(dut, leaf_outputs), **nested_outputs)

        return cls(
            enq=(Bundle.bind(dut, _enq_schema(0)), Bundle.bind(dut, _enq_schema(1))),
            flush=flush,
            responses=responses,
            wakeup_from_wb=wakeup_from_wb,
            wakeup_from_iq=tuple(iq_schemas),
            wakeup_from_wb_delayed=wakeup_from_wb_delayed,
            wakeup_from_iq_delayed=tuple(iq_delayed_schemas),
            wakeup_from_exu=wakeup_from_exu,
            cancels=cancels,
            outputs=outputs,
        )


@dataclass
class _OutputBundles:
    flat: Bundle
    deq_0: Bundle
    og1_0: Bundle
    deq_1: Bundle
    og1_1: Bundle
