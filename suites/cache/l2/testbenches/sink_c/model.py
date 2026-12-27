"""Pure SinkC candidate rules for public-9b0eeb0a5 / DefaultConfig.

O1 input occurrences supply payload and identity. O2 and O3 record inferred,
version-bound leaf conventions, not a producer or consumer protocol contract.
See the source and oracle mapping in docs/spec/verification/sink_c.md.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from suites.cache.l2.testbenches.sink_c.env.transactions import CBeat, MshrLevel, Offer, Task


Halves = tuple[int, int]
TASK_OPCODES = frozenset((2, 3, 6, 7))
HALF_BITS = 256

# CP-SC-FIELDS names the zero-sideband fields explicitly: adding a sampled
# pin does not silently gain a default answer.
_ZERO_TASK = tuple("""
    txChannel alias vaddr isKeyword needProbeAckData mshrTask mshrId aliasTask
    useProbeData mshrRetry readProbeDataDown fromL2pft needHint cdpPfDepth dirty
    way metaWen tagWen dsWen replTask cmoTask cmoAll reqSource mergeA
    aMergeTask_off aMergeTask_alias aMergeTask_vaddr aMergeTask_isKeyword
    aMergeTask_opcode aMergeTask_param aMergeTask_sourceId snpHitRelease
    snpHitReleaseToInval snpHitReleaseToClean snpHitReleaseWithData snpHitReleaseIdx
    tgtID srcID txnID homeNID dbID fwdNID fwdTxnID chiOpcode resp fwdState pCrdType
    retToSrc likelyshared expCompAck allowRetry memAttr_allocate memAttr_cacheable
    memAttr_device memAttr_ewa traceTag
""".split()) + tuple(
    f"{prefix}_{field}"
    for prefix in ("meta", "aMergeTask_meta", "snpHitReleaseMeta")
    for field in "dirty state clients alias prefetch prefetchSrc accessed tagErr dataErr cdpPfDepth".split()
)


def address_key(address: int) -> tuple[int, int]:
    """(tag, set) of the leaf's 48-bit coordinate, not a reconstructed address."""
    return divmod(address // 256, 1024)


def task_payload(beat: CBeat, slot: int) -> dict[str, int]:
    """Projected task, from the planned slot and its input-side last beat."""
    tag, set_index = address_key(beat.address)
    return dict.fromkeys(_ZERO_TASK, 0) | {
        "channel": 4, "set": set_index, "tag": tag, "off": beat.address % 64,
        "opcode": beat.opcode, "param": beat.param, "size": beat.size,
        "sourceId": beat.source, "bufIdx": slot, "wayMask": 255,
        "denied": int(beat.opcode == 6 and beat.corrupt == 1),
        "corrupt": int(beat.opcode == 7 and beat.corrupt == 1),
    }


def probe_payload(offer: Offer | None) -> dict[str, int] | None:
    """Combinational notice in N-, with the input-side beat boundary."""
    if offer is None or offer.beat.opcode in TASK_OPCODES:
        return None
    beat = offer.beat
    tag, set_index = address_key(beat.address)
    return {
        "set": set_index, "tag": tag, "respInfo_opcode": beat.opcode,
        "respInfo_param": beat.param, "respInfo_last": int(offer.last),
        "respInfo_denied": int(beat.opcode == 4 and beat.corrupt == 1),
        "respInfo_corrupt": int(beat.opcode == 5 and beat.corrupt == 1),
    }


def pack_halves(halves: Halves) -> int:
    """Represent (first, last) as an unsigned two-lane bus word, low lane first."""
    low, high = halves
    return low + high * (2**HALF_BITS)


def refill_lane(selected: Task | None, task_ready: bool, mshr: MshrLevel | None) -> int | None:
    """O3 row at E-, only when the schedule has an accepting opcode-7 task."""
    if selected is None or not task_ready or selected.last_beat.opcode != 7 or mshr is None:
        return None
    tag, set_index = address_key(selected.last_beat.address)
    if (mshr.valid, mshr.block_refill, mshr.tag, mshr.set) == (1, 1, tag, set_index):
        return mshr.lane  # 0 is an ID, not absence.
    return None


# Static quiet-reset candidate, not a system cancellation or read-data rule.
QUIET_RESET = MappingProxyType({
    "io_task_valid": 0, "io_refillBufWrite_valid": 0, "io_resp_valid": 0,
    "io_releaseBufWrite_valid": 0, "io_c_ready": 1, "reset": 1,
})
