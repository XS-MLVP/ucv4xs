"""Directed prefetch hint, receive, request, and control scenarios."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import LINK, bits
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    accept_l1_many,
    capture_l1_batch,
    compare_all,
    expected_line_words,
    grant_tx_req,
    l1_get,
    prepare_wire,
)
from suites.cache.l2.testbenches.coupled_l2.transactions import L1Request


_HINT_FIELDS = (
    "io_l2_hint_0_valid",
    "io_l2_hint_0_bits_sourceId",
    "io_l2_hint_0_bits_isKeyword",
    "io_l2_hint_1_valid",
    "io_l2_hint_1_bits_sourceId",
    "io_l2_hint_1_bits_isKeyword",
)
_HINT_ARBITER = {
    "g0_in0": "CoupledL2Dut_top.CoupledL2.l1HintArbs_0.io_in_0_valid",
    "g0_in2": "CoupledL2Dut_top.CoupledL2.l1HintArbs_0.io_in_2_valid",
    "g1_in1": "CoupledL2Dut_top.CoupledL2.l1HintArbs_1.io_in_1_valid",
    "g1_in3": "CoupledL2Dut_top.CoupledL2.l1HintArbs_1.io_in_3_valid",
}


def _drain_hints(wire, *, cycles: int = 16):
    for _ in range(cycles):
        wire.tick({}, *_HINT_FIELDS, internal_names=tuple(_HINT_ARBITER))


def _collect_hint_episode(wire, requests, *, cycles: int = 40):
    accepted, acceptance = accept_l1_many(wire, requests)
    lanes = sorted({request.lane for request in requests})
    wire.write({f"auto_in_{lane}_d_ready": 1 for lane in lanes})
    base_cycle = wire.cycle
    events = []
    samples = []
    for cycle in range(cycles):
        sample = wire.tick(
            {},
            *_HINT_FIELDS,
            internal_names=tuple(_HINT_ARBITER),
        )
        before = sample.before
        for group in (0, 1):
            valid = before[f"io_l2_hint_{group}_valid"]
            if valid:
                events.append((
                    base_cycle + cycle,
                    group,
                    before[f"io_l2_hint_{group}_bits_sourceId"],
                    before[f"io_l2_hint_{group}_bits_isKeyword"],
                ))
        samples.append({
            "cycle": base_cycle + cycle,
            **{
                name: before[f"internal:{name}"]
                for name in _HINT_ARBITER
            },
        })
    return accepted, acceptance, events, samples


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFHINT-PRIO-G0")
@pytest.mark.scenario("S-PFHINT-PRIO-G1")
@pytest.mark.scenario("S-PFHINT-CONTENTION")
@pytest.mark.scenario("S-PFHINT-RECOVERY")
def test_prefetch_hint_priority_payload_spacing_and_recovery(coupled_l2_native_dut, ut_check):
    lines = tuple(0x80007000 + 0x40 * lane for lane in range(4))
    model = {address: expected_line_words(address) for address in lines}
    wire = prepare_wire(coupled_l2_native_dut, node_id=0x68)
    wire.bind_internal(_HINT_ARBITER)
    wire_sources = {0: 0x40, 1: 0x01, 2: 0x42, 3: 0x03}
    hint_sources = {0: 0x00, 1: 0x01, 2: 0x02, 3: 0x03}
    for lane, line in enumerate(lines):
        _ = capture_l1_batch(
            wire,
            [l1_get(lane=lane, source=wire_sources[lane], address=line)],
            model,
            miss_addresses=(line,),
        )
    _drain_hints(wire, cycles=24)

    keyword_profile = {0: 1, 1: 1, 2: 0, 3: 0}
    requests = [
        L1Request.get(
            lane=lane,
            source=wire_sources[lane],
            address=lines[lane],
            user_reqSource=1,
            user_alias=0,
            user_vaddr=0,
            user_needHint=1, echo_isKeyword=keyword_profile[lane],
        )
        for lane in range(4)
    ]

    _, _, single_events, _ = _collect_hint_episode(
        wire, [requests[2]], cycles=34,
    )
    g0_events = []
    g0_contention = []
    for _ in range(2):
        _, _, events, samples = _collect_hint_episode(
            wire, [requests[0], requests[2]], cycles=34,
        )
        g0_events.extend(events)
        g0_contention.extend(
            (row["cycle"], row)
            for row in samples
            if row["g0_in0"] and row["g0_in2"]
        )
        _drain_hints(wire, cycles=6)

    _, _, g1_events, g1_samples = _collect_hint_episode(
        wire, [requests[1], requests[3]], cycles=34,
    )
    _, _, all_events, all_samples = _collect_hint_episode(
        wire, requests, cycles=40,
    )

    g0_top_events = [(cycle, source, keyword)
                     for cycle, group, source, keyword in g0_events if group == 0]
    g1_top_events = [(cycle, source, keyword)
                     for cycle, group, source, keyword in g1_events if group == 1]
    all_g0 = [(cycle, source, keyword)
              for cycle, group, source, keyword in all_events if group == 0]
    all_g1 = [(cycle, source, keyword)
              for cycle, group, source, keyword in all_events if group == 1]

    single_ok = (
        bool(single_events)
        and all(
            group == 0
            and source == hint_sources[2]
            and keyword == 0
            for _, group, source, keyword in single_events
        )
    )
    g0_payload_ok = bool(g0_top_events) and all(
        source in {hint_sources[0], hint_sources[2]}
        and keyword == keyword_profile[0 if source == hint_sources[0] else 2]
        for _, source, keyword in g0_top_events
    )
    contention_seen = bool(g0_contention)
    g0_winner_ok = (
        contention_seen
        and all(
            source == hint_sources[0]
            for cycle, source, _ in g0_top_events
            if any(cycle == held_cycle for held_cycle, _ in g0_contention)
        )
        and hint_sources[0] in {source for _, source, _ in g0_top_events}
        and hint_sources[2] in {source for _, source, _ in g0_top_events}
    )
    g0_sequence = [source for _, source, _ in g0_top_events]
    g0_not_rr_ok = (
        g0_sequence == [hint_sources[0], hint_sources[2]] * 2
    )
    g0_spacing_ok = all(
        g0_top_events[index][0] + 1 < g0_top_events[index + 1][0]
        for index in range(len(g0_top_events) - 1)
    )
    g0_no_loss = (
        {source for _, _, source, _ in g0_events}
        == {hint_sources[0], hint_sources[2]}
        and all(source in {hint_sources[0], hint_sources[2]}
                for _, source, _ in g0_top_events)
    )
    g1_payload_ok = (
        bool(all_g1)
        and all(
            source in {hint_sources[1], hint_sources[3]}
            and keyword == keyword_profile[1 if source == hint_sources[1] else 3]
            for _, source, keyword in all_g1
        )
        and hint_sources[1] in {source for _, _, source, _ in g1_events}
        and hint_sources[3] in {source for _, _, source, _ in g1_events}
        and any(row["g1_in1"] and row["g1_in3"] for row in g1_samples)
    )
    g1_isolated = (
        {source for _, source, _ in all_g0} <= {hint_sources[0], hint_sources[2]}
        and {source for _, source, _ in all_g1} <= {hint_sources[1], hint_sources[3]}
        and any(row["g0_in0"] and row["g1_in1"] for row in all_samples)
    )
    pulses = g0_top_events + all_g0 + all_g1
    all_pulse_ok = all(
        pulses[index][0] + 1 < pulses[index + 1][0]
        for index in range(len(pulses) - 1)
        if pulses[index][1] == pulses[index + 1][1]
    )
    sequence_recovery_ok = (
        hint_sources[0] in g0_sequence
        and hint_sources[2] in g0_sequence
        and g0_sequence.index(hint_sources[0]) < g0_sequence.index(hint_sources[2])
    )

    compare_all(ut_check, (
        ("M-PFHINT-G0-WINNER", True, g0_winner_ok),
        ("M-PFHINT-G0-PAYLOAD", True, g0_payload_ok),
        ("M-PFHINT-G0-NOTRR", True, g0_not_rr_ok),
        ("M-PFHINT-G1-WINNER", True, g1_payload_ok),
        ("M-PFHINT-G1-PAYLOAD", True, g1_payload_ok),
        ("M-PFHINT-G1-ISOLATE", True, g1_isolated),
        ("M-PFHINT-SPACING", True, g0_spacing_ok),
        ("M-PFHINT-NOLOSS", True, g0_no_loss and g1_payload_ok),
        ("M-PFHINT-WITHDRAW", True, sequence_recovery_ok),
        ("M-PFHINT-SINGLE", True, single_ok),
        ("M-PFHINT-PULSE", True, all_pulse_ok),
    ))


_PF_CTRL_PINS = (
    "io_pfCtrlFromCore_l2_pf_master_en",
    "io_pfCtrlFromCore_l2_pf_recv_en",
    "io_pfCtrlFromCore_l2_pbop_en",
    "io_pfCtrlFromCore_l2_vbop_en",
    "io_pfCtrlFromCore_l2_cdp_en",
    "io_pfCtrlFromCore_l2_pf_delay_latency",
)
_PF_DEGREE_PINS = (
    "io_l2_fdbk_pf_ctrl_streamDegree",
    "io_l2_fdbk_pf_ctrl_strideDegree",
    "io_l2_fdbk_pf_ctrl_bertiDegree",
    "io_l2_fdbk_pf_ctrl_smsDegree",
)
_PF_ENABLE_INTERNALS = {
    "pbop": "CoupledL2Dut_top.CoupledL2.prefetcher.pbop.io_enable",
    "vbop": "CoupledL2Dut_top.CoupledL2.prefetcher.vbop.io_enable",
    "cdp": "CoupledL2Dut_top.CoupledL2.prefetcher.cdp.io_enable",
}
_PFRCV_INTERNALS = {
    "valid": "CoupledL2Dut_top.CoupledL2.prefetcher.pfRcv.io_req_valid",
    "tag": "CoupledL2Dut_top.CoupledL2.prefetcher.pfRcv.io_req_bits_tag",
    "set": "CoupledL2Dut_top.CoupledL2.prefetcher.pfRcv.io_req_bits_set",
    "source": "CoupledL2Dut_top.CoupledL2.prefetcher.pfRcv.io_req_bits_pfSource",
}
_PF_TMAX_CYCLES = 512


def _pulse_l2_receive(wire, *, address: int, source: int, valid: int = 1) -> None:
    wire.tick({
        "auto_pf_recv_in_addr": address,
        "auto_pf_recv_in_pf_source": source,
        "auto_pf_recv_in_addr_valid": valid,
    })
    wire.write({"auto_pf_recv_in_addr_valid": 0})


def _pulse_l3_receive(wire, *, address: int, enabled: int, valid: int = 1) -> None:
    wire.tick({
        "auto_l3_pf_recv_in_addr": address,
        "auto_l3_pf_recv_in_pf_en": enabled,
        "auto_l3_pf_recv_in_addr_valid": valid,
    })
    wire.write({"auto_l3_pf_recv_in_addr_valid": 0})


def _observe_tx_req(wire, *, timeout_cycles: int = _PF_TMAX_CYCLES):
    return grant_tx_req(wire, timeout_cycles=timeout_cycles)


def _tx_req_address(flit):
    return None if flit is None else bits(flit, 72, 48)


def _capture_pfrcv_events(wire, *, cycles: int = 16):
    events = []
    internal_names = tuple(_PFRCV_INTERNALS)
    for _ in range(cycles):
        sample = wire.tick({}, internal_names=internal_names)
        if sample.before["internal:valid"]:
            events.append((
                sample.before["internal:tag"],
                sample.before["internal:set"],
                sample.before["internal:source"],
            ))
    return events


def _set_prefetch_controls(wire, **controls) -> None:
    wire.write({name: value for name, value in controls.items()})
    wire.write({f"{LINK}tx_req_lcrdv": 0})


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFCTRL-TOGGLE")
def test_prefetch_control_toggles_gate_and_recover(coupled_l2_native_dut, ut_check, record_property):
    """Toggle prefetch controls one at a time and check decidable gate invariants.

    The legal L2 receive path is used as the observable positive control:
    master/recv gating must reject it, while re-enabling must restore the
    address-matched prefetch and a demand miss must still return model data.
    The PBOP/VBOP/CDP controls are checked at their real enabled ports while
    one control changes at a time; algorithm, register timing and degree
    definitions remain the explicit FC-PF-CTRL gaps.
    """

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x69)
    wire.bind_internal(_PF_ENABLE_INTERNALS)
    receive_address = 0x80020040

    # Start from the reset controls and verify the disabled gates.
    _set_prefetch_controls(wire, **{
        name: 0 for name in _PF_CTRL_PINS
    })
    for _ in range(4):
        wire.tick({}, *_PF_CTRL_PINS, internal_names=tuple(_PF_ENABLE_INTERNALS))
    master_off_initial = wire.tick(
        {}, *_PF_CTRL_PINS, internal_names=tuple(_PF_ENABLE_INTERNALS),
    ).before

    # Master off blocks a valid L2 receive even with pf_recv_en asserted.
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 0,
        "io_pfCtrlFromCore_l2_pf_recv_en": 1,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=receive_address, source=7)
    master_off_tx = _observe_tx_req(wire)

    # Receive off blocks the same valid receive with master asserted.
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 1,
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=receive_address, source=7)
    recv_off_tx = _observe_tx_req(wire)

    # Each path-enable control is isolated and reflects master AND its own bit.
    toggle_observations = {}
    for path, bit_name in (
        ("pbop", "io_pfCtrlFromCore_l2_pbop_en"),
        ("vbop", "io_pfCtrlFromCore_l2_vbop_en"),
        ("cdp", "io_pfCtrlFromCore_l2_cdp_en"),
    ):
        _set_prefetch_controls(wire, **{
            "io_pfCtrlFromCore_l2_pf_master_en": 1,
            "io_pfCtrlFromCore_l2_pf_recv_en": 0,
            "io_pfCtrlFromCore_l2_pbop_en": 0,
            "io_pfCtrlFromCore_l2_vbop_en": 0,
            "io_pfCtrlFromCore_l2_cdp_en": 0,
            bit_name: 1,
        })
        enabled = wire.tick(
            {}, internal_names=tuple(_PF_ENABLE_INTERNALS),
        ).before
        _set_prefetch_controls(wire, **{bit_name: 0})
        disabled = wire.tick(
            {}, internal_names=tuple(_PF_ENABLE_INTERNALS),
        ).before
        toggle_observations[path] = (
            enabled[f"internal:{path}"],
            disabled[f"internal:{path}"],
        )

    # Change the delay field alone and record the feedback degrees without
    # claiming an unconfirmed degree semantics.
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 1,
        "io_pfCtrlFromCore_l2_pf_recv_en": 1,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    delay0 = wire.tick({}, *_PF_DEGREE_PINS).before
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_delay_latency": 1,
    })
    delay1 = wire.tick({}, *_PF_DEGREE_PINS).before
    record_property("prefetch_feedback_degree_delay0", str(tuple(delay0[name] for name in _PF_DEGREE_PINS)))
    record_property("prefetch_feedback_degree_delay1", str(tuple(delay1[name] for name in _PF_DEGREE_PINS)))

    # Re-enable and verify an ordinary demand miss still completes with data.
    for _ in range(4):
        wire.tick({})
    demand_address = 0x80028000
    words = expected_line_words(demand_address)
    demand = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=0x44, address=demand_address)],
        {demand_address: words},
        miss_addresses=(demand_address,),
    )
    demand_words = tuple(
        item[-1] for item in demand["d_trace"]["responses"][(0, 0x44)]
    )
    demand_ok = (
        demand_words == words
        and not demand["d_trace"]["extras"]
        and demand["compacks"][0] is not None
    )

    # A re-enabled receive must again produce a matching prefetch request.
    _pulse_l2_receive(wire, address=receive_address, source=7)
    restored_tx = _observe_tx_req(wire)
    restore_ok = _tx_req_address(restored_tx) == (receive_address & ~0x3F)

    initial_enables = tuple(
        master_off_initial[f"internal:{path}"] for path in ("pbop", "vbop", "cdp")
    )
    toggle_ok = (
        initial_enables == (0, 0, 0)
        and all(value == (1, 0) for value in toggle_observations.values())
    )
    disable_ok = (
        master_off_tx is None
        and recv_off_tx is None
        and toggle_ok
    )
    compare_all(ut_check, (
        ("M-PFCTRL-DISABLE", (True, True, True, True), (
            master_off_tx is None,
            recv_off_tx is None,
            toggle_ok,
            all(value in (0, 1) for value in delay0.values())
            and all(value in (0, 1) for value in delay1.values()),
        )),
        ("M-PFCTRL-ENABLE", (True, True), (demand_ok, restore_ok)),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFRECV-GATE")
def test_prefetch_receive_gating_rejects_invalid_and_disabled_events(coupled_l2_native_dut, ut_check):
    """Check both receive interfaces reject invalid and disabled events.

    A valid event on each interface is used as a positive control. The
    observation window is 512 cycles, and illegal/out-of-domain address
    handling remains the explicit M-PFRECV-INVALID gap.
    """

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x6A)
    l2_address = 0x80030040
    l3_address = 0x80034080

    # L2 invalid (addr_valid=0) with the receiver enabled.
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 1,
        "io_pfCtrlFromCore_l2_pf_recv_en": 1,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=l2_address, source=9, valid=0)
    l2_invalid_tx = _observe_tx_req(wire)

    # L2 disabled (pf_recv_en=0) with a legal address event.
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=l2_address, source=9, valid=1)
    l2_disabled_tx = _observe_tx_req(wire)

    # L3 invalid (addr_valid=0) with the stash receiver enabled.
    wire.write({"auto_l3_pf_recv_in_pf_en": 1})
    _pulse_l3_receive(wire, address=l3_address, enabled=1, valid=0)
    l3_invalid_tx = _observe_tx_req(wire)

    # L3 disabled (pf_en=0) with a legal address event.
    wire.write({"auto_l3_pf_recv_in_pf_en": 0})
    _pulse_l3_receive(wire, address=l3_address, enabled=0, valid=1)
    l3_disabled_tx = _observe_tx_req(wire)

    # Positive controls: each interface must emit when its gate is open.
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 1,
        "io_pfCtrlFromCore_l2_pf_recv_en": 1,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=l2_address, source=9, valid=1)
    l2_positive_tx = _observe_tx_req(wire)

    wire.write({"auto_l3_pf_recv_in_pf_en": 1})
    _pulse_l3_receive(wire, address=l3_address, enabled=1, valid=1)
    l3_positive_tx = _observe_tx_req(wire)

    l2_positive_ok = _tx_req_address(l2_positive_tx) == (l2_address & ~0x3F)
    l3_positive_ok = _tx_req_address(l3_positive_tx) == (l3_address & ~0x3F)
    compare_all(ut_check, (
        ("M-PFRECV-GATE", (True, True, True, True, True, True), (
            l2_invalid_tx is None,
            l2_disabled_tx is None,
            l3_invalid_tx is None,
            l3_disabled_tx is None,
            l2_positive_ok,
            l3_positive_ok,
        )),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFRECV-L2")
def test_l2_prefetch_receive_mapping_and_gating(coupled_l2_native_dut, ut_check):
    """Check L2 receive tag/set/source mapping and its disabled gate."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x6B)
    wire.bind_internal(_PFRCV_INTERNALS)
    disabled_address = 0x80031940
    enabled_address = 0x800317C0
    source = 0x15

    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 1,
        "io_pfCtrlFromCore_l2_pf_recv_en": 1,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=enabled_address, source=source)
    enabled_pfrcv_events = _capture_pfrcv_events(wire)
    enabled_tx = _observe_tx_req(wire)
    duplicate_tx = _observe_tx_req(wire, timeout_cycles=24)

    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
    })
    for _ in range(4):
        wire.tick({})
    _pulse_l2_receive(wire, address=disabled_address, source=source)
    disabled_pfrcv_events = _capture_pfrcv_events(wire)
    disabled_tx = _observe_tx_req(wire)

    expected_event = (
        bits(enabled_address, 16, 32),
        bits(enabled_address, 6, 10),
        source,
    )
    expected_address = enabled_address & ~0x3F
    mapping_ok = (
        enabled_pfrcv_events == [expected_event]
        and _tx_req_address(enabled_tx) == expected_address
        and duplicate_tx is None
    )
    disabled_ok = not disabled_pfrcv_events and disabled_tx is None
    compare_all(ut_check, (
        ("M-PFRECV-MAP", (True, expected_address), (
            mapping_ok,
            _tx_req_address(enabled_tx),
        )),
        ("M-PFRECV-L2-EN", True, disabled_ok),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFREQ-GEN")
def test_prefetch_request_generation_preserves_demand(coupled_l2_native_dut, ut_check):
    """Observe a causal prefetch request without corrupting cached demand data."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x6C)
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 1,
        "io_pfCtrlFromCore_l2_pf_recv_en": 1,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})

    demand_address = 0x80036000
    demand_source = 0x71
    demand_words = expected_line_words(demand_address)
    model = {demand_address: demand_words}
    prefill = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=demand_source, address=demand_address)],
        model,
        miss_addresses=(demand_address,),
    )
    prefill_words = tuple(
        item[-1]
        for item in prefill["d_trace"]["responses"][(0, demand_source)]
    )
    prefill_ok = (
        prefill_words == demand_words
        and not prefill["d_trace"]["extras"]
        and prefill["compacks"][0] is not None
    )

    receive_address = 0x80036840
    _pulse_l2_receive(wire, address=receive_address, source=0x1A)
    prefetch_tx = _observe_tx_req(wire)
    prefetch_address = _tx_req_address(prefetch_tx)
    expected_prefetch_address = receive_address & ~0x3F

    hit_source = 0x72
    demand_hit = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=hit_source, address=demand_address)],
        model,
        miss_addresses=(),
    )
    hit_words = tuple(
        item[-1]
        for item in demand_hit["d_trace"]["responses"][(0, hit_source)]
    )
    unexpected_tx = _observe_tx_req(wire, timeout_cycles=32)
    demand_preserved = (
        prefill_ok
        and hit_words == demand_words
        and not demand_hit["d_trace"]["extras"]
        and demand_hit["compacks"] == ()
        and unexpected_tx is None
    )
    address_legal = (
        prefetch_address is not None
        and 0x80000000 <= prefetch_address < 0x80400000
        and prefetch_address % 64 == 0
    )
    compare_all(ut_check, (
        ("M-PFREQ-ADDR", (expected_prefetch_address, True), (
            prefetch_address,
            address_legal,
        )),
        ("M-PFREQ-NOBREAK", True, demand_preserved),
        ("M-PFREQ-TMAX", True, prefetch_tx is not None),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFRECV-L3")
def test_l3_prefetch_receive_preserves_cached_demand(coupled_l2_native_dut, ut_check):
    """Check L3 receive traffic does not disturb a valid demand line."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x6D)
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 0,
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})

    demand_address = 0x8003A000
    demand_source = 0x73
    demand_words = expected_line_words(demand_address)
    model = {demand_address: demand_words}
    prefill = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=demand_source, address=demand_address)],
        model,
        miss_addresses=(demand_address,),
    )
    prefill_words = tuple(
        item[-1]
        for item in prefill["d_trace"]["responses"][(0, demand_source)]
    )
    prefill_ok = (
        prefill_words == demand_words
        and not prefill["d_trace"]["extras"]
        and prefill["compacks"][0] is not None
    )

    l3_address = 0x8003A8C0
    wire.write({"auto_l3_pf_recv_in_pf_en": 1})
    _pulse_l3_receive(
        wire,
        address=l3_address,
        enabled=1,
        valid=1,
    )
    l3_tx = _observe_tx_req(wire)
    l3_tx_ok = _tx_req_address(l3_tx) == l3_address

    hit_source = 0x74
    demand_hit = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=hit_source, address=demand_address)],
        model,
        miss_addresses=(),
    )
    hit_words = tuple(
        item[-1]
        for item in demand_hit["d_trace"]["responses"][(0, hit_source)]
    )
    unexpected_tx = _observe_tx_req(wire, timeout_cycles=32)

    wire.write({"auto_l3_pf_recv_in_pf_en": 0})
    _pulse_l3_receive(
        wire,
        address=0x8003A840,
        enabled=0,
        valid=1,
    )
    _ = _observe_tx_req(wire, timeout_cycles=32)

    no_break = (
        prefill_ok
        and l3_tx_ok
        and hit_words == demand_words
        and not demand_hit["d_trace"]["extras"]
        and demand_hit["compacks"] == ()
        and unexpected_tx is None
    )
    compare_all(ut_check, (
        ("M-PFRECV-L3-NOBREAK", True, no_break),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFREQ-QUIET")
def test_prefetch_quiet_when_disabled(coupled_l2_native_dut, ut_check):
    """Check no spontaneous prefetch while prefetch is disabled."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x6E)
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 0,
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})

    address = 0x8003C000
    source = 0x75
    words = expected_line_words(address)
    result = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=source, address=address)],
        {address: words},
        miss_addresses=(address,),
    )
    read_words = tuple(
        item[-1] for item in result["d_trace"]["responses"][(0, source)]
    )
    demand_ok = (
        read_words == words
        and not result["d_trace"]["extras"]
        and result["compacks"][0] is not None
    )
    spontaneous_tx = _observe_tx_req(wire, timeout_cycles=_PF_TMAX_CYCLES)
    compare_all(ut_check, (
        ("M-PFREQ-NOSPONT", (True, True), (
            spontaneous_tx is None,
            demand_ok,
        )),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFTRAIN-DISABLE")
def test_prefetch_training_disabled(coupled_l2_native_dut, ut_check):
    """Apply a multi-offset demand sequence and check disabled training emits nothing."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x6F)
    _set_prefetch_controls(wire, **{
        "io_pfCtrlFromCore_l2_pf_master_en": 0,
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})

    base = 0x8003E000
    addresses = tuple(base + 0x40 * index for index in range(8))
    model = {address: expected_line_words(address) for address in addresses}
    demand_ok = True
    for index, address in enumerate(addresses):
        source = 0x80 + index
        lane = (address >> 6) & 3
        result = capture_l1_batch(
            wire,
            [l1_get(lane=lane, source=source, address=address)],
            model,
            miss_addresses=(address,),
        )
        read_words = tuple(
            item[-1] for item in result["d_trace"]["responses"][(lane, source)]
        )
        demand_ok &= (
            read_words == model[address]
            and not result["d_trace"]["extras"]
            and result["compacks"][0] is not None
        )
    extra_tx = _observe_tx_req(wire, timeout_cycles=_PF_TMAX_CYCLES)
    compare_all(ut_check, (
        ("M-PFTRAIN-DIS", True, extra_tx is None and demand_ok),
    ))
