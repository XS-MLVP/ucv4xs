"""Independent input-history expectations for CoupledL2 tests.

The functions and state machines in this module consume only staged specification
facts, legal request history, and deterministic peer inputs.  They never read a
live DUT value to construct an expectation.  Every source remains ``inferred``
or ``open`` because this derive-mode task has no independent protocol document.
"""

from dataclasses import dataclass

from .transactions import IdleCycle, ReadyMarkers


@dataclass(frozen=True)
class OracleScope:
    """Declared applicability and unresolved boundaries for one model family."""

    oracle_id: str
    basis: str
    configuration: str
    identity: str
    units: str
    state: str
    unproven: str


ORACLE_SCOPES = (
    OracleScope(
        "OR-IDLE",
        "inferred: design/verification sampling contract",
        "default four-slice CoupledL2; stopped producers; no reset-state inference",
        "13 input-side public channels: L1 lane A/C/E plus MMIO A",
        "one scheduled rising edge; payload values are not inspected when valid=0",
        "stateless between edges; optional post-rise marker belongs to the stimulus",
        "unreset internal state and protocol legality outside the supplied idle plan",
    ),
    OracleScope(
        "OR-DATA",
        "inferred: 64-byte line, two 32-byte beats, byte-enable contract",
        "cache-line storage under explicit write/refill input history",
        "byte index 0..63 and beat index 0..1; never a physical way or directory slot",
        "byte-granular enable; little-endian 256-bit beat words",
        "initialized-byte map plus known bytes; history only, no replacement state",
        "ECC/poison, invalid byte-enable encodings, directory metadata and victim policy",
    ),
    OracleScope(
        "OR-HINT",
        "inferred: fixed low-number priority and per-group one-cycle fire spacing",
        "two independent hint groups (Slice0/2 and Slice1/3) after caller filtering",
        "group, slice lane, sourceId[7:0], and isKeyword",
        "one rising edge per decision; one-cycle block after a fired hint",
        "one prior-fire block bit per group; no queued hint state",
        "hasData/isDcache filtering, L1 consumer contract and independent priority spec",
    ),
    OracleScope(
        "OR-CREDIT",
        "inferred/open: credit cannot underflow; zero credit gates transmission",
        "one CHI transmit channel with explicitly supplied initial credits",
        "channel and monotonic credit-return event; no source-identity inference",
        "one credit per flit; one returned credit per grant",
        "nonnegative available-credit count; no overflow or fairness policy",
        "initial credit values, simultaneous grant/use order, overflow and arbiter policy",
    ),
    OracleScope(
        "OR-IDENTITY",
        "inferred: accepted identities require every declared response beat exactly once",
        "L1 or MMIO response path keyed by caller-supplied public request identity",
        "port/source/address tuple plus ordered beat index within that identity",
        "one completion event per beat; no ordering between distinct identities",
        "per-identity next beat and total beat count",
        "cross-identity ordering, gating cause and protocol opcode semantics",
    ),
    OracleScope(
        "OR-MMIO",
        "inferred: deterministic peer memory plus little-endian word extraction",
        "controlled MMIO peer memory used only as test stimulus/expectation",
        "byte address; source identity is checked separately by transaction code",
        "1..32 bytes; low-address byte occupies least-significant byte",
        "stateless deterministic byte pattern; writes are outside this helper",
        "address map, opcode/denied/corrupt propagation and peer write behavior",
    ),
    OracleScope(
        "OR-RECENT",
        "inferred characterization: staged recent-request index/tag behavior",
        "single-port BOP recent-request table in the controlled training history",
        "64-byte line number; derived 8-bit index and 12-bit tag",
        "one last tag per index",
        "256 index slots; insert replaces only the addressed index",
        "independent table contract, eviction/replacement rationale and port concurrency",
    ),
)


# The design spec's public interface table for public-292ba8ef6 / DefaultConfig
# defines A/C/E on each of four L1 ports plus one dedicated MMIO A input. Each entry is
# (public channel identity, has_ready), in name order for the scoreboard.
_TL_INPUT_CHANNELS = (
    *((f"l1.{lane}.{channel}", has_ready)
      for lane in range(4)
      for channel, has_ready in (("a", True), ("c", True), ("e", False))),
    ("mmio.a", True),
)


@dataclass(frozen=True)
class IdleExpectation:
    cycle: int
    reset: int
    ready: ReadyMarkers
    input_events: tuple[str, ...]
    after_rise: ReadyMarkers | None
    input_offers: tuple[str, ...]
    input_channels: tuple[tuple[str, bool], ...]


class CoupledL2IdleModel:
    """One independent input-side expectation per scheduled functional rise.

    C-SAMPLE / SC-SAMPLE-IDLE supplies reset and the L1.0 B / L1.3 D
    consumer markers before the rise, plus a separate optional high-phase
    sample. Its stopped producers begin with an empty input ledger and create
    no offers or events. The model carries no DUT state between edges.
    """

    @staticmethod
    def expect(cycle: int, stimulus: IdleCycle) -> IdleExpectation:
        return IdleExpectation(
            cycle=cycle,
            reset=stimulus.reset,
            ready=stimulus.ready,
            input_events=(),
            after_rise=stimulus.after_rise,
            input_offers=(),
            input_channels=_TL_INPUT_CHANNELS,
        )


HINT_GROUPS = {0: (0, 2), 1: (1, 3)}
CACHE_LINE_BYTES = 64
CACHE_BEAT_BYTES = 32
CACHE_BEAT_BITS = 8 * CACHE_BEAT_BYTES
CACHE_BEAT_MASK = (1 << CACHE_BEAT_BITS) - 1
CACHE_BEAT_BE_MASK = (1 << CACHE_BEAT_BYTES) - 1
CHI_FLITPEND_AFTER_RESET = 1


@dataclass(frozen=True)
class HintCandidate:
    """One caller-certified hint offer; filtering policy is outside this model."""

    lane: int
    source_id: int
    is_keyword: int

    def __post_init__(self):
        if self.lane not in (0, 1, 2, 3):
            raise ValueError(f"hint lane must be in 0..3, got {self.lane}")
        if isinstance(self.source_id, bool) or not 0 <= self.source_id <= 0xFF:
            raise ValueError(f"hint source_id must be an 8-bit integer, got {self.source_id}")
        if self.is_keyword not in (0, 1) or isinstance(self.is_keyword, bool):
            raise ValueError(f"hint is_keyword must be 0 or 1, got {self.is_keyword}")


@dataclass(frozen=True)
class HintDecision:
    group: int
    lane: int
    source_id: int
    is_keyword: int


class HintArbiterModel:
    """Fixed-low-priority and per-group spacing model for eligible hints.

    The caller supplies only offers that satisfy the separately checked stimulus
    preconditions.  A fired decision blocks that same group on the next edge; the
    two groups remain independent.
    """

    def __init__(self):
        self._blocked = {0: False, 1: False}

    def reset(self, group=None):
        groups = (0, 1) if group is None else (self._validate_group(group),)
        for selected in groups:
            self._blocked[selected] = False

    @staticmethod
    def _validate_group(group):
        if group not in HINT_GROUPS:
            raise ValueError(f"hint group must be 0 or 1, got {group}")
        return group

    def step(self, group, candidates, *, reset=False):
        group = self._validate_group(group)
        if reset:
            self._blocked[group] = False
            return None

        offers = tuple(candidates)
        by_lane = {}
        allowed = HINT_GROUPS[group]
        for offer in offers:
            if not isinstance(offer, HintCandidate):
                raise TypeError("hint candidates must be HintCandidate instances")
            if offer.lane not in allowed:
                raise ValueError(
                    f"lane {offer.lane} does not belong to hint group {group} {allowed}"
                )
            if offer.lane in by_lane:
                raise ValueError(f"duplicate hint candidate for lane {offer.lane}")
            by_lane[offer.lane] = offer

        if self._blocked[group]:
            self._blocked[group] = False
            return None
        if not by_lane:
            return None

        winner = by_lane[min(by_lane)]
        self._blocked[group] = True
        return HintDecision(
            group=group,
            lane=winner.lane,
            source_id=winner.source_id,
            is_keyword=winner.is_keyword,
        )

    def is_blocked(self, group):
        return self._blocked[self._validate_group(group)]


class CacheLineModel:
    """History-derived 64-byte line assembled from two 32-byte enabled beats.

    The model starts either from known bytes or from an unknown cold line.  A
    read refuses unknown bytes instead of silently treating them as zero.  Byte
    enables map bit ``i`` to byte ``i`` of the addressed 32-byte beat.
    """

    def __init__(self, initial=None):
        if initial is None:
            self._bytes = bytearray(CACHE_LINE_BYTES)
            self._known = [False] * CACHE_LINE_BYTES
            return
        if not isinstance(initial, (bytes, bytearray)) or len(initial) != CACHE_LINE_BYTES:
            raise ValueError(f"initial cache line must contain {CACHE_LINE_BYTES} bytes")
        self._bytes = bytearray(initial)
        self._known = [True] * CACHE_LINE_BYTES

    @property
    def known_mask(self):
        mask = 0
        for index, known in enumerate(self._known):
            if known:
                mask |= 1 << index
        return mask

    @staticmethod
    def _check_word(name, value, maximum):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        if not 0 <= value <= maximum:
            raise ValueError(f"{name} must be in 0..0x{maximum:x}, got 0x{value:x}")
        return value

    def apply_beat(self, beat_index, data, byte_enable=CACHE_BEAT_BE_MASK):
        if isinstance(beat_index, bool) or beat_index not in (0, 1):
            raise ValueError(f"beat_index must be 0 or 1, got {beat_index}")
        data = self._check_word("data", data, CACHE_BEAT_MASK)
        byte_enable = self._check_word("byte_enable", byte_enable, CACHE_BEAT_BE_MASK)
        payload = data.to_bytes(CACHE_BEAT_BYTES, "little")
        base = beat_index * CACHE_BEAT_BYTES
        for offset in range(CACHE_BEAT_BYTES):
            if (byte_enable >> offset) & 1:
                self._bytes[base + offset] = payload[offset]
                self._known[base + offset] = True

    def apply_refill_beat(self, beat_index, data):
        """Apply a complete 256-bit refill beat; partial refill policy remains open."""

        self.apply_beat(beat_index, data, CACHE_BEAT_BE_MASK)

    def read_beat(self, beat_index, *, require_known=True):
        if isinstance(beat_index, bool) or beat_index not in (0, 1):
            raise ValueError(f"beat_index must be 0 or 1, got {beat_index}")
        base = beat_index * CACHE_BEAT_BYTES
        missing = tuple(
            index for index in range(base, base + CACHE_BEAT_BYTES)
            if require_known and not self._known[index]
        )
        if missing:
            raise AssertionError(f"cache line bytes are unknown: {missing}")
        return int.from_bytes(self._bytes[base:base + CACHE_BEAT_BYTES], "little")

    def read_line(self, *, require_known=True):
        missing = tuple(index for index, known in enumerate(self._known)
                        if require_known and not known)
        if missing:
            raise AssertionError(f"cache line bytes are unknown: {missing}")
        return bytes(self._bytes)


class ResponseLedgerModel:
    """Conserve response beats for each caller-supplied public request identity.

    Distinct identities may complete in any order.  Within one identity the
    declared beat sequence is exact, so missing, duplicate and reordered beats
    fail without imposing a cross-identity ordering contract.
    """

    def __init__(self):
        self._pending = {}

    def accept(self, identity, beat_count):
        if isinstance(beat_count, bool) or not isinstance(beat_count, int) or beat_count <= 0:
            raise ValueError("beat_count must be a positive integer")
        if identity in self._pending:
            raise AssertionError(f"duplicate outstanding identity {identity!r}")
        self._pending[identity] = (0, beat_count)

    def complete(self, identity, beat_index):
        if isinstance(beat_index, bool) or not isinstance(beat_index, int):
            raise TypeError("beat_index must be an integer")
        if identity not in self._pending:
            raise AssertionError(f"response for unknown or completed identity {identity!r}")
        expected, total = self._pending[identity]
        if beat_index != expected:
            raise AssertionError(
                f"identity {identity!r} beat observed={beat_index}, expected={expected}"
            )
        if expected + 1 == total:
            del self._pending[identity]
        else:
            self._pending[identity] = (expected + 1, total)

    def pending(self):
        return tuple(
            (identity, next_beat, total)
            for identity, (next_beat, total) in self._pending.items()
        )

    def finish(self):
        if self._pending:
            raise AssertionError(f"outstanding response identities: {self.pending()}")


class CreditGateModel:
    """Credit conservation and zero-credit gating for one CHI transmit channel."""

    def __init__(self, initial_credits):
        if (
            isinstance(initial_credits, bool)
            or not isinstance(initial_credits, int)
            or initial_credits < 0
        ):
            raise ValueError("initial_credits must be a nonnegative integer")
        self.available = initial_credits

    def return_credit(self, count=1):
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("credit return count must be a nonnegative integer")
        self.available += count

    def attempt(self, requested):
        if not requested:
            return False
        if self.available == 0:
            return False
        self.available -= 1
        return True

    def fire(self):
        if self.available == 0:
            raise AssertionError("credit underflow: attempted to fire with zero credits")
        self.available -= 1


# Fixed HN memory contents from the ordinary-read template in the accepted
# operator evidence. State changes and subsequent fills never change the bytes.
CONTROLLED_HN_LINE = (
    0x01030204060708091B1D21282A30FF0011553300050A0AB1CEFFE018BADC0102,
    0xFDFE7F803030C3D6E7F8AFC0A7FF11234657E9E70549F7FDBADE8B4424009008,
)


@dataclass(frozen=True)
class SnoopExpectation:
    """E.b non-forwarding snoop selected by the frozen OpenLLC policy."""

    opcode: int
    ret_to_src: int
    txn_id: int
    state: int
    returns_data: bool = False


def clean_snoop_history(index):
    """UC first snoops and the two follow-up SC snoops in the controlled history."""
    clean_invalid, clean_shared, make_invalid, unique, not_shared_dirty = 9, 8, 10, 7, 4
    invalid, shared_clean, unique_clean = 0, 1, 2
    # Each first snoop starts after a clean exclusive fill and has no data.
    initial = (
        (clean_invalid, 0, invalid),
        (clean_shared, 0, unique_clean),
        (make_invalid, 0, invalid),
        (unique, 1, invalid),
        (not_shared_dirty, 1, shared_clean),
        (unique, 0, invalid),
        (not_shared_dirty, 0, shared_clean),
        (clean_invalid, 0, invalid),
    )
    opcode, ret_to_src, state = initial[index]
    first = SnoopExpectation(opcode, ret_to_src, 0x610 + index, state)
    if index == 4:
        return first, SnoopExpectation(unique, 1, 0x624, invalid, True)
    if index == 6:
        return first, SnoopExpectation(not_shared_dirty, 1, 0x626, shared_clean, True)
    return (first,)


@dataclass(frozen=True)
class GetExpectation:
    """Controlled ICache Get through the frozen fabric with peer-owned bytes."""

    pa: int
    data: tuple[int, int]
    source: int = 144

    @property
    def lane(self):
        return (self.pa >> 6) & 3


@dataclass(frozen=True)
class CacheLineExpectation:
    """DCache request address and deterministic independent peer contents."""

    pa: int
    va: int
    cold: bool

    @property
    def lane(self):
        return (self.pa >> 6) & 3

    @property
    def source(self):
        # Frozen TL source mapping on the two DCache fabric ingress ports.
        return 0 if self.pa & 0x40 else 64

    @property
    def release_source(self):
        return self.source + 17

    @property
    def data(self):
        from hashlib import sha256

        return tuple(
            int.from_bytes(sha256((self.pa + offset).to_bytes(8, "little")).digest(), "little")
            for offset in (0, 32)
        )


def hot_cache_lines():
    """Two traversals of 192 lines from the frozen data-ways review."""
    sets = (0, 1023, 341, 682, 511, 512)
    for number in range(384):
        index = number % 192
        offset = (index // 4 % 8) * 0x40000 + sets[index // 32] * 256 + index % 4 * 64
        yield CacheLineExpectation(0x81000000 + offset, 0x200000000 + offset, number < 192)


def reverse_cache_lines():
    """Frozen reverse history of 384 distinct cold DCache lines."""
    for index in range(384):
        pa = 0x811FFFC0 - index * 64
        yield CacheLineExpectation(pa, 0x8000000000 + pa - 0x80000000, True)


class RecentRequestModel:
    """Inferred characterization of the single-port BOP recent-request table.

    The index/tag mapping follows the staged RTL-derived contract recorded in
    ``ORACLE_SCOPES``.  It is useful for checking controlled replay histories,
    but it is not claimed as an independently confirmed cache-table algorithm.
    """

    def __init__(self):
        self.tags = {}

    @staticmethod
    def address_key(address):
        line = address // 64
        index = (line ^ (line >> 8)) & 0xFF
        tag = (line >> 8) & 0xFFF
        return index, tag

    def contains(self, address):
        index, tag = self.address_key(address)
        return self.tags.get(index) == tag

    def insert(self, address):
        index, tag = self.address_key(address)
        self.tags[index] = tag


def copyback_cache_lines():
    """One cold acquire and writeback for each of 64 consecutive lines."""
    for index in range(64):
        pa = 0x80200000 + index * 64
        yield CacheLineExpectation(pa, pa, True)



# Controlled stride history and page mapping fixed by burst3's producer.
BURST_BASE = 0x81000000
BURST_VA_DELTA = 0x7F80000000
BURST_TRAINING = 2220
VBOP_BURST_CAPACITY = 16
VBOP_BURST_OFFSET = 32


@dataclass(frozen=True)
class ZeroFilledCacheLine(CacheLineExpectation):
    @property
    def data(self):
        return (0, 0)


def burst_training_lines():
    """The coherent peer supplies two zero beats for each cold training line."""
    for index in range(BURST_TRAINING):
        pa = BURST_BASE + 64 * index
        yield ZeroFilledCacheLine(pa, pa + BURST_VA_DELTA, True)


def vbop_burst_offers():
    """Twenty consecutive candidates use the committed positive 32-line offset."""
    for index in range(BURST_TRAINING - 20, BURST_TRAINING):
        parent = BURST_BASE + 64 * index
        pa = parent + VBOP_BURST_OFFSET * 64
        va = pa + BURST_VA_DELTA
        yield va, pa, parent >> 12 == pa >> 12, 0 if parent & 0x40 else 64


def delayed_prefetch_training():
    """The controlled producer's three disjoint groups of forward stride lines."""
    for base, count in ((0x81000000, 2216), (0x810B6000, 32), (0x810F7000, 4)):
        for index in range(count):
            pa = base + 64 * index
            yield ZeroFilledCacheLine(pa, pa + BURST_VA_DELTA, True)


def delayed_prefetch_targets():
    """Targets at the configured +32-line offset, in peer tail-schedule order."""
    return tuple(
        base + 64 * index
        for base, count in ((0x81022E00, 16), (0x810B6800, 32), (0x810F7800, 4))
        for index in range(count)
    )



@dataclass(frozen=True)
class CdpEvictionGroup:
    pointer_pa: int
    pointer_va: int
    pointer: int
    target: int
    conflicts: tuple[int, ...]
    prefetch: tuple[int, ...]
    translations: tuple[tuple[int, int], ...]
    used_hits: int = 0

    @property
    def index(self):
        return (self.target >> 18) & 63

    @property
    def slot(self):
        return (self.target >> 12) & 63


def cdp_eviction_groups(case):
    """Independent address history under the two controlled page maps."""
    if case in ("all64", "lane64", "gap2", "gap5"):
        groups = []
        stride = 0x1000 if case == "lane64" else 0x41000
        count = 2 if case in ("gap2", "gap5") else 64
        for index in range(count):
            page_offset = index * 4096
            target = 0x81000100 + index * stride
            pointer = 0x8000040100 + page_offset
            groups.append(CdpEvictionGroup(
                0x84000200 + page_offset, 0x8000100200 + page_offset,
                pointer, target, tuple(target + (n << 24) for n in range(1, 9)),
                (target, target + 64, target + 128), ((pointer, target),),
                used_hits=4 if case == "lane64" else 0,
            ))
        return tuple(groups)
    assert case == "control", ("unknown CDP eviction history", case)
    target = 0x80009000
    pointer = 0x8000008FC0
    return (CdpEvictionGroup(
        0x80020000, 0x8000020000, pointer, target,
        tuple(target + (n << 18) for n in range(1, 8)),
        (target - 64, target, target + 64),
        ((pointer, target - 64), (pointer + 64, target)),
    ),)



@dataclass(frozen=True)
class TrunkProbeLine:
    """Cold line, then optional L1-owned write before a nonforwarding snoop."""

    pa: int
    write_byte: int
    txn_id: int
    source: int = 64

    @property
    def reread(self):
        return GetExpectation(self.pa, (self.write_byte, 0))

    @property
    def snp(self):
        return SnoopExpectation(7, 1, self.txn_id, 4 if self.write_byte else 0, bool(self.write_byte))


def trunk_probe_lines():
    return tuple(TrunkProbeLine(0x80200100 + 256 * index, 0x31 + index if index % 2 == 0 else 0,
                                0x630 + index) for index in range(4))


def grant_flight_lines():
    """Warm source 15, then the sixteen distinct controlled NtoT requests."""
    return tuple(
        GetExpectation(0x80200100 + index * 0x100,
                       (0x2100 + index, 0x3900 + index), 64 + index)
        for index in (15, *range(16))
    )


MSHR_CAPACITY_BASE = 0x80200000
MSHR_CAPACITY_SNOOP = 0x633


@dataclass(frozen=True)
class MshrCapacityRequest:
    slot: int
    set_index: int
    accepted: int
    first_data: int

    @property
    def pa(self) -> int:
        return MSHR_CAPACITY_BASE + 256 * self.set_index

    @property
    def source(self) -> int:
        return 64 + self.slot

    @property
    def tag(self) -> int:
        return self.pa >> 18


def mshr_capacity_requests(count: int) -> tuple[MshrCapacityRequest, ...]:
    """Cold trunk setup then the fixed, distinct-set L1/peer schedule."""

    assert count in (14, 15)
    return (
        MshrCapacityRequest(0, 0, 1063, 1074),
        *(MshrCapacityRequest(slot, slot + 1, 1113 + 3 * slot, 1232 + 8 * slot)
          for slot in range(count)),
    )


def replacement_released_lines() -> tuple[GetExpectation, ...]:
    """Nine distinct tags in set 0, with a different written byte in each line."""

    return tuple(
        GetExpectation(0x80200000 + index * 0x40000, (index + 1, 0), 64)
        for index in range(9)
    )


def mmio_memory_word(address, width):
    """Return 1..32 deterministic peer-memory bytes as a little-endian word.

    This is a stimulus/oracle value for the controlled peer, not a claim about
    DUT MMIO address decoding or denied/corrupt behavior.
    """

    if isinstance(address, bool) or not isinstance(address, int) or address < 0:
        raise ValueError(f"address must be a nonnegative integer, got {address!r}")
    if (
        isinstance(width, bool)
        or not isinstance(width, int)
        or not 1 <= width <= CACHE_BEAT_BYTES
    ):
        raise ValueError(f"width must be in 1..{CACHE_BEAT_BYTES}, got {width!r}")
    return int.from_bytes(
        bytes((19 * offset + 37) & 255 for offset in range(address, address + width)),
        "little",
    )
