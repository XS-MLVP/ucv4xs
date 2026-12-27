"""TXDAT public-interface coverage for public-9b0eeb0a5 / DefaultConfig.

One case-local TxdatCoverage is fed by the monitor consumer that also runs the
checker. Freeze all public pins at each contract phase before advancing the
reference history. The sampler reads public observations and reference context.
It owns neither the clock nor the checker and has no test/scenario selector.

Canonical point descriptions preserve checkpoint IDs from the design spec.
Comments and supplemental descriptions name legal histories, oracles and
completion windows from the verification spec. Each sample returns links for
persistence alongside the checker records. Observation keys must be unique
across both legs of a paired case. The run supplies the enclosing nodeid, seed
and build identity. Preserve comparison and terminal failures at their original
evidence locations even when coverage was reached.

For CK-DATA, a legal direct or stored alias pair supplies two distinct halves
with odd-parity input bytes. The actual N-minus F links the accepted input
opcode and resp to the observed narrow opcode and mask outcome. O-FMT uses
accepted bytes and independently compares all fields, including parity. A mask
based on the narrow opcode or parity computed on pre-mask bytes must fail at that
comparison. O-FIFO requires both successful F comparisons and the bounded drain
and quiet tail. These are planned checker obligations.

For CK-CLASSIFY and CK-HINTS, the current RTL and verification contract use the
ordinary integer sum C in 0..4. A four-active match at Q=13 therefore produces
S=17 and hints (1,1), not the historical modulo-four 4->0 result. OPEN-DOMAIN-01
continues to retain that semantic conflict until independent protocol evidence
is available.

All applicable bins participate with Toffee's default positive weight and hit
threshold. Every point and group targets 100 percent. Sparse crosses use one
point containing the explicit joint cells rather than a Cartesian product.
There are no ignore bins or zero-weight exclusions.
"""

from dataclasses import dataclass, replace

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import Iff

GOAL = 100.0
ALL_BYTES = (1 << 32) - 1


def _bins(values):
    return {label: Bin.values(value) for label, value in values.items()}


def _point(name, bins, description):
    return CoverPointDef(name, _bins(bins), description=description, goal=GOAL)


def _cross_key(*coordinates):
    # Fixed-width coordinates and fixed arity within each point.
    key = 0
    for coordinate in coordinates:
        if not 0 <= coordinate < 256:
            raise ValueError(f"invalid coverage coordinate: {coordinate}")
        key = (key << 8) | coordinate
    return key


def _cross_bins(cells):
    """Encode only the applicable cells of a sparse cross."""
    return _bins({label: _cross_key(*coords) for label, coords in cells.items()})


def _cross(name, cells, description):
    return CoverPointDef(name, _cross_bins(cells), description=description, goal=GOAL)


ADMIT = CoverGroupDef("G-TXDAT-ADMIT", (
    CoverPointDef("admission", _bins({"invalid": 0, "accepted": 1, "full_wait": 2}),
                  description="CK-INGRESS", goal=GOAL),
    # R-TXDAT-INGRESS SC-TXDAT-INGRESS SC-TXDAT-CAP-FULL.
    # R-TXDAT-CAPACITY SC-TXDAT-CAP-BUSY-EMPTY SC-TXDAT-CAP-REPLACE SC-TXDAT-CAP-FULL.
    # N-minus reference Q excludes the slot. O-FIFO checks ready, then drain.
    CoverPointDef("occupancy", _bins({f"q{q}": q for q in range(17)}),
                  description="CK-CAPACITY", goal=GOAL),
    _cross("q_admission_load", {
        "busy_q0_store": (0, 1, 0), "q1_replace": (1, 1, 1),
        "q15_replace": (15, 1, 1), "q16_load_only": (16, 0, 1),
        "q16_busy_reject": (16, 0, 0),
    }, "R-TXDAT-CAPACITY CK-CAPACITY SC-TXDAT-CAP-BUSY-EMPTY "
       "SC-TXDAT-CAP-REPLACE SC-TXDAT-CAP-FULL. Valid offer, actual A and N-plus "
       "presentation with reference L. O-FIFO/O-FMT old head, new tail and both halves."),
    _point("storage_wrap", {"crossed_16_both_directions": 1},
           "R-TXDAT-CAPACITY CK-CAPACITY SC-TXDAT-CAP-WRAP. Same epoch logical "
           "stores/loads over 16 and empty drain. O-FIFO/O-FMT and both round tails."),
    # R-TXDAT-INGRESS SC-TXDAT-SOURCE-ACCEPT SC-TXDAT-SOURCE-CANCEL. At least two
    # full-wait edges with unchanged actual task/data, then O-FIFO first eligible
    # A or O-RST offer-only withdrawal.
    CoverPointDef("held_offer_terminal", _bins({"first_ready_accept": 1, "reset_withdrawal": 2}),
                  description="CK-SOURCE", goal=GOAL),
), goal=GOAL)

SELECT = CoverGroupDef("G-TXDAT-SELECT", (
    # R-TXDAT-LOAD SC-TXDAT-LOAD-IDLE SC-TXDAT-LOAD-DIRECT SC-TXDAT-LOAD-QUEUED.
    # O-FIFO/O-FMT compares the actual N-minus gap and N-plus first beat.
    CoverPointDef("selection", _bins({"idle": 0, "direct": 1, "queued": 2}),
                  description="CK-LOAD", goal=GOAL),
    _cross("load_ready_offer", {
        **{f"idle_r{r}": (0, r, 0, 0) for r in range(2)},
        **{f"direct_r{r}": (1, r, 1, 0) for r in range(2)},
        **{f"queued_q{q}_r{r}_a{a}": (2, r, a, int(q == 15))
           for q in (1, 15) for r in range(2) for a in range(2)},
    }, "R-TXDAT-LOAD R-TXDAT-CAPACITY CK-LOAD CK-CAPACITY SC-TXDAT-LOAD-IDLE "
       "SC-TXDAT-LOAD-DIRECT SC-TXDAT-LOAD-QUEUED SC-TXDAT-CAP-REPLACE. "
       "Queued Q=15 contrast with hints set. O-FIFO/O-HINT/O-FMT and drain."),
    # R-TXDAT-LOAD R-TXDAT-CAPACITY CK-WAIT-COVER CK-CAPACITY SC-TXDAT-LOAD-IDLE
    # SC-TXDAT-LOAD-QUEUED SC-TXDAT-CAP-FULL. O-FIFO checks the gap and tail.
    CoverPointDef("wait_window", _bins({"idle_no_offer": 0, "queued_load_gap": 1, "full_offer": 2}),
                  description="CK-WAIT-COVER", goal=GOAL),
), goal=GOAL)

DELIVER = CoverGroupDef("G-TXDAT-DELIVER", (
    # R-TXDAT-BEAT SC-TXDAT-BEATS. Actual N-minus F and dataID, checked by O-FIFO/O-FMT.
    CoverPointDef("consumed_position", _bins({"low": 0, "high": 2}),
                  description="CK-BEATS", goal=GOAL),
    _cross("f_position_admission", {
        f"dataid{beat}_a{a}": (beat, a) for beat in (0, 2) for a in range(2)
    }, "R-TXDAT-BEAT CK-BEATS SC-TXDAT-BEATS. O-FIFO/O-FMT compares old UID at F "
       "and tracks any simultaneous A independently. Check N-plus phase and drain."),
    # R-TXDAT-STALL SC-TXDAT-STALL. O-FMT checks all 15 fields at N-minus/N-plus.
    CoverPointDef("held_position", _bins({"low": 0, "high": 2}),
                  description="CK-STALL", goal=GOAL),
    _cross("release_position_pause_activity", {
        f"dataid{beat}_{label}": (beat, count, activity)
        for beat in (0, 2) for label, count, activity in (
            ("continuous", 0, 0), ("one", 1, 0), ("two_with_accept", 2, 1),
            ("two_with_status_change", 2, 2),
        )
    }, "R-TXDAT-STALL CK-STALL SC-TXDAT-STALL. Same UID and position held for "
       "0/1/2+ edges then consumed. Activity is observed A or changed status pins "
       "during hold. O-FIFO/O-FMT/O-HINT checks the full hold and release window."),
    _point("high_hold_hint_change", {"mshr_toggled": 1},
           "R-TXDAT-STALL CK-STALL SC-TXDAT-STALL. Q13 high held DAT, combo MSHR change."),
), goal=GOAL)


# Full seven-bit opcode/resp input coordinates with actual narrow opcode and BE.
# Each cell is legal under the local known-bit contract. Aliases carry no CHI credit.
OPCODE_CELLS = {
    f"op{op:02x}_resp{resp}_dataid{beat}_{'direct' if path == 0 else 'stored'}":
        (op, resp, op & 15, mask, beat, path)
    for op, resp, mask, paths in (
        (0x02, 0, 0, (0, 1)), (0x02, 1, 1, (0,)), (0x02, 7, 1, (0,)),
        (0x07, 0, 0, (0,)), (0x07, 1, 0, (0, 1)), (0x07, 7, 0, (0,)),
        (0x12, 0, 1, (0, 1)), (0x17, 1, 1, (0, 1)), (0x03, 0, 1, (0,)),
    ) for beat in (0, 2) for path in paths
}

UNUSED_FIELDS = (
    *"channel txChannel set tag alias vaddr isKeyword opcode param size sourceId bufIdx "
     "needProbeAckData denied mshrTask mshrId aliasTask useProbeData mshrRetry "
     "readProbeDataDown fromL2pft needHint cdpPfDepth dirty way metaWen tagWen dsWen "
     "wayMask replTask cmoTask cmoAll reqSource mergeA".split(),
    *[f"aMergeTask_{field}" for field in "off alias vaddr isKeyword opcode param sourceId".split()],
    *"snpHitRelease snpHitReleaseToInval snpHitReleaseToClean snpHitReleaseWithData "
     "snpHitReleaseIdx".split(),
    *[f"{prefix}{field}" for prefix in ("meta_", "aMergeTask_meta_", "snpHitReleaseMeta_")
      for field in "dirty state clients alias prefetch prefetchSrc accessed tagErr dataErr cdpPfDepth".split()],
    *"srcID fwdNID fwdTxnID pCrdType retToSrc likelyshared expCompAck allowRetry "
     "memAttr_allocate memAttr_cacheable memAttr_device memAttr_ewa".split(),
    "off[3:0]",
)
PAIR_FIELDS = UNUSED_FIELDS + ("traceTag",)

FORMAT = CoverGroupDef("G-TXDAT-FORMAT", (
    # R-TXDAT-HEADER SC-TXDAT-HEADER. O-FMT compares both positions of the
    # actual header at F with the accepted task. O-FIFO tracks the UID to completion.
    CoverPointDef("header_path_field_value", _cross_bins({
        f"p{path}_{field}_v{value}": (path, index, value)
        for path in range(2) for index, (field, values) in enumerate((
            ("ccid", range(4)), ("datasource", (0, 7)), ("tracetag", range(2)),
            ("tgtID_top", (1,)), ("txnID_top", (1,)), ("homeNID_top", (1,)),
            ("dbID_top", (1,)),
        )) for value in values
    }), description="CK-HEADER", goal=GOAL),
    # R-TXDAT-DATA R-TXDAT-HEADER CK-DATA CK-HEADER SC-TXDAT-DATA SC-TXDAT-HEADER.
    # O-FMT compares actual BE, data, parity and narrow opcode at both F events
    # under nontrivial accepted byte stimulus. The aliases have local scope.
    CoverPointDef("opcode_resp_mask", _cross_bins(OPCODE_CELLS),
                  description="CK-DATA", goal=GOAL),
    # R-TXDAT-DAMAGE SC-TXDAT-DAMAGE. Fixed resp=1, actual mask, respErr and
    # poison on both real F. O-FMT comparisons and normal two-beat terminal.
    CoverPointDef("corrupt_mask_position", _cross_bins({
        f"corrupt{c}_mask{m}_dataid{b}": (c, m, b, 2*c, 15*c)
        for c in range(2) for m in range(2) for b in (0, 2)
    }), description="CK-DAMAGE", goal=GOAL),
    _cross("single_byte_lane_position", {
        f"dataid{b}_lane{j}": (b, j) for b in (0, 2) for j in range(32)
    }, "R-TXDAT-DATA CK-DATA SC-TXDAT-DATA. Actual unmasked lane and check bit "
       "at F with one-hot accepted block. O-FMT all lanes, companion half and drain."),
    _cross("unmasked_uniform_position", {
        f"dataid{b}_{label}": (b, code) for b in (0, 2)
        for code, label in enumerate(("zero", "all_ones"))
    }, "R-TXDAT-DATA CK-DATA SC-TXDAT-DATA. Actual uniform bytes with all-byte BE "
       "and all-one check at F. O-FMT separates zero/unmasked from zero/masked."),
    # R-TXDAT-UNUSED SC-TXDAT-UNUSED. Two complete trajectories with one
    # accepted-field difference. O-PAIR and independent O-FIFO/O-FMT/O-HINT
    # for both, including traceTag positive control and both quiet tails.
    CoverPointDef("unread_pair_path", _cross_bins({
        f"p{path}_{field.replace('[3:0]', '_lo')}": (path, index, int(field == "traceTag"))
        for path in range(2) for index, field in enumerate(PAIR_FIELDS)
    }), description="CK-UNUSED", goal=GOAL),
), goal=GOAL)


# Local input truth-table classes used only to stratify the samples. Hint cells
# always include the observed hint pair. This table never generates a verdict.
MATCH_CODES = (frozenset((2, 3, 5, 7)),) * 2 + (frozenset((3, 5, 7)),) * 2
# Status.raw XOR -> stable bin suffix (not a packed bit index).
# The four unread fields are txChannel[0:1], channel[0] and channel[2].
_UNREAD_STATUS_BITS = {1: 0, 2: 2, 8: 3, 32: 4}

PRESSURE = CoverGroupDef("G-TXDAT-PRESSURE", (
    # R-TXDAT-CLASSIFY SC-TXDAT-CLASSIFY. Q13 fixed with only the selected lane
    # qualified to contribute. Stable combo actual hints and held DAT link to
    # O-HINT/O-FIFO/O-FMT and drain.
    CoverPointDef("lane_valid_tuple_hint", _cross_bins({
        f"lane{lane+1}_v{v}_code{code:03b}": (lane, v, code, 2 * int(v and code in match))
        for lane, match in enumerate(MATCH_CODES) for v in range(2) for code in range(8)
    }), description="CK-CLASSIFY", goal=GOAL),
    _cross("lane_valid_transition", {
        f"lane{lane+1}_{label}": (lane, start, 2 * start, 2 * (1 - start))
        for lane in range(4) for start, label in ((0, "enable"), (1, "disable"))
    }, "R-TXDAT-CLASSIFY CK-CLASSIFY SC-TXDAT-CLASSIFY. Stable Q13 and held DAT. "
       "Only the selected lane's valid flips, with matching tuple held constant. "
       "O-HINT compares both actual hint pairs, followed by O-FIFO/O-FMT drain."),
    _cross("lane_unread_bit", {
        f"lane{lane+1}_bit{bit}": (lane, bit, 2)
        for lane in range(4) for bit in (0, 2, 3, 4)
    }, "R-TXDAT-CLASSIFY CK-CLASSIFY SC-TXDAT-CLASSIFY. Adjacent stable Q13 "
       "samples, one unread bit flipped with actual hint unchanged."),
    _cross("lane_subset_threshold_sum", {
        **{f"q13_lanes{mask:04b}": (13, mask, (0, 2, 2, 3, 3)[mask.bit_count()])
           for mask in range(16)},
        **{f"q14_lanes{mask:04b}": (14, mask, 2 if mask.bit_count() == 1 else 3)
           for mask in range(16) if mask.bit_count() in (1, 2)},
    }, "R-TXDAT-CLASSIFY R-TXDAT-HINTS CK-CLASSIFY CK-HINTS SC-TXDAT-CLASSIFY "
       "SC-TXDAT-HINTS. Fixed Q and actual status subset versus observed hint. "
       "The current contract sums four contributions as 0..4 without modulo wrap."),
    _point("four_active_ordinary_sum", {"q13_c4_hints11": 1},
           "R-TXDAT-CLASSIFY R-TXDAT-HINTS CK-CLASSIFY CK-HINTS SC-TXDAT-CLASSIFY "
           "SC-TXDAT-HINTS. Q=13 with four active matches gives C=4, S=17 and "
           "hints (1,1). Distinguishes the current 0..4 ordinary sum from the "
           "historical modulo-4 4->0 candidate; OPEN-DOMAIN-01 remains open."),
    _cross("threshold_slot_ready", {
        "q0_empty": (0, 0, 0, 0, 1), "q0_busy": (0, 1, 0, 0, 1),
        "q13_clear": (13, 1, 0, 0, 1), "q14_clear": (14, 1, 0, 2, 1),
        "q15_clear": (15, 1, 0, 2, 1), "q16_clear": (16, 1, 0, 3, 0),
        "q16_three_match": (16, 1, 3, 3, 0),
    }, "R-TXDAT-HINTS CK-HINTS SC-TXDAT-HINTS. Q, slot presence, observed input "
       "classification, actual hints and ready. O-HINT/O-FIFO and continued service."),
    # R-TXDAT-HINTS SC-TXDAT-HINTS. Q13 high F with both hints clear at N-minus
    # and N-plus. O-HINT excludes the slot, and O-FIFO checks the phase.
    CoverPointDef("high_f_slot_release", _bins({"same_clear_hints": 1}),
                  description="CK-HINTS", goal=GOAL),
    _cross("both_hints_admission", {"nonfull_accept": (13, 1), "full_reject": (16, 0)},
           "R-TXDAT-HINTS CK-HINTS SC-TXDAT-HINTS SC-TXDAT-CAP-FULL. Same actual "
           "hint pair, actual A at N-minus. Check full release and completion."),
), goal=GOAL)

RECOVER = CoverGroupDef("G-TXDAT-RECOVER", (
    # R-TXDAT-RESET SC-TXDAT-RESET SC-TXDAT-SOURCE-CANCEL. O-RST checks
    # prehistory and actual async control before the next edge.
    CoverPointDef("async_history", _bins({"idle": 0, "full_low_stalled": 1, "queued_high_stalled": 2}),
                  description="CK-RESET", goal=GOAL),
    _point("async_active_status", {"hints_clear": 1},
           "R-TXDAT-RESET CK-RESET SC-TXDAT-RESET. Async reset with active matching status."),
    _cross("reset_history_terminal", {
        "idle_new_epoch_complete": (0, 0),
        "full_unaccepted_withdrawn": (1, 1), "full_accepted_cancel_both": (1, 2),
        "full_new_epoch_complete": (1, 0),
        "high_queued_cancel_both": (2, 2), "high_cancel_only_unconsumed": (2, 3),
        "high_new_epoch_complete": (2, 0),
    }, "R-TXDAT-RESET CK-RESET CK-SOURCE SC-TXDAT-RESET SC-TXDAT-SOURCE-CANCEL. "
       "Actual async boundary and checker ledger terminal records. O-RST/O-FIFO/O-FMT "
       "with post-release quiet and new epoch drain. Idle cancellation is na."),
), goal=GOAL)

GROUP_DEFS = (ADMIT, SELECT, DELIVER, FORMAT, PRESSURE, RECOVER)
GROUP_IDS = ("G-TXDAT-ADMIT", "G-TXDAT-SELECT", "G-TXDAT-DELIVER", "G-TXDAT-FORMAT",
             "G-TXDAT-PRESSURE", "G-TXDAT-RECOVER")

# The supported spec disposition is a deferred scenario + behavior_matrix gap.
# These links give the independent closure obligation for each non-sampled
# family. The accepted verification spec is authoritative.
OPEN_DISPOSITIONS = (
    ("G-TXDAT-PEER", "OPEN-BIND-01", "CK-OPEN-BIND", "SC-TXDAT-OPEN-BIND",
     "Integration/delivery", "Missing current parent instance and closure",
     "Same commit/config parent RTL, receipt and producer/consumer/reset connections"),
    ("G-TXDAT-PEER", "OPEN-DOMAIN-01", "CK-OPEN-DOMAIN", "SC-TXDAT-OPEN-DOMAIN",
     "Protocol/design/consumers", "Missing independent CHI and reader precision contract",
     "Versioned clauses, actual readers and approved applicable positive/negative examples"),
    ("G-TXDAT-PEER", "OPEN-ENV-01", "CK-OPEN-ENV", "SC-TXDAT-OPEN-ENV",
     "Parent/platform", "Missing reachability, service, adoption, CDC and half-transfer contract",
     "Current scheduling/reset/consumer assignments and parent trace or proof"),
    ("G-TXDAT-EVIDENCE", "OPEN-OBS-01", "CK-OPEN-OBS", "SC-TXDAT-OPEN-OBS",
     "Design/verification", "Public pins cannot observe physical storage and control",
     "Approved same-version structural/property or bind evidence of required physical events"),
    ("G-TXDAT-EVIDENCE", "OPEN-VERIFY-01", "CK-OPEN-VERIFY", "SC-TXDAT-OPEN-VERIFY",
     "Verification", "Missing integrated scenario comparison, completion and formal coverage",
     "Current signed scenario and full runs with scope, counters, comparison and residual review"),
)

OUT_OF_DOMAIN = (
    ("SC-TXDAT-PEER-RESPONSE", "OPEN-ENV-01",
     "System response, retry, coherency and final completion are parent-layer obligations"),
)


@dataclass(frozen=True, slots=True)
class Ingress:
    # Case-local offer UID and actual task pin suffix/value pairs in stable order.
    uid: str | None
    task: tuple[tuple[str, int], ...]
    data: int

    def field(self, name):
        return dict(self.task)[name]


@dataclass(frozen=True, slots=True)
class Dat:
    # Full public io_out_bits_* for a valid presentation only.
    tgtID: int
    txnID: int
    homeNID: int
    opcode: int
    respErr: int
    resp: int
    dataSource: int
    dbID: int
    ccID: int
    dataID: int
    traceTag: int
    be: int
    data: int
    dataCheck: int
    poison: int


@dataclass(frozen=True, slots=True)
class Status:
    valid: int
    mshr_task: int
    channel: int
    tx_channel: int

    @property
    def code(self):
        return 4 * self.mshr_task + 2 * ((self.channel >> 1) & 1) + (self.tx_channel >> 2)

    @property
    def raw(self):
        return (self.valid << 7) | (self.mshr_task << 6) | (self.channel << 3) | self.tx_channel


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Known-bit public pins frozen by the monitor at one stable phase."""

    key: str
    reset: bool
    in_valid: bool
    in_ready: bool
    out_ready: bool
    out_valid: bool
    ingress: Ingress
    dat: Dat | None
    status: tuple[Status, Status, Status, Status]
    mshr_hint: bool
    sinkb_hint: bool

    @property
    def hints(self):
        return 2 * self.mshr_hint + self.sinkb_hint


@dataclass(frozen=True, slots=True)
class Presented:
    """Reference-selected identity, acceptance snapshot and load path."""

    epoch: int
    accepted: Ingress
    stored: bool
    position: int  # Reference dataID, either 0 or 2.

    @property
    def identity(self):
        return self.epoch, self.accepted.uid


@dataclass(frozen=True, slots=True)
class History:
    """Snapshot of the reference state before the phase, from prior events."""

    epoch: int
    q: int
    slot: Presented | None
    head: Ingress | None = None  # Old reference queue head when Q is nonzero.


@dataclass(frozen=True, slots=True)
class SampleLink:
    group: str
    point: str
    value: int
    observations: tuple[str, ...]
    obligations: tuple[tuple[int, str | None], ...]


@dataclass(frozen=True, slots=True)
class Terminal:
    """Checker ledger record, with actual compared F and cancellation positions."""

    epoch: int
    uid: str
    key: str
    accepted_at: str | None
    consumed: tuple[int, ...]
    cancelled: tuple[int, ...]
    withdrawn: bool = False
    reset_at: str | None = None


@dataclass(frozen=True, slots=True)
class PairSide:
    """One observed O-PAIR leg, aligned by stable phase and acceptance ordinal.

    Include every stable observation checked by O-PAIR, including the tail.
    acceptance_index is the target's actual N-minus A index in snapshots.
    presented_indices derives from reference identity history, never DAT IDs.
    terminal points to the target's completed ledger record. The consumer
    separately persists comparison and completion evidence for both legs.
    """

    snapshots: tuple[Snapshot, ...]
    acceptance_index: int
    presented_indices: tuple[int, ...]
    stored: bool
    terminal: Terminal


def _status_subset(snapshot):
    return sum(1 << lane for lane, (status, match) in enumerate(zip(snapshot.status, MATCH_CODES, strict=True))
               if status.valid and status.code in match)


def _mask(dat):
    if dat.be == 0 and dat.data == 0 and dat.dataCheck == ALL_BYTES:
        return 0
    if dat.be == ALL_BYTES:
        return 1
    return 2  # Outside the supported observed outcome cells.


def _parity_distinguishing(half):
    return any(((half >> (8*j)) & 0xff).bit_count() % 2 for j in range(32))


def _same_public(left, right, *, trace_delta=False):
    if (left.in_ready, left.out_valid, left.hints) != (right.in_ready, right.out_valid, right.hints):
        return False
    if left.dat is None or right.dat is None:
        return left.dat is right.dat and not trace_delta
    if trace_delta:
        return replace(left.dat, traceTag=1 - left.dat.traceTag) == right.dat
    return left.dat == right.dat


class TxdatCoverage:
    """A single monitor consumer calls the phase methods in observed order.

    Keep the returned links and the immutable phase snapshots. Use their keys
    to join O-FIFO/O-FMT/O-HINT/O-RST/O-PAIR comparison records (including
    failures) and use epoch/UID to join terminal records. For no-identity
    windows join the scenario's bounded no-event or quiet-tail assertion by
    observation key. Sample once for each observation. Empty or out-of-cell
    samples cannot justify passed comparisons or drain. The consumer should
    preserve the first checker failure and its snapshots if sampling also fails.
    """

    def __init__(self, *, capture=True):
        # Toffee samples a group at once. Gate each point on its own event
        # so an absent observation neither needs a value nor increments a bin.
        self.groups = {
            definition.name: replace(definition, points=tuple(
                replace(point, iff=Iff(f'{point.name}_observed'))
                for point in definition.points
            )).instantiate(definition.name, capture=capture)
            for definition in GROUP_DEFS
        }
        self._no_points = {
            definition.name: {f'{point.name}_observed': False for point in definition.points}
            for definition in GROUP_DEFS
        }
        self._pause = None
        self._wait = None
        self._stores = self._loads = 0
        self._quiet_keys = ()
        self._round_events = []
        self._round_ids = []
        self._wrap_first_round = None
        self._combo = []
        self._reset_case = None
        self._reset_release = None

    def _record(self, group, points, observations, obligations=()):
        if not points:
            return ()
        group_id = GROUP_IDS[group]
        for point, value in points:
            sample = {**self._no_points[group_id], f'{point}_observed': True, point: value}
            self.groups[group_id].sample(sample)
        return tuple(SampleLink(group_id, point, value, observations, obligations)
                     for point, value in points)

    def sample_edge(self, before: Snapshot, after: Snapshot, history: History):
        """Call once per rising edge with stable N-minus and N-plus snapshots.

        O-FIFO predicts phases from the supplied prehistory. This sampler
        derives actual A/F from N-minus. Use the exact two snapshots at the
        same comparison point, even if their actual controls are unexpected.
        """
        self._combo.clear()
        if before.reset or after.reset:
            return ()  # Reset-high edges have their own O-RST/no-events comparison.

        q, slot = history.q, history.slot
        a = int(before.in_valid and before.in_ready)
        f = bool(before.out_valid and before.out_ready)
        beat = before.dat if before.out_valid else None
        next_beat = after.dat if after.out_valid else None
        # An observed low presentation after a vacant pre-edge is corroboration
        # for the public load consequence. Old-head correctness belongs to O-FMT.
        load = int(slot is None and not before.out_valid and not f and
                   next_beat is not None and next_beat.dataID == 0 and (q > 0 or a))
        snapshots = (before.key, after.key)
        ids = tuple(dict.fromkeys(
            (identity for identity in (
                slot.identity if slot else None,
                (history.epoch, history.head.uid) if load and q and history.head else None,
                (history.epoch, before.ingress.uid) if before.in_valid else None,
            ) if identity is not None)
        ))
        admit = [("occupancy", q)]
        select = []
        deliver = []
        pressure = []
        full_wait = q == 16 and before.in_valid and not before.in_ready
        if not before.in_valid:
            admit.append(("admission", 0))
        elif a:
            admit.append(("admission", 1))
        elif full_wait:
            admit.append(("admission", 2))
        if before.in_valid and (
            (q == 0 and slot is not None and beat is not None and not f and after.out_valid) or
            (q in (1, 15) and load and a and after.in_ready) or
            (full_wait and ((slot is not None and beat is not None) or (load and after.in_ready)))
        ):
            admit.append(("q_admission_load", _cross_key(q, a, load)))

        quiet = (q == 0 and slot is None and not before.in_valid and before.out_ready
                 and before.in_ready and after.in_ready
                 and not before.out_valid and not after.out_valid)
        if not quiet:
            self._quiet_keys = ()
        elif len(self._quiet_keys) < 4:
            self._quiet_keys += snapshots
        phase_links = self._sample_storage_round(before, history, a, f, load, snapshots)

        if self._reset_release is not None:
            keys, acceptance = self._reset_release
            if acceptance is None:
                if quiet:
                    if len(keys) < 4:
                        self._reset_release = (keys + snapshots, None)
                elif (len(keys) == 4 and a and load and q == 0 and before.out_ready
                      and not f and history.epoch == self._reset_case[1] + 1):
                    self._reset_release = (keys, (history.epoch, before.ingress.uid, before.key))
                else:
                    self._reset_release = None

        source_window = ()
        if full_wait:
            offer, keys = self._wait or (before.ingress, ())
            self._wait = (offer, (*keys, before.key)) if offer == before.ingress else None
        elif self._wait is not None:
            offer, keys = self._wait
            if a and offer == before.ingress and len(keys) >= 2 and q < 16:
                source_window = self._record(0, [("held_offer_terminal", 1)], (*keys, *snapshots), ids)
            self._wait = None

        if slot is None and not before.out_valid:
            selection = None
            if q == 0 and not before.in_valid and not after.out_valid:
                selection = 0
                select.append(("wait_window", 0))
            elif load and q == 0:
                selection = 1
            elif load:
                selection = 2
                if not before.in_valid or a:
                    select.append(("wait_window", 1))
            if selection is not None:
                select.append(("selection", selection))
                if selection != 2 or q == 1 or (q == 15 and before.hints & 2):
                    select.append(("load_ready_offer", _cross_key(selection, before.out_ready, a, int(q == 15))))
        if full_wait:
            select.append(("wait_window", 2))
        if before.in_valid and before.hints == 3 and (
            (q == 13 and _status_subset(before).bit_count() == 3) or
            (q == 16 and _status_subset(before) == 0)
        ):
            pressure.append(("both_hints_admission", _cross_key(q, a)))

        identity = (slot.identity, slot.position) if slot else None
        if f and beat is not None:
            deliver.extend((("consumed_position", beat.dataID),
                            ("f_position_admission", _cross_key(beat.dataID, a))))
            if q == 13 and beat.dataID == 2 and not before.in_valid and not after.out_valid and (
                before.hints == after.hints == _status_subset(before) == _status_subset(after) == 0
            ):
                pressure.append(("high_f_slot_release", 1))
            if slot is not None:
                phase_links += self._sample_format(beat, slot, before.key)
                if self._pause is None:
                    keys, count, any_a, status_changed = (), 0, False, False
                    retained = True
                else:
                    old_id, keys, count, any_a, status_changed, _, held, retained = self._pause
                    retained = retained and old_id == identity and held == beat
                if retained and beat.dataID == slot.position:
                    options = (0,) if count < 2 else tuple(
                        flag for flag, present in ((1, any_a), (2, status_changed)) if present)
                    phase_links += self._record(2, [
                        ("release_position_pause_activity", _cross_key(beat.dataID, min(count, 2), flag))
                        for flag in options
                    ], (*keys, *snapshots), ids)
            self._pause = None
        elif identity is not None and not before.out_ready:
            if self._pause is None:
                keys, count, any_a, changed = (), 0, False, False
                previous_status, held, retained = before.status, beat, True
            else:
                old_id, keys, count, any_a, changed, previous_status, held, retained = self._pause
                retained = retained and old_id == identity
            retained = (retained and beat is not None and held == beat == next_beat
                        and beat.dataID == slot.position)
            self._pause = (identity, (*keys, *snapshots), count + 1, any_a or a,
                           changed or previous_status != before.status or before.status != after.status,
                           after.status, held, retained)
            if retained:
                deliver.append(("held_position", beat.dataID))
        elif self._pause is not None and self._pause[0] == identity:
            # A ready edge without a valid beat missed the first release. Keep
            # that failure sticky for this position until it is consumed.
            old_id, keys, count, any_a, changed, _, held, _ = self._pause
            self._pause = (old_id, (*keys, *snapshots), count, any_a, changed,
                           after.status, held, False)
        else:
            self._pause = None

        return (source_window + phase_links + self._record(0, admit, snapshots, ids) +
                self._record(1, select, snapshots, ids) + self._record(2, deliver, snapshots, ids) +
                self._record(4, pressure, snapshots, ids))

    def _sample_storage_round(self, before, history, a, f, load, snapshots):
        # Track two consecutive drained rounds in one epoch. These counts are
        # inferred logical stores/loads. The checker owns order and the service bound.
        self._stores += int(a and (history.slot is not None or history.q > 0))
        self._loads += int(load and history.q > 0)
        if a:
            self._round_ids.append((history.epoch, before.ingress.uid))
        if self._round_ids:
            self._round_events.extend(snapshots)
        if not self._round_ids or len(self._quiet_keys) != 4 or f:
            return ()

        round_keys = tuple(self._round_events)
        round_ids = tuple(self._round_ids)
        unique = len(set(round_ids)) == len(round_ids)
        first = self._wrap_first_round
        if (first is not None and first[0] == history.epoch and unique
            and self._stores == self._loads == 16 and len(round_ids) == 17
            and set(first[2]).isdisjoint(round_ids)):
            links = self._record(0, [("storage_wrap", 1)], first[1] + round_keys,
                                 first[2] + round_ids)
        else:
            links = ()
        if unique and self._stores == self._loads == 15 and len(round_ids) == 16:
            self._wrap_first_round = (history.epoch, round_keys, round_ids)
        else:
            self._wrap_first_round = None
        self._round_events.clear()
        self._round_ids.clear()
        self._stores = self._loads = 0
        return links

    def _sample_format(self, beat, slot, key):
        accepted = slot.accepted
        path, position = int(slot.stored), beat.dataID
        header = (beat.ccID, beat.dataSource, beat.traceTag, beat.tgtID >> 10,
                  beat.txnID >> 11, beat.homeNID >> 10, beat.dbID >> 11)
        points = [("header_path_field_value", _cross_key(path, index, value))
                  for index, value in enumerate(header)]
        mask = _mask(beat)
        opcode, resp = accepted.field("chiOpcode"), accepted.field("resp")
        half_mask = (1 << 256) - 1
        low, high = accepted.data & half_mask, accepted.data >> 256
        actual_half = low if position == 0 else high
        # Good BE alone is insufficient for the alias/mask outcome. Require
        # distinctive accepted data and a corresponding mask/data consequence.
        if (low != high and _parity_distinguishing(low) and _parity_distinguishing(high)
            and (mask == 0 or (mask == 1 and beat.data == actual_half)) and beat.resp == resp):
            points.append(("opcode_resp_mask", _cross_key(opcode, resp, beat.opcode, mask, position, path)))
        if opcode in (0x07, 0x03) and resp == beat.resp == 1:
            points.append(("corrupt_mask_position", _cross_key(
                accepted.field("corrupt"), mask, position, beat.respErr, beat.poison)))
        if (mask == 1 and accepted.data.bit_count() == 1 and beat.data == actual_half
            and beat.data.bit_count() == 1 and position in (0, 2)):
            lane = (beat.data.bit_length() - 1) // 8
            if beat.dataCheck == (ALL_BYTES ^ (1 << lane)):
                points.append(("single_byte_lane_position", _cross_key(position, lane)))
        if mask == 1 and beat.dataCheck == ALL_BYTES and beat.data == actual_half:
            if beat.data in (0, half_mask):
                points.append(("unmasked_uniform_position", _cross_key(position, int(beat.data == half_mask))))
        return self._record(3, points, (key,), (slot.identity,))

    def sample_comb(self, snapshot: Snapshot, history: History):
        """Use after status propagation and before the next rising edge.

        The consumer compares ready/valid/hints and any valid 15-field DAT
        through O-HINT/O-FIFO/O-FMT at the same key. Consecutive calls between
        rising edges expose the valid-transition and unread-bit controls.
        """
        if snapshot.reset:
            self._combo.clear()
            return ()
        q, slot = history.q, history.slot
        if slot is not None and self._pause is not None:
            old_id, keys, count, any_a, changed, previous_status, held, retained = self._pause
            if old_id == (slot.identity, slot.position):
                retained = retained and held is not None and snapshot.out_valid and snapshot.dat == held
                self._pause = (old_id, (*keys, snapshot.key), count, any_a,
                               changed or previous_status != snapshot.status, snapshot.status, held, retained)
        subset = _status_subset(snapshot)
        points = [("threshold_slot_ready", _cross_key(q, snapshot.out_valid, subset.bit_count(),
                                                      snapshot.hints, snapshot.in_ready))]
        ids = (slot.identity,) if slot else ()
        links = self._record(4, points, (snapshot.key,), ids)
        if (slot is None or snapshot.out_ready or snapshot.dat is None or not snapshot.out_valid
            or snapshot.in_valid or q not in (13, 14)):
            self._combo.clear()
            return links
        links += self._record(4, [("lane_subset_threshold_sum", _cross_key(q, subset, snapshot.hints))],
                              (snapshot.key,), ids)
        if q == 13 and subset.bit_count() == 4 and snapshot.hints == 3:
            links += self._record(4, [("four_active_ordinary_sum", 1)],
                                  (snapshot.key,), ids)
        if q != 13:
            self._combo.clear()
            return links
        points = []
        for lane, active in enumerate(snapshot.status):
            if all(status.raw == 0 for index, status in enumerate(snapshot.status) if index != lane):
                points.append(("lane_valid_tuple_hint", _cross_key(lane, active.valid, active.code, snapshot.hints)))
        links += self._record(4, points, (snapshot.key,), ids)
        if self._combo:
            previous, previous_id = self._combo[-1]
            if previous_id != slot.identity or previous.dat != snapshot.dat:
                self._combo.clear()
            else:
                changes = [(lane, old.raw ^ new.raw) for lane, (old, new) in
                           enumerate(zip(previous.status, snapshot.status, strict=True)) if old != new]
                if len(changes) == 1:
                    lane, xor = changes[0]
                    old_status = previous.status[lane]
                    if (xor == 128 and old_status.code in MATCH_CODES[lane]
                        and not ((_status_subset(previous) | subset) & ~(1 << lane))):
                        links += self._record(4, [("lane_valid_transition", _cross_key(
                            lane, old_status.valid, previous.hints, snapshot.hints))],
                            (previous.key, snapshot.key), ids)
                    if (xor in _UNREAD_STATUS_BITS and _status_subset(previous) == subset == (1 << lane)
                        and previous.hints == snapshot.hints == 2
                        and previous.ingress == snapshot.ingress and previous.in_ready == snapshot.in_ready):
                        value = _cross_key(lane, _UNREAD_STATUS_BITS[xor], snapshot.hints)
                        links += self._record(4, [("lane_unread_bit", value)],
                                              (previous.key, snapshot.key), ids)
                if snapshot.dat.dataID == 2 and previous.mshr_hint != snapshot.mshr_hint:
                    links += self._record(2, [("high_hold_hint_change", 1)], (previous.key, snapshot.key), ids)
        self._combo = [*self._combo[-2:], (snapshot, slot.identity)]
        return links

    def sample_async_reset(self, before: Snapshot, asserted: Snapshot, history: History):
        """Pass pre-assertion and settled reset-high snapshots before a clock edge.

        O-RST compares the asserted pins. Consume terminal records from the
        checker separately. Keep the old epoch even if control comparison fails.
        """
        self._pause = None
        self._combo.clear()
        self._stores = self._loads = 0
        self._quiet_keys = ()
        self._round_events.clear()
        self._round_ids.clear()
        self._wrap_first_round = None
        wait, self._wait = self._wait, None
        self._reset_case = self._reset_release = None
        if (before.reset or not asserted.reset or asserted.out_valid or not asserted.in_ready
            or asserted.hints != 0):
            return ()
        q, slot, beat = history.q, history.slot, before.dat
        if q == 0 and slot is None and not before.out_valid and not before.in_valid:
            kind = 0
        elif (slot is not None and before.out_valid and beat is not None and not before.out_ready
              and q == 16 and beat.dataID == 0 and before.in_valid and not before.in_ready
              and wait and wait[0] == before.ingress and len(wait[1]) >= 2):
            kind = 1
        elif (q > 0 and slot is not None and slot.position == 2 and before.out_valid
              and not before.out_ready and beat is not None and beat.dataID == 2):
            kind = 2
        else:
            return ()
        keys = (before.key, asserted.key)
        self._reset_case = (kind, history.epoch, keys, slot.identity if slot else None, wait)
        self._reset_release = ((), None)
        points = [("async_history", kind)]
        if _status_subset(asserted):
            points.append(("async_active_status", 1))
        return self._record(5, points, keys, (slot.identity,) if slot else ())

    def sample_terminal(self, record: Terminal):
        """Use ledger terminal events after the async observation is sampled.

        Pass old cancellation records at assertion. For new completion, pass
        the record after sampling the two quiet service edges following drain.
        The checker owns accounting and the actual F comparisons.
        """
        if self._reset_case is None:
            return ()
        kind, old_epoch, keys, old_slot, wait = self._reset_case
        identity = (record.epoch, record.uid)
        if record.epoch == old_epoch and record.reset_at == keys[-1]:
            if (kind == 1 and record.withdrawn and record.accepted_at is None
                and wait and record.uid == wait[0].uid and not record.consumed and not record.cancelled):
                return (self._record(0, [("held_offer_terminal", 2)], (*wait[1], *keys, record.key), (identity,)) +
                        self._record(5, [("reset_history_terminal", _cross_key(kind, 1))], (*keys, record.key), (identity,)))
            if record.accepted_at is not None and not record.withdrawn:
                if record.consumed == () and record.cancelled == (0, 2):
                    return self._record(5, [("reset_history_terminal", _cross_key(kind, 2))], (*keys, record.key), (identity,))
                if identity == old_slot and record.consumed == (0,) and record.cancelled == (2,):
                    return self._record(5, [("reset_history_terminal", _cross_key(kind, 3))], (*keys, record.key), (identity,))
        if (self._reset_release is not None and len(self._quiet_keys) == 4
            and record.consumed == (0, 2) and not record.cancelled and not record.withdrawn):
            release_keys, acceptance = self._reset_release
            if acceptance == (*identity, record.accepted_at):
                return self._record(5, [("reset_history_terminal", _cross_key(kind, 0))],
                                    (*keys, *release_keys, record.accepted_at, record.key, *self._quiet_keys),
                                    (identity,))
        return ()

    def sample_pair(self, left: PairSide, right: PairSide):
        """Sample an independently compared pair of actual monitor traces.

        Align by phase and acceptance ordinal. Classify only a real single
        accepted task-field difference with unchanged service, status, reset,
        and data observations. The checker retains all O-PAIR results.
        """
        if (left.stored != right.stored or len(left.snapshots) != len(right.snapshots)
            or left.acceptance_index != right.acceptance_index
            or left.presented_indices != right.presented_indices or not left.presented_indices):
            return ()
        index = left.acceptance_index
        accept_left, accept_right = left.snapshots[index], right.snapshots[index]
        inputs_left, inputs_right = dict(accept_left.ingress.task), dict(accept_right.ingress.task)
        if inputs_left.keys() != inputs_right.keys():
            return ()
        changed = [field for field in inputs_left if inputs_left[field] != inputs_right[field]]
        if len(changed) != 1:
            return ()
        field = changed[0]
        if field == "off" and (inputs_left[field] ^ inputs_right[field]) < 16:
            field = "off[3:0]"
        if field not in PAIR_FIELDS:
            return ()
        if any(not obs.in_valid or not obs.in_ready or obs.reset or
               leg.terminal.accepted_at != obs.key or leg.terminal.uid != obs.ingress.uid or
               leg.terminal.consumed != (0, 2) or leg.terminal.cancelled or leg.terminal.withdrawn
               for obs, leg in ((accept_left, left), (accept_right, right))):
            return ()
        for i, (a, b) in enumerate(zip(left.snapshots, right.snapshots, strict=True)):
            if (a.reset, a.in_valid, a.out_ready, a.status) != (b.reset, b.in_valid, b.out_ready, b.status):
                return ()
            if a.in_valid:
                target_a = a.ingress.uid == accept_left.ingress.uid
                target_b = b.ingress.uid == accept_right.ingress.uid
                if target_a != target_b or a.ingress.data != b.ingress.data:
                    return ()
                raw_a, raw_b = dict(a.ingress.task), dict(b.ingress.task)
                if target_a:
                    if (raw_a != inputs_left or raw_b != inputs_right
                        or a.ingress.data != accept_left.ingress.data):
                        return ()
                elif raw_a != raw_b:
                    return ()
            if not _same_public(a, b, trace_delta=(field == "traceTag" and i in left.presented_indices)):
                return ()
        terminals = (left.terminal, right.terminal)
        return self._record(3, [("unread_pair_path", _cross_key(
            left.stored, PAIR_FIELDS.index(field), int(field == "traceTag")))],
            tuple(obs.key for leg in (left, right) for obs in leg.snapshots) + tuple(t.key for t in terminals),
            tuple((t.epoch, t.uid) for t in terminals))
