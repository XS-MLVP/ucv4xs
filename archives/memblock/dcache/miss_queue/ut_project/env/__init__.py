"""MissQueue Toffee verification environment.

This module owns the binding between the real exported MissQueue ports and
Toffee :class:`Bundle` objects.  Every expected port is declared with its
direction and bit width, checked against the live `DUTMissQueue` instance, and
claimed by exactly one bundle.  Missing ports, direction/width mismatches,
duplicate ownership and unmapped exported ports raise explicit errors; no
field is ever filled with a default zero.

Responsibilities are split by channel rather than by test case:

* input bundles (`direction="in"`) are eligible for exactly one driver claim;
* output bundles (`direction="out"`) are sampled by the monitor/scoreboard path;
* clock/reset belongs to the harness control bundle.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Iterator, Mapping, Sequence

from toffee import Bundle, Field
from toffee.signals import signal_identity, signal_width

__all__ = [
    "PortBindingError",
    "PortOwnershipError",
    "FieldSpec",
    "BundleSpec",
    "BUNDLE_SPECS",
    "MissQueueBundles",
    "PortOwnershipLedger",
    "build_bundles",
    "MissQueueEnv",
    "ProtocolChecker",
    "CheckerError",
    "AcquireEvent",
    "FinishEvent",
    "InstallEvent",
    "RefillEvent",
    "EnvTimeoutError",
    "EnvLifecycleError",
    "InputBundleDriver",
    "QueryPortDriver",
    "QueryRequest",
    "QueryAccept",
    "GrantBeat",
    "MainPipeResponse",
    "S2Info",
    "S3Info",
    "CmoRequest",
    "ProbeRequest",
    "StoreBlockRequest",
    "TransactionValidationError",
    "SOURCE_LOAD",
    "SOURCE_STORE",
    "SOURCE_AMO",
    "GRANT_OPCODE",
    "GRANT_DATA_OPCODE",
    "CBO_ACK_OPCODE",
    "ACQUIRE_BLOCK_OPCODE",
    "ACQUIRE_PERM_OPCODE",
    "CMO_OPCODE_CLEAN",
    "CMO_OPCODE_FLUSH",
    "CMO_OPCODE_INVAL",
    "QUERY_COMMON_FIELDS",
    "QUERY_PORT0_FIELDS",
    "QUERY_OTHER_FIELDS",
    "QUERY_REQUIRED_FIELDS",
    "MINIMAL_LEGAL_LOAD_ADDR",
    "MINIMAL_LEGAL_LOAD_VADDR",
    "MINIMAL_LEGAL_LOAD_REQUEST_ID",
    "MINIMAL_LEGAL_GRANT_SINK",
    "make_minimal_load_request",
    "expected_acquire_fields",
    "expected_install_fields",
    "expected_finish_fields",
]

_RESERVED_FIELD_NAMES = frozenset(
    {"drive", "fields", "items", "keys", "leaves", "sample", "values", "compile_sampler"}
)


class PortBindingError(ValueError):
    """A declared port field does not match the real exported DUT interface."""


class PortOwnershipError(PortBindingError):
    """Two owners claim the same physical DUT signal."""


@dataclass(frozen=True)
class FieldSpec:
    """One physical DUT port required by a channel bundle."""

    name: str
    port: str
    direction: str  # "in" or "out" as seen from the DUT
    width: int

    def __post_init__(self) -> None:
        if self.direction not in ("in", "out"):
            raise ValueError(f"direction must be 'in' or 'out', got {self.direction!r}")
        if self.width <= 0:
            raise ValueError(f"field {self.name!r} width must be positive")


@dataclass(frozen=True)
class BundleSpec:
    """Declarative specification for one channel bundle."""

    name: str
    owner: str
    direction: str
    fields: tuple[FieldSpec, ...]

    def __post_init__(self) -> None:
        if self.direction not in ("in", "out"):
            raise ValueError(f"direction must be 'in' or 'out', got {self.direction!r}")
        if not self.fields:
            raise ValueError(f"bundle {self.name!r} requires at least one field")
        for field in self.fields:
            if field.direction != self.direction:
                raise ValueError(
                    f"bundle {self.name!r} direction {self.direction!r} conflicts with "
                    f"field {field.name!r} direction {field.direction!r}"
                )


def _fields(prefix: str, rows: Iterable[tuple[str, str, str, int]]) -> tuple[FieldSpec, ...]:
    return tuple(FieldSpec(name, prefix + suffix, direction, width) for name, suffix, direction, width in rows)


def _bundle_specs() -> tuple[BundleSpec, ...]:
    specs: list[BundleSpec] = []

    def add(name: str, owner: str, direction: str, fields: Iterable[FieldSpec]) -> None:
        specs.append(BundleSpec(name=name, owner=owner, direction=direction, fields=tuple(fields)))

    # ------------------------------------------------------------------
    # Clock and reset: owned by the harness/Execution, never by a driver.
    # ------------------------------------------------------------------
    add(
        "control",
        "env.harness",
        "in",
        (
            FieldSpec("clock", "clock", "in", 1),
            FieldSpec("reset", "reset", "in", 1),
        ),
    )

    # ------------------------------------------------------------------
    # queryMQ request ports 0..3 and their observable responses.
    # Port 0 carries store/AMO payload and has no exported io_resp_0.
    # ------------------------------------------------------------------
    query_common = [
        ("valid", "req_valid", "in", 1),
        ("source", "req_bits_source", "in", 4),
        ("cmd", "req_bits_cmd", "in", 5),
        ("addr", "req_bits_addr", "in", 48),
        ("vaddr", "req_bits_vaddr", "in", 50),
        ("vaddr_alias", "req_bits_vaddrAlias", "in", 2),
        ("vaddr_set", "req_bits_vaddrSet", "in", 8),
        ("coh_state", "req_bits_req_coh_state", "in", 2),
        ("request_id", "req_bits_id", "in", 6),
        ("is_btot", "req_bits_isBtoT", "in", 1),
        ("occupy_way", "req_bits_occupy_way", "in", 4),
        ("cancel", "req_bits_cancel", "in", 1),
    ]
    query0_extra = [
        ("pf_source", "req_bits_pf_source", "in", 3),
        ("full_overwrite", "req_bits_full_overwrite", "in", 1),
        ("word_idx", "req_bits_word_idx", "in", 3),
        ("amo_data", "req_bits_amo_data", "in", 128),
        ("amo_mask", "req_bits_amo_mask", "in", 16),
        ("amo_cmp", "req_bits_amo_cmp", "in", 128),
        ("store_data", "req_bits_store_data", "in", 512),
        ("store_mask", "req_bits_store_mask", "in", 64),
    ]
    query_other_extra = [("is_spec_miss", "req_bits_isSpecMiss", "in", 1)]
    for port in range(4):
        extra = query0_extra if port == 0 else query_other_extra
        add(
            f"query_req_{port}",
            f"driver.queryMQ_{port}",
            "in",
            _fields(f"io_queryMQ_{port}_", query_common + extra),
        )
        out_fields = [FieldSpec("ready", f"io_queryMQ_{port}_ready", "out", 1)]
        if port >= 1:
            out_fields.extend(
                (
                    FieldSpec("resp_id", f"io_resp_{port}_id", "out", 4),
                    FieldSpec("resp_handled", f"io_resp_{port}_handled", "out", 1),
                )
            )
        add(f"query_out_{port}", f"monitor.queryMQ_{port}", "out", out_fields)

    # ------------------------------------------------------------------
    # CMO request/response channels.
    # ------------------------------------------------------------------
    add(
        "cmo_req_in",
        "driver.cmo",
        "in",
        (
            FieldSpec("valid", "io_cmo_req_valid", "in", 1),
            FieldSpec("opcode", "io_cmo_req_bits_opcode", "in", 3),
            FieldSpec("address", "io_cmo_req_bits_address", "in", 64),
        ),
    )
    add("cmo_req_out", "monitor.cmo", "out", (FieldSpec("ready", "io_cmo_req_ready", "out", 1),))
    add("cmo_resp_in", "driver.cmo_resp", "in", (FieldSpec("ready", "io_cmo_resp_ready", "in", 1),))
    add(
        "cmo_resp_out",
        "monitor.cmo",
        "out",
        (
            FieldSpec("valid", "io_cmo_resp_valid", "out", 1),
            FieldSpec("denied", "io_cmo_resp_bits_denied", "out", 1),
            FieldSpec("corrupt", "io_cmo_resp_bits_corrupt", "out", 1),
        ),
    )

    # ------------------------------------------------------------------
    # Out-of-domain speculative/prefetch request/grant fabric (bypass).
    # ------------------------------------------------------------------
    for index in range(3):
        add(
            f"spec_query_req_in_{index}",
            f"env.oos.spec_query_{index}",
            "in",
            _fields(
                f"io_spec_query_{index}_",
                (
                    ("valid", "req_valid", "in", 1),
                    ("vaddr", "req_bits_vaddr", "in", 50),
                    ("paddr", "req_bits_paddr", "in", 48),
                    ("grow", "req_bits_grow", "in", 2),
                ),
            ),
        )
        add(
            f"spec_query_grant_out_{index}",
            f"monitor.oos.spec_query_{index}",
            "out",
            (
                FieldSpec("valid", f"io_spec_query_{index}_grant_valid", "out", 1),
                FieldSpec("bits", f"io_spec_query_{index}_grant_bits", "out", 4),
            ),
        )
        add(
            f"spec_fabric_candidate_ready_in_{index}",
            f"env.oos.spec_fabric_{index}",
            "in",
            (FieldSpec("ready", f"io_spec_fabric_candidate_{index}_ready", "in", 1),),
        )
        add(
            f"spec_fabric_candidate_out_{index}",
            f"monitor.oos.spec_fabric_{index}",
            "out",
            _fields(
                f"io_spec_fabric_candidate_{index}_",
                (
                    ("valid", "valid", "out", 1),
                    ("vaddr", "bits_vaddr", "out", 50),
                    ("paddr", "bits_paddr", "out", 48),
                    ("grow", "bits_grow", "out", 2),
                    ("id", "bits_id", "out", 4),
                    ("alias", "bits_alias", "out", 50),
                    ("prefetch", "bits_prefetch", "out", 1),
                    ("channel", "bits_channel", "out", 2),
                ),
            ),
        )
        add(
            f"spec_fabric_resolve_out_{index}",
            f"monitor.oos.spec_fabric_{index}",
            "out",
            _fields(
                f"io_spec_fabric_resolve_{index}_",
                (
                    ("valid", "valid", "out", 1),
                    ("id", "bits_id", "out", 4),
                    ("commit", "bits_commit", "out", 1),
                ),
            ),
        )

    # ------------------------------------------------------------------
    # L2 A/D/E channels: two independent channels selected by addr[6].
    # ------------------------------------------------------------------
    for channel in range(2):
        add(
            f"acquire_ready_in_{channel}",
            f"responder.acquire_{channel}",
            "in",
            (FieldSpec("ready", f"io_mem_acquire_{channel}_ready", "in", 1),),
        )
        add(
            f"acquire_out_{channel}",
            f"monitor.acquire_{channel}",
            "out",
            _fields(
                f"io_mem_acquire_{channel}_",
                (
                    ("valid", "valid", "out", 1),
                    ("opcode", "bits_opcode", "out", 4),
                    ("param", "bits_param", "out", 3),
                    ("size", "bits_size", "out", 3),
                    ("source", "bits_source", "out", 6),
                    ("address", "bits_address", "out", 48),
                    ("user_alias", "bits_user_alias", "out", 2),
                    ("user_vaddr", "bits_user_vaddr", "out", 44),
                    ("user_req_source", "bits_user_reqSource", "out", 5),
                    ("user_need_hint", "bits_user_needHint", "out", 1),
                ),
            ),
        )
        add(
            f"grant_in_{channel}",
            f"responder.grant_{channel}",
            "in",
            _fields(
                f"io_mem_grant_{channel}_",
                (
                    ("valid", "valid", "in", 1),
                    ("opcode", "bits_opcode", "in", 4),
                    ("param", "bits_param", "in", 2),
                    ("size", "bits_size", "in", 3),
                    ("source", "bits_source", "in", 6),
                    ("sink", "bits_sink", "in", 10),
                    ("denied", "bits_denied", "in", 1),
                    ("data", "bits_data", "in", 256),
                    ("corrupt", "bits_corrupt", "in", 1),
                ),
            ),
        )
        add(
            f"grant_ready_out_{channel}",
            f"monitor.grant_{channel}",
            "out",
            (FieldSpec("ready", f"io_mem_grant_{channel}_ready", "out", 1),),
        )
        add(
            f"finish_ready_in_{channel}",
            f"responder.finish_{channel}",
            "in",
            (FieldSpec("ready", f"io_mem_finish_{channel}_ready", "in", 1),),
        )
        add(
            f"finish_out_{channel}",
            f"monitor.finish_{channel}",
            "out",
            (
                FieldSpec("valid", f"io_mem_finish_{channel}_valid", "out", 1),
                FieldSpec("sink", f"io_mem_finish_{channel}_bits_sink", "out", 10),
            ),
        )
        add(
            f"l2_hint_in_{channel}",
            f"driver.l2_hint_{channel}",
            "in",
            (FieldSpec("valid", f"io_l2_hint_{channel}_valid", "in", 1),
             FieldSpec("source_id", f"io_l2_hint_{channel}_bits_sourceId", "in", 4)),
        )

    # ------------------------------------------------------------------
    # MainPipe install request, response acknowledgement and info stages.
    # ------------------------------------------------------------------
    add(
        "main_pipe_req_ready_in",
        "responder.main_pipe",
        "in",
        (FieldSpec("ready", "io_main_pipe_req_ready", "in", 1),),
    )
    add(
        "main_pipe_req_out",
        "monitor.main_pipe",
        "out",
        _fields(
            "io_main_pipe_req_",
            (
                ("valid", "valid", "out", 1),
                ("miss_id", "bits_miss_id", "out", 4),
                ("occupy_way", "bits_occupy_way", "out", 4),
                ("miss_fail_cause_evict_btot", "bits_miss_fail_cause_evict_btot", "out", 1),
                ("source", "bits_source", "out", 4),
                ("cmd", "bits_cmd", "out", 5),
                ("vaddr", "bits_vaddr", "out", 50),
                ("addr", "bits_addr", "out", 48),
                ("word_idx", "bits_word_idx", "out", 3),
                ("amo_data", "bits_amo_data", "out", 128),
                ("amo_mask", "bits_amo_mask", "out", 16),
                ("amo_cmp", "bits_amo_cmp", "out", 128),
                ("pf_source", "bits_pf_source", "out", 3),
                ("access", "bits_access", "out", 1),
                ("request_id", "bits_id", "out", 6),
            ),
        ),
    )
    add(
        "main_pipe_resp_in",
        "driver.main_pipe_resp",
        "in",
        _fields(
            "io_main_pipe_resp_",
            (
                ("valid", "valid", "in", 1),
                ("miss_id", "bits_miss_id", "in", 4),
                ("ack_miss_queue", "bits_ack_miss_queue", "in", 1),
            ),
        ),
    )
    add(
        "mainpipe_info_s2_in",
        "driver.mainpipe_info_s2",
        "in",
        _fields(
            "io_mainpipe_info_s2_",
            (
                ("valid", "valid", "in", 1),
                ("miss_id", "miss_id", "in", 4),
                ("replay_to_mq", "replay_to_mq", "in", 1),
                ("evict_btot_way", "evict_BtoT_way", "in", 1),
                ("next_evict_way", "next_evict_way", "in", 4),
            ),
        ),
    )
    add(
        "mainpipe_info_s3_in",
        "driver.mainpipe_info_s3",
        "in",
        _fields(
            "io_mainpipe_info_s3_",
            (
                ("valid", "valid", "in", 1),
                ("miss_id", "miss_id", "in", 4),
                ("refill_resp", "refill_resp", "in", 1),
                ("replay_to_mq", "replay_to_mq", "in", 1),
            ),
        ),
    )
    add(
        "refill_info_out",
        "monitor.refill_info",
        "out",
        _fields(
            "io_refill_info_",
            (
                ("valid", "valid", "out", 1),
                ("store_data", "bits_store_data", "out", 512),
                ("store_mask", "bits_store_mask", "out", 64),
                ("miss_param", "bits_miss_param", "out", 2),
                ("error_denied", "bits_error_tl_denied", "out", 1),
                ("error_corrupt", "bits_error_tl_corrupt", "out", 1),
                ("refill_latency", "bits_refill_latency", "out", 16),
            ),
        ),
    )

    # ------------------------------------------------------------------
    # probe / replace / store_block blocking interfaces.
    # ------------------------------------------------------------------
    add(
        "probe_in",
        "driver.probe",
        "in",
        _fields(
            "io_probe_req_",
            (
                ("addr", "bits_addr", "in", 48),
                ("vaddr", "bits_vaddr", "in", 50),
            ),
        ),
    )
    add("probe_out", "monitor.probe", "out", (FieldSpec("block", "io_probe_block", "out", 1),))
    add(
        "replace_in",
        "driver.replace",
        "in",
        _fields(
            "io_replace_req_",
            (
                ("addr", "bits_addr", "in", 48),
                ("vaddr", "bits_vaddr", "in", 50),
            ),
        ),
    )
    add("replace_out", "monitor.replace", "out", (FieldSpec("block", "io_replace_block", "out", 1),))
    add(
        "store_block_in",
        "driver.store_block",
        "in",
        _fields(
            "io_store_block_req_",
            (
                ("valid", "valid", "in", 1),
                ("addr", "bits_addr", "in", 48),
            ),
        ),
    )
    add(
        "store_block_out",
        "monitor.store_block",
        "out",
        (FieldSpec("block", "io_store_block_block", "out", 1),),
    )

    # ------------------------------------------------------------------
    # Capacity / BtoT / WBQ state ports.
    # ------------------------------------------------------------------
    add(
        "capacity_in",
        "driver.capacity",
        "in",
        (
            FieldSpec("evict_set", "io_evict_set", "in", 8),
            FieldSpec("occupy_set_0", "io_occupy_set_0", "in", 8),
            FieldSpec("occupy_set_1", "io_occupy_set_1", "in", 8),
            FieldSpec("occupy_set_2", "io_occupy_set_2", "in", 8),
        ),
    )
    add(
        "wbq_block_in",
        "driver.wbq_block",
        "in",
        tuple(
            FieldSpec(f"wbq_block_miss_req_{port}", f"io_wbq_block_miss_req_{port}", "in", 1)
            for port in range(4)
        ),
    )
    add(
        "capacity_out",
        "monitor.capacity",
        "out",
        (
            FieldSpec("btot_ways_for_set", "io_btot_ways_for_set", "out", 4),
            FieldSpec("occupy_fail_0", "io_occupy_fail_0", "out", 1),
            FieldSpec("occupy_fail_1", "io_occupy_fail_1", "out", 1),
            FieldSpec("occupy_fail_2", "io_occupy_fail_2", "out", 1),
            FieldSpec("full", "io_full", "out", 1),
        ),
    )

    # ------------------------------------------------------------------
    # Out-of-domain store-to-load forwarding channels.
    # ------------------------------------------------------------------
    for index in range(3):
        add(
            f"forward_in_{index}",
            f"driver.forward_{index}",
            "in",
            _fields(
                f"io_forward_{index}_",
                (
                    ("s0_req_valid", "s0Req_valid", "in", 1),
                    ("s0_req_mshr_id", "s0Req_bits_mshrId", "in", 4),
                    ("s1_req_paddr", "s1Req_paddr", "in", 48),
                ),
            ),
        )
        forward_rows: list[tuple[str, str, str, int]] = [("valid", "s2Resp_valid", "out", 1)]
        forward_rows.extend(
            (f"forward_data_{byte}", f"s2Resp_bits_forwardData_{byte}", "out", 8)
            for byte in range(16)
        )
        forward_rows.extend(
            (f"forward_mask_{byte}", f"s2Resp_bits_forwardMask_{byte}", "out", 1)
            for byte in range(16)
        )
        forward_rows.extend(
            (
                ("denied", "s2Resp_bits_denied", "out", 1),
                ("corrupt", "s2Resp_bits_corrupt", "out", 1),
            )
        )
        add(
            f"forward_out_{index}",
            f"monitor.forward_{index}",
            "out",
            _fields(f"io_forward_{index}_", forward_rows),
        )
        add(
            f"forward_addr_match_out_{index}",
            f"monitor.forward_{index}",
            "out",
            (FieldSpec("s1_paddr_match", f"io_forwardS1PAddrMatch_{index}", "out", 1),),
        )
        add(
            f"forward_stdata_in_{index}",
            f"driver.forward_stData_{index}",
            "in",
            _fields(
                f"io_forward_stData_{index}_",
                (
                    ("s0_req_valid", "s0Req_valid", "in", 1),
                    ("s1_req_paddr", "s1Req_paddr", "in", 48),
                ),
            ),
        )

    # ------------------------------------------------------------------
    # Remaining status, WFI and performance ports.
    # ------------------------------------------------------------------
    add(
        "l2_pf_store_only_in",
        "driver.l2_pf_store_only",
        "in",
        (FieldSpec("l2_pf_store_only", "io_l2_pf_store_only", "in", 1),),
    )
    add(
        "status_out",
        "monitor.status",
        "out",
        (
            FieldSpec("mshr_store_empty", "io_mshr_store_empty", "out", 1),
            FieldSpec("prefetch_pf_late_in_mshr", "io_prefetch_stat_pf_late_in_mshr", "out", 1),
            FieldSpec("prefetch_pf_source", "io_prefetch_stat_pf_source", "out", 3),
            FieldSpec("l1_miss", "io_l1Miss", "out", 1),
            FieldSpec("wfi_wfi_safe", "io_wfi_wfiSafe", "out", 1),
        ),
    )
    add(
        "wfi_wfi_req_in",
        "driver.wfi",
        "in",
        (FieldSpec("wfi_wfi_req", "io_wfi_wfiReq", "in", 1),),
    )
    add(
        "perf_out",
        "monitor.perf",
        "out",
        tuple(FieldSpec(f"perf_value_{index}", f"io_perf_{index}_value", "out", 6) for index in range(5)),
    )

    return tuple(specs)


BUNDLE_SPECS: tuple[BundleSpec, ...] = _bundle_specs()


def _actual_pins(dut: Any) -> Mapping[str, Any]:
    """Return the physical exported pins of a real DUT wrapper instance."""
    pins: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if name.startswith("_"):
            continue
        if callable(getattr(value, "IsOutIO", None)) and callable(getattr(value, "W", None)):
            pins[name] = value
    return MappingProxyType(pins)


def _validate_field_name(bundle: str, name: str) -> None:
    if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
        raise PortBindingError(f"bundle {bundle!r} has invalid field name {name!r}")
    if name in _RESERVED_FIELD_NAMES:
        raise PortBindingError(f"bundle {bundle!r} uses reserved toffee Bundle field name {name!r}")


class MissQueueBundles:
    """Validated Toffee Bundle map for the real exported MissQueue ports.

    Construction fails loudly on any mismatch between the declared channel
    schema and the live DUT wrapper:

    * missing declared port (no silent zero fill);
    * direction mismatch against `XData.IsOutIO()`;
    * width mismatch against `signal_width()`;
    * duplicate ownership of one physical signal;
    * an exported DUT pin not covered by any bundle.
    """

    def __init__(self, dut: Any, specs: Sequence[BundleSpec] | None = None) -> None:
        self.dut = dut
        self._specs: dict[str, BundleSpec] = {}
        self._bundles: dict[str, Bundle] = {}
        self._signals: dict[str, Mapping[str, Any]] = {}
        self._leaf_owner: dict[Any, tuple[str, str, str]] = {}
        self._port_owner: dict[str, tuple[str, str, str]] = {}
        self._build(_bundle_specs() if specs is None else specs)

    def _build(self, specs: Sequence[BundleSpec]) -> None:
        actual_pins = _actual_pins(self.dut)
        if not actual_pins:
            raise PortBindingError("DUT exposes no physical pins; cannot bind bundles")

        for spec in specs:
            if spec.name in self._specs:
                raise PortBindingError(f"duplicate bundle name {spec.name!r}")
            self._specs[spec.name] = spec
            schema: dict[str, Field[Any]] = {}
            signals: dict[str, Any] = {}
            for field in spec.fields:
                _validate_field_name(spec.name, field.name)
                if field.name in schema:
                    raise PortBindingError(
                        f"bundle {spec.name!r} declares duplicate field {field.name!r}"
                    )
                if field.port not in actual_pins:
                    raise PortBindingError(
                        f"{spec.name}.{field.name}: missing DUT port {field.port!r}"
                    )
                signal = actual_pins[field.port]
                actual_direction = "out" if bool(signal.IsOutIO()) else "in"
                if actual_direction != field.direction:
                    raise PortBindingError(
                        f"{spec.name}.{field.name}: direction mismatch for {field.port!r}: "
                        f"expected {field.direction!r}, actual {actual_direction!r}"
                    )
                actual_width = int(signal_width(signal))
                if actual_width != field.width:
                    raise PortBindingError(
                        f"{spec.name}.{field.name}: width mismatch for {field.port!r}: "
                        f"expected {field.width}, actual {actual_width}"
                    )
                key = signal_identity(signal)
                previous = self._leaf_owner.get(key)
                if previous is not None:
                    prev_owner, prev_bundle, prev_field = previous
                    raise PortOwnershipError(
                        f"duplicate ownership for DUT port {field.port!r}: "
                        f"already owned by {prev_owner} ({prev_bundle}.{prev_field}), "
                        f"re-claimed by {spec.owner} ({spec.name}.{field.name})"
                    )
                self._leaf_owner[key] = (spec.owner, spec.name, field.name)
                self._port_owner[field.port] = (spec.owner, spec.name, field.name)
                schema[field.name] = Field(signal, width=field.width)
                signals[field.name] = signal

            try:
                bundle = Bundle.bind(self.dut, schema, path=f"MissQueue.{spec.name}")
            except (ValueError, TypeError, AttributeError) as error:
                raise PortBindingError(
                    f"bundle {spec.name!r} failed Toffee Bundle.bind: {error}"
                ) from error
            self._bundles[spec.name] = bundle
            self._signals[spec.name] = MappingProxyType(signals)

        unmapped = sorted(set(actual_pins) - set(self._port_owner))
        if unmapped:
            preview = ", ".join(unmapped[:8])
            suffix = "" if len(unmapped) <= 8 else f" ... (+{len(unmapped) - 8} more)"
            raise PortBindingError(
                f"unmapped exported DUT ports not covered by bundle schema: {preview}{suffix}"
            )

    # ------------------------------------------------------------------
    # Read-only views.
    # ------------------------------------------------------------------
    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._specs)

    @property
    def input_bundles(self) -> tuple[str, ...]:
        return tuple(name for name, spec in self._specs.items() if spec.direction == "in")

    @property
    def output_bundles(self) -> tuple[str, ...]:
        return tuple(name for name, spec in self._specs.items() if spec.direction == "out")

    @property
    def leaf_owners(self) -> Mapping[str, tuple[str, str, str]]:
        return MappingProxyType(self._port_owner)

    def __getitem__(self, name: str) -> Bundle:
        return self._bundles[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self._bundles)

    def __len__(self) -> int:
        return len(self._bundles)

    def spec(self, name: str) -> BundleSpec:
        return self._specs[name]

    def signals(self, name: str) -> Mapping[str, Any]:
        return self._signals[name]

    def leaves(self, name: str) -> tuple[Any, ...]:
        return tuple(self._signals[name].values())


class PortOwnershipLedger:
    """Runtime ownership ledger for driver claims over input bundles.

    The static :class:`MissQueueBundles` map proves every physical trace has a
    single bundle owner.  This ledger enforces the additional driver rule: an
    input bundle may be claimed by at most one active driver at a time, and an
    output bundle can never be claimed as a drive resource.
    """

    def __init__(self, bundles: MissQueueBundles) -> None:
        self._bundles = bundles
        self._claims: dict[str, str] = {}
        self._leaf_claims: dict[Any, tuple[str, str]] = {}

    def claim(self, owner: str, bundle_name: str) -> tuple[Any, ...]:
        spec = self._bundles.spec(bundle_name)
        if spec.direction != "in":
            raise PortOwnershipError(
                f"owner {owner!r} cannot drive output bundle {bundle_name!r} "
                f"({spec.owner})"
            )
        if owner in self._claims:
            raise PortOwnershipError(
                f"owner {owner!r} already claimed bundle {self._claims[owner]!r}"
            )
        signals = self._bundles.signals(bundle_name)
        conflicts = []
        for field_name, signal in signals.items():
            key = signal_identity(signal)
            current = self._leaf_claims.get(key)
            if current is not None:
                conflicts.append((field_name, current))
        if conflicts:
            field_name, (current_owner, current_bundle) = conflicts[0]
            raise PortOwnershipError(
                f"claim conflict for {bundle_name}.{field_name}: "
                f"already claimed by {current_owner!r} via {current_bundle!r}; "
                f"{owner!r} cannot claim it again"
            )
        for field_name, signal in signals.items():
            self._leaf_claims[signal_identity(signal)] = (owner, bundle_name)
        self._claims[owner] = bundle_name
        return tuple(signals.values())

    def release(self, owner: str) -> None:
        bundle_name = self._claims.pop(owner, None)
        if bundle_name is None:
            return
        for signal in self._bundles.signals(bundle_name).values():
            key = signal_identity(signal)
            current = self._leaf_claims.get(key)
            if current is not None and current[0] == owner:
                del self._leaf_claims[key]

    @property
    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(self._claims)


def build_bundles(dut: Any, specs: Sequence[BundleSpec] | None = None) -> MissQueueBundles:
    """Bind and validate the MissQueue Bundle map against a real DUT."""
    return MissQueueBundles(dut, specs)


# Runtime environment, drivers, monitors, checker and transaction types.
from .checker import (
    AcquireEvent,
    CheckerError,
    FinishEvent,
    InstallEvent,
    ProtocolChecker,
    RefillEvent,
)
from .components import (
    EnvLifecycleError,
    EnvTimeoutError,
    InputBundleDriver,
    QueryPortDriver,
)
from .runtime import MissQueueEnv
from .transactions import (
    ACQUIRE_BLOCK_OPCODE,
    ACQUIRE_PERM_OPCODE,
    CMO_OPCODE_CLEAN,
    CMO_OPCODE_FLUSH,
    CMO_OPCODE_INVAL,
    CBO_ACK_OPCODE,
    GRANT_DATA_OPCODE,
    GRANT_OPCODE,
    MINIMAL_LEGAL_GRANT_SINK,
    MINIMAL_LEGAL_LOAD_ADDR,
    MINIMAL_LEGAL_LOAD_REQUEST_ID,
    MINIMAL_LEGAL_LOAD_VADDR,
    QUERY_COMMON_FIELDS,
    QUERY_OTHER_FIELDS,
    QUERY_PORT0_FIELDS,
    QUERY_REQUIRED_FIELDS,
    SOURCE_AMO,
    SOURCE_LOAD,
    SOURCE_STORE,
    CmoRequest,
    GrantBeat,
    MainPipeResponse,
    ProbeRequest,
    QueryAccept,
    QueryRequest,
    S2Info,
    S3Info,
    StoreBlockRequest,
    TransactionValidationError,
    expected_acquire_fields,
    expected_finish_fields,
    expected_install_fields,
    make_minimal_load_request,
)
