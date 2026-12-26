"""Cycle-level output sampling, comparison, and coverage classification."""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Scoreboard

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.coverage import CycleObservation
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.model import CycleExpectation
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import (
    FILL_OUTPUT_PREFIX,
    PAYLOAD_WIDTHS,
    CycleInput,
    PTWFilterSnapshot,
)


WALK_VALID = "io_ptw_req_0_valid"
WALK_VPN = "io_ptw_req_0_bits_vpn"
WALK_S2XLATE = "io_ptw_req_0_bits_s2xlate"
FILL_VALID = "io_tlb_resp_valid"
FILL_GETGPA = "io_tlb_resp_bits_data_getGpa"
FILL_FROMHW = "io_tlb_resp_bits_data_fromHwPrefetch"

OUTPUT_SPEC_WIDTHS: dict[str, int] = {
    WALK_VALID: 1,
    WALK_VPN: 38,
    WALK_S2XLATE: 2,
    FILL_VALID: 1,
    **{FILL_OUTPUT_PREFIX + name: width for name, width in PAYLOAD_WIDTHS.items()},
    FILL_GETGPA: 1,
    FILL_FROMHW: 1,
}

CLEAR_SOURCE_NAMES = {
    0: "sfence",
    1: "satp_changed",
    2: "vsatp_changed",
    3: "hgatp_changed",
    4: "priv_virt_changed",
}


def _read_int(logic_value: Any) -> int | None:
    try:
        return int(logic_value.as_int())
    except Exception:
        return None


def read_output_snapshot(output_bundle) -> tuple[PTWFilterSnapshot, Any]:
    snapshot = output_bundle.sample()
    widths: dict[str, int] = {}

    def read(port: str) -> int | None:
        value = snapshot[port]
        widths[port] = int(getattr(value, "width", 0))
        return _read_int(value)

    walk_valid = read(WALK_VALID)
    walk_vpn = read(WALK_VPN)
    walk_s2xlate = read(WALK_S2XLATE)
    fill_valid = read(FILL_VALID)
    fill_payload = {name: read(FILL_OUTPUT_PREFIX + name) for name in PAYLOAD_WIDTHS}
    fill_get_gpa = read(FILL_GETGPA)
    fill_from_hw = read(FILL_FROMHW)
    parsed = PTWFilterSnapshot(
        walk_valid=walk_valid,
        walk_vpn=walk_vpn,
        walk_s2xlate=walk_s2xlate,
        fill_valid=fill_valid,
        fill_payload=fill_payload,
        fill_get_gpa=fill_get_gpa,
        fill_from_hw_prefetch=fill_from_hw,
        widths=widths,
    )
    return parsed, snapshot


def _mask(value: int, width: int | None) -> int:
    if width is None or width < 0:
        return value
    return value & ((1 << width) - 1)


def _source_name(mask: int) -> str:
    for bit in range(5):
        if mask & (1 << bit):
            return CLEAR_SOURCE_NAMES[bit]
    return "sfence"


class PTWFilterChecker:
    def __init__(self, *, ut_check=None, coverage=None) -> None:
        self.ut_check = ut_check
        self.coverage = coverage
        self._scoreboards: dict[str, Scoreboard] = {}

    def _scoreboard(self, name: str) -> Scoreboard:
        if name not in self._scoreboards:
            self._scoreboards[name] = Scoreboard(name)
        return self._scoreboards[name]

    def check(self, name: str, expected: Any, actual: Any) -> None:
        self._scoreboard(name).check(expected=expected, actual=actual)

    def check_widths(self, snapshot: PTWFilterSnapshot) -> None:
        actual = dict(snapshot.widths)
        expected = dict(OUTPUT_SPEC_WIDTHS)
        self.check("widths", expected=expected, actual=actual)

    def compare_cycle(self, expectation: CycleExpectation, snapshot: PTWFilterSnapshot) -> None:
        self.check("walk.valid", expected=expectation.walk.valid, actual=snapshot.walk_valid)
        if expectation.walk.valid:
            vpn_width = snapshot.widths.get(WALK_VPN)
            xlate_width = snapshot.widths.get(WALK_S2XLATE)
            self.check(
                "walk.vpn",
                expected=_mask(expectation.walk.vpn, vpn_width),
                actual=snapshot.walk_vpn,
            )
            self.check(
                "walk.s2xlate",
                expected=_mask(expectation.walk.s2xlate, xlate_width),
                actual=snapshot.walk_s2xlate,
            )

        self.check("fill.valid", expected=expectation.fill.valid, actual=snapshot.fill_valid)
        self.check(
            "fill.fromHwPrefetch",
            expected=_mask(0, snapshot.widths.get(FILL_FROMHW)),
            actual=snapshot.fill_from_hw_prefetch,
        )
        if expectation.fill.valid:
            self.check(
                "fill.getGpa",
                expected=_mask(expectation.fill.get_gpa, snapshot.widths.get(FILL_GETGPA)),
                actual=snapshot.fill_get_gpa,
            )
            for name, expected_value in expectation.fill.payload.as_dict().items():
                port = FILL_OUTPUT_PREFIX + name
                self.check(
                    f"fill.data.{name}",
                    expected=_mask(expected_value, snapshot.widths.get(port)),
                    actual=snapshot.fill_payload[name],
                )

    def build_observation(
        self,
        *,
        cycle_index: int,
        cycle_input: CycleInput,
        expectation: CycleExpectation,
        snapshot: PTWFilterSnapshot,
        history: Mapping[str, Any],
        in_flight_before_async: bool,
        delay_known: bool,
        inputs_known: bool,
        flush_chain_drained: bool,
    ) -> CycleObservation:
        reset_active = int(bool(cycle_input.reset))
        actual_walk_valid = snapshot.walk_valid if snapshot.walk_valid in (0, 1) else 0
        if actual_walk_valid == 0:
            send_event = "empty"
            wait_context = "no_wait"
        elif cycle_input.walk_ready:
            send_event = "accept"
            wait_context = "no_wait"
        else:
            payload = (snapshot.walk_vpn, snapshot.walk_s2xlate)
            prev_payload = history.get("wait_payload")
            if prev_payload is not None and payload != prev_payload:
                send_event = "switch"
            else:
                send_event = "hold"
            prev_candidate = history.get("wait_candidate_idx")
            current_candidate = expectation.walk.candidate_index
            if (
                prev_candidate is not None
                and current_candidate is not None
                and current_candidate < prev_candidate
            ):
                wait_context = "wait_lower_join"
            else:
                wait_context = "wait_hold"

        if reset_active and expectation.flush_active:
            clear_source = "reset"
        elif reset_active:
            clear_source = "reset"
        elif expectation.flush_active:
            clear_source = _source_name(expectation.flush_source_mask)
        else:
            clear_source = "none"
        clear_is_flush = int(bool(clear_source not in ("none", "reset")))
        continuous_flush = int(bool(clear_is_flush and history.get("prev_flush_clear", 0)))

        compare_valid = int(expectation.compare_valid)
        consecutive_reply = int(bool(compare_valid and history.get("prev_compare_valid", 0)))

        duplicate_marker = (
            "sent" if expectation.duplicate_sent == 1 else "unsent"
        ) if expectation.allocation_outcome == "duplicate" else "unsent"

        return CycleObservation(
            cycle=cycle_index,
            ask_valid=int(cycle_input.ask is not None),
            reset_active=reset_active,
            inputs_known=int(bool(inputs_known)),
            flush_chain_drained=int(bool(flush_chain_drained)),
            alloc_outcome=expectation.allocation_outcome,
            duplicate_marker=duplicate_marker,
            same_edge_release=int(bool(expectation.fill.valid)),
            send_event=send_event,
            wait_candidate_context=wait_context,
            compare_valid=compare_valid,
            reset_span=reset_active,
            hit_count=expectation.hit_count,
            exception_present=expectation.exception_present,
            consecutive_reply=consecutive_reply,
            mode=expectation.mode,
            effective_level=expectation.effective_level,
            entry_n=expectation.effective_n,
            low_bits_differ=expectation.low_bits_differ,
            g_flag=expectation.fill.payload["s1_entry_perm_g"],
            ident_match=expectation.ident_match,
            index_applicable=expectation.index_applicable,
            index_selected_true=expectation.index_selected_true,
            clear_source=clear_source,
            clear_family="reset" if reset_active else "flush",
            clear_is_flush=clear_is_flush,
            consecutive_flush=continuous_flush,
            clear_in_flight=int(bool(in_flight_before_async)),
            clear_alloc_same_edge=int(bool(clear_source != "none" and cycle_input.ask is not None)),
            clear_handshake_same_edge=int(
                bool(
                    clear_source != "none"
                    and actual_walk_valid == 1
                    and cycle_input.walk_ready
                )
            ),
            delay_history_known=int(bool(delay_known)),
        )

    def sample_coverage(self, observation: CycleObservation) -> None:
        if self.coverage is not None:
            self.coverage.sample_cycle(observation)

    def update_history(
        self,
        history: dict[str, Any],
        cycle_input: CycleInput,
        expectation: CycleExpectation,
        snapshot: PTWFilterSnapshot,
        observation: CycleObservation,
    ) -> None:
        history["prev_reset"] = int(bool(cycle_input.reset))
        history["prev_compare_valid"] = int(expectation.compare_valid)
        history["prev_flush_clear"] = int(observation.clear_is_flush)
        actual_valid = snapshot.walk_valid if snapshot.walk_valid in (0, 1) else 0
        waiting = bool(actual_valid and not cycle_input.walk_ready)
        if waiting:
            history["wait_payload"] = (snapshot.walk_vpn, snapshot.walk_s2xlate)
            history["wait_candidate_idx"] = expectation.walk.candidate_index
        else:
            history["wait_payload"] = None
            history["wait_candidate_idx"] = None
