"""BusErrorUnit functional coverage; see verification/bus_error_unit.md:421–435.

One monitor consumer owns all seven groups. Use manual sampling only (no
edge binding); a DUT instance or a scenario marker does not sample coverage.
These definitions preserve the RTL2Spec COV/FC/CK/CASE identities. A reached bin
is not a comparison, completion witness, or independent product oracle.

Each named bin is a required observation (one witness); cross labels explicitly
enumerate the required tuples, not an automatic Cartesian cross across points.
No per-point goal, weight or ignore overrides. The approved catalog preserves
all active obligations and adds positive-goal successors for the historical zeros.
Bin hits never satisfy the field, oracle, or completion obligations below.
"""

from dataclasses import dataclass
from enum import Enum
from itertools import combinations

from toffee import Bin, CoverGroupDef, CoverPointDef


@dataclass(frozen=True, slots=True)
class GroupSpec:
    name: str
    accepted_ids: str
    observation: str


GROUPS = (
    GroupSpec("COV-LINK", "FC-LINK CK-LINK CASE-LINK", "stable A/D and same-edge delivery"),
    GroupSpec("COV-WAIT", "FC-LINK CK-WAIT CASE-LINK", "held A, zero delivery and separate release"),
    GroupSpec("COV-DECODE", "FC-DECODE CK-DECODE CASE-DECODE", "A selection, E-minus old response and state readback"),
    GroupSpec("COV-RECORD", "FC-RECORD CK-CAUSE CK-VALUE CASE-RECORD", "cause/value competition and byte readback"),
    GroupSpec("COV-CAPTURE", "FC-CAPTURE CK-CAPTURE CASE-CAPTURE", "four actual report inputs and visible record history"),
    GroupSpec("COV-IRQ", "FC-IRQ CK-IRQ CASE-IRQ", "raw report accumulation, mask readback and two IRQ pins"),
    GroupSpec("COV-RESET", "FC-RESET CK-RESET CASE-RECOVERY", "no-edge reset transitions, high-reset edges and first edge"),
)


@dataclass(frozen=True, slots=True)
class PointSpec:
    group: str
    name: str
    checkpoint: str
    scenario: str
    bins: tuple[str, ...]
    observation: str
    gap: str = ""  # prerequisite missing; retain bins but do not sample them

    def definition(self):
        return CoverPointDef(
            self.name,
            {name: Bin.values(name) for name in self.bins},
            description=f"{self.checkpoint} / {self.scenario}: {self.observation}",
        )


SLOTS = ("cause", "value", "enable", "global_mask", "accrued", "local_mask")
SOURCES = ("i", "d", "u", "l2")
BUS_WINDOWS = ("idle", "wait", "read_consume")
NARROW = tuple(name for name in SLOTS if name != "value")
LANES = tuple(f"lane{i}" for i in range(6))
POS_MASKS = (*LANES, "partial", "full")
SOURCE_SETS = tuple(("_".join(SOURCES[i] for i in indices), sum(1 << i for i in indices))
                    for count in (2, 4) for indices in combinations(range(4), count))
UNMAPPED = ("empty6", "empty7", "outside")
RESET_WINDOWS = ("assert_no_edge", "high_idle_edge", "release_no_edge")
OPEN = (
    ("C-OPEN-BUS", "S-OPEN-BUS", "OPEN-BUS-01", "versioned producer/consumer protocol and address map"),
    ("C-OPEN-POLICY", "S-OPEN-POLICY", "OPEN-POLICY-01", "versioned register, source and IRQ policy"),
    ("C-OPEN-RESET", "S-OPEN-RESET", "OPEN-RESET-01", "reset publication, admission and startup/X contract"),
    ("C-OPEN-VERIFY", "S-OPEN-VERIFY", "OPEN-VERIFY-01", "current scenario run, comparator and closure evidence"),
)


def point(group, name, checkpoint, scenario, bins, observation, gap=""):
    return PointSpec("COV-" + group, name, "C-" + checkpoint, "S-" + scenario, bins, observation, gap)


def cross(*axes):
    """Enumerate just the legal/required classes specified by the point, not unrelated axes."""
    from itertools import product
    return tuple("__".join(parts) for parts in product(*axes))


POINTS = (
    PointSpec("COV-LINK", "input_window", "C-LINK", "S-LINK-FLOW",
              ("00", "01", "10", "11"), "observed A.valid and D.ready, not derived handshake"),
    PointSpec("COV-WAIT", "hold_window", "C-WAIT", "S-WAIT-HOLD",
              ("read_1", "read_3", "write_1", "write_3"),
              "one or three held E-minus edges with an independent stop before release"),
    PointSpec("COV-DECODE", "read_slot", "C-READ", "S-READ-SLOTS", SLOTS,
              "actual A address at a consumed read, D data including zero extension"),
    PointSpec("COV-RECORD", "cause_code", "C-CAUSE", "S-CAUSE-SW",
              ("0", "1", "2", "3"), "consumed byte-0 write, observed old and read-back cause/value"),
    PointSpec("COV-CAPTURE", "single_source_window", "C-CAPTURE", "S-CAP-SINGLE",
              tuple(f"{src}_{window}" for src in SOURCES for window in BUS_WINDOWS),
              "raw single report and actual A/D window; distinguish cause/value at readback"),
    PointSpec("COV-IRQ", "irq_level", "C-IRQ", "S-IRQ-LEVEL",
              ("00", "01", "10", "11"), "stable E-plus levels in physical [global,local] order"),
    PointSpec("COV-RESET", "reset_state", "C-RESET-STATE", "S-RESET-DEFAULT",
              ("assert_no_edge", "high_idle_edge"), "reset timing, five selected slots and both IRQs"),
    # Bins in an admission gap stay defined and empty; shared active runs cannot fill them.
    point("LINK", "response_class", "LINK", "LINK-FLOW", ("read", "write"),
          "E-minus prior to actual A accept and D consume; compare D opcode/size/source/data"),
    point("LINK", "delivery_history", "LINK", "LINK-FLOW", ("consecutive", "restart", "repeat_source"),
          "two distinct consumed request UIDs; adjacent or with observed idle edges"),
    point("LINK", "unmapped_delivery", "LINK", "LINK-UNMAPPED", cross(UNMAPPED, ("read", "write")),
          "common E-minus actual acceptance/consumption; Get data or AccessAck header", "OPEN-BUS-01"),
    point("WAIT", "release", "WAIT", "WAIT-HOLD", ("read_1", "read_3", "write_1", "write_3"),
          "first E-minus common actual delivery after verified hold; compare current old data"),
    point("WAIT", "event_wait", "WAIT", "WAIT-EVENT", ("changed", "silent", "release"),
          "held read to value; event E-minus/E-plus or separate release E-minus"),
    point("DECODE", "read_no_delivery", "READ", "READ-SLOTS", cross(SLOTS, ("00", "01", "10")),
          "stable combination / E-minus; compare selected slot and upper zeros with no delivery"),
    point("DECODE", "unrelated_field", "READ", "READ-SLOTS", ("size", "source", "opcode", "mask", "data"),
          "paired stable no-consume probes; only one unrelated A field changes"),
    point("DECODE", "read_repeat", "READ", "READ-SLOTS", SLOTS,
          "same slot actual read UIDs, isolated state and no destructive side effect"),
    point("DECODE", "unmapped", "READ", "READ-UNMAPPED", UNMAPPED,
          "E-minus address class, zero response; compare against nonzero slot 5/0 controls", "OPEN-BUS-01"),
    point("DECODE", "narrow_access", "WRITE", "WRITE-SLOTS", cross(NARROW, ("write", "invalid", "wait", "read")),
          "E-minus target/mask/consumption; compare old data and all-slot effects at readback"),
    point("DECODE", "value_access", "WRITE", "VALUE-BYTES", POS_MASKS,
          "E-minus effective byte selection of actual value write; old and subsequent new read image"),
    point("DECODE", "write_boundary", "WRITE", "WRITE-BOUNDARY",
          (*UNMAPPED, *cross(NARROW, ("byte0_off", "high_only")), "size"),
          "consumed write, E-minus old response and isolated readback, no write or no byte relocation as applicable",
          "OPEN-BUS-01 / OPEN-POLICY-01"),
    point("RECORD", "cause_config", "CAUSE", "CAUSE-SW", ("enable", "global_mask", "local_mask"),
          "matched silent cause writes differing in one observed prior configuration"),
    point("RECORD", "cause_competition", "CAUSE", "CAUSE-COMPETE", ("consumed", "held", "no_report"),
          "old cause zero; software code 2 distinct from D-cache 1; read both slots"),
    point("RECORD", "cause_invalid_byte", "CAUSE", "CAUSE-MASK", ("event",),
          "consumed cause write with byte 0 off plus qualified report; actual result from both slots", "OPEN-BUS-01 / OPEN-POLICY-01"),
    point("RECORD", "cause_clear", "CAUSE", "CAUSE-CLEAR", ("clear_edge", "later_report"),
          "capture independence at old nonzero clearing edge and separate later report at cause zero"),
    point("RECORD", "cause_clear_adjacent", "CAUSE", "CAUSE-CLEAR", ("adjacent", "continuous"),
          "intermediate and next physical edge, not a separated retry", "OPEN-POLICY-01"),
    point("RECORD", "value_bytes", "VALUE", "VALUE-BYTES", POS_MASKS,
          "observe all selected and retained bytes and upper zeros in same-slot E-plus and actual readback"),
    point("RECORD", "value_competition", "VALUE", "VALUE-COMPETE", cross(POS_MASKS, ("software", "held", "silent")),
          "joint E-minus write mask/consumption and raw report with old cause/enable; compare cause and six bytes"),
    point("RECORD", "ineffective_value_mask", "VALUE", "VALUE-MASK", cross(("high_only",), ("silent", "report")),
          "actual consumption but no low lane, full-width value and cause readback", "OPEN-BUS-01 / OPEN-POLICY-01"),
    point("CAPTURE", "multi_source", "CAPTURE", "CAP-MULTI",
          cross(tuple(name for name, _ in SOURCE_SETS), ("enabled", "high_disabled", "no_redelivery")),
          "raw E-minus vector, old enables and discriminating two-slot readback, also after reopening with valid low",
          "OPEN-POLICY-01"),
    point("CAPTURE", "record_history", "CAPTURE", "CAP-HISTORY", ("no_valid", "disabled", "locked", "zero_recapture"),
          "actual record prior state, per-edge inputs and subsequent cause/value comparisons"),
    point("CAPTURE", "consecutive_icache", "CAPTURE", "CAP-HISTORY", ("distinct_payloads",),
          "two adjacent I-cache-valid edges, distinguish both value updates", "OPEN-POLICY-01"),
    point("CAPTURE", "enable_transition", "ENABLE", "ENABLE-EDGE", ("open_old", "close_old", "open_new", "close_new"),
          "same-source write and later control, prior observed cause/enable plus record/config/accrued readback"),
    point("IRQ", "raw_accumulation", "ACCRUED", "ACC-RAW",
          tuple(f"{src}_{window}__{mode}" for src in SOURCES for window in BUS_WINDOWS
                for mode in ("open", "disabled", "locked", "repeat")),
          "raw single-source E-minus plus actual prior bits, accrued readback and stable E-plus IRQ"),
    point("IRQ", "accrued_overwrite", "ACCRUED", "ACC-WRITE", ("clear", "set", "wait_clear", "wait_set"),
          "actual E-minus write/held window with raw report; distinguish OR from overwrite at E-plus and readback"),
    point("IRQ", "accrued_boundary", "ACCRUED", "ACC-BOUNDARY",
          (*tuple(name for name, _ in SOURCE_SETS), "no_low_byte", "continuous_reassert"),
          "real event edges and separate intermediate accrued readback; multi-source, invalid byte and reassertion",
          "OPEN-BUS-01 / OPEN-POLICY-01"),
    point("IRQ", "mask_bit", "IRQ", "IRQ-LEVEL", cross(("global", "local"), SOURCES),
          "one-hot observed accrued and exclusive mask intersection, stable paired IRQ levels"),
    point("IRQ", "mask_change", "IRQ", "IRQ-LEVEL", cross(("global", "local"), ("mask", "unmask")),
          "silent consumed mask write, E-minus/E-plus electric levels, isolated old/new mask and record readbacks"),
    point("IRQ", "mask_capture_control", "IRQ", "IRQ-LEVEL", cross(("global", "local"), ("masked", "unmasked")),
          "matched report history differing only in one mask, compare record slots separately"),
    point("IRQ", "raw_no_edge", "IRQ", "IRQ-LEVEL", SOURCES,
          "same-clock-window raw valid rises without clock edge, both IRQs directly observed"),
    point("RESET", "value_keep", "RESET-VALUE", "RESET-KEEP", RESET_WINDOWS,
          "known six-byte value pre/post each of three distinct windows, compare fixed upper zeros"),
    point("RESET", "value_unknown", "RESET-VALUE", "RESET-UNKNOWN", RESET_WINDOWS,
          "no established value history; compare only fixed upper zeros, account for unknown bytes"),
    point("RESET", "resume", "RESET-RELEASE", "RESET-RESUME",
          ("release_no_edge", "first_idle_edge", "first_admitted_read", "first_admitted_write"),
          "release, silent first physical edge, first separately admitted request; readback and no extra delivery"),
    point("DECODE", "fixed_window", "READ", "READ-FIXED-WINDOW",
          ("byte0", "byte1", "empty_word"), "actual aligned Gets with distinct byte lanes and empty-word control"),
    point("DECODE", "fixed_window_put", "WRITE", "WRITE-FIXED-WINDOW",
          ("byte_lane", "word_partial"), "matched legal size variation and six isolated readbacks"),
    point("WAIT", "reset_low_held_put", "WAIT", "WAIT-HOLD",
          ("no_commit",), "held before release with zero delivery and unchanged live image"),
    point("RESET", "quiet_slot", "RESET-STATE", "RESET-DEFAULT",
          (*NARROW, "irq"), "programmed control versus quiet assertion and high-reset E-minus/E-plus"),
    point("RESET", "quiet_known_value", "RESET-VALUE", "RESET-KEEP",
          ("retained_and_padded",), "known low bytes and fixed padding at assertion, high edges and release"),
    point("RESET", "new_uid", "RESET-RELEASE", "RESET-RESUME",
          ("read", "write"), "quiet release, no replay, first admitted access and UID conservation"),
    point("RECORD", "reset_low_value_race", "VALUE", "VALUE-COMPETE",
          ("effective", "held", "high_only_report", "high_only_silent"),
          "matched quiet and report histories with actual write qualification and full Value readbacks"),
)


def _validate_catalog():
    groups = {group.name for group in GROUPS}
    keys = {(point.group, point.name) for point in POINTS}
    if len(GROUPS) != 7 or len(groups) != 7 or {point.group for point in POINTS} != groups:
        raise ValueError("functional coverage must have the seven specified groups, all nonempty")
    if len(keys) != len(POINTS):
        raise ValueError("duplicate coverage point")
    for point in POINTS:
        if (not point.checkpoint.startswith("C-") or not point.scenario.startswith("S-")
                or not point.observation or not point.bins or not all(point.bins)
                or len(set(point.bins)) != len(point.bins)):
            raise ValueError(f"invalid trace or bins for {point.group}/{point.name}")


_validate_catalog()
GROUP_DEFS = tuple(
    CoverGroupDef(group.name, tuple(point.definition() for point in POINTS if point.group == group.name))
    for group in GROUPS
)


def new_groups(*, capture: bool = True):
    """Allocate unbound instances for one monitor, or uncaptured local self-test groups."""
    return {spec.name: definition.instantiate(spec.name, capture=capture)
            for spec, definition in zip(GROUPS, GROUP_DEFS, strict=True)}


class Phase(str, Enum):
    COMB = "comb"
    E_MINUS = "E-"
    E_PLUS = "E+"
    NO_EDGE = "no-edge"
    READBACK = "readback"  # E-minus of a distinct later actual read


@dataclass(frozen=True, slots=True)
class A:
    valid: int
    ready: int
    opcode: int
    size: int
    source: int
    address: int
    mask: int
    data: int

    @property
    def payload(self):
        return (self.opcode, self.size, self.source, self.address, self.mask, self.data)


@dataclass(frozen=True, slots=True)
class D:
    valid: int
    ready: int
    opcode: int
    size: int
    source: int
    data: int


@dataclass(frozen=True, slots=True)
class Report:
    valid: int
    bits: int


def _bits(values, widths):
    return all(isinstance(value, int) and 0 <= value < 1 << width
               for value, width in zip(values, widths, strict=True))


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Full actual ports frozen by the monitor at one stable observation.

    ``edge`` labels the associated rising edge for E-/E+/readback, otherwise
    the number of rising edges completed so far. ``tick`` strictly increases
    within a trace (use a monitor sequence if timestamps alone are not unique).
    ``request`` is the driver's logical request sequence, never the A.source.
    """

    phase: Phase
    tick: int
    epoch: int
    edge: int
    reset: int
    a: A
    d: D
    reports: tuple[Report, Report, Report, Report]
    irq_global: int
    irq_local: int
    request: int | None = None
    half_tick: int | None = None  # physical clock; tick above is monitor observation order

    def __post_init__(self):
        if (not isinstance(self.phase, Phase) or not isinstance(self.a, A) or not isinstance(self.d, D)
                or not all(isinstance(n, int) and n >= 0 for n in (self.tick, self.epoch, self.edge))
                or not _bits((self.reset, self.irq_global, self.irq_local), (1, 1, 1))
                or not _bits((self.a.valid, self.a.ready, *self.a.payload), (1, 1, 4, 2, 5, 30, 8, 64))
                or not _bits((self.d.valid, self.d.ready, self.d.opcode, self.d.size, self.d.source, self.d.data),
                             (1, 1, 4, 2, 5, 64))
                or not isinstance(self.reports, tuple) or len(self.reports) != 4
                or not all(isinstance(r, Report) and _bits((r.valid, r.bits), (1, 48)) for r in self.reports)
                or (self.request is not None and (not isinstance(self.request, int) or self.request < 0))):
            raise ValueError("invalid actual port snapshot")
        if self.phase is Phase.READBACK and (not self.consume or self.a.opcode != 4 or self.uid is None):
            raise ValueError("readback is E-minus of a real, identified, consumed read")

    @property
    def edge_input(self):
        return self.phase in (Phase.E_MINUS, Phase.READBACK)

    @property
    def accept(self):
        return self.edge_input and bool(self.a.valid and self.a.ready)

    @property
    def consume(self):
        return self.edge_input and bool(self.d.valid and self.d.ready)

    @property
    def uid(self):
        if self.accept and self.request is not None:
            return self.epoch, self.edge, self.request
        return None

    @property
    def delivered(self):
        return self.consume and self.uid is not None

    @property
    def raw(self):
        return sum(r.valid << i for i, r in enumerate(self.reports))

    @property
    def slot(self):
        offset = self.a.address & 0xFFF
        return "outside" if offset >= 0x40 else (*SLOTS, "empty6", "empty7")[offset // 8]

    @property
    def operation(self):
        # Non-4 is a leaf classification, not an admission rule.
        return "read" if self.a.opcode == 4 else "write"

    @property
    def input_window(self):
        return f"{self.a.valid}{self.d.ready}"

    @property
    def waiting(self):
        return self.input_window == "10" and not self.accept and not self.consume

    @property
    def bus_window(self):
        if not self.a.valid and not self.accept and not self.consume:
            return "idle"
        if self.waiting:
            return "wait"
        if self.delivered and self.operation == "read":
            return "read_consume"
        return None

    def actual(self, field):
        """Return an actual scalar for a comparator audit, never an expected value."""
        if field.startswith(("a.", "d.")):
            port, attr = field.split(".", 1)
            if attr in (A if port == "a" else D).__dataclass_fields__:
                return getattr(getattr(self, port), attr)
        source, _, member = field.partition('.')
        if source in ("icache", "dcache", "uncache", "l2") and member in ("valid", "bits"):
            index = ("icache", "dcache", "uncache", "l2").index(source)
            return getattr(self.reports[index], member)
        if field in ("accept", "consume", "irq_global", "irq_local", "reset", "raw"):
            return int(getattr(self, field))
        raise ValueError(f"not a scalar observed field: {field}")


def _stable_window(left, right):
    return (left is not None and right is not None and left.tick < right.tick
            and left.edge == right.edge
            and left.phase in (Phase.COMB, Phase.NO_EDGE)
            and right.phase is Phase.NO_EDGE)


def _same_slot_plus(pre, post):
    return (post is not None and pre.edge_input and post.phase is Phase.E_PLUS
            and (pre.epoch, pre.edge) == (post.epoch, post.edge)
            and pre.a.address == post.a.address and pre.reset == post.reset and pre.tick < post.tick)


def _same_request(one, two):
    return (one.request is not None and one.request == two.request and one.a.valid and two.a.valid
            and one.a.payload == two.a.payload and one.epoch == two.epoch)


def _mask_class(mask):
    low = mask & 0x3F
    if not low:
        return "high_only" if mask else "zero"
    if low.bit_count() == 1:
        return LANES[low.bit_length() - 1]
    if low == 0x3F:
        return "full"
    # Distinguish the required non-adjacent partial case from a contiguous write.
    return "partial" if low >> ((low & -low).bit_length() - 1) != (1 << low.bit_count()) - 1 else None


@dataclass(frozen=True, slots=True)
class Trace:
    """One bounded monitor witness, not a planned stimulus or a scenario label.

    ``target`` is E-minus or a stable probe. ``after`` is associated E-plus or
    the end of a measured no-edge window. ``history`` contains observed edges
    and paired controls; ``prior`` contains the last isolated pre-state slot
    observations (one per slot); ``readbacks`` contains linked, isolated later
    reads produced by the monitor. The checker must separately establish that
    no intervening update obscured a readback. Known-byte provenance comes only
    from committed input history; it must not be inferred from simulator values.
    """

    target: Snapshot
    after: Snapshot | None = None
    history: tuple[Snapshot, ...] = ()
    prior: tuple[Snapshot, ...] = ()
    readbacks: tuple[Snapshot, ...] = ()
    value_known: int | None = None  # pre-target bytes committed by the input history
    control: 'Trace | None' = None  # matched earlier control, with its own observed pre/post-state
    value_known_after: int | None = None  # post-target history, not DUT-derived
    value_known_history: tuple[tuple[int, int], ...] = ()  # (observation tick, known-byte mask)
    release: tuple[Snapshot, Snapshot] | None = None  # eventual release of a finite held target
    tail: tuple[Snapshot, ...] = ()  # measured quiet phase pairs after readback
    companions: tuple['Trace', ...] = ()  # additional earlier matched controls

    def __post_init__(self):
        if self.release is not None:
            first, post = self.release
            if not (self.target.waiting and self.after is not None and first.delivered
                    and _same_slot_plus(first, post) and _same_request(first, post)
                    and _same_request(self.target, first) and first.edge == self.target.edge + 1
                    and first.tick > self.after.tick and all(r.tick > post.tick for r in self.readbacks)):
                raise ValueError("release must be the next measured delivery of the held request")
        if self.control is not None and (not isinstance(self.control, Trace) or self.control.control is not None
                                         or self.control.target.tick >= self.target.tick):
            raise ValueError("a matched control must be an earlier, non-nested monitor trace")
        if (not isinstance(self.companions, tuple)
                or any(not isinstance(w, Trace) or w.control is not None or w.companions
                       or w.target.tick >= self.target.tick for w in self.companions)):
            raise ValueError('companions must be earlier, unnested measured traces')
        for batch in (self.history, self.prior, self.readbacks, self.tail):
            if (not isinstance(batch, tuple) or not all(isinstance(x, Snapshot) for x in batch)
                    or any(a.tick >= b.tick for a, b in zip(batch, batch[1:]))):
                raise ValueError("monitor observations must be ordered immutable snapshots")
        s, p = self.target, self.after
        if p is not None and not (
            _stable_window(s, p) and (p.epoch == s.epoch or p.epoch == s.epoch + 1 and p.reset > s.reset)
            or s.edge_input and p.phase is Phase.E_PLUS and s.tick < p.tick
            and (s.epoch, s.edge, s.reset) == (p.epoch, p.edge, p.reset)
        ):
            raise ValueError("after must be associated E-plus or end of a measured no-edge window")
        if any(x.tick >= s.tick for x in (*self.history, *self.prior)):
            raise ValueError("prior observations must precede target")
        if any(x.epoch != s.epoch or x.edge > s.edge for x in self.prior):
            raise ValueError("prior state must belong to the pre-target epoch and history")
        if len({x.slot for x in self.prior}) != len(self.prior):
            raise ValueError("prior requires at most one observation per selected slot")
        end = p if p is not None else s
        if any(x.phase is not Phase.READBACK or x.tick <= end.tick
               or x.edge <= s.edge or x.epoch != end.epoch for x in self.readbacks):
            raise ValueError("readbacks must be linked later consumed reads in the applicable epoch")
        if any(mask is not None and not _bits((mask,), (6,))
               for mask in (self.value_known, self.value_known_after)):
            raise ValueError("value knownness is a six-lane mask per observation phase")
        ticks = {x.tick for x in (*self.history, *self.prior)}
        if (not isinstance(self.value_known_history, tuple)
                or any(not isinstance(entry, tuple) or len(entry) != 2 or entry[0] not in ticks
                       or not _bits((entry[1],), (6,)) for entry in self.value_known_history)
                or len(dict(self.value_known_history)) != len(self.value_known_history)):
            raise ValueError("historical byte masks must name unique prior observations")

    def known_at(self, snapshot):
        if snapshot is None:
            return None
        if snapshot == self.target:
            return self.value_known
        if snapshot == self.after or snapshot in self.readbacks:
            return self.value_known_after
        return next((mask for tick, mask in self.value_known_history if tick == snapshot.tick), None)

    def before(self, slot):
        if self.target.slot == slot:
            return self.target
        return next((x for x in self.prior if x.slot == slot), None)

    def state(self, slot):
        if self.after is not None and self.after.slot == self.target.slot == slot:
            if _same_slot_plus(self.target, self.after) or _stable_window(self.target, self.after):
                return self.after
        return next((x for x in self.readbacks if x.slot == slot), None)


def _slot_value(snap):
    return None if snap is None else snap.d.data


def _idle(snap):
    return not snap.a.valid and not snap.d.valid and not snap.raw


def _source(snap):
    return snap.raw.bit_length() - 1 if snap.raw.bit_count() == 1 else None


def _reset_window(trace):
    s, p = trace.target, trace.after
    if (_stable_window(s, p) and s.a.address == p.a.address
            and _idle(s) and _idle(p) and s.reset != p.reset):
        return "assert_no_edge" if p.reset else "release_no_edge"
    if _same_slot_plus(s, p) and s.reset and _idle(s) and _idle(p):
        return "high_idle_edge"
    return None


def _hold_edges(s, history):
    """Contiguous E-minus wait edges for the same held A; no release needed."""
    count = 1 if s.edge_input and s.waiting and s.request is not None else 0
    if not count:
        return 0
    for old in reversed(history):
        if not old.edge_input:
            continue
        if old.edge != s.edge - count or not (old.waiting and _same_request(old, s)):
            break
        count += 1
    return count


def _quiet_value_hold(trace, samples):
    first = samples[0]
    if (first.slot != "value" or
            any(h.reset or h.raw or not h.waiting or not h.d.valid or h.a.ready for h in samples)):
        return False
    if first.operation == "read":
        return True
    low_mask = first.a.mask & (trace.known_at(first) or 0)
    return any(low_mask & (1 << lane) and (first.a.data ^ first.d.data) & (0xFF << (8 * lane))
               for lane in range(6))


def _catalog_sample(trace):
    """Return point keys and bins derived only from observed ports and history."""
    s, p = trace.target, trace.after
    edges = tuple(h for h in trace.history if h.edge_input and h.epoch == s.epoch)
    prev = edges[-1] if edges else None
    src = _source(s)
    held = _hold_edges(s, edges)
    consumed, op, slot = s.delivered, s.operation, s.slot
    is_post = (p is not None and p.phase is Phase.E_PLUS and s.edge_input
               and (s.epoch, s.edge, s.reset) == (p.epoch, p.edge, p.reset))
    reset_window = _reset_window(trace)
    cause = _slot_value(trace.before("cause"))
    en = _slot_value(trace.before("enable"))
    old_value = _slot_value(trace.before("value"))
    old_acc = _slot_value(trace.before("accrued"))
    value_mask = _mask_class(s.a.mask)
    lim = s.phase in (Phase.COMB, Phase.E_MINUS, Phase.READBACK)

    def emit(group, name, bin_name):
        return ("COV-" + group, name), bin_name

    if not s.reset and lim:
        yield emit("LINK", "input_window", s.input_window)
        if (consumed and not s.raw and s.a.address in (0x38010030, 0x38010038)
                and s.a.size == 3 and s.a.mask == 0xff and s.a.opcode in (0, 4)):
            yield emit("LINK", "unmapped_delivery", f"{slot}__{op}")
            if op == "read":
                yield emit("DECODE", "unmapped", slot)
            else:
                yield emit("DECODE", "write_boundary", slot)
        if consumed and slot in SLOTS:
            yield emit("LINK", "response_class", op)
            earlier = next((h for h in reversed(edges) if h.delivered and h.request != s.request), None)
            if earlier:
                if s.edge == earlier.edge + 1:
                    yield emit("LINK", "delivery_history", "consecutive")
                between = tuple(h for h in edges if h.edge > earlier.edge)
                if (between and tuple(h.edge for h in between) == tuple(range(earlier.edge + 1, s.edge))
                        and all(_idle(h) and not h.reset and not h.accept and not h.consume for h in between)):
                    yield emit("LINK", "delivery_history", "restart")
                if earlier.a.source == s.a.source:
                    yield emit("LINK", "delivery_history", "repeat_source")
        if op == "read" and slot in SLOTS:
            if consumed:
                yield emit("DECODE", "read_slot", slot)
                if (prev and prev.delivered and prev.operation == "read" and prev.slot == slot
                        and prev.request != s.request and prev.edge + 1 == s.edge
                        and not (prev.raw or s.raw or prev.reset)):
                    yield emit("DECODE", "read_repeat", slot)
            elif s.input_window != "11" and not s.accept and not s.consume:
                yield emit("DECODE", "read_no_delivery", f"{slot}__{s.input_window}")
        if (_stable_window(s, p) and s.phase is Phase.COMB and s.half_tick is not None
                and s.half_tick == p.half_tick and s.epoch == p.epoch and s.a.address == p.a.address
                and _idle(s) and _idle(p) and not (p.reset or s.d.ready or p.d.ready) and slot in SLOTS):
            delta = [name for name in ("opcode", "size", "source", "mask", "data")
                     if getattr(s.a, name) != getattr(p.a, name)]
            if len(delta) == 1:
                yield emit("DECODE", "unrelated_field", delta[0])
        if s.edge_input and not s.raw and slot in NARROW:
            mode = ("read" if consumed else None) if op == "read" else (
                "write" if consumed else "invalid" if not s.a.valid and not s.consume else "wait" if held else None)
            if mode is not None and (op == "read" or s.a.mask & 1):
                yield emit("DECODE", "narrow_access", f"{slot}__{mode}")
        if consumed and op == "write" and slot == "value" and value_mask in POS_MASKS and not s.raw:
            yield emit("DECODE", "value_access", value_mask)
            yield emit("RECORD", "value_bytes", value_mask)
        if (held in (1, 3) and _same_slot_plus(s, p) and _same_request(s, p) and not p.d.ready
                and _quiet_value_hold(trace, (*edges[len(edges) - (held - 1):], s))):
            # Selection of a block witness doesn't require that a bad DUT actually held its D.data.
            yield emit("WAIT", "hold_window", f"{op}_{held}")
        if (held and slot == "value" and op == "read" and _same_slot_plus(s, p)
                and _same_request(s, p) and not p.d.ready and cause == 0 and en is not None and en & 1):
            if s.raw == 1 and s.reports[0].bits != s.d.data:
                yield emit("WAIT", "event_wait", "changed")
            elif not s.raw:
                yield emit("WAIT", "event_wait", "silent")
        if (consumed and prev and prev.waiting and prev.edge + 1 == s.edge and _same_request(prev, s)
                and slot == "value"):
            count = _hold_edges(prev, edges[:-1])
            held_edges = edges[-count:]  # prev is a waiting edge, so count is positive
            if count in (1, 3) and _quiet_value_hold(trace, held_edges):
                yield emit("WAIT", "release", f"{op}_{count}")
            if op == "read" and any(h.raw == 1 and not h.reset and trace.known_at(h) == 63
                                    and h.reports[0].bits != h.d.data for h in held_edges):
                yield emit("WAIT", "event_wait", "release")

    if not s.reset and s.edge_input:
        if slot == "cause" and op == "write" and s.a.mask & 1:
            code = s.a.data & 3
            if consumed and not s.raw:
                yield emit("RECORD", "cause_code", str(code))
            if cause == 0 and en is not None and en & 2 and code == 2 and (consumed or held):
                if s.raw == 2 and old_value is not None and s.reports[1].bits != old_value:
                    yield emit("RECORD", "cause_competition", "consumed" if consumed else "held")
                elif consumed and not s.raw:
                    yield emit("RECORD", "cause_competition", "no_report")
            if (consumed and not code and cause not in (None, 0) and s.raw == 2 and en is not None and en & 2
                    and old_value is not None and s.reports[1].bits != old_value):
                yield emit("RECORD", "cause_clear", "clear_edge")
        if (s.raw == 2 and cause == 0 and en is not None and en & 2 and s.bus_window
                and old_value is not None and s.reports[1].bits != old_value
                and prev and not prev.raw and any(h.delivered and h.operation == "write" and h.slot == "cause"
                    and h.a.mask & 1 and not (h.a.data & 3) and h.d.data != 0 and h.raw == 2
                    and h.reports[1].bits != s.reports[1].bits for h in edges[:-1])):
            yield emit("RECORD", "cause_clear", "later_report")
        if (slot == "value" and op == "write" and value_mask in POS_MASKS and (consumed or held)
                and cause == 0 and en is not None and en & 2):
            if (s.raw == 2 and all(len({(s.d.data >> (8*i)) & 255, (s.a.data >> (8*i)) & 255,
                                        (s.reports[1].bits >> (8*i)) & 255}) == 3 for i in range(6))):
                yield emit("RECORD", "value_competition", f"{value_mask}__{'software' if consumed else 'held'}")
            elif consumed and not s.raw:
                yield emit("RECORD", "value_competition", f"{value_mask}__silent")
        if s.bus_window and src is not None and cause == 0 and en is not None and en & s.raw:
            if old_value is not None and s.reports[src].bits != old_value:
                yield emit("CAPTURE", "single_source_window", f"{SOURCES[src]}_{s.bus_window}")
        if s.bus_window and cause is not None and en is not None and old_value is not None:
            if not s.raw and any(r.bits != old_value for r in s.reports):
                yield emit("CAPTURE", "record_history", "no_valid")
            elif src is not None and s.reports[src].bits != old_value:
                if cause != 0 and en & s.raw:
                    yield emit("CAPTURE", "record_history", "locked")
                elif cause == 0 and not (en & s.raw):
                    yield emit("CAPTURE", "record_history", "disabled")
                elif (src == 0 and cause == 0 and prev is not None and not prev.raw
                      and any(h.raw == 1 and h.reports[0].bits == old_value for h in edges[:-1])):
                    yield emit("CAPTURE", "record_history", "zero_recapture")
        if s.raw == 2 and cause == 0 and old_value is not None and s.reports[1].bits != old_value and en is not None:
            if consumed and op == "write" and slot == "enable" and s.a.mask & 1:
                new_en = s.a.data & 15
                if en ^ new_en == 2:
                    yield emit("CAPTURE", "enable_transition", "open_old" if new_en & 2 else "close_old")
            elif s.bus_window and prev and not prev.raw:
                for old in reversed(edges[:-1]):
                    if old.delivered and old.operation == "write" and old.slot == "enable" and old.a.mask & 1:
                        if ((old.a.data & 15) == en and old.d.data ^ en == 2 and old.raw == 2
                                and old.reports[1].bits != s.reports[1].bits):
                            yield emit("CAPTURE", "enable_transition", "open_new" if en & 2 else "close_new")
                        break
        if s.bus_window and src is not None and old_acc is not None and en is not None and cause is not None:
            mode = ("repeat" if (old_acc & s.raw and prev and not prev.raw
                                and any(h.raw == s.raw for h in edges[:-1])) else
                    "locked" if not (old_acc & s.raw) and cause != 0 and en & s.raw else
                    "disabled" if not (old_acc & s.raw) and cause == 0 and not en & s.raw else
                    "open" if not (old_acc & s.raw) and cause == 0 and en & s.raw else None)
            if mode is not None:
                yield emit("IRQ", "raw_accumulation", f"{SOURCES[src]}_{s.bus_window}__{mode}")
        if (slot == "accrued" and op == "write" and s.a.mask & 1 and src is not None and (held or consumed)
                and (s.a.data & 15) != (s.d.data | s.raw)):
            name = "set" if s.a.data & 15 else "clear"
            yield emit("IRQ", "accrued_overwrite", name if consumed else f"wait_{name}")
        if is_post:
            yield emit("IRQ", "irq_level", f"{p.irq_global}{p.irq_local}")
            acc = _slot_value(trace.state("accrued"))
            g = _slot_value(trace.state("global_mask"))
            l = _slot_value(trace.state("local_mask"))
            if acc in (1, 2, 4, 8) and g is not None and l is not None:
                if bool(acc & g) != bool(acc & l):
                    yield emit("IRQ", "mask_bit", f"{'global' if acc & g else 'local'}__{SOURCES[acc.bit_length()-1]}")
            if (consumed and op == "write" and slot in ("global_mask", "local_mask") and s.a.mask & 1
                    and not s.raw and old_acc is not None and old_acc
                    and bool(s.d.data & old_acc) != bool(s.a.data & 15 & old_acc)):
                line = slot.split("_")[0]
                change = "unmask" if s.a.data & 15 & old_acc else "mask"
                yield emit("IRQ", "mask_change", f"{line}__{change}")

    if (_stable_window(s, p) and s.phase is Phase.COMB and s.half_tick is not None
            and s.half_tick == p.half_tick and s.epoch == p.epoch and s.a.payload == p.a.payload
            and not (s.reset or p.reset or s.a.valid or p.a.valid or s.d.ready or p.d.ready or s.raw)
            and (source := _source(p)) is not None and old_acc is not None and not (old_acc & p.raw)):
        if any((value is not None and value & p.raw) for value in
               (_slot_value(trace.before("global_mask")), _slot_value(trace.before("local_mask")))):
            yield emit("IRQ", "raw_no_edge", SOURCES[source])
    if reset_window:
        if reset_window != "release_no_edge" and s.slot in NARROW:
            yield emit("RESET", "reset_state", reset_window)
        if s.slot == "value" and trace.value_known == trace.value_known_after and trace.value_known in (0, 63):
            yield emit("RESET", "value_keep" if trace.value_known == 63 else "value_unknown", reset_window)
        if reset_window == "release_no_edge":
            yield emit("RESET", "resume", reset_window)
    releases = [(a, b) for a, b in zip(trace.history, trace.history[1:])
                if a.reset and not b.reset and _stable_window(a, b) and _idle(a) and _idle(b)]
    if not s.reset and s.edge_input and releases:
        _, release = releases[-1]
        if s.epoch == release.epoch and s.edge == release.edge + 1 and _idle(s) and is_post:
            yield emit("RESET", "resume", "first_idle_edge")
        first = next((h for h in edges if h.edge == release.edge + 1 and not h.reset), None)
        between = tuple(h for h in edges if h.edge > release.edge)
        if (consumed and not s.raw and slot in SLOTS and first and _idle(first)
                and tuple(h.edge for h in between) == tuple(range(release.edge + 1, s.edge))
                and all(_idle(h) and not h.reset and not h.accept and not h.consume for h in between)
                and (op == "read" or (s.a.mask & (0x3F if slot == "value" else 1)))):
            yield emit("RESET", "resume", f"first_admitted_{op}")

    control = trace.control
    if control is not None and not s.reset and s.edge_input:
        old = control.target
        before, baseline = ({x.slot: x.d.data for x in t.prior} for t in (trace, control))
        before_delta = tuple(name for name in SLOTS if before.get(name) != baseline.get(name))
        if (set(before) == set(baseline) == set(SLOTS) and len(before_delta) == 1
                and old.edge_input and not old.reset and old.a.payload == s.a.payload
                and old.input_window == s.input_window and old.reports == s.reports):
            diff, = before_delta
            if (slot == "cause" and op == "write" and s.a.mask & 1 and consumed and old.delivered
                    and not (s.raw or old.raw) and diff in ("enable", "global_mask", "local_mask")):
                yield emit("RECORD", "cause_config", diff)
            if (s.raw == old.raw and s.reports == old.reports and s.bus_window == old.bus_window
                    and s.bus_window and src is not None and cause == 0 and en & s.raw
                    and old_value is not None and s.reports[src].bits != old_value
                    and diff in ("global_mask", "local_mask")):
                before_mask = trace.before(diff).d.data
                control_mask = control.before(diff).d.data
                if bool(before_mask & s.raw) != bool(control_mask & s.raw):
                    tag = "unmasked" if before_mask & s.raw else "masked"
                    yield emit("IRQ", "mask_capture_control", f"{diff.split('_')[0]}__{tag}")
                    yield emit("IRQ", "mask_capture_control",
                               f"{diff.split('_')[0]}__{'masked' if tag == 'unmasked' else 'unmasked'}")


LEAF_ACCEPTANCE = "docs/spec/design/bus_error_unit.md#leaf-contract"


PINNED_EMPTY = "docs/spec/design/bus_error_unit.md#pinned-register-path"
_PINNED_EMPTY_BINS = frozenset([
    *(("COV-LINK", "unmapped_delivery", f"{slot}__{op}")
      for slot in ("empty6", "empty7") for op in ("read", "write")),
    *(("COV-DECODE", point, slot) for point in ("unmapped", "write_boundary")
      for slot in ("empty6", "empty7")),
])


PINNED_BOUNDARY = "docs/spec/design/bus_error_unit.md#pinned-register-path:boundary"
_PINNED_BOUNDARY_BINS = frozenset({
    *(('COV-LINK', 'unmapped_delivery', f'outside__{op}') for op in ('read', 'write')),
    ('COV-DECODE', 'unmapped', 'outside'),
    *(('COV-DECODE', 'write_boundary', name) for name in ('outside', 'size')),
    *(('COV-DECODE', 'write_boundary', name) for name in cross(NARROW, ('byte0_off', 'high_only'))),
    ('COV-RECORD', 'ineffective_value_mask', 'high_only__silent'),
    *(('COV-WAIT', point, f'write_{count}') for point in ('hold_window', 'release') for count in (1, 3)),
    *(('COV-DECODE', 'narrow_access', f'{slot}__wait') for slot in NARROW),
})


def _boundary_sample(trace):
    """Classify only the pinned, quiet witnesses from actual pins and history."""
    s, p = trace.target, trace.after
    control = trace.control
    if control is None or not (_same_slot_plus(s, p) and _same_request(s, p)
                               and not (s.raw or p.raw or s.reset)):
        return
    old = control.target
    prior = {x.slot: x.d.data for x in trace.prior}
    baseline = {x.slot: x.d.data for x in control.prior}
    if not (old.delivered and not (old.raw or old.reset) and set(prior) == set(SLOTS) and prior == baseline):
        return
    named = s.slot in SLOTS and s.a.address == 0x38010000 + 8 * SLOTS.index(s.slot)
    if s.waiting or trace.history:
        held = tuple(h for h in trace.history if h.edge_input)
        if s.waiting:
            held += (s,)
        release = trace.release[0] if trace.release else s
        count = len(held)
        if (not named or s.a.opcode != 1 or s.a.size != 3 or s.a.mask != 1 or count not in (1, 3)
                or not release.delivered or release.reset or release.raw
                or tuple(h.edge for h in held) != tuple(range(release.edge - count, release.edge))
                or any(not (h.waiting and _same_request(h, release) and h.d.valid and
                            not (h.a.ready or h.reset or h.raw)) for h in held)):
            return
        low_mask = {'value': 0xff, 'cause': 3}.get(s.slot, 15)
        if old.a.payload != s.a.payload or control.history or not ((s.a.data ^ prior[s.slot]) & low_mask):
            return
        if s.slot == 'value' and _quiet_value_hold(trace, held):
            yield ('COV-WAIT', 'hold_window' if s.waiting else 'release'), f'write_{count}'
        if s.waiting and s.slot in NARROW:
            yield ('COV-DECODE', 'narrow_access'), f'{s.slot}__wait'
        return

    if not s.delivered:
        return
    changed = {f for f in ('opcode', 'size', 'source', 'address', 'mask', 'data')
               if getattr(s.a, f) != getattr(old.a, f)}
    if (s.a.address == 0x38010040 and old.a.address == 0x38010000 and changed == {'address'}
            and s.a.size == 3 and s.a.mask == 0xff and s.a.opcode in (0, 4)):
        yield ('COV-LINK', 'unmapped_delivery'), f'outside__{s.operation}'
        yield ('COV-DECODE', 'unmapped' if s.operation == 'read' else 'write_boundary'), 'outside'
    if not named or s.a.opcode != 1:
        return
    if s.a.size == 3 and changed == {'mask'} and old.a.mask == 1:
        if s.slot in NARROW and s.a.mask in (2, 128):
            yield ('COV-DECODE', 'write_boundary'), f'{s.slot}__{"byte0_off" if s.a.mask == 2 else "high_only"}'
        elif s.slot == 'value' and s.a.mask == 128 and prior['cause'] == 0 and prior['enable'] & 2:
            yield ('COV-RECORD', 'ineffective_value_mask'), 'high_only__silent'
    if (s.slot == 'value' and changed == {'size'} and (old.a.size, s.a.size) == (0, 3)
            and s.a.mask == 1):
        yield ('COV-DECODE', 'write_boundary'), 'size'


PINNED_REPORT = "docs/spec/design/bus_error_unit.md#pinned-report-publication"
_PINNED_REPORT_BINS = frozenset(
    (f'COV-{group}', point, bin_name)
    for group, point, bins in (
        ('RECORD', 'cause_competition', ('held', 'consumed')),
        ('RECORD', 'cause_invalid_byte', ('event',)),
        ('RECORD', 'cause_clear', ('clear_edge', 'later_report')),
        ('RECORD', 'value_competition', cross(POS_MASKS, ('held', 'software'))),
        ('RECORD', 'ineffective_value_mask', ('high_only__report',)),
        ('CAPTURE', 'consecutive_icache', ('distinct_payloads',)),
        ('CAPTURE', 'enable_transition', ('open_old', 'close_old', 'open_new', 'close_new')),
        ('IRQ', 'accrued_overwrite', ('clear', 'set', 'wait_clear', 'wait_set')),
        ('IRQ', 'accrued_boundary', ('no_low_byte',)),
    )
    for bin_name in bins
)


def _report_sample(trace):
    """Exact reset-low single-source leaf histories admitted by PINNED_REPORT."""
    s, p, ctl = trace.target, trace.after, trace.control
    if ctl is None:
        return
    def phase_pair(pre, post):
        return (_same_slot_plus(pre, post) and pre.half_tick is not None and not pre.reset
                and post.half_tick == pre.half_tick + 1
                and (pre.a.valid, pre.a.payload, pre.request, pre.input_window, pre.reports) ==
                    (post.a.valid, post.a.payload, post.request, post.input_window, post.reports)
                and not (post.accept or post.consume) and post.uid is None)

    def named_get(row, slot):
        return (row.slot == slot and row.delivered and not (row.reset or row.raw)
                and row.a.opcode == 4 and row.a.size == 3 and row.a.mask == 255
                and row.a.address == 0x38010000 + 8 * SLOTS.index(slot))

    for window in (trace, ctl):
        pre, post = window.target, window.after
        if not (phase_pair(pre, post) and (pre.delivered or pre.waiting or not pre.a.valid)):
            return
        end = pre
        if pre.waiting:
            if pre.accept or pre.consume or pre.a.ready or not pre.d.valid or window.release is None:
                return
            end, release_post = window.release
            if end.raw or end.half_tick != pre.half_tick + 2 or not phase_pair(end, release_post):
                return
        if not (len(window.prior) == len(window.readbacks) == len(SLOTS)
                and all(named_get(row, slot) for row, slot in zip(window.prior, SLOTS))
                and all(named_get(row, slot) and row.edge == end.edge + offset
                        and row.half_tick == end.half_tick + 2 * offset
                        for offset, (row, slot) in enumerate(zip(window.readbacks, SLOTS), 1))):
            return
        pairs = tuple(zip(window.history[::2], window.history[1::2]))
        if (len(window.history) != 2 * len(pairs)
                or any(not phase_pair(before, after) or before.epoch != pre.epoch
                       or before.edge != pre.edge - len(pairs) + i
                       or before.half_tick != pre.half_tick - 2 * (len(pairs) - i)
                       for i, (before, after) in enumerate(pairs))):
            return
    if (ctl.target.raw or any(h.raw for h in ctl.history) or s.a.payload != ctl.target.a.payload
            or s.input_window != ctl.target.input_window
            or tuple((h.a.payload, h.input_window) for h in trace.history) !=
                tuple((h.a.payload, h.input_window) for h in ctl.history)):
        return
    old = {h.slot: h.d.data for h in trace.prior}
    quiet = {h.slot: h.d.data for h in ctl.prior}
    if set(old) != set(SLOTS) or set(quiet) != set(SLOTS) or trace.value_known != 63 or ctl.value_known != 63:
        return
    cause, value, enable, accrued = (old[k] for k in ('cause', 'value', 'enable', 'accrued'))
    history = trace.history[::2]
    control_history = ctl.history[::2]
    if old != quiet:
        return
    for window in (trace, ctl):
        first = window.history[0] if window.history else window.target
        if any((row.edge, row.half_tick) != (first.edge - offset, first.half_tick - 2 * offset)
               for offset, row in enumerate(reversed(window.prior), 1)):
            return
    if s.raw == 1 and not s.a.valid and len(history) == 1:
        first = history[0]
        if (cause == 0 and enable & 1 and first.raw == 1 and not first.a.valid
                and first.slot == s.slot == 'value'
                and len({value, first.reports[0].bits, s.reports[0].bits}) == 3):
            yield ('COV-CAPTURE', 'consecutive_icache'), 'distinct_payloads'
        return
    if s.raw != 2:
        return
    payload = s.reports[1].bits
    if not s.a.valid and history:
        def word_put(row, slot):
            return (row.delivered and row.slot == slot and row.a.opcode == 1 and row.a.mask == 1
                    and row.a.size == 3 and row.a.address == 0x38010000 + 8 * SLOTS.index(slot))

        def read_set(rows):
            if len(rows) == len(SLOTS) and all(named_get(row, slot) for row, slot in zip(rows, SLOTS)):
                return {row.slot: row.d.data for row in rows}
            return {}

        first = history[0]
        ctl_first = control_history[0]
        if (len(history) not in (8, 16) or any(row.raw for row in history[1:])
                or first.raw != 2 or history[-1].a.valid or history[-1].d.ready
                or payload in (first.reports[1].bits, value) or first.reports[1].bits == value):
            return
        middle = read_set(history[1:7])
        ctl_middle = read_set(control_history[1:7])
        if not middle or not ctl_middle:
            return
        mask_fields = ('global_mask', 'local_mask')
        if any(middle[k] != old[k] or ctl_middle[k] != old[k] for k in mask_fields):
            return
        if (len(history) == 8 and word_put(first, 'cause') and word_put(ctl_first, 'cause')
                and first.d.data == ctl_first.d.data == cause and cause and enable & 2
                and not first.a.data & 3 and middle['cause'] == ctl_middle['cause'] == 0
                and middle['value'] == ctl_middle['value'] == value
                and middle['enable'] == ctl_middle['enable'] == enable
                and middle['accrued'] == (accrued | 2) and ctl_middle['accrued'] == accrued):
            yield ('COV-RECORD', 'cause_clear'), 'later_report'
        if (len(history) == 16 and word_put(first, 'enable') and word_put(ctl_first, 'enable')
                and not (cause or accrued & 2) and first.d.data == ctl_first.d.data == enable
                and middle['enable'] == ctl_middle['enable'] == (first.a.data & 15)
                and middle['enable'] ^ enable == 2 and ctl_middle['cause'] == 0
                and ctl_middle['value'] == value and middle['accrued'] == (accrued | 2)
                and ctl_middle['accrued'] == accrued):
            for rows in (history, control_history):
                clear, restore = rows[7:9]
                if (not word_put(clear, 'cause') or clear.a.data & 3
                        or not word_put(restore, 'accrued') or restore.a.data & 15 != accrued):
                    return
            target_setup = {**middle, 'cause': 0, 'accrued': accrued}
            quiet_setup = {**ctl_middle, 'cause': 0, 'accrued': accrued}
            if (read_set(history[9:15]) == target_setup
                    and read_set(control_history[9:15]) == quiet_setup
                    and payload != middle['value']):
                yield ('COV-CAPTURE', 'enable_transition'), 'open_new' if middle['enable'] & 2 else 'close_new'
        return
    if (history or not s.a.valid or s.slot not in ('cause', 'value', 'enable', 'accrued')
            or s.a.address != 0x38010000 + 8 * SLOTS.index(s.slot) or s.a.opcode != 1
            or s.a.size != 3 or not s.a.mask or s.d.data != old[s.slot]):
        return
    if s.slot == 'cause' and enable & 2 and payload != value:
        code = s.a.data & 3
        if cause == 0 and code == 2:
            if s.a.mask == 1:
                yield ('COV-RECORD', 'cause_competition'), 'held' if s.waiting else 'consumed'
            elif s.delivered and s.a.mask == 2:
                yield ('COV-RECORD', 'cause_invalid_byte'), 'event'
        elif cause and code == 0 and s.delivered and s.a.mask == 1:
            yield ('COV-RECORD', 'cause_clear'), 'clear_edge'
    if s.slot == 'value' and cause == 0 and enable & 2:
        name = _mask_class(s.a.mask)
        if name in POS_MASKS and all(len({(x >> (8 * i)) & 255 for x in (value, s.a.data, payload)}) == 3
                                     for i in range(6)):
            yield ('COV-RECORD', 'value_competition'), f"{name}__{'held' if s.waiting else 'software'}"
        elif s.delivered and name == 'high_only' and payload != value:
            yield ('COV-RECORD', 'ineffective_value_mask'), 'high_only__report'
    if (s.slot == 'enable' and s.delivered and s.a.mask == 1 and cause == 0 and payload != value
            and not accrued & 2 and enable ^ (s.a.data & 15) == 2):
        yield ('COV-CAPTURE', 'enable_transition'), 'close_old' if enable & 2 else 'open_old'
    if s.slot == 'accrued' and not accrued & 2:
        code = s.a.data & 15
        if s.a.mask == 1 and code != accrued | 2:
            name = 'set' if code else 'clear'
            yield ('COV-IRQ', 'accrued_overwrite'), f'wait_{name}' if s.waiting else name
        elif s.delivered and s.a.mask == 2:
            yield ('COV-IRQ', 'accrued_boundary'), 'no_low_byte'


PINNED_MATRIX = "docs/spec/design/bus_error_unit.md#pinned-report-matrix"
_PINNED_MATRIX_BINS = frozenset((
    *(("COV-CAPTURE", "multi_source", f"{name}__{mode}") for name, _ in SOURCE_SETS
      for mode in ("enabled", "high_disabled", "no_redelivery")),
    *(("COV-IRQ", "accrued_boundary", name) for name, _ in SOURCE_SETS),
    ("COV-IRQ", "accrued_boundary", "continuous_reassert"),
    *(("COV-RECORD", "cause_clear_adjacent", name) for name in ("adjacent", "continuous")),
))


def _matrix_pair(pre, post):
    return (_same_slot_plus(pre, post) and not (pre.reset or post.reset) and pre.half_tick is not None
            and post.half_tick == pre.half_tick + 1
            and (pre.a.valid, pre.a.payload, pre.request, pre.input_window, pre.reports) ==
                (post.a.valid, post.a.payload, post.request, post.input_window, post.reports)
            and not (post.accept or post.consume) and post.uid is None)


def _matrix_get(row, slot, *, raw=0):
    return (row.delivered and row.uid is not None and row.raw == raw and not row.reset and row.slot == slot
            and row.a.opcode == 4 and row.a.size == 3 and row.a.mask == 255
            and row.a.address == 0x38010000 + 8 * SLOTS.index(slot))


def _matrix_clear(row, slot):
    return (row.delivered and row.uid is not None and row.slot == slot and row.a.opcode == 1
            and row.a.size == 3 and row.a.mask == 1 and row.a.data == 0
            and row.a.address == 0x38010000 + 8 * SLOTS.index(slot))


def _matrix_idle(row):
    return not (row.a.valid or row.a.ready or row.d.valid or row.d.ready or row.accept or row.consume
                or row.request is not None or row.uid is not None)


def _matrix_images(rows):
    return {row.slot: row.d.data for row in rows}


def _matrix_window(w):
    """Bind uninterrupted physical phases, issued Gets and distinct delivery identities."""
    if (w.release is not None or w.value_known != 63 or w.value_known_after != 63
            or len(w.history) % 2 or len(w.tail) != 4 or len(w.prior) != 6 or len(w.readbacks) != 6):
        return False
    prefix = w.history[::2]
    edges = (*w.prior, *prefix, w.target, *w.readbacks, *w.tail[::2])
    if any(not row.edge_input or row.reset or row.epoch != w.target.epoch or row.half_tick is None
           or (row.edge, row.half_tick) != (edges[0].edge + i, edges[0].half_tick + 2 * i)
           for i, row in enumerate(edges)):
        return False
    if any(not _matrix_pair(pre, post) for pre, post in (
            *zip(prefix, w.history[1::2]), (w.target, w.after), *zip(w.tail[::2], w.tail[1::2]))):
        return False
    if not all(_matrix_get(pre, slot) and post.phase is Phase.READBACK and _matrix_get(post, slot)
               for pre, post, slot in zip(w.prior, w.readbacks, SLOTS)):
        return False
    if any(row.raw or not _matrix_idle(row) or row.slot != 'value' for row in w.tail):
        return False
    uids = [row.uid for row in edges if row.delivered]
    return len(set(uids)) == len(uids) and None not in uids


def _matrix_irq(row, accrued, old):
    return (row.irq_global, row.irq_local) == (int(bool(accrued & old['global_mask'])),
                                                int(bool(accrued & old['local_mask'])))


def _matrix_final(w, images):
    return (_matrix_images(w.readbacks) == images
            and all(_matrix_irq(row, images['accrued'], images) for row in (*w.readbacks, *w.tail))
            and all(row.d.data == images['value'] for row in w.tail))


def _matrix_capture(pre, post, old):
    if (not _matrix_idle(pre) or not _matrix_idle(post) or pre.slot != 'value'
            or pre.d.data != old['value'] or not _matrix_irq(pre, old['accrued'], old)):
        return None
    eligible = pre.raw & old['enable'] if not old['cause'] else 0
    images = {**old, 'accrued': old['accrued'] | pre.raw}
    if eligible:
        winner = eligible.bit_length() - 1
        images.update(cause=winner, value=pre.reports[winner].bits)
    if post.d.data != images['value'] or not _matrix_irq(post, images['accrued'], old):
        return None
    return images


def _matrix_sources(row, old):
    payloads = tuple(r.bits for r in row.reports if r.valid)
    return (len({old['value'], *payloads}) == len(payloads) + 1
            and (not row.raw & 4 or row.reports[2].bits % 64 == 0)
            and (not row.raw & 8 or row.reports[3].bits < 1 << 46))


def _matrix_reopen(w, old):
    if len(w.history) != 6:
        return None
    first, first_post, clear, clear_post, quiet, quiet_post = w.history
    captured = _matrix_capture(first, first_post, old)
    if (captured is None or not _matrix_clear(clear, 'cause') or clear.raw
            or clear.d.data != captured['cause'] or clear_post.d.data != 0
            or not all(_matrix_irq(row, captured['accrued'], old) for row in (clear, clear_post))
            or quiet.raw):
        return None
    reopened = {**captured, 'cause': 0}
    if _matrix_capture(quiet, quiet_post, reopened) != reopened:
        return None
    final = _matrix_capture(w.target, w.after, reopened)
    return (captured, final) if final is not None and _matrix_final(w, final) else None


def _matrix_concurrent(trace):
    s, quiet = trace.target, trace.control
    reopening = len(trace.history) == 6
    event = trace.history[0] if reopening else s
    name = next((label for label, raw in SOURCE_SETS if raw == event.raw), None)
    if name is None or len(trace.companions) != (3 if reopening else 2):
        return
    single, other, *positive = trace.companions
    old = _matrix_images(trace.prior)
    raw = event.raw
    high = raw.bit_length() - 1
    lower = (raw ^ (1 << high)).bit_length() - 1
    high_disabled = 15 ^ (1 << high)
    enable = old['enable']
    winner = high if enable == 15 else lower
    if (old['cause'] or old['accrued'] & raw or enable not in (15, high_disabled)
            or (raw != 15 and not old['accrued']) or not _matrix_sources(event, old)
            or [old['global_mask'], old['local_mask']] != [1 << high, 1 << lower]
            or _matrix_images(quiet.prior) != old or _matrix_images(single.prior) != old
            or single.target.raw != 1 << winner or single.target.reports[winner] != event.reports[winner]
            or single.history or other.history or other.target.reports != event.reports):
        return
    other_old = {**old, 'enable': high_disabled if enable == 15 else 15}
    if _matrix_images(other.prior) != other_old:
        return
    for measure, images in ((single, old), (other, other_old)):
        final = _matrix_capture(measure.target, measure.after, images)
        if final is None or not _matrix_final(measure, final):
            return
    if reopening:
        if enable != 15 or s.raw or not quiet.history or quiet.history[0].raw or quiet.target.raw:
            return
        later, = positive
        if (_matrix_images(later.prior) != old or len(later.history) != 6
                or later.history[0].reports != event.reports or later.target.raw != 1 << high
                or not _matrix_sources(later.target, old)):
            return
        kept = _matrix_reopen(trace, old)
        control = _matrix_reopen(quiet, old)
        republished = _matrix_reopen(later, old)
        if (kept is not None and control == (old, old) and republished is not None
                and kept[0]['cause'] == high and kept[1] == {**kept[0], 'cause': 0}
                and republished[0] == kept[0] and republished[1]['cause'] == high
                and republished[1]['value'] != kept[1]['value']):
            yield ('COV-CAPTURE', 'multi_source'), f'{name}__no_redelivery'
        return
    if trace.history or quiet.history or quiet.target.raw:
        return
    result = _matrix_capture(s, trace.after, old)
    if (result is None or _matrix_capture(quiet.target, quiet.after, old) != old
            or not _matrix_final(quiet, old) or not _matrix_final(trace, result)):
        return
    if enable == 15:
        yield ('COV-CAPTURE', 'multi_source'), f'{name}__enabled'
        yield ('COV-IRQ', 'accrued_boundary'), name
    else:
        yield ('COV-CAPTURE', 'multi_source'), f'{name}__high_disabled'


def _matrix_adjacent(trace):
    quiet = trace.control
    first, first_post = trace.history
    second, second_post = trace.target, trace.after
    old = _matrix_images(trace.prior)
    if len(trace.companions) != 2 or first.raw != 2 or second.raw != 2 or not old['cause'] or not old['enable'] & 2:
        return
    if len({old['value'], first.reports[1].bits, second.reports[1].bits}) != 3:
        return
    no_clear, cutoff = trace.companions
    slot = first.slot
    read_slot = {'cause': 'value', 'accrued': 'accrued'}.get(slot)
    if (read_slot is None or not _matrix_clear(first, slot) or not _matrix_get(second, read_slot, raw=2)
            or len(quiet.history) != 2 or len(no_clear.history) != 2 or cutoff.history
            or any(_matrix_images(w.prior) != old for w in (quiet, no_clear, cutoff))):
        return
    quiet_first, quiet_post = quiet.history
    no_first, no_post = no_clear.history
    if (quiet_first.raw or quiet_first.a.payload != first.a.payload or quiet.target.a.payload != second.a.payload
            or not _matrix_clear(quiet_first, slot) or not _matrix_get(quiet.target, read_slot)
            or not _matrix_idle(no_first) or no_first.reports != first.reports
            or not _matrix_get(no_clear.target, read_slot, raw=2) or no_clear.target.reports != second.reports
            or not _matrix_clear(cutoff.target, slot) or cutoff.target.reports != first.reports):
        return
    middle = {**old, slot: 0, 'accrued': (old['accrued'] | 2) if slot == 'cause' else 0}
    quiet_middle = {**old, slot: 0}
    no_result = {**old, 'accrued': old['accrued'] | 2}
    if (_matrix_capture(no_first, no_post, old) != no_result and slot == 'cause'):
        # The no-clear control selects Cause, so compare its own selected image below.
        if not (no_first.slot == slot and no_first.d.data == no_post.d.data == old[slot]):
            return
    for pre, post, state in ((first, first_post, middle), (quiet_first, quiet_post, quiet_middle),
                             (cutoff.target, cutoff.after, middle), (no_first, no_post, no_result)):
        if (pre.slot != slot or pre.d.data != old[slot] or post.d.data != state[slot]
                or not _matrix_irq(pre, old['accrued'], old) or not _matrix_irq(post, state['accrued'], old)):
            return
    if not (_matrix_final(cutoff, middle) and _matrix_final(quiet, quiet_middle)
            and _matrix_final(no_clear, no_result)):
        return
    final = {**middle, 'accrued': middle['accrued'] | 2}
    if slot == 'cause':
        final.update(cause=1, value=second.reports[1].bits)
    for w, pre_state, post_state in ((trace, middle, final), (quiet, quiet_middle, quiet_middle),
                                     (no_clear, no_result, no_result)):
        if (w.target.d.data != pre_state[read_slot] or w.after.d.data != post_state[read_slot]
                or not _matrix_irq(w.target, pre_state['accrued'], old)
                or not _matrix_irq(w.after, post_state['accrued'], old) or not _matrix_final(w, post_state)):
            return
    if slot == 'cause':
        yield ('COV-RECORD', 'cause_clear_adjacent'), 'adjacent'
        # E+ of the first and E- of the next physical edge both retain valid.
        if first_post.raw == second.raw == 2:
            yield ('COV-RECORD', 'cause_clear_adjacent'), 'continuous'
    elif old['accrued'] & 2 and first_post.raw == second.raw == 2:
        yield ('COV-IRQ', 'accrued_boundary'), 'continuous_reassert'


def _matrix_sample(trace):
    if trace.control is None or not all(_matrix_window(w) for w in (trace, trace.control, *trace.companions)):
        return
    if len(trace.history) == 2:
        yield from _matrix_adjacent(trace)
    else:
        yield from _matrix_concurrent(trace)


@dataclass(frozen=True, slots=True)
class Admission:
    """Reference to reviewed leaf-input admission, not a scenario or hit flag.

    The environment supplies this from its legality ledger for the actual
    trace, after checking opcode/size/address/mask, held request and event/reset
    history. The pinned fixed-manager source authorizes only its exact
    per-bin exceptions; other PointSpec gaps still apply.
    """

    source: str
    target_tick: int
    control_tick: int | None = None

    def __post_init__(self):
        if not self.source or not isinstance(self.target_tick, int):
            raise ValueError("admission needs a reviewed source and actual target identity")


class Basis(str, Enum):
    CHARACTERIZATION = "conditional-RTL2Spec"
    INDEPENDENT = "independent-contract"


@dataclass(frozen=True, slots=True)
class Comparison:
    """One comparator result, tied to a particular actual port sample/mask.

    The checker supplies its independently computed expected value from the
    applicable input history. The coverage classifier never receives it.
    Comparisons and mismatches are recorded, not used to select reached bins.
    """

    checkpoint: str
    snapshot: Snapshot
    field: str
    mask: int
    actual: int
    matched: bool
    basis: Basis
    source: str

    def __post_init__(self):
        if (not isinstance(self.mask, int) or self.mask <= 0 or not isinstance(self.matched, bool)
                or not isinstance(self.basis, Basis) or not self.source
                or self.snapshot.actual(self.field) != self.actual):
            raise ValueError("comparison must refer to a real observed field and verdict")
        prefix, _, name = self.field.partition('.')
        widths = {"size": 2, "source": 5, "opcode": 4, "address": 30, "mask": 8,
                  "data": 64, "raw": 4}
        width = widths.get(name if prefix in ("a", "d") else prefix, 1)
        if prefix in ("icache", "dcache", "uncache", "l2") and name == "bits":
            width = 48
        if self.mask >= 1 << width:
            raise ValueError("comparison mask wider than the observed field")


@dataclass(frozen=True, slots=True)
class Completion:
    """Checker closure, separate from observations and compare verdicts."""

    checkpoint: str
    target_tick: int
    witness: str


@dataclass(frozen=True, slots=True)
class Status:
    reached: int
    compared: int
    checked: int  # all required field masks for the bounded witness
    failed: int  # comparison performed and at least one compared field mismatched
    independent: int  # all required comparisons independently sourced
    completed: int  # separate checker-supplied closure witness
    gap: str


_BY_KEY = {(p.group, p.name): p for p in POINTS}
_GROUP_FIELDS = {group.name: tuple(p.name for p in POINTS if p.group == group.name) for group in GROUPS}
_ALL_BINS = tuple((p.group, p.name, b) for p in POINTS for b in p.bins)
_FULL_DATA = (1 << 64) - 1
_NO_HIT = ""  # a present field, unequal to every named bin


def _data_mask(slot, known):
    if slot != "value":
        return _FULL_DATA
    return (0xFFFF << 48) | sum(0xFF << (8 * i) for i in range(6) if (known or 0) & (1 << i))


def _needed(spec, trace, bin_name=None, *, boundary=False, report=False):
    """Per-point field/phase routing; None in a required witness remains a gap."""
    s, p = trace.target, trace.after
    name = spec.name
    rows = []

    def fields(snapshot, names):
        rows.extend((snapshot, field, mask) for field, mask in names)

    def irq(snapshot):
        fields(snapshot, (("irq_global", 1), ("irq_local", 1)))

    def data(snapshot, slot, witness=trace, *, all_lanes=False):
        if snapshot is not None and snapshot.slot != slot:
            snapshot = None
        known = witness.known_at(snapshot)
        if slot == "value" and (known is None or all_lanes and known != 63):
            # Omitted provenance isn't equivalent to a declared zero-known mask.
            rows.append((None, "d.data", _FULL_DATA))
        fields(snapshot, (("d.data", _data_mask(slot, known)),))

    def bus(snapshot, slot, *, edge=False, witness=trace):
        fields(snapshot, (("a.ready", 1), ("d.valid", 1), ("d.opcode", 15), ("d.size", 3), ("d.source", 31)))
        data(snapshot, slot, witness)
        if edge:
            fields(snapshot, (("accept", 1), ("consume", 1)))

    def states(*slots, later=False, witness=trace, all_lanes=False):
        for slot in slots:
            snapshot = (next((r for r in witness.readbacks if r.slot == slot), None)
                        if later else witness.state(slot))
            data(snapshot, slot, witness, all_lanes=all_lanes)
            if later:
                fields(snapshot, (("a.ready", 1), ("d.valid", 1), ("accept", 1), ("consume", 1),
                                  ("d.opcode", 15), ("d.size", 3), ("d.source", 31)))

    if name in ("cause_config", "mask_capture_control"):
        for witness in (trace, trace.control):
            for slot in SLOTS:
                snap = next((r for r in witness.prior if r.slot == slot), None)
                bus(snap, slot, edge=True, witness=witness)

    ck = spec.checkpoint
    if report:
        for witness in (trace, trace.control, *trace.companions):
            for snap in (witness.target, witness.after, *witness.history, *witness.prior,
                         *witness.readbacks, *(witness.release or ()), *witness.tail):
                fields(snap, (("a.valid", 1), ("a.ready", 1), ("a.opcode", 15), ("a.size", 3),
                              ("a.source", 31), ("a.address", (1 << 30) - 1), ("a.mask", 255),
                              ("a.data", _FULL_DATA), ("d.ready", 1), ("d.valid", 1),
                              ("accept", 1), ("consume", 1), ("raw", 15), ("reset", 1),
                              ("d.data", _FULL_DATA)))
                if snap.a.valid:
                    fields(snap, (("d.opcode", 15), ("d.size", 3), ("d.source", 31)))
                for src in ("icache", "dcache", "uncache", "l2"):
                    fields(snap, ((f"{src}.valid", 1), (f"{src}.bits", (1 << 48) - 1)))
                irq(snap)
        return tuple(rows)
    if boundary:
        def boundary_bus(snap, *, write_data=True):
            fields(snap, (("a.valid", 1), ("a.ready", 1), ("a.opcode", 15),
                          ("a.size", 3), ("a.source", 31), ("a.address", (1 << 30) - 1),
                          ("a.mask", 255), ("a.data", _FULL_DATA), ("d.ready", 1),
                          ("d.valid", 1), ("d.opcode", 15), ("d.size", 3), ("d.source", 31),
                          ("accept", 1), ("consume", 1), ("raw", 15), ("reset", 1)))
            irq(snap)
            if write_data or snap is None or snap.operation == "read":
                fields(snap, (("d.data", _FULL_DATA),))

        witnesses = (trace,) if trace.control is None else (trace, trace.control)
        for witness in witnesses:
            for snap in (witness.target, witness.after, *witness.history, *(witness.release or ())):
                boundary_bus(snap, write_data=ck != "C-LINK")
            for batch in (witness.prior, witness.readbacks):
                for slot in SLOTS:
                    read = next((r for r in batch if r.slot == slot and r.delivered and r.operation == 'read'
                                 and r.a.size == 3 and r.a.mask == 0xff), None)
                    boundary_bus(read)
        return tuple(rows)
    if (spec.group, name, bin_name) in _PINNED_EMPTY_BINS:
        # AccessAck has no TL data obligation. The DECODE Put witness, in
        # contrast, checks the separate zero leaf read image as well as Ack.
        for snap in (s, p):
            fields(snap, (("a.valid", 1), ("a.ready", 1), ("a.opcode", 15),
                          ("a.size", 3), ("a.source", 31), ("a.address", (1 << 30) - 1),
                          ("a.mask", 255), ("a.data", _FULL_DATA), ("d.ready", 1),
                          ("d.valid", 1), ("d.opcode", 15), ("d.size", 3), ("d.source", 31),
                          ("accept", 1), ("consume", 1), ("raw", 15), ("reset", 1)))
            irq(snap)
            if s.operation == "read" or ck == "C-WRITE":
                data(snap, s.slot)
        states(*SLOTS, later=True, all_lanes=True)
        for read in trace.readbacks:
            irq(read)
        return tuple(rows)
    if ck == "C-LINK":
        bus(s, s.slot, edge=s.edge_input)
        if name == "delivery_history":
            old = next((h for h in reversed(trace.history) if h.delivered and h.request != s.request), None)
            bus(old, old.slot if old else s.slot, edge=True)
    elif ck == "C-WAIT":
        bus(s, s.slot, edge=True)
        if not s.delivered:
            bus(p, s.slot)
            if name == "hold_window" and bin_name.endswith("_3"):
                for edge in (s.edge - 2, s.edge - 1):
                    prior = next((h for h in trace.history if h.edge_input and h.edge == edge), None)
                    bus(prior, s.slot, edge=True)
    elif ck == "C-READ":
        bus(s, s.slot, edge=s.edge_input)
        if name == "unrelated_field":
            bus(p, s.slot)
            for snap in (s, p):
                fields(snap, (("accept", 1), ("consume", 1)))
            states(*SLOTS, later=True, all_lanes=True)
        if name == "read_repeat":
            old = next((h for h in reversed(trace.history) if h.edge_input), None)
            bus(old, s.slot, edge=True)
    elif ck == "C-WRITE":
        bus(s, s.slot, edge=True)
        if name == "value_access":
            data(p, "value", all_lanes=True)
        states(*SLOTS, later=True, all_lanes=name == "value_access")
    elif ck in ("C-CAUSE", "C-VALUE", "C-CAPTURE", "C-ENABLE"):
        if s.a.valid:
            bus(s, s.slot, edge=True)
        if ck == "C-VALUE":
            data(p, "value", all_lanes=True)
        states("cause", "value", later=True, all_lanes=ck == "C-VALUE")
        if name in ("cause_code", "cause_config"):
            states("enable", "global_mask", "local_mask", later=True)
        if name == "cause_config":
            ctl = trace.control
            bus(ctl.target, "cause", edge=True, witness=ctl)
            states("cause", "value", "enable", "global_mask", "local_mask", later=True, witness=ctl)
        if ck == "C-ENABLE":
            states("enable", "accrued", later=True)
    elif ck == "C-ACCRUED":
        if s.a.valid:
            bus(s, s.slot, edge=True)
        if s.waiting and name == "accrued_overwrite":
            data(trace.state("accrued"), "accrued")
        else:
            states("accrued", later=True)
        irq(p if p is not None and p.phase is Phase.E_PLUS else None)
    elif ck == "C-IRQ":
        irq(s)
        irq(p)
        if name == "raw_no_edge":
            for snap in (s, p):
                bus(snap, s.slot)
                fields(snap, (("accept", 1), ("consume", 1)))
            for slot in ("global_mask", "local_mask", "accrued"):
                data(trace.before(slot), slot)
            states(*SLOTS, later=True, all_lanes=True)
        else:
            states("global_mask", "local_mask", "accrued", later=True)
        if name in ("mask_change", "mask_capture_control"):
            states("cause", "value", later=True)
        if name == "mask_capture_control":
            ctl = trace.control
            irq(ctl.target)
            irq(ctl.after)
            states("cause", "value", "global_mask", "local_mask", "accrued", later=True, witness=ctl)
    elif ck in ("C-RESET-STATE", "C-RESET-VALUE", "C-RESET-RELEASE"):
        irq(s)
        irq(p)
        bus(s, s.slot, edge=s.edge_input)
        bus(p, s.slot)
        if ck == "C-RESET-RELEASE" and s.delivered:
            states(*SLOTS, later=True)
        if ck == "C-RESET-STATE":
            states(*NARROW, later=True)
        if ck == "C-RESET-VALUE" and name == "value_keep":
            states("value", later=True)
        # For value_unknown only the fixed high bits are required; the six
        # unestablished byte lanes remain explicitly outside this comparison.
    return rows


class Coverage:
    """The single downstream consumer: monitor trace + checker results -> Toffee.

    Construct once per scenario environment, then call ``sample`` only from
    the monitor/checker path. Do not additionally bind these same groups to
    Execution. The monitor delivers the complete bounded witness once; multiple
    bins of one point at one observation are legal. A comparison mismatch
    must still be propagated by the checker to pytest, never swallowed here.
    Coverage accounting is incremental per instance, distinct from RunToffee's
    functional JSON and from the product verdict.
    """

    def __init__(self, *, capture=True):
        self.groups = new_groups(capture=capture)
        self._samples = {}

    def sample(self, trace: Trace, admission: Admission, comparisons=(), completions=()):
        """Consume measured snapshots; no DUT access, expected values or stimulus labels."""
        if not isinstance(trace, Trace) or not isinstance(admission, Admission):
            raise TypeError("coverage requires a trace and reviewed leaf admission")
        if admission.target_tick != trace.target.tick or (
                trace.control is not None and admission.control_tick != trace.control.target.tick):
            raise ValueError("admission does not apply to the observed target/control")
        witnesses = (trace,) if trace.control is None else (trace, trace.control)
        matrix = admission.source == PINNED_MATRIX
        if matrix:
            witnesses += trace.companions
        elif any(witness.companions or witness.tail for witness in witnesses):
            raise ValueError("extra report witnesses require matrix admission")
        observed = {snap for witness in witnesses for snap in
                    (witness.target, witness.after, *witness.history, *witness.prior,
                     *witness.readbacks, *(witness.release or ()), *witness.tail) if snap is not None}
        checks = tuple(comparisons)
        if any(c.snapshot not in observed for c in checks):
            raise ValueError("comparison from an unrelated trace")
        closed = {c.checkpoint for c in completions if c.witness and c.target_tick == trace.target.tick}
        pending = {}
        group_hits = {}
        boundary = admission.source == PINNED_BOUNDARY
        report = admission.source == PINNED_REPORT
        catalog = (_matrix_sample(trace) if matrix else _report_sample(trace) if report
                   else _boundary_sample(trace) if boundary else _catalog_sample(trace))
        for key, bin_name in dict.fromkeys(catalog):
            spec = _BY_KEY[key]
            exact = (*key, bin_name)
            pinned = (exact in _PINNED_MATRIX_BINS if matrix else
                      exact in _PINNED_REPORT_BINS if report else
                      exact in _PINNED_BOUNDARY_BINS if boundary else
                      exact in _PINNED_EMPTY_BINS and admission.source == PINNED_EMPTY)
            if ((spec.gap or boundary or report or matrix) and not pinned) or bin_name not in spec.bins:
                raise RuntimeError(f"classifier produced an undeclared or non-admitted bin: {key}/{bin_name}")
            group, name = key
            identity = (trace.target.epoch, trace.target.edge, trace.target.tick, *key, bin_name)
            if identity in self._samples:
                raise ValueError(f"duplicate functional observation: {identity}")
            required = _needed(spec, trace, bin_name, boundary=boundary, report=report or matrix)
            masks, independent_masks = {}, {}
            failed = False
            for c in checks:
                if c.checkpoint != spec.checkpoint:
                    continue
                if any((c.snapshot, c.field) == (snap, field) and c.mask & mask
                       for snap, field, mask in required):
                    field_id = (c.snapshot, c.field)
                    masks[field_id] = masks.get(field_id, 0) | c.mask
                    if c.basis is Basis.INDEPENDENT:
                        independent_masks[field_id] = independent_masks.get(field_id, 0) | c.mask
                    failed |= not c.matched

            def covers(available):
                return bool(required) and all(snap is not None and available.get((snap, field), 0) & mask == mask
                                              for snap, field, mask in required)

            verdict = (bool(masks), covers(masks), failed, covers(independent_masks), spec.checkpoint in closed)
            if (report or matrix) and verdict != (True, True, False, True, True):
                missing = [(snap.tick if snap else None, field) for snap, field, mask in required
                           if independent_masks.get((snap, field), 0) & mask != mask]
                raise ValueError(f"pinned report {exact} lacks checked completion: {verdict}; "
                                 f"missing independent fields={missing[:12]}")
            pending[identity] = verdict
            group_hits.setdefault(group, {}).setdefault(name, []).append(bin_name)

        # Toffee reads every point at each group sample. Batch co-occurring
        # points and use an out-of-domain value for inapplicable siblings. If
        # one point reaches two bins, emit another row without re-hitting any
        # sibling. These are qualifying observation rows, not clock counts.
        for group, hits in group_hits.items():
            for i in range(max(map(len, hits.values()))):
                row = dict.fromkeys(_GROUP_FIELDS[group], _NO_HIT)
                row.update({name: values[i] for name, values in hits.items() if i < len(values)})
                self.groups[group].sample(row)
        self._samples.update(pending)
        return tuple(identity[-3:] for identity in pending)

    def sample_leaf(self, checkpoint, selector, required, comparisons, completion):
        """Record a scoped successor after its native history and ledger are checked."""
        group, point_name, bin_name = selector
        spec = _BY_KEY[group, point_name]
        if spec.checkpoint != checkpoint or bin_name not in spec.bins or spec.gap:
            raise ValueError(f"unknown leaf successor {selector}")
        if completion.checkpoint != checkpoint or not completion.witness:
            raise ValueError("leaf successor needs the checked UID settlement")
        required = tuple(required)
        evidence = {}
        for comparison in comparisons:
            if (comparison.checkpoint == checkpoint and comparison.basis is Basis.INDEPENDENT
                    and comparison.source == LEAF_ACCEPTANCE and comparison.matched):
                key = comparison.snapshot, comparison.field
                evidence[key] = evidence.get(key, 0) | comparison.mask
        if (not required or not any(snap.tick == completion.target_tick for snap, _, _ in required)
                or any(evidence.get((snap, field), 0) & mask != mask
                       for snap, field, mask in required)):
            raise ValueError(f"leaf successor {selector} lacks independent pin comparisons")
        target = next(snap for snap, _, _ in required if snap.tick == completion.target_tick)
        identity = (target.epoch, target.edge, target.tick, *selector)
        if identity in self._samples:
            raise ValueError(f"duplicate leaf successor {selector}")
        row = dict.fromkeys(_GROUP_FIELDS[group], _NO_HIT)
        row[point_name] = bin_name
        self.groups[group].sample(row)
        self._samples[identity] = (True, True, False, True, True)

    def close(self, trace, completions):
        """Attach checker closure without resampling, and only to checked successes."""
        s = trace.target
        if any(not c.witness or c.target_tick != s.tick for c in completions):
            raise ValueError("completion does not apply to the observed target")
        checkpoints = {c.checkpoint for c in completions}
        for identity, evidence in self._samples.items():
            if (identity[:3] == (s.epoch, s.edge, s.tick) and evidence[1] and not evidence[2]
                    and _BY_KEY[identity[3:5]].checkpoint in checkpoints):
                self._samples[identity] = (*evidence[:4], True)

    def status(self):
        """Keep misses, observation-only, compare, failure, oracle and closure distinct."""
        counts = {key: [0] * 6 for key in _ALL_BINS}
        for identity, evidence in self._samples.items():
            entry = counts[identity[-3:]]
            for i, flag in enumerate((True, *evidence)):
                entry[i] += flag
        result = {}
        for key, values in counts.items():
            spec = _BY_KEY[key[:2]]
            reached, compared, checked, failed, independent, completed = values
            admitted = key in _PINNED_EMPTY_BINS or (reached and key in _PINNED_BOUNDARY_BINS)
            gap = ((spec.gap if not admitted else None) or ('no observed witness' if not reached else
                               'missing required comparisons' if checked < reached else
                               'comparison mismatch' if failed else
                               'completion witness missing' if completed < checked else
                               'independent product contract missing' if independent < checked else ''))
            result[key] = Status(reached, compared, checked, failed, independent, completed, gap)
        return result
