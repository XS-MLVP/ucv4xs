"""MainPipe transaction environment runtime.

This module implements the single cycle driver, the environment-side array
model, a same-cycle full-channel SamplingMonitor snapshot, the independent
checker ledger and the basic transaction API used by tests.

Lifecycle semantics are kept separate:
* offer/submit registers a validated request with the single driver and does
  not advance the clock;
* accepted is recorded only on a snapshot where valid && ready at the clock
  boundary;
* a response event is recorded when the DUT presents the matching response or
  output handshake;
* completion is when all event kinds required by the request's completion
  contract have been observed.  A replay response may terminate one attempt;
  a retry is a new offer.

All DUT input pins are owned by one driver (mainpipe_env) through the checked
MainPipeBundle; tests never drive or poll raw pins directly and never call
Step inside Execution.
"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from toffee import (
    Bundle,
    DriveStable,
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    SignalDriver,
    XCommClockBackend,
)
from toffee.signals import sample_signal

from coverage import MainPipeCoverage

from . import MainPipeBundle, PORT_SPECS, ROLE_PORTS


class CheckerError(AssertionError):
    """Base error for environment/checker obligation violations."""


class CheckerIncompleteError(CheckerError):
    """An accepted transaction did not complete within its bounded budget."""


class AcceptanceTimeout(TimeoutError):
    """An input request was not accepted within its bounded budget."""


class ResponseTimeout(TimeoutError):
    """No matching response arrived within its bounded budget."""


class RequestValidationError(ValueError):
    """A request field set or domain rule was rejected at the API boundary."""


class RequestDomainError(RequestValidationError):
    """A request violates a legal-domain/relationship constraint."""


class RequestLifecycleError(RuntimeError):
    """A request lifecycle operation was used out of order."""


REQUEST_CHANNELS = (
    "store_req",
    "atomic_req",
    "probe_req",
    "refill_req",
    "prefetch_req",
)
_STORE_CHANNELS = REQUEST_CHANNELS

# Event kinds that can satisfy completion obligations.  Write pulses are
# observed in the full snapshot instead of being injected as fake responses.
_KNOWN_EVENTS = frozenset(
    {
        "store_hit_resp",
        "store_replay_resp",
        "atomic_resp",
        "probe_resp",
        "wb",
        "miss_req",
        "s3_refill_resp",
        "access_flag_write",
        "prefetch_flag_write",
        "latency_flag_write",
        "error_flag_write",
    }
)

_DEFAULT_COMPLETION: dict[str, tuple[tuple[str, ...], ...]] = {
    "store_req": (("store_hit_resp",), ("store_replay_resp",)),
    "atomic_req": (("atomic_resp",),),
    "probe_req": (("wb", "probe_resp"),),
    "refill_req": (("s3_refill_resp",),),
    "prefetch_req": (("access_flag_write",), ("miss_req",)),
}

# Semantic external control names accepted by set_control(); tests must not
# use raw pin names to configure flow control or preconditions.
_CONTROL_MAP = {
    "tag_read_ready": "io_tag_read_ready",
    "data_readline_ready": "io_data_readline_ready",
    "miss_req_ready": "io_miss_req_ready",
    "wb_ready": "io_wb_ready",
    "tag_evict_ready": "io_tag_evict_ready",
    "data_evict_ready": "io_data_evict_ready",
    "wbq_block_miss_req": "io_wbq_block_miss_req",
    "store_block": "io_store_block_block",
    "replace_block": "io_replace_block",
    "btot_ways_for_set": "io_btot_ways_for_set",
    "invalid_resv_set": "io_invalid_resv_set",
    "replace_way": "io_replace_way_way",
}

_LINE_FIELD_WIDTHS = {
    "tag": 36,
    "coh": 2,
    "data": 512,
    "error_tl_denied": 1,
    "error_tl_corrupt": 1,
    "prefetch": 3,
    "access": 1,
    "latency": 16,
    "ecc_error_mask": 16,
    "ecc_correctable": 1,
    "ecc_uncorrectable": 1,
}

_REFILL_INFO_FIELDS = (
    "store_data",
    "store_mask",
    "miss_param",
    "error_tl_denied",
    "error_tl_corrupt",
    "refill_latency",
)


def _sample_int(signal: Any) -> int:
    value = sample_signal(signal)
    as_int = getattr(value, "as_int", None)
    if callable(as_int):
        return int(as_int())
    return int(value)


def _require_uint(name: str, value: Any, width: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit unsigned {width} bits")
    return value


def _channel_fields(channel: str) -> dict[str, int]:
    prefix = f"io_{channel}_bits_"
    fields: dict[str, int] = {}
    for raw, spec in PORT_SPECS.items():
        if raw.startswith(prefix):
            fields[raw[len(prefix):]] = spec.width
    if not fields:
        raise RequestValidationError(f"unknown request channel: {channel!r}")
    return fields


def _validate_request(request: "TransactionRequest") -> None:
    if not isinstance(request, TransactionRequest):
        raise TypeError("request must be a TransactionRequest")
    if request.channel not in REQUEST_CHANNELS:
        raise RequestValidationError(
            f"unsupported request channel: {request.channel!r}"
        )
    expected = _channel_fields(request.channel)
    if not isinstance(request.fields, Mapping):
        raise TypeError(f"{request.channel} request fields must be a mapping")
    missing = sorted(set(expected) - set(request.fields))
    extra = sorted(set(request.fields) - set(expected))
    if missing or extra:
        raise RequestValidationError(
            f"{request.channel} request field mismatch: missing={missing} extra={extra}"
        )
    for name, width in expected.items():
        value = request.fields[name]
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{request.channel}.{name} must be an integer")
        if value < 0 or value >= (1 << width):
            raise ValueError(
                f"{request.channel}.{name}={value} does not fit unsigned {width} bits"
            )


def _validate_request_domain(request: "TransactionRequest") -> None:
    """Reject illegal combinations before any pin is driven.

    These rules are inferred from the candidate contract and the exported
    port shape (document_mode=derive): addr/paddr must be 64B block aligned,
    vaddr/paddr and addr must carry the same 12-bit page offset, store mask
    must enable at least one byte, and probe-path selectors are mutually
    exclusive.  Producer encodings that remain open (cmd/source strings,
    coh/probe_param encodings, amo_mask forms and get_dcache_idx hash) are
    intentionally not invented here and stay recorded in the verification
    specification.
    """
    f = request.fields
    channel = request.channel
    block_mask = 0x3F
    page_mask = 0xFFF
    if channel in ("store_req", "atomic_req", "probe_req", "refill_req"):
        addr = f["addr"]
        vaddr = f["vaddr"]
        if addr & block_mask:
            raise RequestDomainError(
                f"{channel}.addr={addr:#x} must be 64B block aligned (addr[5:0]==0)"
            )
        if vaddr & block_mask:
            raise RequestDomainError(
                f"{channel}.vaddr={vaddr:#x} must be 64B block aligned (vaddr[5:0]==0)"
            )
        if (addr & page_mask) != (vaddr & page_mask):
            raise RequestDomainError(
                f"{channel}.addr={addr:#x} and vaddr={vaddr:#x} disagree on "
                "the 12-bit page offset; they must address the same line"
            )
    elif channel == "prefetch_req":
        paddr = f["paddr"]
        vaddr = f["vaddr"]
        if paddr & block_mask:
            raise RequestDomainError(
                f"prefetch_req.paddr={paddr:#x} must be 64B block aligned"
            )
        if vaddr & block_mask:
            raise RequestDomainError(
                f"prefetch_req.vaddr={vaddr:#x} must be 64B block aligned"
            )
        if (paddr & page_mask) != (vaddr & page_mask):
            raise RequestDomainError(
                f"prefetch_req.paddr={paddr:#x} and vaddr={vaddr:#x} disagree on "
                "the 12-bit page offset"
            )
    if channel == "store_req" and f["mask"] == 0:
        raise RequestDomainError(
            "store_req.mask must enable at least one byte (mask != 0)"
        )
    if channel == "probe_req":
        selectors = [
            name for name in ("probe", "local_evict", "replace", "miss")
            if f[name]
        ]
        if len(selectors) > 1:
            raise RequestDomainError(
                "probe_req control selectors are mutually exclusive: "
                + ",".join(selectors)
            )
        if f["probe"]:
            leftover = [
                name for name in (
                    "local_evict_tag",
                    "local_evict_clean_only",
                    "local_evict_way_en",
                )
                if f[name]
            ]
            if leftover:
                raise RequestDomainError(
                    "probe_req probe path requires local_evict fields zero: "
                    + ",".join(leftover)
                )
        if f["local_evict"]:
            way_en = f["local_evict_way_en"]
            if way_en not in (1, 2, 4, 8):
                raise RequestDomainError(
                    "probe_req.local_evict_way_en must be one-hot (1,2,4,8)"
                )


def _validate_full_request(request: "TransactionRequest") -> None:
    _validate_request(request)
    _validate_request_domain(request)


def _normalize_completion(
    channel: str,
    completion: Any,
) -> tuple[tuple[str, ...], ...]:
    if completion is None:
        return _DEFAULT_COMPLETION[channel]
    if isinstance(completion, str):
        raw_options: Any = ((completion,),)
    else:
        try:
            items = list(completion)
        except TypeError as error:
            raise RequestValidationError(
                "completion must be a string or a sequence of event names"
            ) from error
        if not items:
            raise RequestValidationError("completion must not be empty")
        if all(isinstance(item, str) for item in items):
            raw_options = (tuple(items),)
        else:
            raw_options = []
            for option in items:
                if isinstance(option, str):
                    raise RequestValidationError(
                        "completion mixes event names and alternatives"
                    )
                try:
                    names = tuple(option)
                except TypeError as error:
                    raise RequestValidationError(
                        "completion alternative must be a sequence of event names"
                    ) from error
                raw_options.append(names)
            raw_options = tuple(raw_options)
    options: list[tuple[str, ...]] = []
    for option in raw_options:
        names = tuple(option)
        if not names:
            raise RequestValidationError(
                "completion alternative must contain at least one event"
            )
        for name in names:
            if not isinstance(name, str):
                raise RequestValidationError(
                    f"completion event name must be a string, got {name!r}"
                )
            if name not in _KNOWN_EVENTS:
                raise RequestValidationError(
                    f"unknown completion event kind {name!r}; "
                    f"expected one of {sorted(_KNOWN_EVENTS)}"
                )
        options.append(names)
    if not options:
        raise RequestValidationError("completion must not be empty")
    return tuple(options)


def _validated_request(
    channel: str,
    fields: Mapping[str, int],
    *,
    label: str = "",
    completion: Any = None,
) -> "TransactionRequest":
    request = TransactionRequest(
        channel=channel,
        fields=dict(fields),
        label=label,
        completion=completion,
    )
    _validate_full_request(request)
    return request


def make_request(
    channel: str,
    fields: Mapping[str, int],
    *,
    label: str = "",
    completion: Any = None,
) -> "TransactionRequest":
    """Build and validate a complete request; missing/extra fields error."""
    return _validated_request(channel, fields, label=label, completion=completion)


def make_store_request(
    *,
    addr: int,
    vaddr: int,
    data: int,
    mask: int,
    id: int,
    label: str = "",
    completion: Any = None,
) -> "TransactionRequest":
    return _validated_request(
        "store_req",
        {"vaddr": vaddr, "addr": addr, "data": data, "mask": mask, "id": id},
        label=label,
        completion=completion,
    )


def make_atomic_request(
    *,
    cmd: int,
    vaddr: int,
    addr: int,
    word_idx: int,
    amo_data: int,
    amo_mask: int,
    amo_cmp: int,
    label: str = "",
    completion: Any = None,
) -> "TransactionRequest":
    return _validated_request(
        "atomic_req",
        {
            "cmd": cmd,
            "vaddr": vaddr,
            "addr": addr,
            "word_idx": word_idx,
            "amo_data": amo_data,
            "amo_mask": amo_mask,
            "amo_cmp": amo_cmp,
        },
        label=label,
        completion=completion,
    )


def make_probe_request(
    *,
    label: str = "",
    completion: Any = None,
    **fields: int,
) -> "TransactionRequest":
    """Build a complete probe_req; every exported field must be supplied."""
    return _validated_request("probe_req", fields, label=label, completion=completion)


def make_refill_request(
    *,
    label: str = "",
    completion: Any = None,
    **fields: int,
) -> "TransactionRequest":
    """Build a complete refill_req; every exported field must be supplied."""
    return _validated_request("refill_req", fields, label=label, completion=completion)


def make_prefetch_request(
    *,
    paddr: int,
    vaddr: int,
    pf_source_value: int,
    label: str = "",
    completion: Any = None,
) -> "TransactionRequest":
    return _validated_request(
        "prefetch_req",
        {"paddr": paddr, "vaddr": vaddr, "pf_source_value": pf_source_value},
        label=label,
        completion=completion,
    )


@dataclass
class ArrayLine:
    """External array contents for one cache line (environment-owned)."""

    tag: int = 0
    coh: int = 0  # ClientStates: 0 Nothing, 1 Branch, 2 Trunk, 3 Dirty
    data: int = 0
    error_tl_denied: int = 0
    error_tl_corrupt: int = 0
    prefetch: int = 0
    access: int = 0
    latency: int = 0
    ecc_error_mask: int = 0
    ecc_correctable: int = 0
    ecc_uncorrectable: int = 0


class MainPipeArrayModel:
    """Environment-side tag/meta/extra-meta/data/ecc array model.

    This is the peer storage role for the DUT read ports, not a correctness
    oracle for the DUT.  Tests preload lines with preload_line()/set_array_line();
    the model returns the requested set/way contents on tag/meta reads and
    data_readline.  Writes observed on the DUT write ports update the model so
    later reads see the installed line.
    """

    def __init__(self) -> None:
        self._sets: dict[int, dict[int, ArrayLine]] = {}

    def clear(self) -> None:
        self._sets.clear()

    def get(self, set_index: int, way: int) -> ArrayLine:
        return self._sets.get(int(set_index), {}).get(int(way), ArrayLine())

    def load(self, set_index: int, way: int, **fields: int) -> ArrayLine:
        line = ArrayLine(**fields)
        self._sets.setdefault(int(set_index), {})[int(way)] = line
        return line

    def update(self, set_index: int, way: int, **fields: int) -> ArrayLine:
        line = self._sets.setdefault(int(set_index), {}).get(int(way))
        if line is None:
            line = ArrayLine()
            self._sets[int(set_index)][int(way)] = line
        for key, value in fields.items():
            if not hasattr(line, key):
                raise ValueError(f"unknown array line field: {key}")
            setattr(line, key, int(value))
        return line

    def apply_writes(self, snapshot: Mapping[str, int]) -> None:
        if snapshot.get("io_meta_write_valid"):
            idx = snapshot.get("io_meta_write_bits_idx", 0) & 0xFF
            way_en = snapshot.get("io_meta_write_bits_way_en", 0) & 0xF
            coh = snapshot.get("io_meta_write_bits_meta_coh_state", 0) & 0x3
            for way in range(4):
                if way_en & (1 << way):
                    self.update(idx, way, coh=coh)
        if snapshot.get("io_tag_write_valid"):
            idx = snapshot.get("io_tag_write_bits_idx", 0) & 0xFF
            way_en = snapshot.get("io_tag_write_bits_way_en", 0) & 0xF
            tag = snapshot.get("io_tag_write_bits_tag", 0) & ((1 << 36) - 1)
            for way in range(4):
                if way_en & (1 << way):
                    self.update(idx, way, tag=tag)
        if snapshot.get("io_data_write_valid"):
            addr = snapshot.get("io_data_write_bits_addr", 0)
            way_en = snapshot.get("io_data_write_bits_way_en", 0) & 0xF
            wmask = snapshot.get("io_data_write_bits_wmask", 0) & 0xFFFFFFFF
            idx = self._set_from_vaddr(addr)
            for way in range(4):
                if way_en & (1 << way):
                    line = self.get(idx, way)
                    data = line.data
                    for bank in range(32):
                        if wmask & (1 << bank):
                            bank_value = snapshot.get(
                                f"io_data_write_bits_data_{bank}", 0
                            ) & 0xFFFF
                            data = (data & ~(0xFFFF << (16 * bank))) | (
                                bank_value << (16 * bank)
                            )
                    self.update(idx, way, data=data)
        if snapshot.get("io_error_flag_write_valid"):
            idx = snapshot.get("io_error_flag_write_bits_idx", 0) & 0xFF
            way_en = snapshot.get("io_error_flag_write_bits_way_en", 0) & 0xF
            for way in range(4):
                if way_en & (1 << way):
                    self.update(
                        idx,
                        way,
                        error_tl_denied=snapshot.get(
                            "io_error_flag_write_bits_error_tl_denied", 0
                        ) & 1,
                        error_tl_corrupt=snapshot.get(
                            "io_error_flag_write_bits_error_tl_corrupt", 0
                        ) & 1,
                    )
        if snapshot.get("io_prefetch_flag_write_valid"):
            idx = snapshot.get("io_prefetch_flag_write_bits_idx", 0) & 0xFF
            way_en = snapshot.get("io_prefetch_flag_write_bits_way_en", 0) & 0xF
            source = snapshot.get("io_prefetch_flag_write_bits_source", 0) & 0x7
            for way in range(4):
                if way_en & (1 << way):
                    self.update(idx, way, prefetch=source)
        if snapshot.get("io_access_flag_write_valid"):
            idx = snapshot.get("io_access_flag_write_bits_idx", 0) & 0xFF
            way_en = snapshot.get("io_access_flag_write_bits_way_en", 0) & 0xF
            flag = snapshot.get("io_access_flag_write_bits_flag", 0) & 1
            for way in range(4):
                if way_en & (1 << way):
                    self.update(idx, way, access=flag)
        if snapshot.get("io_latency_flag_write_valid"):
            idx = snapshot.get("io_latency_flag_write_bits_idx", 0) & 0xFF
            way_en = snapshot.get("io_latency_flag_write_bits_way_en", 0) & 0xF
            latency = snapshot.get("io_latency_flag_write_bits_latency", 0) & 0xFFFF
            for way in range(4):
                if way_en & (1 << way):
                    self.update(idx, way, latency=latency)

    @staticmethod
    def _set_from_vaddr(vaddr: int) -> int:
        # Only used to keep the environment storage coherent across consecutive
        # transactions; it is not a DUT correctness oracle (get_dcache_idx hash
        # contract remains OPEN-05).  For the low-bit linear sets used by the
        # environment selftests this matches the direct vaddr[11:6] field.
        return (int(vaddr) >> 6) & 0xFF


@dataclass
class TransactionRequest:
    """One input-channel transaction and its lifecycle state."""

    channel: str
    fields: dict[str, int]
    label: str = ""
    completion: Any = None
    offered: bool = field(default=False, init=False)
    offer_cycle: int | None = field(default=None, init=False)
    offer_seq: int | None = field(default=None, init=False)
    accepted: bool = field(default=False, init=False)
    accepted_cycle: int | None = field(default=None, init=False)
    responses: list["MainPipeResponse"] = field(default_factory=list, init=False)
    completed: bool = field(default=False, init=False)
    completed_cycle: int | None = field(default=None, init=False)

    def identity(self) -> tuple[str, Any]:
        if "id" in self.fields:
            return (self.channel, self.fields["id"])
        return (self.channel, self.label or tuple(sorted(self.fields.items())))

    @property
    def id(self) -> int | None:
        return self.fields.get("id")


@dataclass
class MainPipeResponse:
    """One observed response/event record with its full cycle snapshot."""

    kind: str
    identity: tuple[str, Any]
    id: int | None
    cycle: int
    snapshot: dict[str, int]
    owner_seq: int | None = None


class MainPipeChecker:
    """Independent comparison and completion ledger for the environment.

    Direct-mode Toffee Scoreboard checks compare expected fields with observed
    snapshots.  The ledger records offered/accepted/completed by offer sequence
    and enforces bounded completion, no unexpected or duplicate responses, and
    no silent dropping of obligations.
    """

    def __init__(self) -> None:
        self.scoreboard = Scoreboard("mainpipe.checker")
        self.reset()

    def reset(self) -> None:
        self.scoreboard = Scoreboard("mainpipe.checker")
        self.offered: dict[int, TransactionRequest] = {}
        self.accepted: dict[int, TransactionRequest] = {}
        self.completed: dict[int, MainPipeResponse] = {}
        self.responses: list[MainPipeResponse] = []
        self.unexpected: list[MainPipeResponse] = []
        self.duplicates: list[MainPipeResponse] = []
        self.cycles = 0
        self.last_snapshot: dict[str, int] = {}
        self._next_seq = 0

    def _new_seq(self) -> int:
        self._next_seq += 1
        return self._next_seq

    def record_offer(self, request: TransactionRequest) -> None:
        if request.offer_seq is not None:
            raise CheckerError(
                f"request {request.label or request.identity()!r} already offered"
            )
        seq = self._new_seq()
        request.offer_seq = seq
        request.offered = True
        self.offered[seq] = request

    def record_accept(self, request: TransactionRequest) -> None:
        if request.offer_seq is None:
            self.record_offer(request)
        seq = request.offer_seq
        if seq in self.accepted:
            raise CheckerError(
                f"duplicate acceptance for identity {request.identity()!r}"
            )
        self.accepted[seq] = request

    @staticmethod
    def _seen_kinds(request: TransactionRequest) -> set[str]:
        return {item.kind for item in request.responses}

    def _active_for_channel(self, channel: str, avoid_kind: str | None = None):
        for seq, request in self.accepted.items():
            if request.completed or request.channel != channel:
                continue
            if avoid_kind is not None and avoid_kind in self._seen_kinds(request):
                continue
            yield seq, request

    def _completed_identity_match(self, response: MainPipeResponse) -> bool:
        if response.kind in ("store_hit_resp", "store_replay_resp"):
            for request in self.accepted.values():
                if (
                    request.completed
                    and request.channel == "store_req"
                    and request.fields.get("id") == response.id
                ):
                    return True
            return False
        channel = {
            "atomic_resp": "atomic_req",
            "probe_resp": "probe_req",
        }.get(response.kind)
        if channel is None:
            return False
        return any(
            request.completed and request.channel == channel
            for request in self.accepted.values()
        )

    def _find_owner(self, response: MainPipeResponse):
        kind = response.kind
        snap = response.snapshot
        if kind in ("store_hit_resp", "store_replay_resp"):
            for seq, request in self._active_for_channel("store_req", kind):
                if request.fields.get("id") == response.id:
                    return request, seq, None
            if self._completed_identity_match(response):
                return None, None, "duplicate"
            return None, None, "unexpected"
        if kind == "atomic_resp":
            for seq, request in self._active_for_channel("atomic_req", kind):
                return request, seq, None
            if self._completed_identity_match(response):
                return None, None, "duplicate"
            return None, None, "unexpected"
        if kind == "probe_resp":
            for seq, request in self._active_for_channel("probe_req", kind):
                return request, seq, None
            if self._completed_identity_match(response):
                return None, None, "duplicate"
            return None, None, "unexpected"
        if kind == "wb":
            for seq, request in self._active_for_channel("probe_req", kind):
                return request, seq, None
            return None, None, "unassociated"
        if kind == "miss_req":
            req_id = snap.get("io_miss_req_bits_id", 0)
            for seq, request in self._active_for_channel("store_req", kind):
                if request.fields.get("id") == req_id:
                    return request, seq, None
            candidates = []
            for channel in ("store_req", "atomic_req", "prefetch_req"):
                candidates.extend(list(self._active_for_channel(channel, kind)))
            if len(candidates) == 1:
                return candidates[0][1], candidates[0][0], None
            return None, None, "unassociated"
        if kind == "s3_refill_resp":
            miss_id = snap.get("io_mainpipe_info_s3_miss_id", 0)
            candidates = list(self._active_for_channel("refill_req", kind))
            for seq, request in candidates:
                if request.fields.get("miss_id") == miss_id:
                    return request, seq, None
            if len(candidates) == 1:
                return candidates[0][1], candidates[0][0], None
            return None, None, "unassociated"
        if kind in (
            "access_flag_write",
            "prefetch_flag_write",
            "latency_flag_write",
            "error_flag_write",
        ):
            seq, request = next(
                iter(self._active_for_channel("prefetch_req", kind)), (None, None)
            )
            if request is not None:
                return request, seq, None
            return None, None, "unassociated"
        return None, None, "unassociated"

    def record_response(
        self, response: MainPipeResponse, *, complete: bool = True
    ) -> None:
        owner, seq, status = self._find_owner(response)
        if owner is None:
            if status == "duplicate":
                self.duplicates.append(response)
                raise CheckerError(
                    f"duplicate response {response.kind} for identity "
                    f"{response.identity!r} at cycle {response.cycle}"
                )
            if status == "unexpected":
                self.unexpected.append(response)
                raise CheckerError(
                    f"response {response.kind} for unaccepted identity "
                    f"{response.identity!r} at cycle {response.cycle}"
                )
            self.responses.append(response)
            return
        response.identity = owner.identity()
        response.owner_seq = seq
        owner.responses.append(response)
        self.responses.append(response)
        if complete:
            seen = self._seen_kinds(owner)
            options = _normalize_completion(owner.channel, owner.completion)
            if any(all(name in seen for name in option) for option in options):
                owner.completed = True
                owner.completed_cycle = response.cycle
                self.completed[owner.offer_seq] = response

    def record_cycle(self, snapshot: Mapping[str, int], cycle: int) -> None:
        self.cycles = cycle
        self.last_snapshot = dict(snapshot)

    def outstanding(self) -> list[tuple[str, Any]]:
        return [
            request.identity()
            for request in self.accepted.values()
            if not request.completed
        ]

    def finish(self) -> dict[str, int]:
        outstanding = self.outstanding()
        if outstanding:
            raise CheckerIncompleteError(
                f"accepted transactions not completed: {outstanding!r}"
            )
        unaccepted = [
            request.identity()
            for seq, request in self.offered.items()
            if seq not in self.accepted
        ]
        if unaccepted:
            raise CheckerIncompleteError(
                f"offered transactions were not accepted: {unaccepted!r}"
            )
        if self.unexpected:
            raise CheckerError(
                f"unexpected responses without accepted request: "
                f"{[item.kind for item in self.unexpected]!r}"
            )
        if self.duplicates:
            raise CheckerError(
                f"duplicate responses: {[item.kind for item in self.duplicates]!r}"
            )
        return self.status()

    def status(self) -> dict[str, int]:
        return {
            "accepted": len(self.accepted),
            "completed": sum(1 for item in self.accepted.values() if item.completed),
            "outstanding": len(self.outstanding()),
            "responses": len(self.responses),
        }

    def check_store_hit(
        self,
        response: MainPipeResponse,
        *,
        expected_id: int,
        expected_wmask: int,
        expect_data_write: bool = True,
    ) -> None:
        snap = response.snapshot
        self.scoreboard.check(expected="store_hit_resp", actual=response.kind)
        self.scoreboard.check(expected=expected_id, actual=response.id)
        self.scoreboard.check(
            expected=1 if expect_data_write else 0,
            actual=snap.get("io_data_write_valid", 0),
        )
        if expect_data_write:
            self.scoreboard.check(
                expected=expected_wmask,
                actual=snap.get("io_data_write_bits_wmask", 0),
            )
        self.scoreboard.check(expected=0, actual=snap.get("io_tag_write_valid", 0))
        self.scoreboard.check(expected=0, actual=snap.get("io_miss_req_valid", 0))
        self.scoreboard.check(
            expected=0, actual=snap.get("io_store_replay_resp_valid", 0)
        )


class MainPipeDriver(SignalDriver[TransactionRequest]):
    """Single owner of every DUT input pin (except the backend clock).

    offer() registers a validated request with the single driver without
    advancing the clock.  send() is offer() followed by wait_accepted().
    All channels are serviced together each cycle so simultaneous events
    are never missed.
    """

    def __init__(self, env: "MainPipeEnv") -> None:
        self.env = env
        self._pending: dict[str, TransactionRequest] = {}
        signals = [env.bundle.leaf(raw) for raw in env.driven_inputs]
        super().__init__(signals, name="mainpipe_driver")

    def offer(self, request: TransactionRequest) -> TransactionRequest:
        self._claim()
        _validate_full_request(request)
        channel = request.channel
        if channel in self._pending:
            raise RequestLifecycleError(
                f"channel {channel!r} already has an active request"
            )
        self._pending[channel] = request
        return request

    async def send(
        self, request: TransactionRequest, *, timeout_cycles: int = 64
    ) -> TransactionRequest:
        return await self.env.send(request, timeout_cycles=timeout_cycles)

    def close(self) -> None:
        self._pending.clear()
        super().close()


class MainPipeEnv:
    """Transaction environment over the real native MainPipe DUT.

    Lifecycle (fixture-owned): enter Execution -> drive defaults -> yield ->
    close Execution/components/backend before the root native_dut fixture calls
    Finish.  One driver owns every DUT input pin; one SamplingMonitor captures a
    full-channel immutable snapshot at DriveStable each cycle; the env consumes
    that single snapshot stream for handshakes, array responses and checker
    updates.  The Execution backend is the only clock advancer (no raw Step).
    """

    def __init__(self, native_dut: Any, bundle: MainPipeBundle | None = None) -> None:
        self.dut = native_dut
        self.bundle = bundle if bundle is not None else MainPipeBundle.bind(native_dut)
        self.owner = "mainpipe_env"
        for names in ROLE_PORTS.values():
            self.bundle.claim(self.owner, *names)
        self.driven_inputs = [
            raw for raw, spec in PORT_SPECS.items()
            if spec.direction == "in" and raw != "clock"
        ]
        self.array = MainPipeArrayModel()
        self.checker = MainPipeChecker()
        self.faults: set[str] = set()
        self._default_inputs: dict[str, int] = {
            "reset": 0,
            "io_tag_read_ready": 1,
            "io_data_readline_ready": 1,
            "io_miss_req_ready": 1,
            "io_wb_ready": 1,
            "io_tag_evict_ready": 1,
            "io_data_evict_ready": 1,
            "io_wbq_block_miss_req": 0,
            "io_store_block_block": 0,
            "io_replace_block": 0,
            "io_replace_way_way": 0,
            "io_btot_ways_for_set": 0,
            "io_invalid_resv_set": 0,
            "io_refill_info_valid": 0,
        }
        self._input_overrides: dict[str, int] = {}
        self._shadow: dict[str, int] = {}
        self._cycle_lock = asyncio.Lock()
        self._cycle_count = 0
        self._response_queue: deque[MainPipeResponse] = deque()
        self._last_snapshot: dict[str, int] = {}
        self._reset_level = 0
        self._tag_response_idx: int | None = None
        self._data_response_req: dict[str, int] | None = None
        self._last_read_set = 0
        self._refill_info_queue: deque[dict[str, int]] = deque()
        self._refill_info_drive: dict[str, int] | None = None
        self._closing = False
        self._entered = False
        self._snapshot_items = [
            (raw, self.bundle.leaf(raw))
            for raw in PORT_SPECS
            if self._include_in_snapshot(raw)
        ]
        self._backend = XCommClockBackend(native_dut.GetXClock())
        self._driver = MainPipeDriver(self)
        self._monitor = SamplingMonitor(
            DriveStable(self.bundle.clock), capture=self._capture_snapshot
        )
        self._execution = Execution(
            self._backend, drivers=[self._driver], monitors=[self._monitor]
        )
        # Formal functional coverage groups (capture=True).  Tests sample these
        # only after their independent checker comparison for the observed
        # transaction has passed.
        self.coverage = MainPipeCoverage()

    @staticmethod
    def _include_in_snapshot(raw: str) -> bool:
        if raw.startswith("io_status_dup_"):
            return raw.startswith("io_status_dup_0_")
        if raw.startswith("io_data_write_dup_"):
            return raw.startswith("io_data_write_dup_0_")
        return True

    def _capture_snapshot(self, event: Any) -> dict[str, int]:
        return {raw: _sample_int(signal) for raw, signal in self._snapshot_items}

    async def __aenter__(self) -> "MainPipeEnv":
        await self._execution.__aenter__()
        self._entered = True
        self._apply_inputs()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if not self._entered:
            return
        self._closing = True
        self._entered = False
        await self._execution.__aexit__(exc_type, exc, traceback)

    @property
    def last_snapshot(self) -> dict[str, int]:
        return dict(self._last_snapshot)

    async def _cycle(self) -> dict[str, int]:
        if not self._entered:
            raise RuntimeError("MainPipeEnv must be entered before advancing cycles")
        async with self._cycle_lock:
            await FallingEdge(self.bundle.clock)
            self._apply_inputs()
            transfer = await self._monitor.recv()
            self._process_snapshot(transfer.value)
            self._apply_inputs()
            await RisingEdge(self.bundle.clock)
            self._refill_info_drive = None
            for channel, request in list(self._driver._pending.items()):
                if request.accepted:
                    self._driver._pending.pop(channel, None)
            return self._last_snapshot

    def _apply_inputs(self) -> None:
        desired = dict(self._default_inputs)
        desired["reset"] = self._reset_level
        desired.update(self._input_overrides)
        for channel in REQUEST_CHANNELS:
            request = self._driver._pending.get(channel)
            valid_raw = f"io_{channel}_valid"
            if request is not None:
                # Fault injection: "no_accept" suppresses valid at the driver
                # boundary so the acceptance timeout path is exercised without
                # creating a stray DUT acceptance.
                desired[valid_raw] = 0 if "no_accept" in self.faults else 1
                for name, value in request.fields.items():
                    desired[f"io_{channel}_bits_{name}"] = value
            else:
                desired[valid_raw] = 0
        if self._tag_response_idx is not None:
            idx = self._tag_response_idx
            for way in range(4):
                line = self.array.get(idx, way)
                desired[f"io_tag_resp_{way}"] = line.tag & ((1 << 36) - 1)
                desired[f"io_meta_resp_{way}_coh_state"] = line.coh & 3
                desired[f"io_extra_meta_resp_{way}_error_tl_denied"] = (
                    line.error_tl_denied & 1
                )
                desired[f"io_extra_meta_resp_{way}_error_tl_corrupt"] = (
                    line.error_tl_corrupt & 1
                )
                desired[f"io_extra_meta_resp_{way}_prefetch"] = line.prefetch & 7
                desired[f"io_extra_meta_resp_{way}_access"] = line.access & 1
                desired[f"io_extra_meta_resp_{way}_latency"] = line.latency & 0xFFFF
            self._tag_response_idx = None
        if self._data_response_req is not None:
            request = self._data_response_req
            line = self.array.get(request["set"], request["way"])
            for bank in range(32):
                desired[f"io_data_resp_{bank}_raw_data"] = (
                    line.data >> (16 * bank)
                ) & 0xFFFF
                desired[f"io_data_ecc_{bank}_errorMask"] = (
                    line.ecc_error_mask & 0xFFFF
                )
                desired[f"io_data_ecc_{bank}_correctable"] = (
                    line.ecc_correctable & 1
                )
                desired[f"io_data_ecc_{bank}_uncorrectable"] = (
                    line.ecc_uncorrectable & 1
                )
            self._data_response_req = None
        if self._refill_info_drive is not None:
            desired["io_refill_info_valid"] = 1
            for name, value in self._refill_info_drive.items():
                desired[f"io_refill_info_bits_{name}"] = value
        changed = False
        for raw, value in desired.items():
            if self._shadow.get(raw) != value:
                self.bundle.drive(self.owner, raw, value)
                self._shadow[raw] = value
                changed = True
        if changed:
            self._backend.refresh_comb()

    def _make_response(
        self,
        kind: str,
        snapshot: dict[str, int],
        *,
        identity: tuple[str, Any],
        observed_id: int | None,
    ) -> MainPipeResponse:
        return MainPipeResponse(
            kind=kind,
            identity=identity,
            id=observed_id,
            cycle=self._cycle_count,
            snapshot=snapshot,
        )

    def _emit_response(self, response: MainPipeResponse) -> None:
        allow_complete = "accepted_not_completed" not in self.faults
        if "duplicate_response" in self.faults:
            self.checker.record_response(response, complete=allow_complete)
            self._response_queue.append(response)
            self.checker.record_response(response, complete=allow_complete)
            return
        self.checker.record_response(response, complete=allow_complete)
        self._response_queue.append(response)

    def _process_snapshot(self, snapshot: Mapping[str, int]) -> None:
        snap = dict(snapshot)
        if "wrong_identity" in self.faults and snap.get("io_store_hit_resp_valid"):
            snap["io_store_hit_resp_bits_id"] = (
                snap.get("io_store_hit_resp_bits_id", 0) ^ 1
            )
        if "wrong_field" in self.faults and snap.get("io_data_write_valid"):
            snap["io_data_write_bits_wmask"] = (
                snap.get("io_data_write_bits_wmask", 0) ^ 1
            )
        if "drop_response" in self.faults:
            snap["io_store_hit_resp_valid"] = 0
            snap["io_store_replay_resp_valid"] = 0
        self._last_snapshot = snap
        self._cycle_count += 1
        if self._reset_level:
            return
        for channel, request in list(self._driver._pending.items()):
            if snap.get(f"io_{channel}_valid", 0) and snap.get(
                f"io_{channel}_ready", 0
            ):
                request.accepted = True
                request.accepted_cycle = self._cycle_count
                self.checker.record_accept(request)
        if snap.get("io_tag_read_valid", 0) and snap.get("io_tag_read_ready", 0):
            idx = snap.get("io_tag_read_bits_idx", 0) & 0xFF
            self._last_read_set = idx
            self._tag_response_idx = idx
        if snap.get("io_meta_read_valid", 0):
            idx = snap.get("io_meta_read_bits_idx", 0) & 0xFF
            self._last_read_set = idx
            self._tag_response_idx = idx
        if snap.get("io_data_readline_valid", 0) and snap.get(
            "io_data_readline_ready", 0
        ):
            self._data_response_req = {
                "set": self._last_read_set,
                "way": snap.get("io_data_readline_bits_way", 0) & 0x3,
                "addr": snap.get("io_data_readline_bits_addr", 0),
                "rmask": snap.get("io_data_readline_bits_rmask", 0),
            }
        if snap.get("io_mainpipe_info_s2_valid", 0):
            if self._refill_info_queue and self._refill_info_drive is None:
                self._refill_info_drive = self._refill_info_queue.popleft()
        if snap.get("io_store_hit_resp_valid", 0):
            observed_id = snap.get("io_store_hit_resp_bits_id", 0)
            self._emit_response(
                self._make_response(
                    "store_hit_resp",
                    snap,
                    identity=("store_req", observed_id),
                    observed_id=observed_id,
                )
            )
        if snap.get("io_store_replay_resp_valid", 0):
            observed_id = snap.get("io_store_replay_resp_bits_id", 0)
            self._emit_response(
                self._make_response(
                    "store_replay_resp",
                    snap,
                    identity=("store_req", observed_id),
                    observed_id=observed_id,
                )
            )
        if snap.get("io_atomic_resp_valid", 0):
            observed_id = snap.get("io_atomic_resp_bits_id", 0)
            self._emit_response(
                self._make_response(
                    "atomic_resp",
                    snap,
                    identity=("atomic_req", "ordered"),
                    observed_id=observed_id,
                )
            )
        if snap.get("io_probe_resp_valid", 0):
            observed_id = snap.get("io_probe_resp_bits_id", 0)
            self._emit_response(
                self._make_response(
                    "probe_resp",
                    snap,
                    identity=("probe_req", "ordered"),
                    observed_id=observed_id,
                )
            )
        if snap.get("io_wb_valid", 0) and snap.get("io_wb_ready", 0):
            self._emit_response(
                self._make_response(
                    "wb",
                    snap,
                    identity=("probe_req", "ordered_wb"),
                    observed_id=None,
                )
            )
        if snap.get("io_miss_req_valid", 0) and snap.get("io_miss_req_ready", 0):
            observed_id = snap.get("io_miss_req_bits_id", 0)
            self._emit_response(
                self._make_response(
                    "miss_req",
                    snap,
                    identity=("miss_req", observed_id),
                    observed_id=observed_id,
                )
            )
        if snap.get("io_mainpipe_info_s3_refill_resp", 0):
            observed_id = snap.get("io_mainpipe_info_s3_miss_id", 0)
            self._emit_response(
                self._make_response(
                    "s3_refill_resp",
                    snap,
                    identity=("refill_req", observed_id),
                    observed_id=observed_id,
                )
            )
        if snap.get("io_access_flag_write_valid", 0):
            if any(
                request.channel == "prefetch_req" and not request.completed
                for request in self.checker.accepted.values()
            ):
                self._emit_response(
                    self._make_response(
                        "access_flag_write",
                        snap,
                        identity=("flag", "access"),
                        observed_id=None,
                    )
                )
        self.array.apply_writes(snap)
        self.checker.record_cycle(snap, self._cycle_count)

    async def cycle(self, cycles: int = 1) -> dict[str, int]:
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        snapshot: dict[str, int] = self._last_snapshot
        for _ in range(cycles):
            snapshot = await self._cycle()
        return snapshot

    async def reset(self, cycles: int = 2) -> None:
        if cycles <= 0:
            raise ValueError("reset cycles must be positive")
        self.checker.reset()
        self._response_queue.clear()
        self._driver._pending.clear()
        self._tag_response_idx = None
        self._data_response_req = None
        self._refill_info_queue.clear()
        self._refill_info_drive = None
        self._reset_level = 1
        for _ in range(cycles):
            await self._cycle()
        self._reset_level = 0
        await self._cycle()

    # ---- request lifecycle API ----------------------------------------

    def offer(
        self, request: TransactionRequest, *, completion: Any = None
    ) -> TransactionRequest:
        """Validate and offer one request without advancing the clock."""
        if not self._entered or self._closing:
            raise RequestLifecycleError("environment is not active")
        _validate_full_request(request)
        if request.offered or request.offer_seq is not None:
            raise RequestLifecycleError(
                f"request {request.label or request.identity()!r} was already offered"
            )
        if completion is not None:
            if request.completion is not None:
                if _normalize_completion(
                    request.channel, request.completion
                ) != _normalize_completion(request.channel, completion):
                    raise RequestValidationError(
                        "conflicting completion contracts on request and offer"
                    )
            request.completion = completion
        request.completion = _normalize_completion(
            request.channel, request.completion
        )
        self._driver.offer(request)
        request.offer_cycle = self._cycle_count
        self.checker.record_offer(request)
        return request

    def submit(
        self, request: TransactionRequest, *, completion: Any = None
    ) -> TransactionRequest:
        """Alias for offer(): submits a request without waiting for accept."""
        return self.offer(request, completion=completion)

    async def wait_accepted(
        self, request: TransactionRequest, *, timeout_cycles: int = 64
    ) -> TransactionRequest:
        if not request.offered:
            raise RequestLifecycleError(
                "request must be offered before waiting for acceptance"
            )
        if request.accepted:
            return request
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        for _ in range(timeout_cycles):
            await self._cycle()
            if request.accepted:
                return request
        if self._driver._pending.get(request.channel) is request:
            self._driver._pending.pop(request.channel, None)
        raise AcceptanceTimeout(
            f"{request.channel} request "
            f"{request.label or request.identity()!r} was not accepted within "
            f"{timeout_cycles} cycles"
        )

    async def wait_completed(
        self, request: TransactionRequest, *, timeout_cycles: int = 64
    ) -> TransactionRequest:
        if not request.offered:
            raise RequestLifecycleError(
                "request must be offered before waiting for completion"
            )
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        for _ in range(timeout_cycles):
            if request.completed:
                return request
            await self._cycle()
        if request.completed:
            return request
        raise CheckerIncompleteError(
            f"{request.channel} request "
            f"{request.label or request.identity()!r} not completed within "
            f"{timeout_cycles} cycles; completion={request.completion!r} "
            f"observed={[item.kind for item in request.responses]!r}"
        )

    async def send(
        self, request: TransactionRequest, *, timeout_cycles: int = 64
    ) -> TransactionRequest:
        self.offer(request)
        return await self.wait_accepted(request, timeout_cycles=timeout_cycles)

    async def send_store(
        self,
        *,
        addr: int,
        vaddr: int,
        data: int,
        mask: int,
        id: int,
        timeout_cycles: int = 64,
        label: str = "",
        completion: Any = None,
    ) -> TransactionRequest:
        request = make_store_request(
            addr=addr,
            vaddr=vaddr,
            data=data,
            mask=mask,
            id=id,
            label=label,
            completion=completion,
        )
        return await self.send(request, timeout_cycles=timeout_cycles)

    async def send_atomic(
        self,
        *,
        cmd: int,
        vaddr: int,
        addr: int,
        word_idx: int,
        amo_data: int,
        amo_mask: int,
        amo_cmp: int,
        timeout_cycles: int = 64,
        label: str = "",
        completion: Any = None,
    ) -> TransactionRequest:
        request = make_atomic_request(
            cmd=cmd,
            vaddr=vaddr,
            addr=addr,
            word_idx=word_idx,
            amo_data=amo_data,
            amo_mask=amo_mask,
            amo_cmp=amo_cmp,
            label=label,
            completion=completion,
        )
        return await self.send(request, timeout_cycles=timeout_cycles)

    async def send_probe(
        self,
        *,
        timeout_cycles: int = 64,
        label: str = "",
        completion: Any = None,
        **fields: int,
    ) -> TransactionRequest:
        request = make_probe_request(
            label=label, completion=completion, **fields
        )
        return await self.send(request, timeout_cycles=timeout_cycles)

    async def send_refill(
        self,
        *,
        timeout_cycles: int = 64,
        label: str = "",
        completion: Any = None,
        **fields: int,
    ) -> TransactionRequest:
        request = make_refill_request(
            label=label, completion=completion, **fields
        )
        return await self.send(request, timeout_cycles=timeout_cycles)

    async def send_prefetch(
        self,
        *,
        paddr: int,
        vaddr: int,
        pf_source_value: int,
        timeout_cycles: int = 64,
        label: str = "",
        completion: Any = None,
    ) -> TransactionRequest:
        request = make_prefetch_request(
            paddr=paddr,
            vaddr=vaddr,
            pf_source_value=pf_source_value,
            label=label,
            completion=completion,
        )
        return await self.send(request, timeout_cycles=timeout_cycles)

    def offer_store(
        self,
        *,
        addr: int,
        vaddr: int,
        data: int,
        mask: int,
        id: int,
        label: str = "",
        completion: Any = None,
    ) -> TransactionRequest:
        return self.offer(
            make_store_request(
                addr=addr,
                vaddr=vaddr,
                data=data,
                mask=mask,
                id=id,
                label=label,
                completion=completion,
            )
        )

    def offer_atomic(
        self,
        *,
        cmd: int,
        vaddr: int,
        addr: int,
        word_idx: int,
        amo_data: int,
        amo_mask: int,
        amo_cmp: int,
        label: str = "",
        completion: Any = None,
    ) -> TransactionRequest:
        return self.offer(
            make_atomic_request(
                cmd=cmd,
                vaddr=vaddr,
                addr=addr,
                word_idx=word_idx,
                amo_data=amo_data,
                amo_mask=amo_mask,
                amo_cmp=amo_cmp,
                label=label,
                completion=completion,
            )
        )

    def offer_probe(
        self,
        *,
        label: str = "",
        completion: Any = None,
        **fields: int,
    ) -> TransactionRequest:
        return self.offer(
            make_probe_request(label=label, completion=completion, **fields)
        )

    def offer_refill(
        self,
        *,
        label: str = "",
        completion: Any = None,
        **fields: int,
    ) -> TransactionRequest:
        return self.offer(
            make_refill_request(label=label, completion=completion, **fields)
        )

    def offer_prefetch(
        self,
        *,
        paddr: int,
        vaddr: int,
        pf_source_value: int,
        label: str = "",
        completion: Any = None,
    ) -> TransactionRequest:
        return self.offer(
            make_prefetch_request(
                paddr=paddr,
                vaddr=vaddr,
                pf_source_value=pf_source_value,
                label=label,
                completion=completion,
            )
        )

    # ---- response / completion API ------------------------------------

    @staticmethod
    def _normalize_kinds(kind: Any) -> set[str] | None:
        if kind is None:
            return None
        if isinstance(kind, str):
            return {kind}
        try:
            kinds = {str(item) for item in kind}
        except TypeError as error:
            raise TypeError("kind must be a string or a sequence of strings") from error
        unknown = sorted(kinds - _KNOWN_EVENTS)
        if unknown:
            raise RequestValidationError(
                f"unknown response kind(s): {unknown}; "
                f"expected one of {sorted(_KNOWN_EVENTS)}"
            )
        return kinds

    async def receive_response(
        self,
        timeout_cycles: int = 64,
        *,
        kind: Any = None,
        id: int | None = None,
    ) -> MainPipeResponse:
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        kinds = self._normalize_kinds(kind)

        def matches(item: MainPipeResponse) -> bool:
            if kinds is not None and item.kind not in kinds:
                return False
            if id is not None and item.id != id:
                return False
            return True

        def take_match() -> MainPipeResponse | None:
            for index, item in enumerate(self._response_queue):
                if matches(item):
                    if index == 0:
                        return self._response_queue.popleft()
                    self._response_queue.rotate(-index)
                    taken = self._response_queue.popleft()
                    self._response_queue.rotate(index)
                    return taken
            return None

        for _ in range(timeout_cycles):
            taken = take_match()
            if taken is not None:
                return taken
            await self._cycle()
        taken = take_match()
        if taken is not None:
            return taken
        raise ResponseTimeout(
            f"no response observed within {timeout_cycles} cycles; "
            f"outstanding={self.checker.outstanding()!r}"
        )

    async def wait_response(
        self,
        request: TransactionRequest,
        *,
        kind: Any = None,
        timeout_cycles: int = 64,
    ) -> MainPipeResponse:
        if not request.offered:
            raise RequestLifecycleError(
                "request must be offered before waiting for a response"
            )
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        kinds = self._normalize_kinds(kind)

        def find() -> MainPipeResponse | None:
            for item in request.responses:
                if kinds is None or item.kind in kinds:
                    return item
            return None

        for _ in range(timeout_cycles):
            found = find()
            if found is not None:
                return found
            await self._cycle()
        found = find()
        if found is not None:
            return found
        raise ResponseTimeout(
            f"request {request.label or request.identity()!r} produced no matching "
            f"response within {timeout_cycles} cycles; "
            f"observed={[item.kind for item in request.responses]!r}"
        )

    async def finish(
        self, *, timeout_cycles: int = 64, observe_cycles: int = 0
    ) -> dict[str, int]:
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        spent = 0
        while self.checker.outstanding() and spent < timeout_cycles:
            await self._cycle()
            spent += 1
        if self.checker.outstanding():
            raise CheckerIncompleteError(
                f"accepted transactions not completed within {timeout_cycles} "
                f"cycles: {self.checker.outstanding()!r}"
            )
        if self._driver._pending:
            pending = [
                request.label or request.identity()
                for request in self._driver._pending.values()
            ]
            raise CheckerIncompleteError(
                f"offered requests were not accepted: {pending!r}"
            )
        for _ in range(observe_cycles):
            await self._cycle()
        if self._driver._pending:
            pending = [
                request.label or request.identity()
                for request in self._driver._pending.values()
            ]
            raise CheckerIncompleteError(
                f"offered requests were not accepted: {pending!r}"
            )
        return self.checker.finish()

    # ---- formal functional coverage sampling --------------------------

    def sample_coverage(self, group_name: str, snapshot: Mapping[str, Any]) -> None:
        """Sample one formal coverage group after independent comparison.

        The test must have already compared the observed transaction against
        its independent oracle; the snapshot carries the semantic result-domain
        values derived from that comparison, never DUT-internal state.
        """
        self.coverage.sample(group_name, snapshot)

    # ---- preconditions and external controls --------------------------

    def preload_line(self, set_index: int, way: int, **fields: int) -> ArrayLine:
        """Load a peer array line (known precondition, not a DUT oracle)."""
        _require_uint("set_index", set_index, 8)
        _require_uint("way", way, 2)
        unknown = sorted(set(fields) - set(_LINE_FIELD_WIDTHS))
        if unknown:
            raise RequestValidationError(
                f"unknown array line field(s): {unknown}; "
                f"expected subset of {sorted(_LINE_FIELD_WIDTHS)}"
            )
        for name, value in fields.items():
            _require_uint(f"array line {name}", value, _LINE_FIELD_WIDTHS[name])
        return self.array.load(set_index, way, **fields)

    def set_array_line(self, set_index: int, way: int, **fields: int) -> ArrayLine:
        """Backward-compatible alias for preload_line()."""
        return self.preload_line(set_index, way, **fields)

    def clear_array(self) -> None:
        self.array.clear()

    def set_control(self, name: str, value: Any) -> None:
        if name not in _CONTROL_MAP:
            raise RequestValidationError(
                f"unknown control {name!r}; expected one of {sorted(_CONTROL_MAP)}"
            )
        raw = _CONTROL_MAP[name]
        spec = self.bundle.spec(raw)
        if spec.direction != "in" or raw == "clock":
            raise RequestValidationError(f"control {name!r} is not an input control")
        if isinstance(value, bool):
            value = int(value)
        _require_uint(f"control {name}", value, spec.width)
        self._input_overrides[raw] = int(value)

    def clear_control(self, name: str) -> None:
        if name not in _CONTROL_MAP:
            raise RequestValidationError(
                f"unknown control {name!r}; expected one of {sorted(_CONTROL_MAP)}"
            )
        self._input_overrides.pop(_CONTROL_MAP[name], None)

    def provide_refill_info(
        self,
        *,
        store_data: int,
        store_mask: int,
        miss_param: int,
        error_tl_denied: int,
        error_tl_corrupt: int,
        refill_latency: int,
    ) -> None:
        """Queue MissQueue refill_info to drive at the matching S2 cycle."""
        values = {
            "store_data": store_data,
            "store_mask": store_mask,
            "miss_param": miss_param,
            "error_tl_denied": error_tl_denied,
            "error_tl_corrupt": error_tl_corrupt,
            "refill_latency": refill_latency,
        }
        fields: dict[str, int] = {}
        for name in _REFILL_INFO_FIELDS:
            raw = f"io_refill_info_bits_{name}"
            spec = self.bundle.spec(raw)
            _require_uint(f"refill_info.{name}", values[name], spec.width)
            fields[name] = int(values[name])
        self._refill_info_queue.append(fields)

    def clear_refill_info(self) -> None:
        self._refill_info_queue.clear()
        self._refill_info_drive = None

    def set_faults(self, *names: str) -> None:
        self.faults = set(names)

    def clear_faults(self) -> None:
        self.faults.clear()

    def set_input(self, raw: str, value: int) -> None:
        spec = self.bundle.spec(raw)
        if spec.direction != "in" or raw == "clock":
            raise ValueError(f"{raw!r} is not a drivable non-clock input pin")
        _require_uint(f"input {raw}", value, spec.width)
        self._input_overrides[raw] = int(value)

    def clear_input(self, raw: str) -> None:
        self._input_overrides.pop(raw, None)
