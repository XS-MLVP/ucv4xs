"""Bind the accepted DefaultConfig port schema to one native MSHRCtl."""

from collections import Counter
from types import MappingProxyType

from toffee import Bundle


# Source: inputs/rtl2spec/evidence/ports.csv, checked against the Picker XData
# declarations. Each group describes input then output suffixes; an omitted
# width means one bit. Indexed groups use the exported slot order.
_CHANNELS = (
    ("io_fromMainPipe_mshr_alloc_s3_", 0,
     "valid bits_dirResult_hit bits_dirResult_tag:30 bits_dirResult_set:10 "
     "bits_dirResult_way:3 bits_dirResult_meta_dirty bits_dirResult_meta_state:2 "
     "bits_dirResult_meta_clients bits_dirResult_meta_alias:2 "
     "bits_dirResult_meta_prefetch bits_dirResult_meta_prefetchSrc:4 "
     "bits_dirResult_meta_accessed bits_dirResult_meta_tagErr "
     "bits_dirResult_meta_dataErr bits_dirResult_meta_cdpPfDepth:2 "
     "bits_dirResult_error bits_state_s_acquire bits_state_s_rprobe "
     "bits_state_s_pprobe bits_state_s_release bits_state_s_probeack "
     "bits_state_s_refill bits_state_s_cmoresp bits_state_w_rprobeackfirst "
     "bits_state_w_rprobeacklast bits_state_w_pprobeackfirst "
     "bits_state_w_pprobeacklast bits_state_w_grantfirst bits_state_w_grantlast "
     "bits_state_w_grant bits_state_w_releaseack bits_state_w_replResp "
     "bits_state_s_rcompack bits_state_s_dct bits_task_channel:3 bits_task_set:10 "
     "bits_task_tag:30 bits_task_off:6 bits_task_alias:2 bits_task_isKeyword "
     "bits_task_opcode:4 bits_task_param:3 bits_task_sourceId:8 "
     "bits_task_aliasTask bits_task_fromL2pft bits_task_cdpPfDepth:2 "
     "bits_task_reqSource:5 bits_task_snpHitRelease bits_task_snpHitReleaseToInval "
     "bits_task_snpHitReleaseToClean bits_task_snpHitReleaseWithData "
     "bits_task_snpHitReleaseIdx:8 bits_task_snpHitReleaseMeta_dirty "
     "bits_task_snpHitReleaseMeta_state:2 bits_task_snpHitReleaseMeta_clients "
     "bits_task_snpHitReleaseMeta_alias:2 bits_task_snpHitReleaseMeta_prefetch "
     "bits_task_snpHitReleaseMeta_prefetchSrc:4 "
     "bits_task_snpHitReleaseMeta_accessed bits_task_snpHitReleaseMeta_tagErr "
     "bits_task_snpHitReleaseMeta_dataErr bits_task_snpHitReleaseMeta_cdpPfDepth:2 "
     "bits_task_srcID:11 bits_task_txnID:12 bits_task_fwdNID:11 "
     "bits_task_fwdTxnID:12 bits_task_chiOpcode:7 bits_task_retToSrc "
     "bits_task_traceTag",
     ""),
    ("io_pipeStatusVec_", 2,
     "valid",
     ""),
    ("io_mshrTask_", 0,
     "ready",
     "valid bits_channel:3 bits_txChannel:3 bits_set:10 bits_tag:30 bits_off:6 "
     "bits_alias:2 bits_isKeyword bits_opcode:4 bits_param:3 bits_size:3 "
     "bits_sourceId:8 bits_denied bits_corrupt bits_mshrTask bits_mshrId:8 "
     "bits_aliasTask bits_useProbeData bits_mshrRetry bits_readProbeDataDown "
     "bits_fromL2pft bits_dirty bits_way:3 bits_meta_dirty bits_meta_state:2 "
     "bits_meta_clients bits_meta_alias:2 bits_meta_prefetch "
     "bits_meta_prefetchSrc:4 bits_meta_accessed bits_meta_tagErr "
     "bits_meta_dataErr bits_meta_cdpPfDepth:2 bits_metaWen bits_tagWen bits_dsWen "
     "bits_replTask bits_cmoTask bits_reqSource:5 bits_mergeA "
     "bits_aMergeTask_off:6 bits_aMergeTask_alias:2 bits_aMergeTask_vaddr:44 "
     "bits_aMergeTask_isKeyword bits_aMergeTask_opcode:3 bits_aMergeTask_param:3 "
     "bits_aMergeTask_sourceId:8 bits_aMergeTask_meta_dirty "
     "bits_aMergeTask_meta_state:2 bits_aMergeTask_meta_clients "
     "bits_aMergeTask_meta_alias:2 bits_aMergeTask_meta_accessed "
     "bits_snpHitRelease bits_snpHitReleaseToInval bits_snpHitReleaseToClean "
     "bits_snpHitReleaseWithData bits_snpHitReleaseIdx:8 "
     "bits_snpHitReleaseMeta_dirty bits_snpHitReleaseMeta_state:2 "
     "bits_snpHitReleaseMeta_clients bits_snpHitReleaseMeta_alias:2 "
     "bits_snpHitReleaseMeta_prefetch bits_snpHitReleaseMeta_prefetchSrc:4 "
     "bits_snpHitReleaseMeta_accessed bits_snpHitReleaseMeta_tagErr "
     "bits_snpHitReleaseMeta_dataErr bits_snpHitReleaseMeta_cdpPfDepth:2 "
     "bits_tgtID:11 bits_txnID:12 bits_homeNID:11 bits_dbID:12 bits_chiOpcode:7 "
     "bits_resp:3 bits_fwdState:3 bits_retToSrc bits_likelyshared bits_expCompAck "
     "bits_allowRetry bits_memAttr_allocate bits_memAttr_cacheable "
     "bits_memAttr_ewa bits_traceTag"),
    ("io_toTXREQ_", 0,
     "ready",
     "valid bits_qos:4 bits_tgtID:11 bits_txnID:12 bits_opcode:7 bits_size:3 "
     "bits_addr:48 bits_likelyshared bits_allowRetry bits_order:2 bits_pCrdType:4 "
     "bits_memAttr_allocate bits_memAttr_cacheable bits_memAttr_device "
     "bits_memAttr_ewa bits_snpAttr bits_expCompAck"),
    ("io_toTXRSP_", 0,
     "ready",
     "valid bits_tgtID:11 bits_txnID:12 bits_opcode:5 bits_traceTag"),
    ("io_toSourceB_", 0,
     "ready",
     "valid bits_opcode:3 bits_param:2 bits_address:48 bits_data:256"),
    ("io_grantStatus_", 16,
     "valid set:10 tag:30",
     ""),
    ("io_resps_sinkC_", 0,
     "valid set:10 tag:30 respInfo_opcode:3 respInfo_param:3 respInfo_last "
     "respInfo_denied respInfo_corrupt",
     ""),
    ("io_resps_rxrsp_", 0,
     "valid mshrId:8 respInfo_chiOpcode:7 respInfo_srcID:11 respInfo_dbID:12 "
     "respInfo_resp:3 respInfo_pCrdType:4 respInfo_respErr:2 respInfo_traceTag",
     ""),
    ("io_resps_rxdat_", 0,
     "valid mshrId:8 respInfo_last respInfo_corrupt respInfo_chiOpcode:7 "
     "respInfo_homeNID:11 respInfo_dbID:12 respInfo_resp:3 respInfo_respErr:2 "
     "respInfo_traceTag",
     ""),
    ("io_nestedwb_", 0,
     "set:10 tag:30 c_set_dirty c_set_tip b_inv_dirty b_toB b_toN b_toClean",
     ""),
    ("io_nestedwbDataId_", 0,
     "",
     "valid bits:8"),
    ("io_msInfo_", 16,
     "",
     "valid bits_channel:3 bits_set:10 bits_way:3 bits_reqTag:30 bits_reqSource:5 "
     "bits_reqTimer:16 bits_willFree bits_aliasTask bits_needRelease "
     "bits_blockRefill bits_meta_dirty bits_meta_state:2 bits_meta_clients "
     "bits_meta_alias:2 bits_meta_prefetch bits_meta_prefetchSrc:4 "
     "bits_meta_accessed bits_meta_tagErr bits_meta_dataErr bits_meta_cdpPfDepth:2 "
     "bits_metaTag:30 bits_dirHit bits_isAcqOrPrefetch bits_isPrefetch "
     "bits_param:3 bits_mergeA bits_w_grantfirst bits_w_grantlast bits_w_grant "
     "bits_s_release bits_s_refill bits_s_cmoresp bits_s_cmometaw "
     "bits_w_releaseack bits_w_replResp bits_w_rprobeacklast bits_replaceData "
     "bits_releaseToClean"),
    ("io_aMergeTask_", 0,
     "valid bits_idOH:16 bits_task_off:6 bits_task_alias:2 bits_task_vaddr:44 bits_task_isKeyword "
     "bits_task_opcode:4 bits_task_param:3 bits_task_sourceId:8",
     ""),
    ("io_replResp_", 0,
     "valid bits_tag:30 bits_way:3 bits_meta_dirty bits_meta_state:2 "
     "bits_meta_clients bits_meta_alias:2 bits_meta_prefetch "
     "bits_meta_prefetchSrc:4 bits_meta_accessed bits_meta_tagErr "
     "bits_meta_dataErr bits_meta_cdpPfDepth:2 bits_mshrId:8 bits_retry",
     ""),
    ("io_dataRefill_", 0,
     "",
     "valid bits_latency:16"),
    ("io_pCrd_", 16,
     "grant",
     "query_valid query_bits_pCrdType:4 query_bits_srcID:11"),
    ("io_perf_", 0,
     "",
     "0_value:6 1_value:6 3_value:6"),
    ("io_toReqArb_", 0,
     "",
     "blockA_s1 blockB_s1"),
    ("io_toMainPipe_", 0,
     "",
     "mshr_alloc_ptr:8"),
    ("", 0,
     "clock reset",
     "io_releaseBufWriteId:8 io_l2Miss"),
)


def _schema():
    fields = {}
    for prefix, slots, inputs, outputs in _CHANNELS:
        stems = (f"{prefix}{index}_" for index in range(slots)) if slots else (prefix,)
        for stem in stems:
            for direction, names in (("input", inputs), ("output", outputs)):
                for token in names.split():
                    suffix, _, width = token.partition(":")
                    name = stem + suffix
                    if name in fields:
                        raise ValueError(f"Duplicate MSHRCtl schema field: {name}")
                    fields[name] = (direction, int(width or "1"))
    return MappingProxyType(fields)


PORT_SCHEMA = _schema()
DRIVE_FIELDS = tuple(
    name for name, (direction, _) in PORT_SCHEMA.items()
    if direction == "input" and name != "clock"
)

class MSHRCtlBundle:
    """Strict native binding and exclusive ownership of inputs used by the driver."""

    def __init__(self, dut):
        port = dut.GetXPort()
        counts = Counter(port.GetKeys())
        missing = PORT_SCHEMA.keys() - counts.keys()
        if missing:
            raise ValueError(f"MSHRCtl missing native fields: {', '.join(sorted(missing))}")
        extra = counts.keys() - PORT_SCHEMA.keys()
        if extra:
            raise ValueError(f"MSHRCtl unexpected native fields: {', '.join(sorted(extra))}")
        for name, (direction, width) in PORT_SCHEMA.items():
            if counts[name] != 1:
                raise ValueError(f"Duplicate MSHRCtl native field: {name}")
            pin = port.Get(name)
            correct_direction = (pin.IsInIO(), pin.IsOutIO())
            if correct_direction != (direction == "input", direction == "output"):
                raise ValueError(f"MSHRCtl {name}: expected native direction {direction}")
            # Picker represents scalar pins with W() == 0.
            actual_width = pin.W() or 1
            if actual_width != width:
                raise ValueError(f"MSHRCtl {name}: expected {width} bits, got {actual_width}")
        self._pins = Bundle.bind(dut, {name: name for name in PORT_SCHEMA}, path="mshr_ctl")
        self._claims = {}

    def claim(self, owner, fields):
        """Reserve a batch atomically. Only the xclock backend owns the clock."""
        fields = tuple(fields)
        if owner is None:
            raise ValueError("MSHRCtl drive claim requires an owner")
        for name, count in Counter(fields).items():
            if name not in PORT_SCHEMA:
                raise ValueError(f"Unknown MSHRCtl drive field: {name}")
            if name not in DRIVE_FIELDS:
                raise ValueError(f"MSHRCtl field is not driver-owned: {name}")
            if count > 1 or name in self._claims:
                raise ValueError(f"MSHRCtl drive claim conflict: {name}")
        self._claims.update(dict.fromkeys(fields, owner))

    def release(self, owner):
        self._claims = {name: current for name, current in self._claims.items()
                        if current is not owner}

    def drive(self, owner, values):
        """Validate the entire vector before touching any pin."""
        for name, value in values.items():
            if owner is None or self._claims.get(name) is not owner:
                raise ValueError(f"MSHRCtl field has no matching drive claim: {name}")
            _, width = PORT_SCHEMA[name]
            if not isinstance(value, int) or not 0 <= value < 1 << width:
                raise ValueError(f"MSHRCtl {name}: {value!r} does not fit unsigned {width} bits")
        for name, value in values.items():
            self._pins[name].ImmSet(value)

    def driver_pins(self):
        """Supply bound leaves for the Execution's SignalDriver claims."""
        return tuple(self._pins[name] for name in DRIVE_FIELDS)

    def snapshot(self, fields):
        """Capture requested actual fields with native width preserved."""
        return MappingProxyType({name: int(self._pins[name].value) for name in fields})
