"""Directory transactions for ordinary lookup and the reviewed cold refill."""

from dataclasses import dataclass, fields


GET = (1, 4, 0, 0)
ACQUIRE_BLOCK = (1, 6, 2, 0)
ACQUIRE_BLOCK_REQ_SOURCE_3 = (1, 6, 3, 0)
RELEASE = (4, 6, 0, 0)
RELEASE_DATA = (4, 7, 0, 0)
COLD_REFILL = (1, 5, 2, 0)
PREFETCH_SOURCE8_LOOKUP = (1, 5, 8, 0)
_PARENT_COLD_REFILLS = frozenset({(12, 8256, 2), (13, 8256, 2), (12, 8257, 3), (12, 8256, 3)})
COLD_REFILL_TAG = 8263
COLD_REFILL_SETS = frozenset(range(928, 1024))


def cold_refill_address(set_index, tag):
    return tag == COLD_REFILL_TAG and set_index in COLD_REFILL_SETS


def full_set_ordinal(set_index, tag):
    """The exact 64×9 address grid of the accepted CDP/I-cache history."""
    group, remainder = divmod(set_index - 1, 16)
    ordinal, residue = divmod(tag - 8256 - group, 64)
    if 0 <= group < 64 and remainder == residue == 0 and 0 <= ordinal <= 8:
        return ordinal
    return None


def full_set_profile(set_index, tag, encoding, *, refill):
    ordinal = full_set_ordinal(set_index, tag)
    if ordinal is None:
        return False
    if ordinal == 0:
        return encoding == ((1, 2, 16, 1) if refill else (1, 5, 16, 0))
    return encoding == ((1, 1, 1, 0) if refill else (1, 4, 1, 0))


def cold_refill_profile(set_index, tag, replacer_info):
    return (replacer_info == COLD_REFILL and cold_refill_address(set_index, tag)
            or (set_index, tag, replacer_info[2]) in _PARENT_COLD_REFILLS
            and replacer_info == (1, 5, replacer_info[2], 0)
            or full_set_profile(set_index, tag, replacer_info, refill=True))


def multislot_address(set_index, tag):
    return 0 <= set_index <= 15 and tag == 8200


def ordinary_read_profile(set_index, tag, encoding):
    """Admit the default Get and the exact supplemental producer identities."""
    if encoding == GET or full_set_profile(set_index, tag, encoding, refill=False):
        return True
    if encoding == PREFETCH_SOURCE8_LOOKUP:
        # Frozen many2, ordinary acceptance at tick 134871 for 0x81023100.
        return (set_index, tag) == (561, 8256)
    if encoding == ACQUIRE_BLOCK:
        return (set_index, tag) in {(12, 8256), (13, 8256), (12, 8257)} or cold_refill_address(set_index, tag)
    if encoding == ACQUIRE_BLOCK_REQ_SOURCE_3:
        return (set_index == 12 and tag in (8256, 8257)) or multislot_address(set_index, tag)
    if encoding == (2, 0, 0, 0):
        return (set_index, tag) == (0, 8200)
    if encoding == RELEASE:
        return ((set_index, tag) in {(12, 8256), (13, 8256), (12, 8257)}
                or cold_refill_address(set_index, tag))
    return encoding == RELEASE_DATA and (set_index, tag) == (12, 8256)


def unsigned(name, value, width):
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(f"{name} requires an unsigned {width}-bit value")


@dataclass(frozen=True)
class Metadata:
    """Typed leaf payload with a neutral sample profile.

    Use from_fields for a complete externally supplied payload.
    """

    dirty: int = 0
    state: int = 0
    clients: int = 0
    alias: int = 0
    prefetch: int = 0
    prefetch_src: int = 0
    accessed: int = 0
    tag_err: int = 0
    data_err: int = 0
    cdp_pf_depth: int = 0

    def __post_init__(self):
        for field, width in (
            ("dirty", 1), ("state", 2), ("clients", 1), ("alias", 2),
            ("prefetch", 1), ("prefetch_src", 4), ("accessed", 1),
            ("tag_err", 1), ("data_err", 1), ("cdp_pf_depth", 2),
        ):
            unsigned(field, getattr(self, field), width)

    @classmethod
    def from_fields(cls, **payload):
        """Build a complete payload without defaulting any supplied record."""
        required = {field.name for field in fields(cls)}
        missing = required - payload.keys()
        unknown = payload.keys() - required
        if missing or unknown:
            raise ValueError(
                f"Metadata fields: missing={sorted(missing)}, unknown={sorted(unknown)}"
            )
        return cls(**payload)


@dataclass(frozen=True)
class Read:
    set_index: int
    tag: int
    # Get remains the default. Other profiles are limited to the reviewed
    # producer identities with full wayMask and neutral refill/CMO sidebands.
    replacer_info: tuple[int, int, int, int] = GET

    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("tag", self.tag, 30)
        if (
            type(self.replacer_info) is not tuple
            or any(type(value) is not int for value in self.replacer_info)
            or not ordinary_read_profile(self.set_index, self.tag, self.replacer_info)
        ):
            raise ValueError("Only the default Get and reviewed ordinary producer samples are admitted")

    @property
    def identity(self):
        return self.set_index, self.tag, self.replacer_info


@dataclass(frozen=True)
class TagWrite:
    set_index: int
    way: int
    tag: int

    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("way", self.way, 3)
        unsigned("tag", self.tag, 30)


@dataclass(frozen=True)
class MetaWrite:
    set_index: int
    way: int
    meta: Metadata

    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("way", self.way, 3)
        if not isinstance(self.meta, Metadata):
            raise TypeError("MetaWrite requires Metadata")


@dataclass(frozen=True)
class ColdRefill:
    """An exact reviewed cold refill with only MSHR0 active."""

    set_index: int
    tag: int = COLD_REFILL_TAG
    mshr_id: int = 0
    req_source: int = 2

    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("tag", self.tag, 30)
        unsigned("mshr_id", self.mshr_id, 8)
        unsigned("req_source", self.req_source, 5)
        if self.mshr_id != 0 or not cold_refill_profile(self.set_index, self.tag, self.replacer_info):
            raise ValueError("Cold refill requires the reviewed reverse address and MSHR0 or a bound parent identity")

    @property
    def parent(self):
        return (self.set_index, self.tag, self.req_source) in _PARENT_COLD_REFILLS

    @property
    def replacer_info(self):
        return (1, 5, self.req_source, 0)

    @property
    def identity(self):
        return self.set_index, self.tag, self.replacer_info


@dataclass(frozen=True)
class FullSetRefill(ColdRefill):
    """One refill from the source-bound nine-install group."""
    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("tag", self.tag, 30)
        unsigned("req_source", self.req_source, 5)
        if (type(self.mshr_id) is not int or self.mshr_id != 0
                or not full_set_profile(self.set_index, self.tag, self.replacer_info, refill=True)):
            raise ValueError("Full-set refill requires an accepted CDP/I-cache address and MSHR0")

    @property
    def ordinal(self):
        return full_set_ordinal(self.set_index, self.tag)

    @property
    def parent(self):
        return True

    @property
    def replacer_info(self):
        return (1, 2, self.req_source, 1) if self.ordinal == 0 else (1, 1, self.req_source, 0)


@dataclass(frozen=True)
class MultislotRefill(ColdRefill):
    """A cold A refill from the reviewed capacity history."""

    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("tag", self.tag, 30)
        unsigned("mshr_id", self.mshr_id, 8)
        unsigned("req_source", self.req_source, 5)
        if (not multislot_address(self.set_index, self.tag) or self.req_source != 3
                or self.mshr_id != max(0, self.set_index - 1)):
            raise ValueError("Refill does not belong to the reviewed capacity history")

    @property
    def parent(self):
        return True


@dataclass(frozen=True)
class Mshr0Status:
    """Complete logical payload from one valid producer snapshot."""

    channel: int
    set_index: int
    way: int
    tag: int
    req_source: int
    req_timer: int
    will_free: int
    alias_task: int
    need_release: int
    block: int
    meta_tag: int
    hit: int
    is_acq_or_prefetch: int
    is_prefetch: int
    param: int
    merge_a: int
    w_grantfirst: int
    w_grantlast: int
    w_grant: int
    s_release: int
    s_refill: int
    s_cmoresp: int
    s_cmometaw: int
    w_releaseack: int
    w_repl_resp: int
    w_rprobeacklast: int
    replace_data: int
    release_to_clean: int
    meta: Metadata

    def __post_init__(self):
        if not isinstance(self.meta, Metadata):
            raise TypeError("MSHR status requires complete metadata")
        for field, width in (
            ("channel", 3),
            ("set_index", 10),
            ("way", 3),
            ("tag", 30),
            ("req_source", 5),
            ("req_timer", 16),
            ("meta_tag", 30),
            ("param", 3),
        ):
            unsigned(field, getattr(self, field), width)
        for field in (
            "will_free",
            "alias_task",
            "need_release",
            "block",
            "hit",
            "is_acq_or_prefetch",
            "is_prefetch",
            "merge_a",
            "w_grantfirst",
            "w_grantlast",
            "w_grant",
            "s_release",
            "s_refill",
            "s_cmoresp",
            "s_cmometaw",
            "w_releaseack",
            "w_repl_resp",
            "w_rprobeacklast",
            "replace_data",
            "release_to_clean",
        ):
            unsigned(field, getattr(self, field), 1)


@dataclass(frozen=True)
class ColdRefillInstall:
    """A reviewed MainPipe pair of tag and metadata writes."""

    refill: ColdRefill
    meta: Metadata
    mshr0: tuple[Mshr0Status, Mshr0Status, Mshr0Status]
    way: int = 0

    def __post_init__(self):
        if not isinstance(self.refill, ColdRefill) or not isinstance(self.meta, Metadata):
            raise TypeError("Cold install requires its typed refill and complete metadata")
        unsigned("way", self.way, 3)
        if not self.refill.parent and self.way != 0:
            raise ValueError("Reverse-stream cold installs use the reviewed way 0")
        if not self.meta.state or self.meta.tag_err or self.meta.data_err:
            raise ValueError("Cold install requires valid, clean metadata")
        if type(self.mshr0) is not tuple or len(self.mshr0) != 3:
            raise ValueError("Cold install requires MSHR0 at accept and the two following edges")
        for frame in self.mshr0:
            if (
                not isinstance(frame, Mshr0Status)
                or (frame.set_index, frame.tag) != (self.refill.set_index, self.refill.tag)
                or frame.block or frame.hit
            ):
                raise ValueError("Cold install requires same-target, nonblocking miss MSHR0 snapshots")

    @property
    def writes(self):
        return (
            TagWrite(self.refill.set_index, self.way, self.refill.tag),
            MetaWrite(self.refill.set_index, self.way, self.meta),
        )


@dataclass(frozen=True)
class MultislotInstall:
    """Paired MainPipe input for the independently qualified recipient way."""

    refill: MultislotRefill
    meta: Metadata
    way: int

    @property
    def writes(self):
        return (
            TagWrite(self.refill.set_index, self.way, self.refill.tag),
            MetaWrite(self.refill.set_index, self.way, self.meta),
        )


@dataclass(frozen=True)
class MultislotHistory:
    count: int
    frames: dict
    reads: dict
    installs: dict
    invalidate_at: int


def write_intents(write):
    if isinstance(write, (ColdRefillInstall, MultislotInstall)):
        return write.writes
    return () if write is None else (write,)


@dataclass(frozen=True)
class ParentColdWindow:
    """One source-bound cold refill and the parent frames before and after it."""

    install: ColdRefillInstall
    before_refill: tuple[Mshr0Status | None, ...]
    tail: Mshr0Status
    release_meta: Metadata
    neighbor: TagWrite | None
    neighbor_meta: Metadata | None

    def __post_init__(self):
        refill = self.install.refill
        if (not refill.parent or isinstance(refill, FullSetRefill)
                or len(self.before_refill) != 14 or any(self.before_refill[:2])):
            raise ValueError("Expected a reviewed parent miss-to-refill window")
        for frame in (*self.before_refill[2:], *self.install.mshr0, self.tail):
            if (not isinstance(frame, Mshr0Status)
                    or (frame.set_index, frame.tag, frame.req_source) !=
                    (refill.set_index, refill.tag, refill.req_source)
                    or frame.block or frame.hit):
                raise ValueError("Expected one nonblocking parent MSHR0 for the cold target")
        if bool(self.neighbor) != bool(self.neighbor_meta):
            raise ValueError("Neighbor prestate requires both tag and metadata")


@dataclass(frozen=True)
class FullSetWindow:
    """Actual producer snapshots from ordinary acceptance to MSHR0 withdrawal."""
    install: ColdRefillInstall
    ordinary: Read
    before_refill: tuple[Mshr0Status | None, ...]
    tail: tuple[Mshr0Status, ...]

    def __post_init__(self):
        refill = self.install.refill
        if (not isinstance(refill, FullSetRefill)
                or self.ordinary.identity[:2] != refill.identity[:2]
                or not full_set_profile(*self.ordinary.identity, refill=False)):
            raise ValueError("Full-set window requires the exact ordinary and refill identities")
        if len(self.before_refill) != 14 or any(self.before_refill[:2]) or not self.tail:
            raise ValueError("Full-set window has incomplete producer framing")
        for frame in (*self.before_refill[2:], *self.install.mshr0, *self.tail):
            if (not isinstance(frame, Mshr0Status)
                    or (frame.set_index, frame.tag, frame.req_source) !=
                    (refill.set_index, refill.tag, refill.req_source)):
                raise ValueError("Full-set window requires one same-target valid MSHR0")
