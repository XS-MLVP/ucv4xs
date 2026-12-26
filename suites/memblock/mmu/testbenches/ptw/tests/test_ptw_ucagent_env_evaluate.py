"""Environment self-checks with known-correct and single-error controls.

These tests verify only the interaction and comparison chain of the test
environment (and a coverage-sampling API check).  They are marked
``selftest``/``envcheck`` and do not claim DUT functional coverage.
"""

import copy

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptw.transactions import PtwRequest, PtwResponse


def _known_response():
    """Known-correct response derived from the independent spec contract."""
    entry = {
        "tag": 0x80402,
        "asid": 0x1234,
        "vmid": 0,
        "n": 0,
        "pbmt": 0,
        "perm_d": 1,
        "perm_a": 1,
        "perm_g": 0,
        "perm_u": 1,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
        "level": 2,
        "v": 1,
        "ppn": 0x8000,
        "ppn_low": 0,
        "af": 0,
        "pf": 0,
        "cf": 0,
    }
    return PtwResponse(
        source=1,
        s2xlate=0,
        entries=[dict(entry) for _ in range(8)],
        pteidx=0x1,
        not_super=0,
        h_resp={},
        gpf=0,
        gaf=0,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_response_comparison_positive_and_single_error(uca_ptw_env):
    env = uca_ptw_env
    known = _known_response().as_dict()
    expected = copy.deepcopy(known)

    # Positive control: the compliant sample passes through the real checker.
    env.check("M-ENV-RESP", expected=expected, actual=known)

    # Negative controls: copy the same sample and change exactly one observation.
    wrong_ppn = copy.deepcopy(known)
    wrong_ppn["entries"][0]["ppn"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-ENV-RESP"):
        env.check("M-ENV-RESP", expected=expected, actual=wrong_ppn)

    wrong_identity = copy.deepcopy(known)
    wrong_identity["source"] = 2
    with pytest.raises(ScoreboardMismatch, match="M-ENV-RESP"):
        env.check("M-ENV-RESP", expected=expected, actual=wrong_identity)

    wrong_slot = copy.deepcopy(known)
    wrong_slot["pteidx"] = 0x2
    with pytest.raises(ScoreboardMismatch, match="M-ENV-RESP"):
        env.check("M-ENV-RESP", expected=expected, actual=wrong_slot)

    wrong_count = copy.deepcopy(known)
    wrong_count["entries"] = wrong_count["entries"][:7]
    with pytest.raises(ScoreboardMismatch, match="M-ENV-RESP"):
        env.check("M-ENV-RESP", expected=expected, actual=wrong_count)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_selftest_reports_expected_hits():
    definition = CoverGroupDef(
        "env_eval_coverage",
        (
            CoverPointDef(
                "kind",
                {"zero": Bin.values(0), "one": Bin.values(1)},
                description="[SELFTEST-ENV-COV] auxiliary environment self-check bin",
            ),
        ),
    )
    group = definition.instantiate("env.eval.coverage", capture=False)
    empty = group.report()
    assert empty["points"][0]["counts"] == {"one": 0, "zero": 0}
    assert empty["coverage"] == 0.0

    group.sample({"kind": 1})
    one = group.report()
    assert one["points"][0]["counts"] == {"one": 1, "zero": 0}
    assert one["coverage"] == 50.0
    assert one["has_illegal"] is False
    assert one["collection_complete"] is True

    group.sample({"kind": 0})
    full = group.report()
    assert full["points"][0]["counts"] == {"one": 1, "zero": 1}
    assert full["coverage"] == 100.0
    assert full["samples"] == 2


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_real_dut_roundtrip_positive_and_single_error(uca_ptw_env):
    """One real mode-0 leaf transaction with known expected fields and a flip."""
    env = uca_ptw_env
    vpn = 0x00402010
    satp_ppn = 0x1000
    satp_asid = 0x1234
    pte_ppn = 0x40000  # level-2 leaf aligned to 2^18
    pte = (pte_ppn << 10) | 0xDF  # D/A/U/X/W/R/V set, G=0, no faults

    await env.reset()
    env.mem.set_read_fn(lambda addr: pte)
    env.set_csr(satp_mode=0, satp_ppn=satp_ppn, satp_asid=satp_asid)
    request = PtwRequest(vpn=vpn, s2xlate=0, source=1, ppn=0)
    accepted = await env.send_request(request, timeout_cycles=20)
    assert accepted["request"] is request
    response = await env.receive_response(timeout_cycles=60)

    assert env.mem_requests, "expected a MEM request for the non-hit walk"
    expected_addr = ((satp_ppn & ((1 << 36) - 1)) << 12) | ((((vpn >> 18) & 0x1FF) << 3))
    assert env.mem_requests[0]["addr"] == expected_addr

    expected_entry = {
        "tag": vpn >> 3,
        "asid": satp_asid,
        "vmid": 0,
        "n": 0,
        "pbmt": 0,
        "perm_d": 1,
        "perm_a": 1,
        "perm_g": 0,
        "perm_u": 1,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
        "level": 2,
        "v": 1,
        "ppn": pte_ppn >> 3,
        "ppn_low": pte_ppn & 0x7,
        "af": 0,
        "pf": 0,
        "cf": 0,
    }
    observed = {
        "source": response.source,
        "s2xlate": response.s2xlate,
        "entries": response.entries,
        "pteidx": response.pteidx,
        "not_super": response.not_super,
    }
    expected = {
        "source": 1,
        "s2xlate": 0,
        "entries": [dict(expected_entry) for _ in range(8)],
        "pteidx": 1 << (vpn & 0x7),
        "not_super": 0,
    }

    # Positive: same comparison path used for the negative control below.
    env.check("M-ENV-ROUNDTRIP", expected=expected, actual=observed)

    wrong = copy.deepcopy(observed)
    wrong["entries"][0]["ppn"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-ENV-ROUNDTRIP"):
        env.check("M-ENV-ROUNDTRIP", expected=expected, actual=wrong)

    wrong_id = copy.deepcopy(observed)
    wrong_id["source"] = 2
    with pytest.raises(ScoreboardMismatch, match="M-ENV-ROUNDTRIP"):
        env.check("M-ENV-ROUNDTRIP", expected=expected, actual=wrong_id)

    assert env.responses[-1]["edge"] > accepted["edge"]
    assert len(env.ll_transfers) == 0
    await env.step(1)
    assert env.output_value("io_req_ready") == 1
    assert len(env.responses) == 1
    await env.finish(observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_real_dut_ll_handoff_observation(uca_ptw_env):
    """Two level-1/2 non-leaf PTEs end in one LLPTW handoff with known fields."""
    env = uca_ptw_env
    await env.reset()
    nonleaf = (0x1234 << 10) | 0x1  # V=1, R/W/X=0, no reserved/PBMT faults
    env.mem.set_read_fn(lambda addr: nonleaf)
    env.set_csr(satp_mode=0, satp_ppn=0x1000)
    request = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    accepted = await env.send_request(request, timeout_cycles=20)
    transfer = await env.receive_ll(timeout_cycles=60)
    expected = {"vpn": request.vpn, "s2xlate": 0, "source": 1}
    observed = {
        "vpn": transfer.vpn,
        "s2xlate": transfer.s2xlate,
        "source": transfer.source,
    }
    env.check("M-ENV-LL", expected=expected, actual=observed)
    wrong = copy.deepcopy(observed)
    wrong["source"] = 2
    with pytest.raises(ScoreboardMismatch, match="M-ENV-LL"):
        env.check("M-ENV-LL", expected=expected, actual=wrong)
    assert len(env.responses) == 0
    assert env.ll_transfers[-1]["edge"] > accepted["edge"]
    await env.step(1)
    assert env.output_value("io_req_ready") == 1
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_finish_detects_pending_and_unread_obligations(uca_ptw_env):
    env = uca_ptw_env
    await env.reset()
    await env.finish()

    # Unaccepted pending request is an outstanding obligation.
    await env.present_request(PtwRequest(vpn=0x1234, s2xlate=0, source=0))
    with pytest.raises(RuntimeError, match="pending"):
        await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_finish_detects_unread_response(uca_ptw_env):
    env = uca_ptw_env
    await env.reset()
    pte = (0x40000 << 10) | 0xDF
    env.mem.set_read_fn(lambda addr: pte)
    env.set_csr(satp_mode=0, satp_ppn=0x1000)
    await env.send_request(PtwRequest(vpn=0x00402010, s2xlate=0, source=1), timeout_cycles=20)
    await env.wait_for(lambda e: len(e.responses) > 0, timeout_cycles=60, name="RESP")
    with pytest.raises(RuntimeError, match="unread RESP"):
        await env.finish()
