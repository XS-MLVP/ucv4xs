"""Environment/fixture self-checks for TLBFA (not DUT functional credit)."""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent import coverage as cov
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent import (
    EXPECTED_PORT_COUNT,
    PORT_SPECS,
    TLBFAEnv,
)
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.bundle import (
    BundleBindingError,
    PortSpec,
    _validate_pin,
)
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import Context, FillRequest


def _tag_from_vpn(vpn: int) -> int:
    """Build a level-0 N=0 35-bit tag matching a 38-bit VPN."""
    return (
        (((vpn >> 27) & 0x7FF) << 24)
        | (((vpn >> 18) & 0x1FF) << 15)
        | (((vpn >> 9) & 0x1FF) << 6)
        | ((vpn >> 3) & 0x3F)
    )


def _point_counts(report) -> dict[str, dict[str, int]]:
    mapping = {}
    for item in report.get("points", []):
        name = item.get("name") or item.get("point") or item.get("id")
        mapping[name] = item.get("counts", {})
    return mapping


class _FakePin:
    def __init__(self, width, *, is_in=True, is_out=False):
        self._width = width
        self._in = is_in
        self._out = is_out

    def IsInIO(self):
        return self._in

    def IsOutIO(self):
        return self._out

    def W(self):
        return self._width


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binding_rejects_missing_or_mismatched_ports():
    """Port binding must fail on missing ports, wrong direction or width."""
    assert len(PORT_SPECS) == EXPECTED_PORT_COUNT == 102
    assert len({spec.port for spec in PORT_SPECS}) == 102
    spec = PortSpec("lookup", "vpn", "io_r_req_0_bits_vpn", "in", 38)

    class _Missing:
        pass

    class _WrongWidth:
        io_r_req_0_bits_vpn = _FakePin(37, is_in=True)

    class _WrongDirection:
        io_r_req_0_bits_vpn = _FakePin(38, is_in=False, is_out=True)

    class _Good:
        io_r_req_0_bits_vpn = _FakePin(38, is_in=True)

    with pytest.raises(BundleBindingError, match="missing"):
        _validate_pin(_Missing(), spec)
    with pytest.raises(BundleBindingError, match="width mismatch"):
        _validate_pin(_WrongWidth(), spec)
    with pytest.raises(BundleBindingError, match="must be an input"):
        _validate_pin(_WrongDirection(), spec)
    assert _validate_pin(_Good(), spec) is _Good.io_r_req_0_bits_vpn


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_and_single_deviation(uca_tlbfa_env):
    """Exercise the real DUT fixture, comparison and coverage wiring."""
    env = uca_tlbfa_env
    assert isinstance(env.dut, ucagent_native_class("tlbfa", "TlbfaDut"))
    assert type(env.dut).__module__ == ucagent_native_class("tlbfa", "TlbfaDut").__module__
    assert env.record_coverage is False  # selftest never pollutes formal bins

    vpn = (0x1234567 << 3) | 0b101
    sub = vpn & 0x7
    ctx = Context(satp_asid=0x11, vsatp_asid=0x22, hgatp_vmid=0x3)
    env.set_context(ctx)

    # Post-reset probe miss observes the reset window without a new response.
    probe = await env.lookup(vpn, 0)
    assert probe.hit == 0 and probe.multi_hit == 0
    assert probe.touch_valid == 0

    fill_req = FillRequest(
        wayIdx=3,
        s2xlate=0,
        s1_entry_tag=_tag_from_vpn(vpn),
        s1_entry_asid=0x11,
        s1_entry_vmid=0x1,
        s1_entry_level=0,
        s1_entry_n=0,
        s1_entry_ppn=(0x1F << 33) | 0x1234567,
        s1_ppn_low=(1, 2, 3, 4, 5, 6, 7, 0),
        s1_valididx=1 << sub,
        s1_pteidx=0,
        s1_entry_v=1,
        s1_entry_perm_r=1,
        s1_entry_perm_w=1,
        s1_entry_perm_x=1,
        s1_entry_pbmt=2,
        s1_entry_perm_d=1,
        s2_entry_pbmt=1,
        s2_entry_perm_a=1,
    )
    fill_obs = await env.fill(fill_req)
    assert fill_obs.hit == 0 and fill_obs.multi_hit == 0
    assert fill_obs.touch_valid == 1 and fill_obs.touch_bits == 3
    assert fill_obs.expected.touch_valid == 1

    hit_obs = await env.lookup(vpn, 0)
    expected_ppn = ((fill_req.s1_entry_ppn & ((1 << 33) - 1)) << 3) | fill_req.s1_ppn_low[sub]
    assert hit_obs.hit == 1 and hit_obs.multi_hit == 0
    assert hit_obs.ppn == expected_ppn
    assert hit_obs.actual["pbmt"] == 2
    assert hit_obs.actual["g_pbmt"] == 1
    assert hit_obs.actual["perm_v"] == 1
    assert hit_obs.actual["perm_r"] == 1
    assert hit_obs.actual["g_perm_a"] == 1
    assert hit_obs.touch_valid == 1 and hit_obs.touch_bits == 3

    idle_obs = (await env.idle(1))[0]
    assert idle_obs.touch_valid == 0 and idle_obs.multi_hit == 0
    await env.finish(observe_cycles=1)

    # --- coverage wiring: same snapshots fed into capture=False probes ---
    probes = {
        name: definition.instantiate(f"tlbfa.selftest.envcheck.{name}", capture=False)
        for name, definition in cov.FORMAL_DEFINITIONS.items()
    }
    for sample in env.coverage_trace:
        probes[sample.kind].sample(sample.snapshot)

    assert {"input_sample", "lookup_result", "fill_transform", "touch_notify", "invalidate_clear"} <= {
        sample.kind for sample in env.coverage_trace
    }
    assert probes["input_sample"].samples >= 1
    assert probes["lookup_result"].samples >= 2
    assert probes["fill_transform"].samples == 1
    assert probes["touch_notify"].samples >= 3
    assert probes["invalidate_clear"].samples >= 3

    lookup_counts = _point_counts(probes["lookup_result"].report())
    assert lookup_counts["result"]["hit"] >= 1
    assert lookup_counts["result"]["miss"] >= 1
    assert lookup_counts["mode"]["mode0"] >= 2
    assert lookup_counts["ppn_concat"]["level0_plain"] >= 1

    fill_counts = _point_counts(probes["fill_transform"].report())
    assert fill_counts["fill_mode"]["mode0"] >= 1
    assert fill_counts["way_index"]["way_mid"] >= 1

    touch_counts = _point_counts(probes["touch_notify"].report())
    assert touch_counts["touch_source"]["write_touch"] >= 1
    assert touch_counts["touch_source"]["read_touch"] >= 1
    assert touch_counts["touch_source"]["no_touch"] >= 1
    assert touch_counts["touch_scenario"]["idle"] >= 1

    clear_counts = _point_counts(probes["invalidate_clear"].report())
    assert clear_counts["clear_effect"]["reset_cleared"] >= 1
    assert clear_counts["reset_recovery"]["post_reset_probe_miss"] >= 1
    assert clear_counts["reset_recovery"]["refill_then_hit"] >= 1

    # --- single-field deviation from the positive snapshot must be rejected ---
    env.checker.check_cycle(hit_obs.expected, dict(hit_obs.actual), units=None)
    bad = dict(hit_obs.actual)
    bad["ppn"] ^= 1 << 20
    with pytest.raises(ScoreboardMismatch, match="ppn"):
        env.checker.check_cycle(hit_obs.expected, bad, units=None)

    bad_hit = dict(hit_obs.actual)
    bad_hit["hit"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="hit"):
        env.checker.check_cycle(hit_obs.expected, bad_hit, units=None)

    bad_touch = dict(fill_obs.actual)
    bad_touch["touch_bits"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="touch_bits"):
        env.checker.check_cycle(fill_obs.expected, bad_touch, units=None)

    # Timing/attribution controls: the valid read/touch response must be
    # observed at its contract response cycle, not in an earlier miss cycle.
    with pytest.raises(ScoreboardMismatch, match="hit"):
        env.checker.check_cycle(hit_obs.expected, probe.actual, units=None)
    with pytest.raises(ScoreboardMismatch, match="touch_valid"):
        env.checker.check_cycle(fill_obs.expected, probe.actual, units=None)
