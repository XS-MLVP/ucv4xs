"""Environment self-checks on the real PTWRepeaterNB DUT.

These nodes verify the drive/sample/compare chain with known-good stimuli and
single-deviation negative controls. They do not replace DUT functional scenarios.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import compare_qo, compare_ro, request_record, response_record
from suites.memblock.mmu.testbenches.ptwrepeater.transactions import Request, Response


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_request_response_roundtrip(uca_ptwrepeater_env, ut_check):
    """Drive one request and one response and compare the first valid outputs."""
    env = uca_ptwrepeater_env
    await env.reset()
    assert env.width_gaps() == {}
    request = Request(vpn=0x123456789, s2xlate=1)
    req_edge = await env.exchange_request(request, "M-REQ-SINGLE")
    assert req_edge.qo_fire is True
    assert env.outstanding() == {"request": False, "response": False}

    response = Response.from_overrides(
        s2xlate=2,
        s1_entry_tag=0x5A5A5A5A5,
        s1_entry_asid=0xBEEF,
        s1_entry_vmid=0x1234,
        s1_entry_n=1,
        s1_entry_pbmt=3,
        s1_entry_perm_d=1,
        s1_entry_perm_a=1,
        s1_entry_perm_g=1,
        s1_entry_perm_u=1,
        s1_entry_perm_x=1,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s1_entry_level=2,
        s1_entry_v=1,
        s1_entry_ppn=0x1ABCDEF0123,
        s1_addr_low=5,
        s1_ppn_low_0=1,
        s1_ppn_low_1=2,
        s1_ppn_low_2=3,
        s1_ppn_low_3=4,
        s1_ppn_low_4=5,
        s1_ppn_low_5=6,
        s1_ppn_low_6=7,
        s1_ppn_low_7=0,
        s1_valididx_0=1,
        s1_valididx_3=1,
        s1_valididx_7=1,
        s1_pteidx_1=1,
        s1_pteidx_4=1,
        s1_pteidx_6=1,
        s1_pf=0,
        s1_af=0,
        s2_entry_tag=0x2AB2AB2AB2,
        s2_entry_vmid=0x2ABC,
        s2_entry_n=1,
        s2_entry_pbmt=1,
        s2_entry_ppn=0x3CDEF01234,
        s2_entry_perm_d=1,
        s2_entry_perm_a=1,
        s2_entry_perm_x=1,
        s2_entry_perm_w=1,
        s2_entry_perm_r=1,
        s2_entry_level=3,
        s2_gpf=0,
        s2_gaf=0,
    )
    resp_edge = await env.exchange_response(response, "M-RESP-SINGLE")
    assert resp_edge.ro_fire is True
    assert env.outstanding() == {"request": False, "response": False}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_comparator_rejects_single_field_errors(uca_ptwrepeater_env, ut_check):
    """Mutating one payload field or one identity bit must fail at the same check."""
    env = uca_ptwrepeater_env
    await env.reset()
    request = Request(vpn=0x2A5, s2xlate=2)
    req_edge = await env.exchange_request(request, "M-REQ-SINGLE")
    actual_qo = request_record(req_edge.pre.qo_valid, req_edge.pre.qo_payload())
    expected_qo = {"valid": 1, "vpn": request.vpn, "s2xlate": request.s2xlate}
    compare_qo(ut_check, "M-REQ-SINGLE", expected_qo, actual_qo)
    wrong_qo = dict(actual_qo)
    wrong_qo["vpn"] ^= 1 << 37
    with pytest.raises(ScoreboardMismatch, match="M-REQ-SINGLE"):
        compare_qo(ut_check, "M-REQ-SINGLE", expected_qo, wrong_qo)

    response = Response.from_overrides(
        s2xlate=3,
        s1_entry_tag=0x123456789,
        s2_entry_ppn=0x2FEDCBA98,
        s1_entry_perm_r=1,
        s1_pf=1,
    )
    resp_edge = await env.exchange_response(response, "M-RESP-SINGLE")
    actual_ro = response_record(resp_edge.pre.ro_valid, resp_edge.pre.ro_payload())
    expected_ro = {"valid": 1, **response.as_mapping()}
    compare_ro(ut_check, "M-RESP-SINGLE", expected_ro, actual_ro)
    wrong_ro = dict(actual_ro)
    wrong_ro["s1_pf"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-RESP-SINGLE"):
        compare_ro(ut_check, "M-RESP-SINGLE", expected_ro, wrong_ro)
