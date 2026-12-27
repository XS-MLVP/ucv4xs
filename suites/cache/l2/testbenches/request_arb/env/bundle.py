"""Fixed public-292ba8ef6 RequestArb port contract and ownership boundary.

Mapping transcribed from accepted inputs/rtl2spec/evidence/ports.csv (1383
ports). The repeated task and msInfo layouts were checked for identical field
names and widths across every instance. This describes the observable leaf
surface only; see OPEN-DIR-01 for the 3-bit directory opcode and OPEN-PARENT-01,
OPEN-BUF-01 and OPEN-RESET-01 for unobservable parent obligations.
"""

from types import MappingProxyType

from toffee import Bundle

SOURCE_PREFIX = MappingProxyType({
    "A": "io_sinkA", "B": "io_sinkB", "C": "io_sinkC", "M": "io_mshrTask",
})
TASK_WIDTHS = MappingProxyType({
    "channel": 3,
    "txChannel": 3,
    "set": 10,
    "tag": 30,
    "off": 6,
    "alias": 2,
    "vaddr": 44,
    "isKeyword": 1,
    "opcode": 4,
    "param": 3,
    "size": 3,
    "sourceId": 8,
    "bufIdx": 2,
    "needProbeAckData": 1,
    "denied": 1,
    "corrupt": 1,
    "mshrTask": 1,
    "mshrId": 8,
    "aliasTask": 1,
    "useProbeData": 1,
    "mshrRetry": 1,
    "readProbeDataDown": 1,
    "fromL2pft": 1,
    "needHint": 1,
    "cdpPfDepth": 2,
    "dirty": 1,
    "way": 3,
    "meta_dirty": 1,
    "meta_state": 2,
    "meta_clients": 1,
    "meta_alias": 2,
    "meta_prefetch": 1,
    "meta_prefetchSrc": 4,
    "meta_accessed": 1,
    "meta_tagErr": 1,
    "meta_dataErr": 1,
    "meta_cdpPfDepth": 2,
    "metaWen": 1,
    "tagWen": 1,
    "dsWen": 1,
    "wayMask": 8,
    "replTask": 1,
    "cmoTask": 1,
    "cmoAll": 1,
    "reqSource": 5,
    "mergeA": 1,
    "aMergeTask_off": 6,
    "aMergeTask_alias": 2,
    "aMergeTask_vaddr": 44,
    "aMergeTask_isKeyword": 1,
    "aMergeTask_opcode": 3,
    "aMergeTask_param": 3,
    "aMergeTask_sourceId": 8,
    "aMergeTask_meta_dirty": 1,
    "aMergeTask_meta_state": 2,
    "aMergeTask_meta_clients": 1,
    "aMergeTask_meta_alias": 2,
    "aMergeTask_meta_prefetch": 1,
    "aMergeTask_meta_prefetchSrc": 4,
    "aMergeTask_meta_accessed": 1,
    "aMergeTask_meta_tagErr": 1,
    "aMergeTask_meta_dataErr": 1,
    "aMergeTask_meta_cdpPfDepth": 2,
    "snpHitRelease": 1,
    "snpHitReleaseToInval": 1,
    "snpHitReleaseToClean": 1,
    "snpHitReleaseWithData": 1,
    "snpHitReleaseIdx": 8,
    "snpHitReleaseMeta_dirty": 1,
    "snpHitReleaseMeta_state": 2,
    "snpHitReleaseMeta_clients": 1,
    "snpHitReleaseMeta_alias": 2,
    "snpHitReleaseMeta_prefetch": 1,
    "snpHitReleaseMeta_prefetchSrc": 4,
    "snpHitReleaseMeta_accessed": 1,
    "snpHitReleaseMeta_tagErr": 1,
    "snpHitReleaseMeta_dataErr": 1,
    "snpHitReleaseMeta_cdpPfDepth": 2,
    "tgtID": 11,
    "srcID": 11,
    "txnID": 12,
    "homeNID": 11,
    "dbID": 12,
    "fwdNID": 11,
    "fwdTxnID": 12,
    "chiOpcode": 7,
    "resp": 3,
    "fwdState": 3,
    "pCrdType": 4,
    "retToSrc": 1,
    "likelyshared": 1,
    "expCompAck": 1,
    "allowRetry": 1,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 1,
    "memAttr_ewa": 1,
    "traceTag": 1,
})
MSINFO_WIDTHS = MappingProxyType({
    "channel": 3,
    "set": 10,
    "way": 3,
    "reqTag": 30,
    "reqSource": 5,
    "reqTimer": 16,
    "willFree": 1,
    "aliasTask": 1,
    "needRelease": 1,
    "blockRefill": 1,
    "meta_dirty": 1,
    "meta_state": 2,
    "meta_clients": 1,
    "meta_alias": 2,
    "meta_prefetch": 1,
    "meta_prefetchSrc": 4,
    "meta_accessed": 1,
    "meta_tagErr": 1,
    "meta_dataErr": 1,
    "meta_cdpPfDepth": 2,
    "metaTag": 30,
    "dirHit": 1,
    "isAcqOrPrefetch": 1,
    "isPrefetch": 1,
    "param": 3,
    "mergeA": 1,
    "w_grantfirst": 1,
    "w_grantlast": 1,
    "w_grant": 1,
    "s_release": 1,
    "s_refill": 1,
    "s_cmoresp": 1,
    "s_cmometaw": 1,
    "w_releaseack": 1,
    "w_replResp": 1,
    "w_rprobeacklast": 1,
    "replaceData": 1,
    "releaseToClean": 1,
})

# Name: (direction, width). Clock ownership belongs to the backend.
_PORTS = {
    "clock": ("input", 1),
    "reset": ("input", 1),
    "io_sinkA_ready": ("output", 1),
    "io_sinkA_valid": ("input", 1),
    "io_ATag": ("input", 30),
    "io_ASet": ("input", 10),
    "io_s1Entrance_valid": ("output", 1),
    "io_s1Entrance_bits_set": ("output", 10),
    "io_sinkB_ready": ("output", 1),
    "io_sinkB_valid": ("input", 1),
    "io_sinkC_ready": ("output", 1),
    "io_sinkC_valid": ("input", 1),
    "io_mshrTask_ready": ("output", 1),
    "io_mshrTask_valid": ("input", 1),
    "io_dirRead_s1_ready": ("input", 1),
    "io_dirRead_s1_valid": ("output", 1),
    "io_dirRead_s1_bits_tag": ("output", 30),
    "io_dirRead_s1_bits_set": ("output", 10),
    "io_dirRead_s1_bits_wayMask": ("output", 8),
    "io_dirRead_s1_bits_replacerInfo_channel": ("output", 3),
    "io_dirRead_s1_bits_replacerInfo_opcode": ("output", 3),
    "io_dirRead_s1_bits_replacerInfo_reqSource": ("output", 5),
    "io_dirRead_s1_bits_replacerInfo_refill_prefetch": ("output", 1),
    "io_dirRead_s1_bits_refill": ("output", 1),
    "io_dirRead_s1_bits_mshrId": ("output", 8),
    "io_dirRead_s1_bits_cmoAll": ("output", 1),
    "io_dirRead_s1_bits_cmoWay": ("output", 3),
    "io_taskToPipe_s2_valid": ("output", 1),
    "io_mshrHintQInfo_valid": ("output", 1),
    "io_sinkCHintQInfo_valid": ("output", 1),
    "io_hint_s1QueueFull": ("input", 1),
    "io_refillBufRead_s2_valid": ("output", 1),
    "io_refillBufRead_s2_bits_id": ("output", 8),
    "io_releaseBufRead_s2_valid": ("output", 1),
    "io_releaseBufRead_s2_bits_id": ("output", 8),
    "io_status_s1_tags_0": ("output", 30),
    "io_status_s1_tags_1": ("output", 30),
    "io_status_s1_tags_2": ("output", 30),
    "io_status_s1_tags_3": ("output", 30),
    "io_status_s1_sets_0": ("output", 10),
    "io_status_s1_sets_1": ("output", 10),
    "io_status_s1_sets_2": ("output", 10),
    "io_status_s1_sets_3": ("output", 10),
    "io_status_vec_0_valid": ("output", 1),
    "io_status_vec_0_bits_channel": ("output", 3),
    "io_status_vec_1_valid": ("output", 1),
    "io_status_vec_1_bits_channel": ("output", 3),
    "io_status_vec_toTX_0_valid": ("output", 1),
    "io_status_vec_toTX_0_bits_channel": ("output", 3),
    "io_status_vec_toTX_0_bits_txChannel": ("output", 3),
    "io_status_vec_toTX_0_bits_mshrTask": ("output", 1),
    "io_status_vec_toTX_1_valid": ("output", 1),
    "io_status_vec_toTX_1_bits_channel": ("output", 3),
    "io_status_vec_toTX_1_bits_txChannel": ("output", 3),
    "io_status_vec_toTX_1_bits_mshrTask": ("output", 1),
    "io_fromMSHRCtl_blockG_s1": ("input", 1),
    "io_fromMSHRCtl_blockA_s1": ("input", 1),
    "io_fromMSHRCtl_blockB_s1": ("input", 1),
    "io_fromMSHRCtl_blockC_s1": ("input", 1),
    "io_fromMainPipe_blockG_s1": ("input", 1),
    "io_fromMainPipe_blockA_s1": ("input", 1),
    "io_fromMainPipe_blockB_s1": ("input", 1),
    "io_fromMainPipe_blockC_s1": ("input", 1),
    "io_fromGrantBuffer_blockSinkReqEntrance_blockG_s1": ("input", 1),
    "io_fromGrantBuffer_blockSinkReqEntrance_blockA_s1": ("input", 1),
    "io_fromGrantBuffer_blockSinkReqEntrance_blockB_s1": ("input", 1),
    "io_fromGrantBuffer_blockSinkReqEntrance_blockC_s1": ("input", 1),
    "io_fromGrantBuffer_blockMSHRReqEntrance": ("input", 1),
    "io_fromTXDAT_blockMSHRReqEntrance": ("input", 1),
    "io_fromTXDAT_blockSinkBReqEntrance": ("input", 1),
    "io_fromTXRSP_blockMSHRReqEntrance": ("input", 1),
    "io_fromTXRSP_blockSinkBReqEntrance": ("input", 1),
    "io_fromTXREQ_blockMSHRReqEntrance": ("input", 1),
}
for prefix in SOURCE_PREFIX.values():
    _PORTS.update({f"{prefix}_bits_{field}": ("input", width)
                   for field, width in TASK_WIDTHS.items()})
for prefix in ("io_taskToPipe_s2", "io_mshrHintQInfo", "io_sinkCHintQInfo"):
    _PORTS.update({f"{prefix}_bits_{field}": ("output", width)
                   for field, width in TASK_WIDTHS.items()})
for i in range(16):
    _PORTS[f"io_msInfo_{i}_valid"] = ("input", 1)
    _PORTS.update({f"io_msInfo_{i}_bits_{field}": ("input", width)
                   for field, width in MSINFO_WIDTHS.items()})
PORTS = MappingProxyType(_PORTS)
INPUTS = frozenset(name for name, (direction, _) in PORTS.items()
                   if direction == "input")
OUTPUTS = frozenset(PORTS) - INPUTS


# The framework binds all exported signals; the separate fixed table checks the
# complete native shape before binding (including any new or missing field).
def _bind_native(dut):
    return Bundle.bind(dut, {name: name for name in PORTS})


class RequestArbBundle:
    """Bind the full fixed port contract to one native DUT.

    XData exports scalar bits with width zero internally, so only that
    representation is normalized to one. Claim checks cover clock/reset and
    data pins; no second writer is permitted.
    """

    def __init__(self, dut):
        if getattr(dut, "_request_arb_bundle_bound", False):
            raise RuntimeError("RequestArb Bundle already bound to this DUT")
        keys = set(dut.xport.GetKeys())
        if keys != set(PORTS):
            raise ValueError(f"RequestArb port set mismatch: missing={sorted(set(PORTS) - keys)}, "
                             f"unexpected={sorted(keys - set(PORTS))}")
        for name, (direction, width) in PORTS.items():
            pin = dut.xport.Get(name)
            actual_width = max(1, pin.W())
            if actual_width != width:
                raise ValueError(f"{name}: width {actual_width}, expected {width}")
            if (bool(pin.IsInIO()), bool(pin.IsOutIO())) != (direction == "input", direction == "output"):
                raise ValueError(f"{name}: direction mismatch, expected {direction}")
        self._bound = _bind_native(dut)
        self._pins = {name: getattr(self._bound, name) for name in PORTS}
        self._claims = {}
        dut._request_arb_bundle_bound = True

    def claim(self, owner, names):
        names = tuple(names)
        if len(names) != len(set(names)):
            raise ValueError("duplicate port in claim")
        for name in names:
            if name not in INPUTS:
                raise ValueError(f"{name}: cannot claim non-input or missing port")
            if name in self._claims:
                raise ValueError(f"{name}: already claimed")
        self._claims.update(dict.fromkeys(names, owner))

    def drive(self, owner, values):
        for name, value in values.items():
            if name not in self._claims or self._claims[name] is not owner:
                raise ValueError(f"{name}: write without matching claim")
            width = PORTS[name][1]
            if not isinstance(value, int) or not 0 <= value < (1 << width):
                raise ValueError(f"{name}: value {value!r} does not fit {width} bits")
        for name, value in values.items():
            self._pins[name].ImmSet(value)

    def snapshot(self):
        """Return an immutable, complete set of current physical observations."""
        return MappingProxyType({name: int(pin.U()) for name, pin in self._pins.items()})
