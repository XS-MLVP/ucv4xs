"""Read a complete observable LoadUnitS2 port snapshot from the real DUT.

The snapshot contains only actual exported pin values (post-edge state).  It is
the raw observation input for the functional coverage model; no test name,
scenario tag or expected value is read here.
"""

from __future__ import annotations

_IN_EXCEPTION_BITS = (3, 5, 6, 7, 13, 15, 19, 21, 23)
_OUT_EXCEPTION_BITS = (3, 4, 5, 6, 7, 13, 15, 19, 21, 23)
_OUT_CAUSE_BITS = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11)


def _bits16(dut, prefix: str) -> int:
    value = 0
    for index in range(16):
        if int(getattr(dut, f"{prefix}_bits_forwardMask_{index}").value):
            value |= 1 << index
    return value


def _rob(dut, prefix: str) -> dict:
    return {
        "flag": int(getattr(dut, f"{prefix}_flag").value),
        "value": int(getattr(dut, f"{prefix}_value").value),
        "isFormer": int(getattr(dut, f"{prefix}_isFormer").value),
    }


def _nuke_req(dut, index: int) -> dict:
    base = f"io_staNukeQueryReq_{index}"
    return {
        "valid": int(getattr(dut, f"{base}_valid").value),
        "rob": _rob(dut, f"{base}_bits_robIdx"),
        "sqIdx_value": int(getattr(dut, f"{base}_bits_sqIdx_value").value),
        "paddr": int(getattr(dut, f"{base}_bits_paddr").value),
        "mask": int(getattr(dut, f"{base}_bits_mask").value),
        "matchType": int(getattr(dut, f"{base}_bits_matchType").value),
    }


def read_dut_snapshot(dut) -> dict:
    """Capture every port field used by the functional coverage model."""
    def r(name: str) -> int:
        return int(getattr(dut, name).value)

    return {
        "reset": r("reset"),
        "comb": {
            "unalignTailValid": r("io_unalignTailValid"),
            "dcacheKill": r("io_dcacheKill"),
            "rrBankCandidate": r("io_rrBankConflictFastReplayCandidate"),
        },
        "in": {
            "valid": r("io_pipeIn_valid"),
            "entrance": r("io_pipeIn_bits_entrance"),
            "instrType": r("io_pipeIn_bits_accessType_instrType"),
            "pftType": r("io_pipeIn_bits_accessType_pftType"),
            "trigger": r("io_pipeIn_bits_uop_trigger"),
            "exc": {str(i): r(f"io_pipeIn_bits_uop_exceptionVec_{i}") for i in _IN_EXCEPTION_BITS},
            "align": r("io_pipeIn_bits_align"),
            "unalignHead": r("io_pipeIn_bits_unalignHead"),
            "mask": r("io_pipeIn_bits_mask"),
            "paddr": r("io_pipeIn_bits_paddr"),
            "vaddr": r("io_pipeIn_bits_vaddr"),
            "fullva": r("io_pipeIn_bits_fullva"),
            "size": r("io_pipeIn_bits_size"),
            "tlb": r("io_pipeIn_bits_tlbAccessResult"),
            "pbmt": r("io_pipeIn_bits_pbmt"),
            "gpaddr": r("io_pipeIn_bits_gpaddr"),
            "replayQueueIdx": r("io_pipeIn_bits_replayQueueIdx"),
            "cause11": r("io_pipeIn_bits_cause_11"),
            "specialModeReplay": r("io_pipeIn_bits_specialModeReplay"),
            "fastReplayNukeFirst": r("io_pipeIn_bits_fastReplayNukeFirst"),
            "uncacheReplay": r("io_pipeIn_bits_uncacheReplay"),
            "ncReplay": r("io_pipeIn_bits_ncReplay"),
            "shouldFastReplay": r("io_pipeIn_bits_shouldFastReplay"),
            "storeSetHit": r("io_pipeIn_bits_uop_storeSetHit"),
            "fuOpType": r("io_pipeIn_bits_uop_fuOpType"),
            "rob": _rob(dut, "io_pipeIn_bits_uop_robIdx"),
            "lqIdx": {
                "flag": r("io_pipeIn_bits_uop_lqIdx_flag"),
                "value": r("io_pipeIn_bits_uop_lqIdx_value"),
            },
            "sqIdx": {
                "first_flag": r("io_pipeIn_bits_uop_sqIdx_first_flag"),
                "second_flag": r("io_pipeIn_bits_uop_sqIdx_second_flag"),
                "value": r("io_pipeIn_bits_uop_sqIdx_value"),
            },
            "waitSqIdx": {
                "first_flag": r("io_pipeIn_bits_uop_waitSqIdx_first_flag"),
                "second_flag": r("io_pipeIn_bits_uop_waitSqIdx_second_flag"),
                "value": r("io_pipeIn_bits_uop_waitSqIdx_value"),
            },
            "isRVC": r("io_pipeIn_bits_uop_isRVC"),
            "ftqPtr": {
                "flag": r("io_pipeIn_bits_uop_ftqPtr_flag"),
                "value": r("io_pipeIn_bits_uop_ftqPtr_value"),
            },
            "ftqOffset": r("io_pipeIn_bits_uop_ftqOffset"),
        },
        "redirect": {
            "valid": r("io_redirect_valid"),
            "level": r("io_redirect_bits_level"),
            "flag": r("io_redirect_bits_robIdx_flag"),
            "value": r("io_redirect_bits_robIdx_value"),
            "isFormer": r("io_redirect_bits_robIdx_isFormer"),
        },
        "pmp": {
            "ld": r("io_pmp_ld"),
            "instr": r("io_pmp_instr"),
            "mmio": r("io_pmp_mmio"),
        },
        "tlbHint": {"id": r("io_tlbHint_id"), "full": r("io_tlbHint_full")},
        "dcache": {
            "miss": r("io_dcacheResp_bits_miss"),
            "mshr_id": r("io_dcacheResp_bits_mshr_id"),
            "meta_prefetch": r("io_dcacheResp_bits_meta_prefetch"),
            "handled": r("io_dcacheResp_bits_handled"),
            "bankConflict": r("io_dcacheBankConflict"),
            "rrBankConflict": r("io_dcacheRRBankConflict"),
            "mshrNack": r("io_dcacheMSHRNack"),
        },
        "rrGrant": r("io_rrBankConflictFastReplayGrant"),
        "forward": {
            "sq": {
                "valid": r("io_sqForwardResp_valid"),
                "forwardMask": _bits16(dut, "io_sqForwardResp"),
                "forwardInvalid": r("io_sqForwardResp_bits_forwardInvalid"),
                "matchInvalid": r("io_sqForwardResp_bits_matchInvalid"),
                "addrInvalid_valid": r("io_sqForwardResp_bits_addrInvalid_valid"),
                "addrInvalid_value": r("io_sqForwardResp_bits_addrInvalid_bits_value"),
                "dataInvalid_valid": r("io_sqForwardResp_bits_dataInvalid_valid"),
                "dataInvalid_value": r("io_sqForwardResp_bits_dataInvalid_bits_value"),
            },
            "sbuffer": {
                "valid": r("io_sbufferForwardResp_valid"),
                "forwardMask": _bits16(dut, "io_sbufferForwardResp"),
                "matchInvalid": r("io_sbufferForwardResp_bits_matchInvalid"),
            },
            "uncache": {
                "valid": r("io_uncacheForwardResp_valid"),
                "forwardMask": _bits16(dut, "io_uncacheForwardResp"),
                "matchInvalid": r("io_uncacheForwardResp_bits_matchInvalid"),
            },
            "mshr": {
                "valid": r("io_mshrForwardResp_valid"),
                "forwardMask": _bits16(dut, "io_mshrForwardResp"),
                "denied": r("io_mshrForwardResp_bits_denied"),
                "corrupt": r("io_mshrForwardResp_bits_corrupt"),
            },
            "tld": {
                "valid": r("io_tldForwardResp_valid"),
                "denied": r("io_tldForwardResp_bits_denied"),
                "corrupt": r("io_tldForwardResp_bits_corrupt"),
            },
            "bypass": {
                "valid": r("io_uncacheBypassResp_valid"),
                "nderr": r("io_uncacheBypassResp_bits_nderr"),
                "derr": r("io_uncacheBypassResp_bits_derr"),
            },
        },
        "stdDataWrite": {
            "current_0": (r("io_stdDataWrite_current_0_valid"), r("io_stdDataWrite_current_0_bits_value")),
            "current_1": (r("io_stdDataWrite_current_1_valid"), r("io_stdDataWrite_current_1_bits_value")),
            "previous_0": (r("io_stdDataWrite_previous_0_valid"), r("io_stdDataWrite_previous_0_bits_value")),
            "previous_1": (r("io_stdDataWrite_previous_1_valid"), r("io_stdDataWrite_previous_1_bits_value")),
        },
        "sta": [_nuke_req(dut, 0), _nuke_req(dut, 1)],
        "ready": {"rar": r("io_rarNukeQueryReq_ready"), "raw": r("io_rawNukeQueryReq_ready")},
        "out": {
            "valid": r("io_pipeOut_valid"),
            "entrance": r("io_pipeOut_bits_entrance"),
            "instrType": r("io_pipeOut_bits_accessType_instrType"),
            "pftType": r("io_pipeOut_bits_accessType_pftType"),
            "trigger": r("io_pipeOut_bits_uop_trigger"),
            "exc": {str(i): r(f"io_pipeOut_bits_uop_exceptionVec_{i}") for i in _OUT_EXCEPTION_BITS},
            "rob": _rob(dut, "io_pipeOut_bits_uop_robIdx"),
            "lqIdx": {
                "flag": r("io_pipeOut_bits_uop_lqIdx_flag"),
                "value": r("io_pipeOut_bits_uop_lqIdx_value"),
            },
            "sqIdx": {
                "first_flag": r("io_pipeOut_bits_uop_sqIdx_first_flag"),
                "second_flag": r("io_pipeOut_bits_uop_sqIdx_second_flag"),
                "value": r("io_pipeOut_bits_uop_sqIdx_value"),
            },
            "paddr": r("io_pipeOut_bits_paddr"),
            "vaddr": r("io_pipeOut_bits_vaddr"),
            "fullva": r("io_pipeOut_bits_fullva"),
            "mask": r("io_pipeOut_bits_mask"),
            "size": r("io_pipeOut_bits_size"),
            "pmp_mmio": r("io_pipeOut_bits_pmp_mmio"),
            "nc": r("io_pipeOut_bits_nc"),
            "mmio": r("io_pipeOut_bits_mmio"),
            "mshrId": r("io_pipeOut_bits_mshrId"),
            "replayQueueIdx": r("io_pipeOut_bits_replayQueueIdx"),
            "cause": {i: r(f"io_pipeOut_bits_cause_{i}") for i in _OUT_CAUSE_BITS},
            "causeOrR": r("io_pipeOut_bits_causeOrR"),
            "troubleMaker": r("io_pipeOut_bits_troubleMaker"),
            "shouldFastReplay": r("io_pipeOut_bits_shouldFastReplay"),
            "shouldWakeup": r("io_pipeOut_bits_shouldWakeup"),
            "shouldWriteback": r("io_pipeOut_bits_shouldWriteback"),
            "matchInvalid": r("io_pipeOut_bits_matchInvalid"),
            "uncacheReplay": r("io_pipeOut_bits_uncacheReplay"),
            "ncReplay": r("io_pipeOut_bits_ncReplay"),
            "specialModeReplay": r("io_pipeOut_bits_specialModeReplay"),
            "handledByMSHR": r("io_pipeOut_bits_handledByMSHR"),
            "dataInvalidSqIdx": r("io_pipeOut_bits_dataInvalidSqIdx_value"),
            "addrInvalidSqIdx": r("io_pipeOut_bits_addrInvalidSqIdx_value"),
            "tlbId": r("io_pipeOut_bits_tlbId"),
            "tlbFull": r("io_pipeOut_bits_tlbFull"),
            "rrBankConflictFastReplay": r("io_pipeOut_bits_rrBankConflictFastReplay"),
            "rrBankConflictFastReplayGrant": r("io_pipeOut_bits_rrBankConflictFastReplayGrant"),
        },
        "query": {
            "rar_valid": r("io_rarNukeQueryReq_valid"),
            "rar_dataValid": r("io_rarNukeQueryReq_bits_dataValid"),
            "rar_nc": r("io_rarNukeQueryReq_bits_nc"),
            "rar_paddr": r("io_rarNukeQueryReq_bits_paddr"),
            "rar_rob_flag": r("io_rarNukeQueryReq_bits_robIdx_flag"),
            "rar_rob_value": r("io_rarNukeQueryReq_bits_robIdx_value"),
            "rar_lq_flag": r("io_rarNukeQueryReq_bits_lqIdx_flag"),
            "rar_lq_value": r("io_rarNukeQueryReq_bits_lqIdx_value"),
            "raw_valid": r("io_rawNukeQueryReq_valid"),
            "raw_dataValid": r("io_rawNukeQueryReq_bits_dataValid"),
            "raw_paddr": r("io_rawNukeQueryReq_bits_paddr"),
            "raw_sq_value": r("io_rawNukeQueryReq_bits_sqIdx_value"),
            "raw_mask": r("io_rawNukeQueryReq_bits_mask"),
            "raw_isRVC": r("io_rawNukeQueryReq_bits_isRVC"),
            "raw_ftqPtr_flag": r("io_rawNukeQueryReq_bits_ftqPtr_flag"),
            "raw_ftqPtr_value": r("io_rawNukeQueryReq_bits_ftqPtr_value"),
            "raw_ftqOffset": r("io_rawNukeQueryReq_bits_ftqOffset"),
        },
        "train": {
            "valid": r("io_prefetchTrain_valid"),
            "rob_flag": r("io_prefetchTrain_bits_robIdx_flag"),
            "rob_value": r("io_prefetchTrain_bits_robIdx_value"),
            "rob_isFormer": r("io_prefetchTrain_bits_robIdx_isFormer"),
            "vaddr": r("io_prefetchTrain_bits_vaddr"),
            "paddr": r("io_prefetchTrain_bits_paddr"),
            "miss": r("io_prefetchTrain_bits_miss"),
            "metaSource": r("io_prefetchTrain_bits_metaSource"),
            "isFirstIssue": r("io_prefetchTrain_bits_isFirstIssue"),
            "isHwPrefetch": r("io_prefetchTrain_bits_isHwPrefetch"),
        },
        "perf": {str(i): r(f"io_perf_{i}_value") for i in range(4)},
    }
