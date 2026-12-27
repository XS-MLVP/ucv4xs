"""Native arbitration, translation, miss and performance observations."""

import pytest

from ..env.cache_replay import CacheReplay
from ..env.resource_observer import ResourceObserver
from ..env.scenario_support import capture_l1_batch, expected_line_words, l1_get, prepare_wire
from ..transactions import L1Request
from .test_cache_data_replay import HOT_INPUTS
from .test_prefetch_and_receive import _HINT_ARBITER, _collect_hint_episode, _drain_hints
from .test_train_window import _check_window

pytestmark = pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)


def _hint_requests(native, lanes):
    wire = prepare_wire(native, node_id=0x68)
    wire.bind_internal(_HINT_ARBITER)
    requests = {}
    for lane in lanes:
        address = 0x80007000 + lane * 64
        source = (0x40, 1, 0x42, 3)[lane]
        capture_l1_batch(wire, [l1_get(lane=lane, source=source, address=address)],
                         {address: expected_line_words(address)}, miss_addresses=(address,))
        requests[lane] = L1Request.get(lane=lane, source=source, address=address,
                                       user_reqSource=1, user_alias=0, user_vaddr=0,
                                       user_needHint=1, echo_isKeyword=int(lane < 2))
    _drain_hints(wire, cycles=24)
    return wire, requests


def _check_contention(wire, requests, groups):
    _, _, events, samples = _collect_hint_episode(wire, list(requests.values()), cycles=40)
    for group in groups:
        pending = {x["cycle"] for x in samples
                   if x[f"g{group}_in{group}"] and x[f"g{group}_in{group+2}"]}
        responses = [(cycle, source, bit) for cycle, g, source, bit in events if g == group]
        assert pending and any(c in pending for c, _, _ in responses), (group, pending, events)
        assert all(source == group for c, source, _ in responses if c in pending), responses
        assert sorted((source, bit) for _, source, bit in responses) == [(group, 1), (group+2, 0)]
        assert all(b[0] - a[0] >= 2 for a, b in zip(responses, responses[1:]))
    _drain_hints(wire, cycles=6)


@pytest.mark.scenario("S-PFHINT-PRIO-G0")
def test_template_hint_group0_fixed_priority(coupled_l2_native_dut):
    wire, requests = _hint_requests(coupled_l2_native_dut, (0, 2))
    for _ in range(2):
        _check_contention(wire, requests, (0,))


@pytest.mark.scenario("S-PFHINT-PRIO-G1")
def test_template_hint_group1_fixed_priority(coupled_l2_native_dut):
    wire, requests = _hint_requests(coupled_l2_native_dut, (1, 3))
    for _ in range(2):
        _check_contention(wire, requests, (1,))


@pytest.mark.scenario("S-PFHINT-CONTENTION")
def test_template_hint_continuous_contention(coupled_l2_native_dut):
    wire, requests = _hint_requests(coupled_l2_native_dut, range(4))
    for _ in range(3):
        _check_contention(wire, requests, (0, 1))


@pytest.mark.scenario("S-PFHINT-RECOVERY")
def test_template_hint_contention_recovery(coupled_l2_native_dut):
    wire, requests = _hint_requests(coupled_l2_native_dut, (0, 2))
    _check_contention(wire, requests, (0,))
    _, _, events, _ = _collect_hint_episode(wire, [requests[2]], cycles=34)
    assert [(g, source, bit) for _, g, source, bit in events] == [(0, 2, 0)]


@pytest.mark.scenario("S-TLB-REQ-SINGLE")
def test_template_tlb_request_and_priority(coupled_l2_native_dut, record_property):
    """Check translation request identity. Simultaneous producer priority remains open."""
    _check_window(coupled_l2_native_dut, record_property, "long")


@pytest.mark.scenario("S-TLB-ATTR-VARIANTS")
@pytest.mark.parametrize("variant", ("deny", "remap"))
def test_template_tlb_attribute_variants(coupled_l2_native_dut, record_property, variant):
    """Compare paired permission and remap responses against the input-side peer."""
    _check_window(coupled_l2_native_dut, record_property, variant)


def _observe_four_slices(native, performance):
    replay = CacheReplay(native, "data-ways-384-20261218", 10447, HOT_INPUTS)
    monitor = ResourceObserver(replay, performance=performance)
    replay.run((monitor.observe,))
    assert monitor.samples > 10_000 and monitor.nonzero == set(range(4))
    assert replay.tl and replay.chi


@pytest.mark.scenario("S-STAT-MISS-CAUSE")
def test_template_miss_cause_observability(coupled_l2_native_dut):
    """Check the registered OR across four slice miss outputs, including quiet edges."""
    _observe_four_slices(coupled_l2_native_dut, False)


@pytest.mark.scenario("S-STAT-PERF-MAP")
def test_template_performance_event_mapping(coupled_l2_native_dut):
    """Compare all 64 exported event counters with their two-cycle child histories."""
    _observe_four_slices(coupled_l2_native_dut, True)
