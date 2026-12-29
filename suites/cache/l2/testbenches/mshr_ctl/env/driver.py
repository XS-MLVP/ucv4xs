"""Translate one logical producer/consumer vector into owned native inputs."""

from toffee import CombStable, SignalDriver

from suites.cache.l2.testbenches.mshr_ctl.coverage import READY_PINS

from .bundle import DRIVE_FIELDS, PORT_SCHEMA


_REQUIRED_FIELDS = frozenset(DRIVE_FIELDS)
_ALLOCATION_PAYLOAD_PREFIX = "io_fromMainPipe_mshr_alloc_s3_bits_"
_ALLOCATION_NON_ADDRESS_FIELDS = {
    control: tuple(
        (field, (1 << PORT_SCHEMA[field][1]) - 1)
        for field in DRIVE_FIELDS
        if field.startswith(_ALLOCATION_PAYLOAD_PREFIX + family)
        and not field.endswith(("_set", "_tag"))
    )
    for control, family in (
        ("directory_payload_high", "dirResult_"),
        ("pending_payload_high", "state_"),
        ("task_payload_high", "task_"),
    )
}


class QuietDriver(SignalDriver):
    """Drive a complete, explicit vector each cycle under one claim.

    A single synchronous submission maintains agreement across all producers
    and ready channels. Per-channel handshake drivers would advance or
    withdraw independently in a scenario with no valid input handshake.
    """

    def __init__(self, bundle):
        super().__init__(bundle.driver_pins(), name="mshr_ctl.quiet")
        self._bundle = bundle

    async def __aenter__(self):
        self._bundle.claim(self, DRIVE_FIELDS)
        try:
            return await super().__aenter__()
        except BaseException:
            self._bundle.release(self)
            raise

    @staticmethod
    def encode(request, *, reset):
        vector = dict.fromkeys(DRIVE_FIELDS, 0)
        vector.update(zip(READY_PINS, request.ready, strict=True))
        vector.update({
            "reset": reset,
            "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_set": request.allocation.directory.set_index,
            "io_fromMainPipe_mshr_alloc_s3_bits_dirResult_tag": request.allocation.directory.tag,
            "io_fromMainPipe_mshr_alloc_s3_bits_task_set": request.allocation.task.set_index,
            "io_fromMainPipe_mshr_alloc_s3_bits_task_tag": request.allocation.task.tag,
            "io_resps_rxrsp_mshrId": request.rxrsp.mshr_id,
            "io_resps_rxrsp_respInfo_chiOpcode": request.rxrsp.opcode,
            "io_resps_rxrsp_respInfo_dbID": request.rxrsp.dbid,
            "io_resps_rxrsp_respInfo_srcID": request.rxrsp.source_id,
            "io_resps_rxrsp_respInfo_pCrdType": request.rxrsp.credit_type,
            "io_resps_rxrsp_respInfo_resp": request.rxrsp.response,
            "io_resps_rxrsp_respInfo_respErr": request.rxrsp.response_error,
            "io_resps_rxrsp_respInfo_traceTag": request.rxrsp.trace_tag,
            "io_resps_rxdat_mshrId": request.rxdat.mshr_id,
            "io_resps_rxdat_respInfo_chiOpcode": request.rxdat.opcode,
            "io_resps_rxdat_respInfo_dbID": request.rxdat.dbid,
            "io_resps_rxdat_respInfo_last": request.rxdat.last,
            "io_resps_rxdat_respInfo_homeNID": request.rxdat.home_node,
            "io_resps_rxdat_respInfo_resp": request.rxdat.response,
            "io_resps_rxdat_respInfo_respErr": request.rxdat.response_error,
            "io_resps_rxdat_respInfo_corrupt": request.rxdat.corrupt,
            "io_resps_rxdat_respInfo_traceTag": request.rxdat.trace_tag,
            "io_resps_sinkC_set": request.sinkc.line.set_index,
            "io_resps_sinkC_tag": request.sinkc.line.tag,
            "io_resps_sinkC_respInfo_last": request.sinkc.last,
            "io_resps_sinkC_respInfo_opcode": request.sinkc.opcode,
            "io_resps_sinkC_respInfo_param": request.sinkc.param,
            "io_resps_sinkC_respInfo_denied": request.sinkc.denied,
            "io_resps_sinkC_respInfo_corrupt": request.sinkc.corrupt,
            "io_replResp_bits_retry": request.replacement.retry,
            "io_replResp_bits_mshrId": request.replacement.mshr_id,
            "io_replResp_bits_tag": request.replacement.tag,
            "io_replResp_bits_way": request.replacement.way,
            "io_replResp_bits_meta_dirty": request.replacement.dirty,
            "io_replResp_bits_meta_state": request.replacement.state,
            "io_replResp_bits_meta_clients": request.replacement.clients,
            "io_replResp_bits_meta_alias": request.replacement.alias,
            "io_replResp_bits_meta_prefetch": request.replacement.prefetch,
            "io_replResp_bits_meta_prefetchSrc": request.replacement.prefetch_source,
            "io_replResp_bits_meta_accessed": request.replacement.accessed,
            "io_replResp_bits_meta_tagErr": request.replacement.tag_error,
            "io_replResp_bits_meta_dataErr": request.replacement.data_error,
            "io_replResp_bits_meta_cdpPfDepth": request.replacement.prefetch_depth,
            "io_aMergeTask_bits_idOH": request.merge.targets,
            "io_aMergeTask_bits_task_off": request.merge.offset,
            "io_aMergeTask_bits_task_alias": request.merge.alias,
            "io_aMergeTask_bits_task_isKeyword": request.merge.keyword,
            "io_aMergeTask_bits_task_vaddr": request.merge.vaddr,
            "io_aMergeTask_bits_task_opcode": request.merge.opcode,
            "io_aMergeTask_bits_task_param": request.merge.param,
            "io_aMergeTask_bits_task_sourceId": request.merge.source_id,
            "io_nestedwb_set": request.nested_address.set_index,
            "io_nestedwb_tag": request.nested_address.tag,
        })
        for control, fields in _ALLOCATION_NON_ADDRESS_FIELDS.items():
            if getattr(request.allocation, control):
                vector.update(fields)
        for slot, address in enumerate(request.grant_addresses):
            vector[f"io_grantStatus_{slot}_set"] = address.set_index
            vector[f"io_grantStatus_{slot}_tag"] = address.tag
        return vector

    async def send(self, vector):
        """Drive every owned input and wait for the current low phase to settle."""
        if vector.keys() != _REQUIRED_FIELDS:
            missing = _REQUIRED_FIELDS - vector.keys()
            unexpected = vector.keys() - _REQUIRED_FIELDS
            raise ValueError(
                f"MSHRCtl drive vector fields: missing={sorted(missing)}, "
                f"unexpected={sorted(unexpected)}"
            )
        self._bundle.drive(self, vector)
        return await CombStable()

    def close(self):
        try:
            super().close()
        finally:
            self._bundle.release(self)
