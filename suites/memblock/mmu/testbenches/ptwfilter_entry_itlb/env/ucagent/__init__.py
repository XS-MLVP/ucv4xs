"""Toffee environment for PTWFilterEntry.

Responsibilities are split by the project layout: transactions live in
``ut_project/transactions.py``, the independent port-history oracle in
``ut_project/model.py``, comparison in ``ut_project/checker.py`` and functional
coverage in ``ut_project/coverage.py``.  This module owns the real pin bundles,
the single driver path (immediate writes before each rising edge), the
same-cycle pre-edge snapshot of all output channels, and the coverage hook.

A cycle protocol with no ready on ``lookup``/``reply`` and a combinational
``notice`` requires sampling the outputs in the same cycle as the reply before
the accepting rising edge.  A fixed-edge SyncSingleCycleDriver cannot expose
that pre-edge combinational snapshot together with the post-drive state, so the
environment drives all bundled inputs with ``AsImmWrite`` and samples the two
output bundles after ``CombStable`` but before advancing the clock.  Everything
else (ownership, direction/width checks, immutable snapshots, independent
prediction, matrix comparison) reuses Toffee primitives.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import asynccontextmanager

from toffee import Bundle, ClockCycles, CombStable, Execution, XCommClockBackend

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.checker import check_cycle
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.coverage import FunctionalCoverage
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.model import (
    PTWFilterEntryModel,
    comparison_word,
    match_entry,
    merged_level_and_n,
)
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import (
    NOTICE_SPEC_WIDTHS,
    WALK_SPEC_WIDTHS,
    Context,
    CycleExpectation,
    CycleObservation,
    FinishReport,
    LookupRequest,
    LookupTicket,
    NoticeObservation,
    ReplyOutcome,
    ReplyResponse,
    WalkObservation,
    WalkResponse,
)


INPUT_PORTS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_csr_satp_asid": 16,
    "io_csr_vsatp_asid": 16,
    "io_csr_hgatp_vmid": 16,
    "io_tlb_req_0_valid": 1,
    "io_tlb_req_0_bits_vpn": 38,
    "io_tlb_req_0_bits_s2xlate": 2,
    "io_tlb_req_0_bits_getGpa": 1,
    "io_ptw_req_0_ready": 1,
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_perm_g": 1,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_addr_low": 3,
    **{f"io_ptw_resp_bits_s1_valididx_{i}": 1 for i in range(8)},
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_flush": 1,
}

OUTPUT_PORTS: dict[str, int] = {
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_refill": 1,
    "io_getGpa": 1,
}

PORT_TABLE: dict[str, tuple[str, int]] = {
    **{name: ("input", width) for name, width in INPUT_PORTS.items()},
    **{name: ("output", width) for name, width in OUTPUT_PORTS.items()},
}

CONTEXT_SCHEMA = {
    "satp_asid": "io_csr_satp_asid",
    "vsatp_asid": "io_csr_vsatp_asid",
    "hgatp_vmid": "io_csr_hgatp_vmid",
}

LOOKUP_SCHEMA = {
    "valid": "io_tlb_req_0_valid",
    "vpn": "io_tlb_req_0_bits_vpn",
    "s2xlate": "io_tlb_req_0_bits_s2xlate",
    "get_gpa": "io_tlb_req_0_bits_getGpa",
}

WALK_READY_SCHEMA = {"ready": "io_ptw_req_0_ready"}

REPLY_SCHEMA = {
    "valid": "io_ptw_resp_valid",
    "s2xlate": "io_ptw_resp_bits_s2xlate",
    "s1_entry_tag": "io_ptw_resp_bits_s1_entry_tag",
    "s1_entry_asid": "io_ptw_resp_bits_s1_entry_asid",
    "s1_entry_vmid": "io_ptw_resp_bits_s1_entry_vmid",
    "s1_entry_n": "io_ptw_resp_bits_s1_entry_n",
    "s1_entry_perm_g": "io_ptw_resp_bits_s1_entry_perm_g",
    "s1_entry_level": "io_ptw_resp_bits_s1_entry_level",
    "s1_addr_low": "io_ptw_resp_bits_s1_addr_low",
    **{
        f"s1_valididx_{i}": f"io_ptw_resp_bits_s1_valididx_{i}"
        for i in range(8)
    },
    "s2_entry_tag": "io_ptw_resp_bits_s2_entry_tag",
    "s2_entry_vmid": "io_ptw_resp_bits_s2_entry_vmid",
    "s2_entry_n": "io_ptw_resp_bits_s2_entry_n",
    "s2_entry_level": "io_ptw_resp_bits_s2_entry_level",
}

PURGE_SCHEMA = {"flush": "io_flush"}
RESET_SCHEMA = {"reset": "reset"}

WALK_OUTPUTS_SCHEMA = {
    "valid": "io_ptw_req_0_valid",
    "vpn": "io_ptw_req_0_bits_vpn",
    "s2xlate": "io_ptw_req_0_bits_s2xlate",
}

NOTICE_OUTPUTS_SCHEMA = {
    "refill": "io_refill",
    "get_gpa": "io_getGpa",
}

CLOCK_VIEW_SCHEMA = {"clock": "clock"}

_ZERO_CONTEXT = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)


class WalkTimeoutError(TimeoutError):
    """No walk handshake arrived within the caller's bounded cycle budget."""


class OutstandingTransactionError(RuntimeError):
    """Accepted lookup obligations remain unserved at finish."""


def _bit(name: str, value: object) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int) or value not in (0, 1):
        raise ValueError(f"{name} must be 0 or 1, got {value!r}")
    return value


def _as_int(snapshot, field: str) -> int:
    try:
        return snapshot[field].as_int()
    except Exception as exc:  # noqa: BLE001 - report the failing field clearly
        raise AssertionError(
            f"output field {field!r} is not a known logic value: {exc}"
        ) from exc


def _field_width(snapshot, field: str) -> int | None:
    try:
        return getattr(snapshot[field], "width", None)
    except Exception:  # noqa: BLE001 - minimal decode doubles lack width
        return None


def _coerce_context(value: Context | Mapping[str, object]) -> Context:
    if isinstance(value, Context):
        return value
    if isinstance(value, Mapping):
        return Context.from_fields(value)
    raise TypeError(
        f"context must be Context or mapping, got {type(value).__name__}"
    )


def _coerce_lookup(
    value: LookupRequest | Mapping[str, object] | None,
) -> LookupRequest | None:
    if value is None:
        return None
    if isinstance(value, LookupRequest):
        return value
    if isinstance(value, Mapping):
        return LookupRequest.from_fields(value)
    raise TypeError(
        f"lookup must be LookupRequest, mapping or None, got {type(value).__name__}"
    )


def _coerce_reply(
    value: ReplyResponse | Mapping[str, object] | None,
) -> ReplyResponse | None:
    if value is None:
        return None
    if isinstance(value, ReplyResponse):
        return value
    if isinstance(value, Mapping):
        return ReplyResponse.from_fields(value)
    raise TypeError(
        f"reply must be ReplyResponse, mapping or None, got {type(value).__name__}"
    )


def decode_walk(snapshot) -> WalkObservation:
    return WalkObservation(
        valid=_as_int(snapshot, "valid"),
        vpn=_as_int(snapshot, "vpn"),
        s2xlate=_as_int(snapshot, "s2xlate"),
        valid_width=_field_width(snapshot, "valid"),
        vpn_width=_field_width(snapshot, "vpn"),
        s2xlate_width=_field_width(snapshot, "s2xlate"),
    )


def decode_notice(snapshot) -> NoticeObservation:
    return NoticeObservation(
        refill=_as_int(snapshot, "refill"),
        get_gpa=_as_int(snapshot, "get_gpa"),
        refill_width=_field_width(snapshot, "refill"),
        get_gpa_width=_field_width(snapshot, "get_gpa"),
    )


def decode_outputs(
    walk_snapshot,
    notice_snapshot,
    *,
    ready: int,
    resp_valid: int,
) -> CycleObservation:
    walk = decode_walk(walk_snapshot)
    notice = decode_notice(notice_snapshot)
    return CycleObservation(
        walk=walk,
        notice=notice,
        walk_ready=ready,
        resp_valid=resp_valid,
        handshake=int(bool(walk.valid and ready)),
    )


def _reply_payload(
    reply: ReplyResponse | None, valid: bool = True
) -> dict[str, int]:
    if reply is None:
        payload = {"valid": 0, "s2xlate": 0}
        for field in REPLY_SCHEMA:
            payload.setdefault(field, 0)
        return payload
    payload = {
        "valid": int(bool(valid)),
        "s2xlate": reply.s2xlate,
        "s1_entry_tag": reply.s1_entry_tag,
        "s1_entry_asid": reply.s1_entry_asid,
        "s1_entry_vmid": reply.s1_entry_vmid,
        "s1_entry_n": reply.s1_entry_n,
        "s1_entry_perm_g": reply.s1_entry_perm_g,
        "s1_entry_level": reply.s1_entry_level,
        "s1_addr_low": reply.s1_addr_low,
        "s2_entry_tag": reply.s2_entry_tag,
        "s2_entry_vmid": reply.s2_entry_vmid,
        "s2_entry_n": reply.s2_entry_n,
        "s2_entry_level": reply.s2_entry_level,
    }
    for index in range(8):
        payload[f"s1_valididx_{index}"] = reply.valididx_bit(index)
    return payload


def _lookup_payload(
    lookup: LookupRequest | None, valid: bool = True
) -> dict[str, int]:
    if lookup is None:
        return {"valid": 0, "vpn": 0, "s2xlate": 0, "get_gpa": 0}
    return {
        "valid": int(bool(valid)),
        "vpn": lookup.vpn,
        "s2xlate": lookup.s2xlate,
        "get_gpa": lookup.get_gpa,
    }


def _context_payload(ctx: Context) -> dict[str, int]:
    return {
        "satp_asid": ctx.satp_asid,
        "vsatp_asid": ctx.vsatp_asid,
        "hgatp_vmid": ctx.hgatp_vmid,
    }


def _context_status(reply: ReplyResponse, ctx: Context) -> str:
    mode = reply.s2xlate
    perm_g = reply.s1_entry_perm_g
    hgatp = ctx.hgatp_vmid & 0xFFFF
    s1_vmid_match = (reply.s1_entry_vmid & 0x3FFF) == hgatp
    s2_vmid_match = (reply.s2_entry_vmid & 0x3FFF) == hgatp
    asid_satp = reply.s1_entry_asid == ctx.satp_asid
    asid_vsatp = reply.s1_entry_asid == ctx.vsatp_asid
    if perm_g and mode in (0, 1, 3):
        return "global_match"
    if mode == 0:
        return "ctx_match" if asid_satp else "ctx_mismatch"
    if mode in (1, 3):
        return (
            "ctx_match"
            if (s1_vmid_match and asid_vsatp)
            else "ctx_mismatch"
        )
    if mode == 2:
        return "ctx_match" if s2_vmid_match else "ctx_mismatch"
    return "ctx_mismatch"


def _vmid_boundary(reply: ReplyResponse, ctx: Context) -> str:
    if reply.s2xlate == 0:
        return "not_applicable"
    vmid = (
        reply.s2_entry_vmid
        if reply.s2xlate == 2
        else reply.s1_entry_vmid
    )
    csr = ctx.hgatp_vmid & 0xFFFF
    if csr == vmid:
        return "low14_equal_high_zero"
    if (csr >> 14) != 0 and (csr & 0x3FFF) == vmid:
        return "high_two_diff"
    return "low14_diff"


def _l0_index(reply: ReplyResponse, lookup: LookupRequest | None, slots) -> str:
    level, n = merged_level_and_n(reply)
    if reply.s2xlate != 0 or level != 0 or n != 0:
        return "other_ignored"
    word = comparison_word(reply)
    word_hi = word >> 3
    candidates = [
        slot.vpn
        for slot in slots
        if slot.valid and slot.s2xlate == 0 and (slot.vpn >> 3) == word_hi
    ]
    if not candidates and lookup is not None and lookup.s2xlate == 0:
        if (lookup.vpn >> 3) == word_hi:
            candidates.append(lookup.vpn)
    vpn_ref = candidates[0] if candidates else (lookup.vpn if lookup is not None else 0)
    bit = reply.valididx_bit(vpn_ref & 0x7)
    return (
        "mode0_l0_n0_index_hit"
        if bit
        else "mode0_l0_n0_index_miss"
    )


def _mode3_case(reply: ReplyResponse) -> str:
    if reply.s2xlate != 3:
        return "not_mode3"
    _, n = merged_level_and_n(reply)
    l1 = reply.s1_entry_level
    l2 = reply.s2_entry_level
    relation = "lt" if l1 < l2 else ("gt" if l1 > l2 else "eq")
    return f"n{n}_{relation}"


class PTWFilterEntryEnv:
    """Own the real PTWFilterEntry pins and provide one-cycle transactions."""

    def __init__(
        self,
        dut,
        ut_check,
        *,
        coverage: FunctionalCoverage | None = None,
        instance_prefix: str = "ptwfilterentry",
        auto_compare: bool = True,
    ) -> None:
        self.dut = dut
        self.ut_check = ut_check
        self.auto_compare = bool(auto_compare)
        self.coverage = coverage or FunctionalCoverage(instance_prefix)
        self.model = PTWFilterEntryModel()
        self.context = _ZERO_CONTEXT
        self._active = False
        self._backend = None
        self._cycle = 0
        self._reset_level = 0
        self._output_widths: dict[str, int] | None = None
        self._ready_low_streak = 0
        self._last_walk_valid = 0
        self._last_selected_slot = 0
        self._last_ready = 0
        self._released_keys: set[tuple[int, int]] = set()
        self._retained_keys: set[tuple[int, int]] = set()
        self._clear_reuse_window: dict[str, object] | None = None
        self._input_bundles: dict[str, Bundle] = {}
        self._bind_ports()
        self.validate_port_bindings()

    def _bind_ports(self) -> None:
        self.clock_view = Bundle.bind(self.dut, CLOCK_VIEW_SCHEMA)
        self.context_inputs = Bundle.bind(self.dut, CONTEXT_SCHEMA)
        self.lookup_inputs = Bundle.bind(self.dut, LOOKUP_SCHEMA)
        self.walk_ready_input = Bundle.bind(self.dut, WALK_READY_SCHEMA)
        self.reply_inputs = Bundle.bind(self.dut, REPLY_SCHEMA)
        self.purge_input = Bundle.bind(self.dut, PURGE_SCHEMA)
        self.reset_input = Bundle.bind(self.dut, RESET_SCHEMA)
        self.walk_outputs = Bundle.bind(self.dut, WALK_OUTPUTS_SCHEMA)
        self.notice_outputs = Bundle.bind(self.dut, NOTICE_OUTPUTS_SCHEMA)
        self._input_bundles = {
            "context": self.context_inputs,
            "lookup": self.lookup_inputs,
            "walk_ready": self.walk_ready_input,
            "reply": self.reply_inputs,
            "purge": self.purge_input,
            "reset": self.reset_input,
        }
        for bundle in self._input_bundles.values():
            for pin in bundle.values():
                pin.AsImmWrite()

    def validate_port_bindings(self) -> None:
        """Verify every exported port is claimed once with the right direction."""
        schemas = {
            "context": CONTEXT_SCHEMA,
            "lookup": LOOKUP_SCHEMA,
            "walk_ready": WALK_READY_SCHEMA,
            "reply": REPLY_SCHEMA,
            "purge": PURGE_SCHEMA,
            "reset": RESET_SCHEMA,
        }
        claimed: dict[str, str] = {}
        for label, schema in schemas.items():
            for port in schema.values():
                if port in claimed:
                    raise EnvironmentError(
                        f"port {port} claimed by both {claimed[port]} and {label}"
                    )
                claimed[port] = label
        expected_inputs = set(INPUT_PORTS) - {"clock"}
        if set(claimed) != expected_inputs:
            missing = sorted(expected_inputs - set(claimed))
            extra = sorted(set(claimed) - expected_inputs)
            raise EnvironmentError(
                f"input bundle mismatch: missing={missing} extra={extra}"
            )
        if set(claimed) & set(OUTPUT_PORTS):
            raise EnvironmentError("an output port was bound as an input driver")

        for name, (direction, _width) in PORT_TABLE.items():
            pin = getattr(self.dut, name, None)
            if pin is None:
                raise EnvironmentError(f"missing exported port {name}")
            if direction == "input" and not pin.IsInIO():
                raise EnvironmentError(f"port {name} is not an input in the DUT package")
            if direction == "output" and not pin.IsOutIO():
                raise EnvironmentError(f"port {name} is not an output in the DUT package")

    def _drive_idle_inputs(self) -> None:
        self.context = _ZERO_CONTEXT
        self.context_inputs.drive(_context_payload(self.context))
        self.lookup_inputs.drive(_lookup_payload(None))
        self.walk_ready_input.drive({"ready": 0})
        self.reply_inputs.drive(_reply_payload(None))
        self.purge_input.drive({"flush": 0})
        self.reset_input.drive({"reset": self._reset_level})

    def _drive_inputs(
        self,
        *,
        lookup: LookupRequest | None,
        reply: ReplyResponse | None,
        ready: int,
        flush: int,
        lookup_valid: bool = True,
        reply_valid: bool = True,
    ) -> None:
        self.context_inputs.drive(_context_payload(self.context))
        self.lookup_inputs.drive(_lookup_payload(lookup, lookup_valid))
        self.walk_ready_input.drive({"ready": ready})
        self.reply_inputs.drive(_reply_payload(reply, reply_valid))
        self.purge_input.drive({"flush": flush})
        self.reset_input.drive({"reset": self._reset_level})

    def _sample_outputs(self):
        walk_snapshot = self.walk_outputs.sample()
        notice_snapshot = self.notice_outputs.sample()
        if self._output_widths is None:
            self._output_widths = {}
            for schema, snapshot in (
                (WALK_OUTPUTS_SCHEMA, walk_snapshot),
                (NOTICE_OUTPUTS_SCHEMA, notice_snapshot),
            ):
                for field, port in schema.items():
                    self._output_widths[port] = snapshot[field].width
        for schema, spec, snapshot in (
            (WALK_OUTPUTS_SCHEMA, WALK_SPEC_WIDTHS, walk_snapshot),
            (NOTICE_OUTPUTS_SCHEMA, NOTICE_SPEC_WIDTHS, notice_snapshot),
        ):
            for field, port in schema.items():
                width = snapshot[field].width
                if width != spec[field]:
                    raise AssertionError(
                        f"output {port} sampled width {width} differs from "
                        f"specification width {spec[field]}"
                    )
                if width != self._output_widths[port]:
                    raise AssertionError(
                        f"output {port} width changed during transaction: "
                        f"{self._output_widths[port]} -> {width}"
                    )
        return walk_snapshot, notice_snapshot

    def observed_widths(self) -> dict[str, int]:
        widths: dict[str, int] = {}
        schema_bundles = (
            (CLOCK_VIEW_SCHEMA, self.clock_view),
            (CONTEXT_SCHEMA, self.context_inputs),
            (LOOKUP_SCHEMA, self.lookup_inputs),
            (WALK_READY_SCHEMA, self.walk_ready_input),
            (REPLY_SCHEMA, self.reply_inputs),
            (PURGE_SCHEMA, self.purge_input),
            (RESET_SCHEMA, self.reset_input),
            (WALK_OUTPUTS_SCHEMA, self.walk_outputs),
            (NOTICE_OUTPUTS_SCHEMA, self.notice_outputs),
        )
        for schema, bundle in schema_bundles:
            snapshot = bundle.sample()
            for field, port in schema.items():
                widths[port] = snapshot[field].width
        return widths

    def verify_widths(self) -> dict[str, int]:
        observed = self.observed_widths()
        mismatches = {
            port: (observed.get(port), expected_width)
            for port, (_direction, expected_width) in PORT_TABLE.items()
            if observed.get(port) != expected_width
        }
        if mismatches:
            raise AssertionError(f"port width mismatches (observed, expected): {mismatches}")
        return observed

    def _ensure_active(self) -> None:
        if not self._active:
            raise RuntimeError("environment is not inside session()")

    @asynccontextmanager
    async def session(self):
        self.dut.InitClock("clock")
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                self._backend = backend
                self._active = True
                self._drive_idle_inputs()
                await CombStable()
                yield self
        finally:
            self._active = False
            self._backend = None
            backend.close()

    def compare_cycle(
        self,
        expectation: CycleExpectation,
        observation: CycleObservation,
    ) -> None:
        check_cycle(self.ut_check, expectation, observation)

    async def reset(self) -> CycleObservation:
        self._ensure_active()
        had_entries = self.model.occupancy() > 0
        had_sent = self.model.has_sent_history()
        pre_valid_keys = {
            (slot.vpn, slot.s2xlate) for slot in self.model.slots if slot.valid
        }
        pre_valid_slots = {
            index for index, slot in enumerate(self.model.slots) if slot.valid
        }
        self.context = _ZERO_CONTEXT
        self._drive_inputs(lookup=None, reply=None, ready=0, flush=0)
        self.reset_input.drive({"reset": 1})
        self._reset_level = 1
        await CombStable()
        self.model.async_reset()
        self._released_keys = set()
        self._retained_keys = set()
        walk_snapshot, notice_snapshot = self._sample_outputs()
        observation = decode_outputs(
            walk_snapshot,
            notice_snapshot,
            ready=0,
            resp_valid=0,
        )
        expectation = CycleExpectation(
            walk_valid=0,
            walk_vpn=None,
            walk_mode=None,
            handshake=0,
            refill=0,
            get_gpa=0,
            resp_valid=0,
            hit_count="zero",
        )
        if self.auto_compare:
            self.compare_cycle(expectation, observation)
        self._sample_clear_cycle(
            flush=0,
            clear_event=int(had_entries or had_sent),
            clear_kind="reset",
            had_sent=had_sent,
            clear_compete="none",
        )
        await ClockCycles(self.dut.clock, 1)
        self._cycle += 1
        self.reset_input.drive({"reset": 0})
        self._reset_level = 0
        await CombStable()
        self._ready_low_streak = 0
        self._last_walk_valid = 0
        self._last_selected_slot = 0
        self._last_ready = 0
        if pre_valid_keys:
            self._declare_clear_reuse_window(pre_valid_keys, pre_valid_slots)
        else:
            self._clear_reuse_window = None
        return observation

    async def set_reset(self, level: int) -> None:
        self._ensure_active()
        level = _bit("reset", level)
        if level and self._reset_level == 0:
            pre_valid_keys = {
                (slot.vpn, slot.s2xlate)
                for slot in self.model.slots
                if slot.valid
            }
            pre_valid_slots = {
                index
                for index, slot in enumerate(self.model.slots)
                if slot.valid
            }
        else:
            pre_valid_keys = set()
            pre_valid_slots = set()
        self.reset_input.drive({"reset": level})
        self._reset_level = level
        if level:
            self.model.async_reset()
            self._released_keys = set()
            self._retained_keys = set()
        await CombStable()
        if pre_valid_keys:
            self._declare_clear_reuse_window(pre_valid_keys, pre_valid_slots)
        elif level:
            self._clear_reuse_window = None

    async def step(
        self,
        *,
        lookup: LookupRequest | None = None,
        reply: ReplyResponse | None = None,
        context: Context | None = None,
        ready: int = 0,
        flush: int = 0,
        lookup_valid: bool = True,
        reply_valid: bool = True,
    ) -> CycleObservation:
        self._ensure_active()
        if context is not None:
            self.context = _coerce_context(context)
        ready_bit = _bit("ready", ready)
        flush_bit = _bit("flush", flush)
        lookup_obj = _coerce_lookup(lookup)
        reply_obj = _coerce_reply(reply)
        effective_lookup = lookup_obj if lookup_valid else None
        effective_reply = reply_obj if reply_valid else None

        self._drive_inputs(
            lookup=lookup_obj,
            reply=reply_obj,
            ready=ready_bit,
            flush=flush_bit,
            lookup_valid=lookup_valid,
            reply_valid=reply_valid,
        )
        await CombStable()
        walk_snapshot, notice_snapshot = self._sample_outputs()
        observation = decode_outputs(
            walk_snapshot,
            notice_snapshot,
            ready=ready_bit,
            resp_valid=int(effective_reply is not None),
        )

        walk = self.model.walk_output()
        notice = self.model.predict_notice(effective_reply, self.context)
        hits = self.model.old_hits(effective_reply, self.context)
        allocation = self.model.allocation(
            effective_lookup, effective_reply, self.context
        )
        pre_valid_keys = {
            (slot.vpn, slot.s2xlate) for slot in self.model.slots if slot.valid
        }
        pre_valid_slots = {
            index for index, slot in enumerate(self.model.slots) if slot.valid
        }
        pre_had_sent = self.model.has_sent_history()
        hit_keys = {
            (self.model.slots[index].vpn, self.model.slots[index].s2xlate)
            for index, hit in enumerate(hits)
            if hit
        }
        clear_reuse = self._evaluate_clear_reuse(
            effective_lookup, allocation, flush_bit, observation
        )
        handshake = int(bool(walk["valid"] and ready_bit))
        expectation = CycleExpectation(
            walk_valid=int(walk["valid"]),
            walk_vpn=int(walk["vpn"]) if walk["valid"] else None,
            walk_mode=int(walk["s2xlate"]) if walk["valid"] else None,
            handshake=handshake,
            refill=int(notice["refill"]),
            get_gpa=(
                int(notice["get_gpa"])
                if notice["get_gpa_judged"]
                else None
            ),
            resp_valid=int(effective_reply is not None),
            hit_count=str(notice["hit_count"]),
        )
        if self.auto_compare:
            self.compare_cycle(expectation, observation)
        self._sample_cycle_coverage(
            effective_lookup,
            effective_reply,
            self.context,
            ready_bit,
            flush_bit,
            observation,
            expectation,
            walk,
            allocation,
            hits,
            clear_reuse,
        )
        self.model.apply_edge(
            effective_lookup,
            effective_reply,
            self.context,
            ready_bit,
            flush_bit,
            reset=bool(self._reset_level),
        )
        self._update_probe_tracking(
            effective_reply, pre_valid_keys, hit_keys
        )
        if flush_bit:
            self._released_keys = set()
            self._retained_keys = set()
        if flush_bit and (pre_valid_keys or pre_had_sent) and pre_valid_keys:
            self._declare_clear_reuse_window(pre_valid_keys, pre_valid_slots)
        await ClockCycles(self.dut.clock, 1)
        self._cycle += 1
        return observation

    async def peek(self) -> CycleObservation:
        """Sample the current combinational outputs without advancing the clock."""
        self._ensure_active()
        await CombStable()
        walk_snapshot, notice_snapshot = self._sample_outputs()
        return decode_outputs(
            walk_snapshot,
            notice_snapshot,
            ready=0,
            resp_valid=0,
        )

    async def sample_inputs(self) -> dict[str, int]:
        """Read back every driven input pin to confirm known, stable values."""
        self._ensure_active()
        await CombStable()
        values: dict[str, int] = {}
        for schema, bundle in (
            (CONTEXT_SCHEMA, self.context_inputs),
            (LOOKUP_SCHEMA, self.lookup_inputs),
            (WALK_READY_SCHEMA, self.walk_ready_input),
            (REPLY_SCHEMA, self.reply_inputs),
            (PURGE_SCHEMA, self.purge_input),
            (RESET_SCHEMA, self.reset_input),
        ):
            snapshot = bundle.sample()
            for field, port in schema.items():
                values[port] = _as_int(snapshot, field)
        return values

    async def drive_preview_inputs(
        self,
        *,
        lookup: LookupRequest | None = None,
        reply: ReplyResponse | None = None,
        context: Context | None = None,
        ready: int = 0,
        flush: int = 0,
        lookup_valid: bool = True,
        reply_valid: bool = True,
    ) -> dict[str, int]:
        """Drive one cycle's inputs and sample them without advancing the clock."""
        self._ensure_active()
        if context is not None:
            self.context = _coerce_context(context)
        lookup_obj = _coerce_lookup(lookup)
        reply_obj = _coerce_reply(reply)
        self._drive_inputs(
            lookup=lookup_obj,
            reply=reply_obj,
            ready=_bit("ready", ready),
            flush=_bit("flush", flush),
            lookup_valid=lookup_valid,
            reply_valid=reply_valid,
        )
        return await self.sample_inputs()

    async def idle(
        self,
        cycles: int = 1,
        *,
        context: Context | None = None,
        ready: int = 0,
        flush: int = 0,
    ) -> CycleObservation | None:
        if cycles < 1:
            raise ValueError("cycles must be >= 1")
        observation = None
        for _ in range(cycles):
            observation = await self.step(
                context=context, ready=ready, flush=flush
            )
        return observation

    def _walk_response(
        self,
        observation: CycleObservation,
        expected_slot: int | None,
    ) -> WalkResponse:
        walk = observation.walk
        valid = walk.valid
        return WalkResponse(
            accepted=bool(observation.handshake),
            valid=valid,
            ready=observation.walk_ready,
            vpn=walk.vpn if valid else None,
            s2xlate=walk.s2xlate if valid else None,
            expected_slot=expected_slot,
            cycle=self._cycle,
            valid_width=walk.valid_width,
            vpn_width=walk.vpn_width,
            s2xlate_width=walk.s2xlate_width,
            notice_refill=observation.notice.refill,
            notice_get_gpa=observation.notice.get_gpa,
            notice_refill_width=observation.notice.refill_width,
            notice_get_gpa_width=observation.notice.get_gpa_width,
        )

    @staticmethod
    def _expected_walk_slot(model: PTWFilterEntryModel) -> int | None:
        walk = model.walk_output()
        return int(walk["selected_slot"]) if walk["valid"] else None

    async def offer_lookup(
        self,
        request: LookupRequest | Mapping[str, object],
        *,
        ready: int = 0,
        context: Context | Mapping[str, object] | None = None,
        flush: int = 0,
    ) -> LookupTicket:
        """Offer one legal lookup on the rising edge and report its outcome.

        The environment drives the real lookup channel and advances one edge;
        callers do not touch pins or call ``Step``.  ``accepted`` is the
        independent allocation-model prediction because the DUT exposes no
        allocation-ack port; later walk/reply probes settle the obligation.
        """
        self._ensure_active()
        req = _coerce_lookup(request)
        if req is None:
            raise ValueError("lookup request is required")
        ctx = self.context if context is None else _coerce_context(context)
        flush_bit = _bit("flush", flush)
        allocation = self.model.allocation(req, None, ctx)
        if allocation["duplicate"]:
            outcome = "duplicate"
        elif allocation["full"]:
            outcome = "full_rejected"
        elif flush_bit:
            outcome = "flush_suppressed"
        else:
            outcome = "allocated"
        accepted = outcome == "allocated"
        slot = (
            int(allocation["write_slot"])
            if accepted and allocation["write_slot"] is not None
            else None
        )
        await self.step(
            lookup=req, ready=ready, context=ctx, flush=flush_bit
        )
        return LookupTicket(
            request=req,
            offered_cycle=self._cycle,
            outcome=outcome,
            accepted=accepted,
            slot=slot,
        )

    async def sample_walk(
        self,
        *,
        ready: int = 0,
        context: Context | Mapping[str, object] | None = None,
        flush: int = 0,
    ) -> WalkResponse:
        """Advance one cycle and return the walk/notice snapshot with widths."""
        self._ensure_active()
        ctx = self.context if context is None else _coerce_context(context)
        expected_slot = self._expected_walk_slot(self.model)
        observation = await self.step(
            ready=ready, context=ctx, flush=flush
        )
        return self._walk_response(observation, expected_slot)

    async def await_walk(
        self,
        *,
        timeout_cycles: int = 16,
        context: Context | Mapping[str, object] | None = None,
    ) -> WalkResponse:
        """Wait for one walk handshake within a bounded cycle budget.

        Each cycle drives idle lookup/reply and ``ready=1`` through the normal
        checked path.  Returning a response means the handshake was accepted;
        missing it within the budget raises ``WalkTimeoutError`` without
        fabricating a response or resetting outstanding entries.
        """
        self._ensure_active()
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        ctx = self.context if context is None else _coerce_context(context)
        for _ in range(timeout_cycles):
            expected_slot = self._expected_walk_slot(self.model)
            observation = await self.step(ready=1, context=ctx)
            if observation.handshake:
                return self._walk_response(observation, expected_slot)
        raise WalkTimeoutError(
            f"no walk handshake within {timeout_cycles} cycle(s); "
            f"pending slots={self.model.pending_indices()}"
        )

    async def send_reply(
        self,
        reply: ReplyResponse | Mapping[str, object],
        *,
        ready: int = 0,
        context: Context | Mapping[str, object] | None = None,
        flush: int = 0,
    ) -> ReplyOutcome:
        """Offer one legal reply and report expected versus observed notice."""
        self._ensure_active()
        rep = _coerce_reply(reply)
        if rep is None:
            raise ValueError("reply response is required")
        ctx = self.context if context is None else _coerce_context(context)
        flush_bit = _bit("flush", flush)
        hits = self.model.old_hits(rep, ctx)
        hit_slots = tuple(index for index, hit in enumerate(hits) if hit)
        expected_notice = self.model.predict_notice(rep, ctx)
        observation = await self.step(
            reply=rep, ready=ready, context=ctx, flush=flush_bit
        )
        return ReplyOutcome(
            reply=rep,
            offered_cycle=self._cycle,
            accepted=True,
            hit_slots=hit_slots,
            expected_refill=int(expected_notice["refill"]),
            expected_get_gpa=(
                int(expected_notice["get_gpa"])
                if expected_notice["get_gpa_judged"]
                else None
            ),
            judged_get_gpa=bool(expected_notice["get_gpa_judged"]),
            released=bool(hit_slots),
            observed_refill=observation.notice.refill,
            observed_get_gpa=observation.notice.get_gpa,
            observed_refill_width=observation.notice.refill_width,
            observed_get_gpa_width=observation.notice.get_gpa_width,
        )

    async def finish(
        self,
        *,
        observe_cycles: int = 0,
        allow_pending: bool = False,
        context: Context | Mapping[str, object] | None = None,
    ) -> FinishReport:
        """Observe idle cycles and verify no accepted walk obligation remains.

        Idle observation never drains pending entries or invents responses.
        Pending accepted requests raise ``OutstandingTransactionError`` unless
        the caller explicitly records an intended residual via
        ``allow_pending=True``.
        """
        self._ensure_active()
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be >= 0")
        ctx = self.context if context is None else _coerce_context(context)
        observed_valid = 0
        for _ in range(observe_cycles):
            observation = await self.step(ready=0, context=ctx)
            observed_valid += observation.walk.valid
        pending_slots = self.model.pending_indices()
        pending = len(pending_slots)
        if pending and not allow_pending:
            raise OutstandingTransactionError(
                f"{pending} accepted lookup(s) still pending walk handshake "
                f"at slots {pending_slots}"
            )
        return FinishReport(
            cycle=self._cycle,
            observe_cycles=observe_cycles,
            observed_walk_valid=observed_valid,
            pending=pending,
            sent=self.model.sent_count(),
            occupancy=self.model.occupancy(),
            allowed_pending=bool(allow_pending),
        )

    def _declare_clear_reuse_window(self, keys, slots) -> None:
        self._clear_reuse_window = {
            "cleared_keys": set(keys),
            "cleared_slots": set(slots),
            "withdrawn": False,
            "withdrawn_cycle": None,
            "candidate": None,
            "done": False,
        }

    def _evaluate_clear_reuse(
        self,
        lookup: LookupRequest | None,
        allocation: dict[str, object],
        flush: int,
        observation: CycleObservation,
    ) -> dict[str, int]:
        reuse = {
            "post_clear_probe": 0,
            "post_clear_ok": 1,
            "realloc_probe": 0,
            "same_slot_reused": 0,
        }
        win = self._clear_reuse_window
        if win is None or win["done"]:
            return reuse
        cand = win["candidate"]
        if cand is not None:
            key = cand["key"]
            payload = (observation.walk.vpn, observation.walk.s2xlate)
            if observation.handshake and observation.walk.valid and payload == key:
                reuse["realloc_probe"] = 1
                reuse["same_slot_reused"] = cand["same_slot"]
                if self._cycle == cand["write_cycle"] + 1 and cand["write_ok"]:
                    reuse["post_clear_probe"] = 1
                    reuse["post_clear_ok"] = 1
                win["done"] = True
                return reuse
            slot = self.model.slots[cand["slot"]]
            still_pending = (
                slot.valid
                and not slot.sent
                and (slot.vpn, slot.s2xlate) == key
            )
            if not still_pending:
                win["done"] = True
                return reuse
        if not win["withdrawn"]:
            if flush == 0 and self._reset_level == 0:
                win["withdrawn"] = True
                win["withdrawn_cycle"] = self._cycle
        if (
            win["candidate"] is None
            and win["withdrawn"]
            and self._cycle == win["withdrawn_cycle"]
        ):
            if lookup is not None and allocation["write_valid"]:
                write_slot = int(allocation["write_slot"])
                win["candidate"] = {
                    "key": (lookup.vpn, lookup.s2xlate),
                    "slot": write_slot,
                    "write_cycle": self._cycle,
                    "same_slot": int(write_slot in win["cleared_slots"]),
                    "write_ok": bool(not observation.walk.valid),
                }
        return reuse

    def _classify_release_probe(
        self,
        reply: ReplyResponse | None,
        ctx: Context,
        hits: list[bool],
    ) -> str:
        if reply is None:
            return "none"
        hit_keys = {
            (self.model.slots[index].vpn, self.model.slots[index].s2xlate)
            for index, hit in enumerate(hits)
            if hit
        }
        if hit_keys:
            if any(key in self._retained_keys for key in hit_keys):
                return "miss_retained"
            return "none"
        for vpn, mode in self._released_keys:
            if match_entry(mode, vpn, reply, ctx):
                return "hit_released"
        return "none"

    def _update_probe_tracking(
        self,
        reply: ReplyResponse | None,
        pre_valid_keys: set[tuple[int, int]],
        hit_keys: set[tuple[int, int]],
    ) -> None:
        current_valid = {
            (slot.vpn, slot.s2xlate) for slot in self.model.slots if slot.valid
        }
        self._released_keys = {
            key for key in self._released_keys if key not in current_valid
        }
        self._retained_keys = {
            key for key in self._retained_keys if key in current_valid
        }
        if reply is not None:
            self._released_keys |= {
                key for key in hit_keys if key not in current_valid
            }
            self._retained_keys |= {
                key
                for key in pre_valid_keys
                if key not in hit_keys and key in current_valid
            }

    def _sample_clear_cycle(
        self,
        *,
        flush: int,
        clear_event: int,
        clear_kind: str,
        had_sent: bool,
        clear_compete: str,
        post_clear_probe: int = 0,
        post_clear_ok: int = 1,
        realloc_probe: int = 0,
        same_slot_reused: int = 0,
    ) -> None:
        self.coverage.sample_clear(
            flush_level=flush,
            clear_event=clear_event,
            clear_kind=clear_kind,
            clear_history="has_sent" if had_sent else "only_unsent",
            clear_compete=clear_compete,
            post_clear_probe=post_clear_probe,
            post_clear_ok=post_clear_ok,
            realloc_probe=realloc_probe,
            same_slot_reused=same_slot_reused,
        )

    def _lookup_key_relation(self, lookup: LookupRequest | None) -> str:
        if lookup is None:
            return "none"
        same_both = any(
            slot.valid
            and slot.vpn == lookup.vpn
            and slot.s2xlate == lookup.s2xlate
            for slot in self.model.slots
        )
        if same_both:
            return "same_vpn_mode"
        if any(slot.valid and slot.vpn == lookup.vpn for slot in self.model.slots):
            return "same_vpn_diff_mode"
        if any(
            slot.valid and slot.s2xlate == lookup.s2xlate
            for slot in self.model.slots
        ):
            return "diff_vpn_same_mode"
        return "new_key"

    def _classify_wait_event(
        self, walk_valid: int, ready: int, selected_slot: int
    ) -> str | None:
        if not walk_valid:
            return "empty"
        if ready == 0:
            if self._last_walk_valid and self._last_ready == 0:
                if selected_slot < self._last_selected_slot:
                    return "reselect_lower"
                if selected_slot == self._last_selected_slot:
                    return "hold"
            return None
        if ready == 1 and self._last_walk_valid and self._last_ready == 0:
            return "release_after_wait"
        return None

    def _sample_cycle_coverage(
        self,
        lookup: LookupRequest | None,
        reply: ReplyResponse | None,
        ctx: Context,
        ready: int,
        flush: int,
        observation: CycleObservation,
        expectation: CycleExpectation,
        walk: dict[str, int],
        allocation: dict[str, object],
        hits: list[bool],
        clear_reuse: dict[str, int] | None = None,
    ) -> None:
        clear_reuse = clear_reuse or {
            "post_clear_probe": 0,
            "post_clear_ok": 1,
            "realloc_probe": 0,
            "same_slot_reused": 0,
        }
        occupancy = self.model.occupancy()
        hits_any = any(hits)
        if lookup is None:
            outcome = "invalid"
        elif allocation["duplicate"]:
            outcome = "duplicate"
        elif allocation["full"]:
            outcome = "full_rejected"
        elif allocation["covered"]:
            outcome = "cover_suppressed"
        elif flush:
            outcome = "flush_suppressed"
        else:
            outcome = "allocated"
        if flush:
            entry_compete = "flush_active"
        elif reply is not None and hits_any and allocation["covered"]:
            entry_compete = "reply_hits_old_and_covers"
        elif reply is not None and allocation["covered"]:
            entry_compete = "reply_covers_candidate"
        elif reply is not None and hits_any:
            entry_compete = "reply_hits_old"
        else:
            entry_compete = "none"
        write_slot = allocation["write_slot"]
        alloc_slot = int(write_slot) if write_slot is not None else 0
        self.coverage.sample_entry(
            lookup_valid=int(lookup is not None),
            reply_valid=int(reply is not None),
            walk_ready=ready,
            flush=flush,
            lookup_outcome=outcome,
            lookup_key_relation=self._lookup_key_relation(lookup),
            alloc_slot=alloc_slot,
            alloc_occupancy=occupancy,
            lookup_getgpa=lookup.get_gpa if lookup is not None else 0,
            alloc_getgpa=lookup.get_gpa if lookup is not None else 0,
            same_cycle_compete=entry_compete,
        )

        walk_valid = int(walk["valid"])
        selected_slot = int(walk["selected_slot"]) if walk_valid else 0
        if walk_valid and flush and hits_any:
            send_compete = "reply_hit_and_flush"
        elif walk_valid and flush:
            send_compete = "flush"
        elif walk_valid and hits_any:
            send_compete = "reply_hit"
        else:
            send_compete = "none"
        self.coverage.sample_send(
            walk_valid=walk_valid,
            walk_ready=ready,
            handshake=int(observation.handshake),
            selected_slot=selected_slot if observation.handshake else 0,
            selected_mode=(
                int(walk["s2xlate"]) if observation.handshake else 0
            ),
            pending_count=len(self.model.pending_indices()),
            compete_event=send_compete,
        )

        wait_event = self._classify_wait_event(
            walk_valid, ready, selected_slot
        )
        if ready == 0:
            streak = self._ready_low_streak + 1
        else:
            streak = 0
        streak_label = "0" if streak == 0 else ("1" if streak == 1 else "2_plus")
        if wait_event is not None:
            self.coverage.sample_wait(
                wait_event=wait_event,
                ready_low_streak=streak_label,
            )

        if reply is None:
            invalid_bits = (
                (observation.notice.refill << 1) | observation.notice.get_gpa
            )
            self.coverage.sample_hit(
                resp_valid=0,
                invalid_notice_bits=invalid_bits,
            )
        else:
            level, n = merged_level_and_n(reply)
            hit_indices = [index for index, hit in enumerate(hits) if hit]
            if not hit_indices:
                hit_count = "zero"
                hit_notice = "zero_hit"
            else:
                hit_count = "single" if len(hit_indices) == 1 else "multi"
                lowest = hit_indices[0]
                hit_notice = (
                    "hit_getgpa1"
                    if self.model.slots[lowest].get_gpa
                    else "hit_getgpa0"
                )
            self.coverage.sample_hit(
                resp_valid=1,
                resp_mode=reply.s2xlate,
                resp_level=level,
                resp_n=n,
                resp_global=reply.s1_entry_perm_g,
                hit_count=hit_count,
                hit_notice=hit_notice,
                context_match=_context_status(reply, ctx),
                vmid_boundary=_vmid_boundary(reply, ctx),
                l0_index=_l0_index(reply, lookup, self.model.slots),
                mode3_merge_case=_mode3_case(reply),
                release_probe=self._classify_release_probe(reply, ctx, hits),
                invalid_notice_bits=0,
            )

        clear_event = int(
            bool(flush) and (occupancy > 0 or self.model.has_sent_history())
        )
        if flush:
            if lookup is not None:
                clear_compete = "with_lookup_write"
            elif observation.handshake:
                clear_compete = "with_walk_handshake"
            elif hits_any:
                clear_compete = "with_reply_hit"
            else:
                clear_compete = "none"
        else:
            clear_compete = "none"
        self._sample_clear_cycle(
            flush=flush,
            clear_event=clear_event,
            clear_kind="flush" if flush else "reset",
            had_sent=self.model.has_sent_history(),
            clear_compete=clear_compete,
            post_clear_probe=clear_reuse["post_clear_probe"],
            post_clear_ok=clear_reuse["post_clear_ok"],
            realloc_probe=clear_reuse["realloc_probe"],
            same_slot_reused=clear_reuse["same_slot_reused"],
        )

        self._ready_low_streak = streak
        self._last_walk_valid = walk_valid
        self._last_selected_slot = selected_slot
        self._last_ready = ready


__all__ = [
    "PTWFilterEntryEnv",
    "WalkTimeoutError",
    "OutstandingTransactionError",
    "INPUT_PORTS",
    "OUTPUT_PORTS",
    "PORT_TABLE",
    "WALK_OUTPUTS_SCHEMA",
    "NOTICE_OUTPUTS_SCHEMA",
    "decode_walk",
    "decode_notice",
    "decode_outputs",
]
