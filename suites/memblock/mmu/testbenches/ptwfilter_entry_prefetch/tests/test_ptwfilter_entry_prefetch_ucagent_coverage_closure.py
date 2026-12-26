"""Coverage-closure tests for PTWFilterEntry_3.

These tests drive legal transactions through the public environment to exercise
reachable RTL paths that earlier directed/random scenarios did not touch:

* every slot's first-match selection arm and every lane's duplicate-match
  index arm (all 16 slots occupied and released in slot order);
* the level-selection ternary when the response supplies a higher secondary
  level (mode 0 still ignores the secondary fields, so the oracle stays
  confirmed);
* full-range input/register bit toggles on CSR, request, response and slot
  payload registers while every pre-edge output is still compared against the
  independent model.

The independent expectations remain those of the confirmed component_spec
contract (allocation/dedup, lowest unsent issue, mode-0 response matching,
flush clearing).  No unconfirmed mode-1/2/3 match result is asserted.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import Csr, CycleInputs, Response, TlbRequest


CSR_VALUES = {"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0}
FULL38 = (1 << 38) - 1
FULL35 = (1 << 35) - 1
FULL16 = (1 << 16) - 1
FULL14 = (1 << 14) - 1


def _req(vpn, s2xlate=0, getGpa=0, fromHwPrefetch=0, valid=1):
    return TlbRequest(
        valid=valid,
        vpn=vpn,
        s2xlate=s2xlate,
        getGpa=getGpa,
        fromHwPrefetch=fromHwPrefetch,
    )


def _mode0_response(vpn, *, asid=3, perm_g=0, valididx=None, s2_level=0):
    return Response(
        valid=1,
        s2xlate=0,
        s1_entry_tag=vpn >> 3,
        s1_entry_asid=asid,
        s1_entry_vmid=0,
        s1_entry_n=0,
        s1_entry_perm_g=perm_g,
        s1_entry_level=0,
        s1_addr_low=0,
        s1_valididx=(1 << (vpn & 0x7)) if valididx is None else valididx,
        s2_entry_tag=0,
        s2_entry_vmid=0,
        s2_entry_n=0,
        s2_entry_level=s2_level,
    )


def _issued_keys(results):
    return [
        (result.actual.ptw_req_vpn, result.actual.ptw_req_s2xlate)
        for result in results
        if result.issue_fired
    ]


@pytest.mark.scenario("S-ALLOC-DEDUP")
@pytest.mark.scenario("S-RETURN-MATCH")
@pytest.mark.asyncio
async def test_coverage_all_slots_first_match_and_duplicate_indices(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Fill all 16 slots, exercise duplicate indices, then release each slot.

    Expected: 16 distinct mode-0 keys allocate to slots 0..15 (lane groups
    0-4, 5-9, 10-15), duplicates across every lane are suppressed, all 16 keys
    issue once in slot order, and each matching mode-0 response releases its
    slot with refill=1.  Completion: finish reports drained and conserved.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()
    keys = [(0x12340 + k * 0x2000, 0) for k in range(16)]

    for c in range(6):
        kwargs = {"csr": csr, "ready": 0}
        if c < 5:
            kwargs["tlb_req_0"] = _req(*keys[c])
            kwargs["tlb_req_1"] = _req(*keys[5 + c])
        kwargs["tlb_req_2"] = _req(*keys[10 + c])
        await env.step(CycleInputs(**kwargs))

    # Same new key on lanes 0 and 2 with lane 1 idle exercises lane-2 key
    # sharing with lane 0 (both groups are full, so both stay suppressed).
    new_key = 0x2F000
    await env.step(
        CycleInputs(
            csr=csr,
            ready=0,
            tlb_req_0=_req(new_key),
            tlb_req_2=_req(new_key),
        )
    )

    # Duplicate request on every lane for every occupied key.
    for lane in range(3):
        for vpn, mode in keys:
            await env.step(
                CycleInputs(
                    csr=csr,
                    ready=0,
                    **{f"tlb_req_{lane}": _req(vpn, mode)},
                )
            )

    issue_start = len(env.history)
    for _ in range(16):
        await env.step(CycleInputs(csr=csr, ready=1))
    issued = _issued_keys(env.history[issue_start:])
    assert issued == keys
    ut_check(
        "M-ALLOC-A-ONCE",
        expected=[keys[0]],
        actual=[key for key in issued if key == keys[0]],
    )

    first_response = None
    for index, (vpn, _mode) in enumerate(keys):
        response = await env.deliver_response(
            _mode0_response(vpn, s2_level=1 if index == 0 else 0),
            csr=csr,
            ready=0,
        )
        assert response.refill == 1
        if first_response is None:
            first_response = response
    ut_check(
        "M-RETURN-CORRECT",
        expected={"refill": 1, "getGpa": 0, "fromHwPrefetch": 0},
        actual={
            "refill": first_response.refill,
            "getGpa": first_response.getGpa,
            "fromHwPrefetch": first_response.fromHwPrefetch,
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=True)
    assert report.conserved is True


@pytest.mark.scenario("S-ALLOC-DEDUP")
@pytest.mark.scenario("S-RETURN-MATCH")
@pytest.mark.asyncio
async def test_coverage_input_and_register_toggle_sweep(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Toggle every input bit, slot payload bit and match term with legal data.

    Expected: while no entry is occupied any response is a miss (refill=0);
    complementary full-width allocation passes set and clear every slot's
    vpn/s2xlate/getGpa/fromHwPrefetch bits; flush clears all occupancy; mode-0
    responses release the second pass in slot order.  Completion: finish
    reports drained and conserved.
    """
    env = uca_ptwfilter_entry_prefetch_env
    csr = env.set_csr(CSR_VALUES)
    await env.reset()

    # CSR full-bit sweep: 0 -> all ones -> 0 and alternating patterns.
    for satp, vsatp, hgatp in (
        (FULL16, FULL16, FULL16),
        (0, 0, 0),
        (0xAAAA, 0x5555, 0xAAAA),
        (0x5555, 0xAAAA, 0x5555),
        (CSR_VALUES["satp_asid"], CSR_VALUES["vsatp_asid"], CSR_VALUES["hgatp_vmid"]),
    ):
        await env.step(
            CycleInputs(csr=Csr(satp_asid=satp, vsatp_asid=vsatp, hgatp_vmid=hgatp))
        )

    # Response-field sweep with no occupied entry: every response is a miss.
    zero_resp = Response(valid=1)
    full_resp = Response(
        valid=1,
        s2xlate=3,
        s1_entry_tag=FULL35,
        s1_entry_asid=FULL16,
        s1_entry_vmid=FULL14,
        s1_entry_n=1,
        s1_entry_perm_g=1,
        s1_entry_level=3,
        s1_addr_low=7,
        s1_valididx=0xFF,
        s2_entry_tag=FULL38,
        s2_entry_vmid=FULL14,
        s2_entry_n=1,
        s2_entry_level=3,
    )
    alt_resp = Response(
        valid=1,
        s2xlate=1,
        s1_entry_tag=0x2AAAAAAAA,
        s1_entry_asid=0x5555,
        s1_entry_vmid=0x2AAA,
        s1_entry_n=0,
        s1_entry_perm_g=0,
        s1_entry_level=1,
        s1_addr_low=5,
        s1_valididx=0x55,
        s2_entry_tag=0x2AAAAAAAAA,
        s2_entry_vmid=0x2AAA,
        s2_entry_n=0,
        s2_entry_level=2,
    )
    alt_resp2 = Response(
        valid=1,
        s2xlate=2,
        s1_entry_tag=0x155555555,
        s1_entry_asid=0xAAAA,
        s1_entry_vmid=0x1555,
        s1_entry_n=1,
        s1_entry_perm_g=1,
        s1_entry_level=2,
        s1_addr_low=2,
        s1_valididx=0xAA,
        s2_entry_tag=0x1555555555,
        s2_entry_vmid=0x1555,
        s2_entry_n=1,
        s2_entry_level=1,
    )
    for resp in (zero_resp, full_resp, alt_resp, alt_resp2, zero_resp):
        await env.step(CycleInputs(csr=csr, response=resp))

    async def fill(keys, *, s2xlate, getGpa, fromHwPrefetch):
        for c in range(6):
            kwargs = {"csr": csr, "ready": 0}
            if c < 5:
                kwargs["tlb_req_0"] = _req(
                    keys[c], s2xlate, getGpa, fromHwPrefetch
                )
                kwargs["tlb_req_1"] = _req(
                    keys[5 + c], s2xlate, getGpa, fromHwPrefetch
                )
            kwargs["tlb_req_2"] = _req(
                keys[10 + c], s2xlate, getGpa, fromHwPrefetch
            )
            await env.step(CycleInputs(**kwargs))

    # Pass A: every bit set in every slot payload; issue all; flush clears.
    a_keys = [((~k) & FULL38) for k in range(16)]
    await fill(a_keys, s2xlate=3, getGpa=1, fromHwPrefetch=1)
    for _ in range(16):
        await env.step(CycleInputs(csr=csr, ready=1))
    await env.step(CycleInputs(csr=csr, ready=0, flush=1))
    await env.step(CycleInputs(csr=csr, ready=0, flush=0))

    # Pass B: complementary payload bits (every slot bit toggles both ways).
    b_keys = [k for k in range(16)]
    await fill(b_keys, s2xlate=0, getGpa=0, fromHwPrefetch=0)
    issue_start = len(env.history)
    for _ in range(16):
        await env.step(CycleInputs(csr=csr, ready=1))
    issued_b = _issued_keys(env.history[issue_start:])
    assert issued_b == [(vpn, 0) for vpn in b_keys]
    ut_check(
        "M-ALLOC-A-ONCE",
        expected=[(b_keys[0], 0)],
        actual=[key for key in issued_b if key == (b_keys[0], 0)],
    )

    first_response = None
    for vpn in b_keys:
        response = await env.deliver_response(
            _mode0_response(vpn), csr=csr, ready=0
        )
        assert response.refill == 1
        if first_response is None:
            first_response = response
    ut_check(
        "M-RETURN-CORRECT",
        expected={"refill": 1, "getGpa": 0, "fromHwPrefetch": 0},
        actual={
            "refill": first_response.refill,
            "getGpa": first_response.getGpa,
            "fromHwPrefetch": first_response.fromHwPrefetch,
        },
    )
    report = await env.finish(observe_cycles=1, require_drained=True)
    assert report.conserved is True
