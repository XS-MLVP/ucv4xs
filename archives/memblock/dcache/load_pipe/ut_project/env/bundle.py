"""Channel bundles and port ownership for the real exported LoadPipe ports.

This module maps logical channel fields onto the exact 146 top-level ports of
the generated `LoadPipe` RTL and the native `DUTLoadPipe` wrapper. It does not
invent default values for missing fields:

* every declared field must exist on the real DUT with the expected direction
  and width;
* a missing field, an unexpected direction/width, an unmapped exported port, a
  duplicate port assignment, a duplicate driver claim or a role conflict raises
  an explicit `BundleMappingError`;
* reads and writes require an existing field name and range-checked values;
* input pins have a single claimed driver and output pins a single claimed
  observer, so two components cannot silently drive or consume the same pin.

The layout follows `ut_project/docs/spec/design/LoadPipe.md` (port list and
OBS-001..OBS-013). Ports whose fields are not exported by the generated RTL are
not invented here; they remain observation gaps in the design spec.
"""

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Optional, Tuple


IN = "in"
OUT = "out"


class BundleMappingError(RuntimeError):
    """Base error for bundle mapping, width, direction or ownership failures."""


class MissingPortError(BundleMappingError):
    """A declared field has no matching exported port on the real DUT."""


class UnmappedPortError(BundleMappingError):
    """A real exported port is not assigned to any bundle."""


class DirectionMismatchError(BundleMappingError):
    """The exported port direction differs from the declared channel role."""


class WidthMismatchError(BundleMappingError):
    """The exported port width differs from the declared channel width."""


class UnknownFieldError(BundleMappingError):
    """A bundle field was requested that is not declared in the layout."""


class OwnershipError(BundleMappingError):
    """A driver/observer claim conflicts with existing ownership."""


@dataclass(frozen=True)
class PortSpec:
    field: str
    port: str
    direction: str
    width: int


def _spec(field: str, port: str, direction: str, width: int) -> PortSpec:
    return PortSpec(field, port, direction, width)


def _actual_pin(dut, port: str):
    if not hasattr(dut, port):
        raise MissingPortError(f"missing exported port '{port}' on real DUT")
    pin = getattr(dut, port)
    if not hasattr(pin, "mWidth") or not hasattr(pin, "mIOType"):
        raise BundleMappingError(
            f"attribute '{port}' is not an XData pin (no mWidth/mIOType)"
        )
    return pin


def _pin_width(pin, port: str) -> int:
    raw = int(getattr(pin, "mWidth", 0))
    if raw > 0:
        return raw
    # Picker/XData uses 0 for a scalar one-bit pin in the native wrapper.
    if raw == 0:
        return 1
    raise WidthMismatchError(f"invalid width metadata {raw} for port '{port}'")


def _pin_direction(pin, port: str) -> str:
    is_in = bool(pin.IsInIO()) if hasattr(pin, "IsInIO") else False
    is_out = bool(pin.IsOutIO()) if hasattr(pin, "IsOutIO") else False
    if is_in and not is_out:
        return IN
    if is_out and not is_in:
        return OUT
    raise DirectionMismatchError(
        f"port '{port}' is not a single-direction pin (in={is_in}, out={is_out})"
    )


def _repeat_specs(patterns: Iterable[Tuple[str, str, str, int]]) -> Tuple[PortSpec, ...]:
    result = []
    for field_fmt, port_fmt, direction, width in patterns:
        result.append(_spec(field_fmt, port_fmt, direction, width))
    return tuple(result)


class Bundle:
    """Base class for a disjoint group of logical fields over real DUT pins."""

    NAME = "bundle"
    SPECS: Tuple[PortSpec, ...] = ()

    def __init__(self, dut, ownership: Optional["PortOwnership"] = None):
        self._dut = dut
        self._ownership = ownership
        self._specs: Dict[str, PortSpec] = {}
        self._pins: Dict[str, object] = {}
        self._driver_claims: Dict[str, str] = {}
        self._observer_claims: Dict[str, str] = {}
        self._build_and_validate()

    def _build_and_validate(self):
        seen_ports = {}
        for spec in self.SPECS:
            if spec.field in self._specs:
                raise BundleMappingError(
                    f"{self.NAME}: duplicate logical field '{spec.field}'"
                )
            if spec.direction not in (IN, OUT):
                raise DirectionMismatchError(
                    f"{self.NAME}.{spec.field}: invalid declared direction "
                    f"'{spec.direction}'"
                )
            if spec.width <= 0:
                raise WidthMismatchError(
                    f"{self.NAME}.{spec.field}: invalid declared width {spec.width}"
                )
            if spec.port in seen_ports:
                raise BundleMappingError(
                    f"{self.NAME}: port '{spec.port}' assigned to both "
                    f"'{seen_ports[spec.port]}' and '{spec.field}'"
                )
            pin = _actual_pin(self._dut, spec.port)
            actual_dir = _pin_direction(pin, spec.port)
            if actual_dir != spec.direction:
                raise DirectionMismatchError(
                    f"{self.NAME}.{spec.field}: port '{spec.port}' direction "
                    f"{actual_dir} != declared {spec.direction}"
                )
            actual_width = _pin_width(pin, spec.port)
            if actual_width != spec.width:
                raise WidthMismatchError(
                    f"{self.NAME}.{spec.field}: port '{spec.port}' width "
                    f"{actual_width} != declared {spec.width}"
                )
            seen_ports[spec.port] = spec.field
            self._specs[spec.field] = spec
            self._pins[spec.field] = pin
        if not self._specs:
            raise BundleMappingError(f"{self.NAME}: empty bundle layout")

    @property
    def fields(self) -> Tuple[str, ...]:
        return tuple(self._specs)

    @property
    def ports(self) -> Tuple[str, ...]:
        return tuple(spec.port for spec in self._specs.values())

    def specs(self) -> Tuple[PortSpec, ...]:
        return tuple(self._specs.values())

    def spec(self, field: str) -> PortSpec:
        try:
            return self._specs[field]
        except KeyError:
            raise UnknownFieldError(
                f"{self.NAME}: unknown field '{field}' (available: "
                f"{', '.join(self.fields)})"
            ) from None

    def pin(self, field: str):
        self.spec(field)
        return self._pins[field]

    def read(self, field: str) -> int:
        """Read the live pin value for a declared field without defaulting."""
        pin = self.pin(field)
        return int(pin.value)

    def write(self, field: str, value: int, *, owner: Optional[str] = None) -> None:
        """Write an input field after ownership and range validation."""
        spec = self.spec(field)
        if spec.direction != IN:
            raise DirectionMismatchError(
                f"{self.NAME}.{field}: cannot drive output port '{spec.port}'"
            )
        claimed = self._driver_claims.get(field)
        if claimed is None:
            raise OwnershipError(
                f"{self.NAME}.{field}: input port '{spec.port}' has no driver claim"
            )
        if owner is not None and owner != claimed:
            raise OwnershipError(
                f"{self.NAME}.{field}: owner '{owner}' cannot drive port "
                f"'{spec.port}' claimed by '{claimed}'"
            )
        if not isinstance(value, int) or isinstance(value, bool):
            if isinstance(value, bool):
                value = int(value)
            else:
                raise BundleMappingError(
                    f"{self.NAME}.{field}: value must be int, got {type(value)}"
                )
        limit = 1 << spec.width
        if value < 0 or value >= limit:
            raise WidthMismatchError(
                f"{self.NAME}.{field}: value {value} outside {spec.width}-bit "
                f"range [0, {limit - 1}] for port '{spec.port}'"
            )
        pin = self._pins[field]
        pin.value = value

    def snapshot(self, fields: Optional[Iterable[str]] = None) -> Dict[str, int]:
        """Capture an immutable dict of declared fields from current pin values."""
        names = self.fields if fields is None else tuple(fields)
        return {name: self.read(name) for name in names}

    def claim(self, owner: str, fields: Optional[Iterable[str]] = None,
              *, role: str = "driver") -> Tuple[str, ...]:
        if not owner:
            raise OwnershipError(f"{self.NAME}: owner name must be non-empty")
        names = self.fields if fields is None else tuple(fields)
        if not names:
            raise OwnershipError(f"{self.NAME}: empty {role} claim")
        for field in names:
            spec = self.spec(field)
            if role == "driver":
                if spec.direction != IN:
                    raise OwnershipError(
                        f"{self.NAME}.{field}: driver claim on output port "
                        f"'{spec.port}' is a role conflict"
                    )
                existing = self._driver_claims.get(field)
                if existing is not None:
                    raise OwnershipError(
                        f"{self.NAME}.{field}: duplicate driver claim on port "
                        f"'{spec.port}' by '{existing}' and '{owner}'"
                    )
                self._driver_claims[field] = owner
                if self._ownership is not None:
                    self._ownership.add_writer(spec.port, spec.field, owner)
            elif role == "observer":
                if spec.direction != OUT:
                    raise OwnershipError(
                        f"{self.NAME}.{field}: observer claim on input port "
                        f"'{spec.port}' is a role conflict"
                    )
                existing = self._observer_claims.get(field)
                if existing is not None:
                    raise OwnershipError(
                        f"{self.NAME}.{field}: duplicate observer claim on port "
                        f"'{spec.port}' by '{existing}' and '{owner}'"
                    )
                self._observer_claims[field] = owner
                if self._ownership is not None:
                    self._ownership.add_observer(spec.port, spec.field, owner)
            else:
                raise OwnershipError(
                    f"{self.NAME}: unknown claim role '{role}'"
                )
        return names

    def driver_of(self, field: str) -> Optional[str]:
        self.spec(field)
        return self._driver_claims.get(field)

    def observer_of(self, field: str) -> Optional[str]:
        self.spec(field)
        return self._observer_claims.get(field)


class PortOwnership:
    """Project-wide claim table catching duplicate drivers/observers and conflicts."""

    def __init__(self):
        self._writers: Dict[str, Tuple[str, str]] = {}
        self._observers: Dict[str, Tuple[str, str]] = {}

    def add_writer(self, port: str, field: str, owner: str) -> None:
        if port in self._observers:
            other_owner, other_field = self._observers[port]
            raise OwnershipError(
                f"port '{port}' has role conflict: observer '{other_owner}' "
                f"({other_field}) vs driver '{owner}' ({field})"
            )
        if port in self._writers:
            other_owner, other_field = self._writers[port]
            raise OwnershipError(
                f"duplicate driver claim on port '{port}': '{other_owner}' "
                f"({other_field}) and '{owner}' ({field})"
            )
        self._writers[port] = (owner, field)

    def add_observer(self, port: str, field: str, owner: str) -> None:
        if port in self._writers:
            other_owner, other_field = self._writers[port]
            raise OwnershipError(
                f"port '{port}' has role conflict: driver '{other_owner}' "
                f"({other_field}) vs observer '{owner}' ({field})"
            )
        if port in self._observers:
            other_owner, other_field = self._observers[port]
            raise OwnershipError(
                f"duplicate observer claim on port '{port}': '{other_owner}' "
                f"({other_field}) and '{owner}' ({field})"
            )
        self._observers[port] = (owner, field)

    def writer_of(self, port: str) -> Optional[str]:
        entry = self._writers.get(port)
        return entry[0] if entry else None

    def observer_of(self, port: str) -> Optional[str]:
        entry = self._observers.get(port)
        return entry[0] if entry else None

    def missing_writers(self, input_ports: Iterable[str]) -> Tuple[str, ...]:
        return tuple(p for p in input_ports if p not in self._writers)

    def missing_observers(self, output_ports: Iterable[str]) -> Tuple[str, ...]:
        return tuple(p for p in output_ports if p not in self._observers)

    def duplicate_writers(self) -> Tuple[str, ...]:
        # Conflicts are rejected eagerly on add; kept for diagnostics/tests.
        return ()


# ---------------------------------------------------------------------------
# Disjoint channel layouts covering all 146 exported LoadPipe ports.
# ---------------------------------------------------------------------------

class ClockResetBundle(Bundle):
    NAME = "clock_reset"
    SPECS = (
        _spec("clock", "clock", IN, 1),
        _spec("reset", "reset", IN, 1),
    )


class RequestBundle(Bundle):
    NAME = "request"
    SPECS = (
        _spec("req_valid", "io_lsu_req_valid", IN, 1),
        _spec("req_cmd", "io_lsu_req_bits_cmd", IN, 5),
        _spec("req_vaddr", "io_lsu_req_bits_vaddr", IN, 50),
        _spec("req_vaddr_dup", "io_lsu_req_bits_vaddr_dup", IN, 50),
        _spec("req_mask", "io_lsu_req_bits_mask", IN, 16),
        _spec("req_instrtype", "io_lsu_req_bits_instrtype", IN, 4),
        _spec("req_lqIdx_flag", "io_lsu_req_bits_lqIdx_flag", IN, 1),
        _spec("req_lqIdx_value", "io_lsu_req_bits_lqIdx_value", IN, 7),
        _spec("load128Req", "io_load128Req", IN, 1),
        _spec("tag_read_ready", "io_tag_read_ready", IN, 1),
    )


class S0ReadBundle(Bundle):
    NAME = "s0_read"
    SPECS = (
        _spec("req_ready", "io_lsu_req_ready", OUT, 1),
        _spec("meta_read_valid", "io_meta_read_valid", OUT, 1),
        _spec("meta_read_idx", "io_meta_read_bits_idx", OUT, 8),
        _spec("tag_read_valid", "io_tag_read_valid", OUT, 1),
        _spec("tag_read_idx", "io_tag_read_bits_idx", OUT, 8),
    )


class S1ControlBundle(Bundle):
    NAME = "s1_control"
    SPECS = (
        _spec("s1_kill", "io_lsu_s1_kill", IN, 1),
        _spec("s2_kill", "io_lsu_s2_kill", IN, 1),
        _spec("s1_paddr_dup_lsu", "io_lsu_s1_paddr_dup_lsu", IN, 48),
        _spec("s1_paddr_dup_dcache", "io_lsu_s1_paddr_dup_dcache", IN, 48),
        _spec("banked_data_read_ready", "io_banked_data_read_ready", IN, 1),
    )


_ARRAY_RESPONSE_SPECS = []
for _w in range(4):
    _ARRAY_RESPONSE_SPECS.append(
        _spec(f"meta_resp_{_w}_coh_state", f"io_meta_resp_{_w}_coh_state", IN, 2)
    )
    _ARRAY_RESPONSE_SPECS.append(
        _spec(
            f"extra_meta_resp_{_w}_tl_denied",
            f"io_extra_meta_resp_{_w}_error_tl_denied",
            IN,
            1,
        )
    )
    _ARRAY_RESPONSE_SPECS.append(
        _spec(
            f"extra_meta_resp_{_w}_tl_corrupt",
            f"io_extra_meta_resp_{_w}_error_tl_corrupt",
            IN,
            1,
        )
    )
    _ARRAY_RESPONSE_SPECS.append(
        _spec(
            f"extra_meta_resp_{_w}_prefetch",
            f"io_extra_meta_resp_{_w}_prefetch",
            IN,
            3,
        )
    )
    _ARRAY_RESPONSE_SPECS.append(
        _spec(f"tag_resp_{_w}", f"io_tag_resp_{_w}", IN, 43)
    )
for _b in range(8):
    _ARRAY_RESPONSE_SPECS.append(
        _spec(
            f"banked_data_resp_{_b}_raw_data",
            f"io_banked_data_resp_{_b}_raw_data",
            IN,
            16,
        )
    )
_ARRAY_RESPONSE_SPECS.extend((
    _spec("read_correctable_delayed", "io_read_correctable_delayed", IN, 1),
    _spec("read_uncorrectable_delayed", "io_read_uncorrectable_delayed", IN, 1),
))


class ArrayResponseBundle(Bundle):
    NAME = "array_response"
    SPECS = tuple(_ARRAY_RESPONSE_SPECS)


class BankReadBundle(Bundle):
    NAME = "bank_read"
    SPECS = (
        _spec("bank_read_valid", "io_banked_data_read_valid", OUT, 1),
        _spec("way_en", "io_banked_data_read_bits_way_en", OUT, 4),
        _spec("addr", "io_banked_data_read_bits_addr", OUT, 48),
        _spec("addr_dup", "io_banked_data_read_bits_addr_dup", OUT, 48),
        _spec("bankMask", "io_banked_data_read_bits_bankMask", OUT, 32),
        _spec("lqIdx_flag", "io_banked_data_read_bits_lqIdx_flag", OUT, 1),
        _spec("lqIdx_value", "io_banked_data_read_bits_lqIdx_value", OUT, 7),
    )


class ResponseBundle(Bundle):
    NAME = "response"
    SPECS = (
        _spec("data", "io_lsu_resp_bits_data", OUT, 128),
        _spec("miss", "io_lsu_resp_bits_miss", OUT, 1),
        _spec("mshr_id", "io_lsu_resp_bits_mshr_id", OUT, 4),
        _spec("meta_prefetch", "io_lsu_resp_bits_meta_prefetch", OUT, 3),
        _spec("handled", "io_lsu_resp_bits_handled", OUT, 1),
        _spec("error_delayed", "io_lsu_resp_bits_error_delayed", OUT, 1),
        _spec("ecc_replay_delayed", "io_lsu_resp_bits_ecc_replay_delayed", OUT, 1),
        _spec(
            "tl_denied_delayed",
            "io_lsu_resp_bits_tl_error_delayed_tl_denied",
            OUT,
            1,
        ),
        _spec(
            "tl_corrupt_delayed",
            "io_lsu_resp_bits_tl_error_delayed_tl_corrupt",
            OUT,
            1,
        ),
    )


class ConflictBundle(Bundle):
    NAME = "conflict"
    SPECS = (
        _spec("bank_conflict_slow", "io_bank_conflict_slow", IN, 1),
        _spec("rr_bank_conflict_slow", "io_rr_bank_conflict_slow", IN, 1),
        _spec("s2_bank_conflict", "io_lsu_s2_bank_conflict", OUT, 1),
        _spec("s2_rr_bank_conflict", "io_lsu_s2_rr_bank_conflict", OUT, 1),
        _spec("s2_mq_nack", "io_lsu_s2_mq_nack", OUT, 1),
    )


class MtrackBundle(Bundle):
    NAME = "mtrack"
    SPECS = (
        _spec("s0_valid", "io_mtrack_s0_valid", OUT, 1),
        _spec("s0_vaddr", "io_mtrack_s0_vaddr", OUT, 50),
        _spec("s2_valid", "io_mtrack_s2_valid", OUT, 1),
        _spec("s2_vaddr", "io_mtrack_s2_bits_vaddr", OUT, 50),
        _spec("s2_way", "io_mtrack_s2_bits_way", OUT, 4),
    )


class SpecBundle(Bundle):
    NAME = "spec"
    SPECS = (
        _spec("specmiss", "io_specmiss", IN, 1),
        _spec("mshr_full", "io_mshr_full", IN, 1),
        _spec("grant_valid", "io_spec_query_grant_valid", IN, 1),
        _spec("grant_bits", "io_spec_query_grant_bits", IN, 4),
        _spec("query_valid", "io_spec_query_req_valid", OUT, 1),
        _spec("query_vaddr", "io_spec_query_req_bits_vaddr", OUT, 50),
        _spec("query_paddr", "io_spec_query_req_bits_paddr", OUT, 48),
        _spec("query_grow", "io_spec_query_req_bits_grow", OUT, 2),
    )


class MissChannelBundle(Bundle):
    NAME = "miss_channel"
    SPECS = (
        _spec("miss_req_ready", "io_miss_req_ready", IN, 1),
        _spec("miss_resp_id", "io_miss_resp_id", IN, 4),
        _spec("miss_resp_handled", "io_miss_resp_handled", IN, 1),
        _spec("wbq_block_miss_req", "io_wbq_block_miss_req", IN, 1),
        _spec("occupy_fail", "io_occupy_fail", IN, 1),
        _spec("miss_req_valid", "io_miss_req_valid", OUT, 1),
        _spec("miss_source", "io_miss_req_bits_source", OUT, 4),
        _spec("miss_cmd", "io_miss_req_bits_cmd", OUT, 5),
        _spec("miss_addr", "io_miss_req_bits_addr", OUT, 48),
        _spec("miss_vaddr", "io_miss_req_bits_vaddr", OUT, 50),
        _spec("miss_vaddrAlias", "io_miss_req_bits_vaddrAlias", OUT, 2),
        _spec("miss_vaddrSet", "io_miss_req_bits_vaddrSet", OUT, 8),
        _spec("miss_req_coh_state", "io_miss_req_bits_req_coh_state", OUT, 2),
        _spec("miss_id", "io_miss_req_bits_id", OUT, 6),
        _spec("miss_isBtoT", "io_miss_req_bits_isBtoT", OUT, 1),
        _spec("miss_occupy_way", "io_miss_req_bits_occupy_way", OUT, 4),
        _spec("miss_cancel", "io_miss_req_bits_cancel", OUT, 1),
        _spec("miss_isSpecMiss", "io_miss_req_bits_isSpecMiss", OUT, 1),
        _spec("wbq_conflict_check_valid", "io_wbq_conflict_check_valid", OUT, 1),
        _spec("wbq_conflict_check_bits", "io_wbq_conflict_check_bits", OUT, 48),
        _spec("replace_access_valid", "io_replace_access_valid", OUT, 1),
        _spec("replace_access_set", "io_replace_access_bits_set", OUT, 8),
        _spec("replace_access_way", "io_replace_access_bits_way", OUT, 2),
        _spec("occupy_set", "io_occupy_set", OUT, 8),
    )


class EvictBundle(Bundle):
    NAME = "evict"
    SPECS = (
        _spec("tag_evict_valid", "io_tag_evict_valid", OUT, 1),
        _spec("tag_evict_addr", "io_tag_evict_bits_addr", OUT, 48),
        _spec("tag_evict_vaddr", "io_tag_evict_bits_vaddr", OUT, 50),
        _spec("tag_evict_way_en", "io_tag_evict_bits_way_en", OUT, 4),
        _spec("data_evict_valid", "io_data_evict_valid", OUT, 1),
        _spec("data_evict_addr", "io_data_evict_bits_addr", OUT, 48),
        _spec("data_evict_vaddr", "io_data_evict_bits_vaddr", OUT, 50),
        _spec("data_evict_way_en", "io_data_evict_bits_way_en", OUT, 4),
        _spec("data_evict_clean_only", "io_data_evict_bits_clean_only", OUT, 1),
    )


class FlagWriteBundle(Bundle):
    NAME = "flag_write"
    SPECS = (
        _spec("access_flag_write_valid", "io_access_flag_write_valid", OUT, 1),
        _spec("access_flag_write_idx", "io_access_flag_write_bits_idx", OUT, 8),
        _spec("access_flag_write_way_en", "io_access_flag_write_bits_way_en", OUT, 4),
        _spec("prefetch_flag_write_valid", "io_prefetch_flag_write_valid", OUT, 1),
        _spec("prefetch_flag_write_idx", "io_prefetch_flag_write_bits_idx", OUT, 8),
        _spec(
            "prefetch_flag_write_way_en",
            "io_prefetch_flag_write_bits_way_en",
            OUT,
            4,
        ),
        _spec("latency_flag_write_valid", "io_latency_flag_write_valid", OUT, 1),
        _spec("latency_flag_write_idx", "io_latency_flag_write_bits_idx", OUT, 8),
        _spec(
            "latency_flag_write_way_en",
            "io_latency_flag_write_bits_way_en",
            OUT,
            4,
        ),
    )


_BYPASS_SPECS = [
    _spec("counter_filter_query_resp", "io_counter_filter_query_resp", IN, 1),
    _spec("prefetch_stat_total_prefetch", "io_prefetch_stat_total_prefetch", OUT, 1),
    _spec(
        "prefetch_stat_pf_late_in_cache",
        "io_prefetch_stat_pf_late_in_cache",
        OUT,
        1,
    ),
    _spec(
        "prefetch_stat_hit_pf_in_cache",
        "io_prefetch_stat_hit_pf_in_cache",
        OUT,
        1,
    ),
    _spec("prefetch_stat_hit_source", "io_prefetch_stat_hit_source", OUT, 3),
    _spec(
        "counter_filter_query_req_valid",
        "io_counter_filter_query_req_valid",
        OUT,
        1,
    ),
    _spec(
        "counter_filter_query_req_idx",
        "io_counter_filter_query_req_bits_idx",
        OUT,
        8,
    ),
    _spec(
        "counter_filter_query_req_way",
        "io_counter_filter_query_req_bits_way",
        OUT,
        2,
    ),
    _spec("counter_filter_enq_valid", "io_counter_filter_enq_valid", OUT, 1),
    _spec("counter_filter_enq_idx", "io_counter_filter_enq_bits_idx", OUT, 8),
    _spec("counter_filter_enq_way", "io_counter_filter_enq_bits_way", OUT, 2),
]
for _p in range(7):
    _BYPASS_SPECS.append(_spec(f"perf_{_p}_value", f"io_perf_{_p}_value", OUT, 6))


class BypassBundle(Bundle):
    NAME = "bypass"
    SPECS = tuple(_BYPASS_SPECS)


CHANNEL_BUNDLES = (
    ("clock_reset", ClockResetBundle),
    ("request", RequestBundle),
    ("s0_read", S0ReadBundle),
    ("s1_control", S1ControlBundle),
    ("array_response", ArrayResponseBundle),
    ("bank_read", BankReadBundle),
    ("response", ResponseBundle),
    ("conflict", ConflictBundle),
    ("mtrack", MtrackBundle),
    ("spec", SpecBundle),
    ("miss_channel", MissChannelBundle),
    ("evict", EvictBundle),
    ("flag_write", FlagWriteBundle),
    ("bypass", BypassBundle),
)


def instantiate_bundles(dut, ownership: Optional[PortOwnership] = None) -> Dict[str, Bundle]:
    """Instantiate all channel bundles and verify a complete disjoint partition."""
    bundles: Dict[str, Bundle] = {}
    assigned: Dict[str, str] = {}
    for name, cls in CHANNEL_BUNDLES:
        bundle = cls(dut, ownership=ownership)
        if name in bundles:
            raise BundleMappingError(f"duplicate bundle name '{name}'")
        for spec in bundle.specs():
            if spec.port in assigned:
                raise BundleMappingError(
                    f"port '{spec.port}' assigned to both '{assigned[spec.port]}' "
                    f"and '{name}'"
                )
            assigned[spec.port] = f"{name}.{spec.field}"
        bundles[name] = bundle

    # Enumerate real XData pins exported by the native wrapper without
    # assuming the layout above is complete.
    actual_ports = {}
    for attr_name, value in vars(dut).items():
        if hasattr(value, "mWidth") and hasattr(value, "mIOType"):
            actual_ports[attr_name] = value
    missing = sorted(set(actual_ports) - set(assigned))
    if missing:
        raise UnmappedPortError(
            "exported LoadPipe ports missing from bundle layout: "
            + ", ".join(missing)
        )
    unknown = sorted(set(assigned) - set(actual_ports))
    if unknown:
        raise MissingPortError(
            "bundle layout references absent LoadPipe ports: " + ", ".join(unknown)
        )
    if len(actual_ports) != len(assigned):
        raise BundleMappingError(
            f"port partition mismatch: actual={len(actual_ports)} "
            f"assigned={len(assigned)}"
        )
    return bundles
