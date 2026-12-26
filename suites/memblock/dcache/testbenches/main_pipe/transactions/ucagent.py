"""Transaction descriptions for MainPipe public-port operations.

Constructors validate field widths and the documented local_evict candidate
domain so illegal encodings fail at the transaction boundary rather than
being silently masked into the DUT.
"""

from dataclasses import dataclass, field


def _check_bits(name: str, value: int, width: int):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit in {width} bits")


@dataclass(frozen=True)
class WayState:
    tag: int = 0
    coh: int = 0
    line: int = 0
    error_tl_denied: int = 0
    error_tl_corrupt: int = 0
    prefetch: int = 0
    access: int = 0
    latency: int = 0
    tag_raw: int | None = None

    def __post_init__(self):
        _check_bits("tag", self.tag, 36)
        _check_bits("coh", self.coh, 2)
        _check_bits("line", self.line, 512)
        _check_bits("prefetch", self.prefetch, 3)
        _check_bits("latency", self.latency, 16)
        if self.tag_raw is not None:
            _check_bits("tag_raw", self.tag_raw, 43)


@dataclass(frozen=True)
class StoreRequest:
    vaddr: int
    addr: int
    data: int
    mask: int
    id: int

    def __post_init__(self):
        _check_bits("vaddr", self.vaddr, 50)
        _check_bits("addr", self.addr, 48)
        _check_bits("data", self.data, 512)
        _check_bits("mask", self.mask, 64)
        _check_bits("id", self.id, 6)
        if self.mask == 0:
            raise ValueError("store mask must cover at least one byte")


@dataclass(frozen=True)
class AtomicRequest:
    cmd: int
    vaddr: int
    addr: int
    word_idx: int
    amo_data: int = 0
    amo_mask: int = 0
    amo_cmp: int = 0

    def __post_init__(self):
        _check_bits("cmd", self.cmd, 5)
        _check_bits("vaddr", self.vaddr, 50)
        _check_bits("addr", self.addr, 48)
        _check_bits("word_idx", self.word_idx, 3)
        _check_bits("amo_data", self.amo_data, 128)
        _check_bits("amo_mask", self.amo_mask, 16)
        _check_bits("amo_cmp", self.amo_cmp, 128)


@dataclass(frozen=True)
class ProbeRequest:
    vaddr: int
    addr: int
    id: int = 0
    probe: int = 1
    miss: int = 0
    miss_id: int = 0
    occupy_way: int = 0
    miss_fail_cause_evict_btot: int = 0
    local_evict: int = 0
    local_evict_tag: int = 0
    local_evict_clean_only: int = 0
    local_evict_way_en: int = 0
    probe_param: int = 0
    probe_need_data: int = 0
    source: int = 0
    cmd: int = 0
    store_data: int = 0
    store_mask: int = 0
    word_idx: int = 0
    amo_data: int = 0
    amo_mask: int = 0
    amo_cmp: int = 0
    replace: int = 0
    pf_source: int = 0
    access: int = 0

    def __post_init__(self):
        _check_bits("vaddr", self.vaddr, 50)
        _check_bits("addr", self.addr, 48)
        _check_bits("id", self.id, 6)
        _check_bits("miss_id", self.miss_id, 4)
        _check_bits("occupy_way", self.occupy_way, 4)
        _check_bits("local_evict_way_en", self.local_evict_way_en, 4)
        _check_bits("probe_param", self.probe_param, 2)
        _check_bits("source", self.source, 4)
        _check_bits("cmd", self.cmd, 5)
        _check_bits("store_data", self.store_data, 512)
        _check_bits("store_mask", self.store_mask, 64)
        _check_bits("word_idx", self.word_idx, 3)
        _check_bits("amo_data", self.amo_data, 128)
        _check_bits("amo_mask", self.amo_mask, 16)
        _check_bits("amo_cmp", self.amo_cmp, 128)
        _check_bits("pf_source", self.pf_source, 3)
        if self.local_evict:
            if self.local_evict_way_en not in (1, 2, 4, 8):
                raise ValueError("local_evict requires a one-hot way_en")
            if (self.addr & 0x3F) or (self.vaddr & 0x3F):
                raise ValueError("local_evict addr/vaddr must be 64B aligned")
            if self.cmd != 0x10 or self.probe_param != 2 or self.probe_need_data != 1:
                raise ValueError("local_evict candidate domain requires cmd=0x10, probe_param=2, need_data=1")
            if self.id & ~0x7:
                raise ValueError("local_evict producer id uses only low 3 bits")


@dataclass(frozen=True)
class RefillRequest:
    vaddr: int
    addr: int
    miss_id: int = 0
    occupy_way: int = 0
    miss_fail_cause_evict_btot: int = 0
    source: int = 0
    cmd: int = 0
    word_idx: int = 0
    amo_data: int = 0
    amo_mask: int = 0
    amo_cmp: int = 0
    pf_source: int = 0
    access: int = 0
    id: int = 0

    def __post_init__(self):
        _check_bits("vaddr", self.vaddr, 50)
        _check_bits("addr", self.addr, 48)
        _check_bits("miss_id", self.miss_id, 4)
        _check_bits("occupy_way", self.occupy_way, 4)
        _check_bits("source", self.source, 4)
        _check_bits("cmd", self.cmd, 5)
        _check_bits("word_idx", self.word_idx, 3)
        _check_bits("amo_data", self.amo_data, 128)
        _check_bits("amo_mask", self.amo_mask, 16)
        _check_bits("amo_cmp", self.amo_cmp, 128)
        _check_bits("pf_source", self.pf_source, 3)
        _check_bits("id", self.id, 6)


@dataclass(frozen=True)
class RefillInfo:
    store_data: int = 0
    store_mask: int = 0
    miss_param: int = 0
    error_tl_denied: int = 0
    error_tl_corrupt: int = 0
    refill_latency: int = 0

    def __post_init__(self):
        _check_bits("store_data", self.store_data, 512)
        _check_bits("store_mask", self.store_mask, 64)
        _check_bits("miss_param", self.miss_param, 2)
        _check_bits("refill_latency", self.refill_latency, 16)


@dataclass(frozen=True)
class PrefetchRequest:
    paddr: int
    vaddr: int
    pf_source: int = 0

    def __post_init__(self):
        _check_bits("paddr", self.paddr, 48)
        _check_bits("vaddr", self.vaddr, 50)
        _check_bits("pf_source", self.pf_source, 3)


@dataclass(frozen=True)
class Snapshot:
    cycle: int
    values: dict = field(default_factory=dict)

    def get(self, name: str, default: int = 0) -> int:
        return self.values.get(name, default)
