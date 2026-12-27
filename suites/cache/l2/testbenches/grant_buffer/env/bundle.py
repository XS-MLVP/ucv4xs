"""GrantBuffer's checked binding to the accepted Picker export."""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle


# Pin widths of the locked task bus, including members held at startup idle.
_TASK_WIDTHS = {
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
}


@dataclass(frozen=True)
class Port:
    name: str
    width: int
    owner: str | None = None


PORTS = MappingProxyType({
    "clock": Port("clock", 1, "clock"),
    "reset": Port("reset", 1, "reset"),
    "task_valid": Port("io_d_task_valid", 1, "mainpipe"),
    "task_data": Port("io_d_task_bits_data_data", 512, "mainpipe"),
    **{f"task_{name}": Port(f"io_d_task_bits_task_{name}", width, "mainpipe")
       for name, width in _TASK_WIDTHS.items()},
    "d_ready": Port("io_d_ready", 1, "tilelink"),
    "d_valid": Port("io_d_valid", 1),
    "d_opcode": Port("io_d_bits_opcode", 4),
    "d_param": Port("io_d_bits_param", 2),
    "d_source": Port("io_d_bits_source", 8),
    "d_sink": Port("io_d_bits_sink", 8),
    "d_denied": Port("io_d_bits_denied", 1),
    "d_keyword": Port("io_d_bits_echo_isKeyword", 1),
    "d_data": Port("io_d_bits_data", 256),
    "d_corrupt": Port("io_d_bits_corrupt", 1),
    "e_valid": Port("io_e_valid", 1, "tilelink"),
    "e_sink": Port("io_e_bits_sink", 8, "tilelink"),
    "h_ready": Port("io_prefetchResp_ready", 1, "prefetch"),
    "h_valid": Port("io_prefetchResp_valid", 1),
    "query_set": Port("io_fromReqArb_status_s1_sets_1", 10, "reqarb"),
    "query_tag": Port("io_fromReqArb_status_s1_tags_1", 30, "reqarb"),
    **{f"pipe_{stage}_{field}": Port(f"io_pipeStatusVec_{stage}_{suffix}", width, "reqarb")
       for stage in range(1, 5)
       for field, suffix, width in (("valid", "valid", 1), ("channel", "bits_channel", 3))},
    **{f"block_{kind}": Port(f"io_toReqArb_blockSinkReqEntrance_block{kind}_s1", 1)
       for kind in "ABC"},
    "block_MSHR": Port("io_toReqArb_blockMSHRReqEntrance", 1),
    **{f"slot_{slot}_{field}": Port(f"io_grantStatus_{slot}_{field}", width)
       for slot in range(16)
       for field, width in (("valid", 1), ("set", 10), ("tag", 30))},
})


def validate_export(xport, ports=PORTS):
    """Check all public pin names, directions and widths before any runtime claim."""
    declared = {port.name for port in ports.values()}
    if len(declared) != len(ports):
        raise ValueError("Bundle contains duplicate physical pins")
    exported = set(xport.GetKeys())
    missing = declared - exported
    extra = exported - declared
    if missing or extra:
        raise ValueError(f"GrantBuffer export mismatch: missing={sorted(missing)} extra={sorted(extra)}")

    for port in ports.values():
        pin = xport[port.name]
        input_pin = port.owner is not None
        if pin.IsInIO() != input_pin or pin.IsOutIO() != (not input_pin):
            raise ValueError(f"{port.name}: expected {'input' if input_pin else 'output'}")
        # Picker uses XData(0) for a scalar pin.
        width = max(1, pin.W())
        if width != port.width:
            raise ValueError(f"{port.name}: expected {port.width} bits, got {width}")


class InputClaim:
    """A writer restricted to its owner's checked aliases."""

    def __init__(self, pins, widths):
        self._pins = pins
        self._widths = widths

    def write(self, values):
        for field, value in values.items():
            if field not in self._pins:
                raise ValueError(f"{field}: input does not belong to this claim")
            if not isinstance(value, int) or not 0 <= value < 1 << self._widths[field]:
                raise ValueError(f"{field}: {value!r} does not fit {self._widths[field]} bits")
        for field, value in values.items():
            self._pins[field].ImmSet(int(value))


class GrantBufferBundle:
    """Checked public signals with one claim ledger per native DUT."""

    def __init__(self, dut):
        xport = dut.GetXPort()
        validate_export(xport)
        mapping = {field: port.name for field, port in PORTS.items()}
        self._bundle = Bundle.bind(dut, mapping)
        if not hasattr(dut, "_grant_buffer_claims"):
            dut._grant_buffer_claims = set()
        self._claims = dut._grant_buffer_claims

    def read(self, field):
        return self._bundle[field].U()

    def claim(self, owner, *fields):
        if not fields or len(set(fields)) != len(fields):
            raise ValueError(f"{owner}: claim needs distinct input fields")
        for field in fields:
            if owner is None or field not in PORTS or PORTS[field].owner != owner:
                raise ValueError(f"{owner}: cannot claim {field}")
            if field in self._claims:
                raise ValueError(f"{field}: input already claimed")
        pins = {field: self._bundle[field] for field in fields}
        self._claims.update(fields)
        return InputClaim(pins, {field: PORTS[field].width for field in fields})
