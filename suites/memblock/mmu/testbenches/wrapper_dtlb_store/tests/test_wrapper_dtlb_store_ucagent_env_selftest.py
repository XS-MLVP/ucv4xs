"""Environment self-checks for TlbStorageWrapper_2.

These selftests exercise the comparison, attribution, completion, and coverage
plumbing only. They are not DUT functional coverage credit.
"""

from copy import deepcopy

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.mmu.testbenches.wrapper_dtlb_store.env.ucagent import (
    CycleResult,
    ResponseSnapshot,
    make_write_payload,
    minimal_legal_sector_write,
)

SECTOR_S1 = {
    "tag": 0x2468,
    "asid": 3,
    "vmid": 0,
    "v": 1,
    "level": 0,
    "perm_r": 1,
    "perm_a": 1,
    "ppn": 0x34560 >> 3,
    "valididx": 1 << 2,
    "ppn_low": {2: 5},
}

AUTO_BINS = CoverGroupDef(
    "env_selftest_bins",
    (
        CoverPointDef(
            "observed_hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description="selftest auxiliary coverage point",
        ),
    ),
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_comparator_known_good_and_single_field_error(ut_check):
    """A compliant sample passes; a one-field mutation fails at the same check."""
    expected = {"hit": 1, "ppn_0": 0x34565, "perm_vra": {"v": 1, "r": 1, "a": 1}}
    observed = deepcopy(expected)

    ut_check("M-SECTOR-HIT-R0", expected=expected["hit"], actual=observed["hit"])
    ut_check("M-SECTOR-PPN-R0", expected=expected["ppn_0"],
             actual=observed["ppn_0"])
    ut_check("M-SECTOR-PERM-R0", expected=expected["perm_vra"],
             actual=observed["perm_vra"])

    wrong = deepcopy(observed)
    wrong["ppn_0"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-PPN-R0"):
        ut_check("M-SECTOR-PPN-R0", expected=expected["ppn_0"],
                 actual=wrong["ppn_0"])


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_payload_controls():
    """Unknown fields and overflowing values are rejected before driving pins."""
    payload = make_write_payload(s1=SECTOR_S1)
    assert payload["data"]["s1"]["entry"]["tag"] == 0x2468
    assert payload["data"]["s1"]["valididx_2"] == 1
    assert payload["data"]["s1"]["ppn_low_2"] == 5

    with pytest.raises(ValueError, match="unknown s1 write fields"):
        make_write_payload(s1={"bogus": 1})
    with pytest.raises(ValueError, match="ppn_low"):
        make_write_payload(s1={"ppn_low": 3})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bubble_attribution_control():
    """Bubble snapshots remain observable but are rejected as lane responses."""
    lane0 = ResponseSnapshot(0, 7, 1, 0x34565, 0, 0, 0,
                             {"v": 1}, {}, 0)
    lane1 = ResponseSnapshot(1, 7, 0, 0, 0, 0, 0,
                             {}, {}, 0)
    result = CycleResult(
        tick=7,
        requested=frozenset({0}),
        responses={0: lane0},
        observed={0: lane0, 1: lane1},
        multi_hit=0,
        csr={},
    )
    assert result.response(0).hit == 1
    with pytest.raises(KeyError, match="lane 1"):
        result.response(1)
    assert result.raw_lane(1).hit == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_auxiliary_coverage_sampling_controls():
    """Auxiliary capture=False group records the observed bins locally."""
    group = AUTO_BINS.instantiate("env_selftest.aux", capture=False)
    assert group.point_coverage("observed_hit") == 0
    sample = group.sample({"observed_hit": 1})
    assert sample is not None
    partial = group.point_coverage("observed_hit")
    assert 0 < partial < 100
    group.sample({"observed_hit": 0})
    assert group.point_coverage("observed_hit") == 100
    assert group.covered
    assert group.report()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_dut_known_sample_and_error_controls(uca_wrapper_dtlb_store_env):
    """Known sector sample is sampled and compared; one-field mutation fails."""
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=SECTOR_S1)
    await env.idle(2)

    expected = env.predict(vpn=0x12342)
    response = await env.read(0, vpn=0x12342)
    actual = {
        "hit": response.hit,
        "ppn_0": response.ppn_0,
        "perm_vra": {
            "v": response.perm_0["v"],
            "r": response.perm_0["r"],
            "a": response.perm_0["a"],
        },
    }
    exp = {
        "hit": expected["hit"],
        "ppn_0": expected["ppn_0"],
        "perm_vra": {
            "v": expected["perm_0"]["v"],
            "r": expected["perm_0"]["r"],
            "a": expected["perm_0"]["a"],
        },
    }
    env.check("M-SECTOR-HIT-R0", expected=exp["hit"], actual=actual["hit"])
    env.check("M-SECTOR-PPN-R0", expected=exp["ppn_0"], actual=actual["ppn_0"])
    env.check("M-SECTOR-PERM-R0", expected=exp["perm_vra"],
              actual=actual["perm_vra"])

    wrong = deepcopy(actual)
    wrong["ppn_0"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-SECTOR-PPN-R0"):
        env.check("M-SECTOR-PPN-R0", expected=exp["ppn_0"],
                  actual=wrong["ppn_0"])

    miss = await env.read(0, vpn=0x12343)
    env.check("M-SECTOR-SUBPAGE3-MISS", expected=0, actual=miss.hit)

    lane1 = await env.read(1, vpn=0x12342)
    env.check("M-SECTOR-R1-HIT", expected=expected["hit"], actual=lane1.hit)
    env.check("M-SECTOR-R1-PPN", expected=expected["ppn_0"],
              actual=lane1.ppn_0)

    pair = await env.read_pair(request0={"vpn": 0x12342}, request1=None)
    assert pair.requested == frozenset({0})
    with pytest.raises(KeyError):
        pair.response(1)
    env.check("SELFTEST-LANE-BUBBLE", expected=True, actual=1 not in pair.requested)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_completion_control(uca_wrapper_dtlb_store_env):
    """finish rejects an outstanding obligation, then succeeds once settled."""
    env = uca_wrapper_dtlb_store_env
    await env.idle(1)
    env._pending = 1
    try:
        with pytest.raises(RuntimeError, match="outstanding"):
            await env.finish()
    finally:
        env._pending = 0
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_api_validation_and_sampled_widths(uca_wrapper_dtlb_store_env):
    """Reject bad request shapes, keep response widths, and distinguish four steps."""
    env = uca_wrapper_dtlb_store_env
    full_bits = {"vpn": 1, "s2xlate": 0, "fromHwPrefetch": 0}
    with pytest.raises(ValueError, match="unknown read request fields"):
        await env.read_pair(request0={"bits": full_bits, "opcode": 1})
    with pytest.raises(ValueError, match="missing read bits fields"):
        await env.read_pair(request0={"bits": {"vpn": 1}})
    with pytest.raises(ValueError, match="unknown read bits fields"):
        await env.read_pair(request0={"bits": {**full_bits, "bogus": 0}})
    with pytest.raises(ValueError, match="unknown read request fields"):
        await env.read_pair(request0={"vpn": 1, "bogus": 0})

    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=minimal_legal_sector_write())
    await env.idle(2)
    result = await env.read_pair(request0={"vpn": 0x12342})
    assert result.accepted == frozenset({0})
    response = env.response(result, 0)
    assert response.sampled_widths["hit"] == 1
    assert response.sampled_widths["ppn_0"] == 36
    assert env.outstanding == 0
    with pytest.raises(KeyError):
        env.response(result, 1)
