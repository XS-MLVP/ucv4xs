"""P-ISSUE scenarios (FC-PIPE-VALID) on the real TLB_1 DUT.

S-VALID-LANE is implemented in ``test_api_basic.py``.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

LANES = (0, 1, 2, 3)


def valid_map(record_or_snapshot, from_record=True):
    out = {}
    for lane in LANES:
        port = f"io_requestor_{lane}_resp_valid"
        if from_record:
            out[f"lane{lane}_resp_valid"] = record_or_snapshot.outputs[
                port].as_int()
        else:
            out[f"lane{lane}_resp_valid"] = record_or_snapshot[port].as_int()
    return out


def expected_valid_for(reqs):
    arrivals = {lane: 0 for lane in LANES}
    for req in reqs:
        if req.get("req_valid", 1) == 1 and not req["kill"]:
            arrivals[req["lane"]] = 1
    return {f"lane{lane}_resp_valid": arrivals[lane] for lane in LANES}


@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-CANCEL")
async def test_valid_cancel(uca_dtlb_load_env, ut_check):
    """Bundle cancel, late cancel and their combination on all lanes."""
    env = uca_dtlb_load_env
    ctx = model.make_context(priv_dmode=0)
    await h.configure(env, ctx)

    # Bundle-kill clears next-cycle resp_valid (no acceptance).
    bk_reqs = [
        model.make_request(lane=0, vaddr=0x1000, fullva=0x1000, kill=1),
        model.make_request(lane=3, vaddr=0x2000, fullva=0x2000, kill=1),
    ]
    rec_bk = await h.drive_cycle(env, requests=bk_reqs)
    ut_check(
        "M-VALID-BUNDLE-KILL",
        expected={"bundle_kill": expected_valid_for(bk_reqs)},
        actual={"bundle_kill": valid_map(rec_bk)},
    )

    # Late cancel (lanes 0..2) does not revoke an accepted response.
    lk_reqs = [
        model.make_request(lane=0, vaddr=0x3000, fullva=0x3000, req_kill=1),
        model.make_request(lane=1, vaddr=0x4000, fullva=0x4000, req_kill=1),
        model.make_request(lane=2, vaddr=0x5000, fullva=0x5000, req_kill=1),
    ]
    rec_lk = await h.drive_cycle(env, requests=lk_reqs)
    lk_req2 = [
        model.make_request(lane=1, vaddr=0x6000, fullva=0x6000, req_kill=1),
    ]
    rec_lk2 = await h.drive_cycle(env, requests=lk_req2)
    ut_check(
        "M-VALID-LATE-KILL",
        expected={
            "all_late": expected_valid_for(lk_reqs),
            "lane1_late": expected_valid_for(lk_req2),
        },
        actual={
            "all_late": valid_map(rec_lk),
            "lane1_late": valid_map(rec_lk2),
        },
    )

    # Bundle cancel combined with late cancel still gives no response.
    combo_reqs = [
        model.make_request(
            lane=0, vaddr=0x7000, fullva=0x7000, kill=1, req_kill=1),
        model.make_request(
            lane=1, vaddr=0x8000, fullva=0x8000, kill=1, req_kill=1),
        model.make_request(
            lane=2, vaddr=0x9000, fullva=0x9000, kill=1, req_kill=1),
        model.make_request(
            lane=3, vaddr=0xA000, fullva=0xA000, kill=1),
    ]
    rec_cb = await h.drive_cycle(env, requests=combo_reqs)
    ut_check(
        "M-VALID-KILL-COMBO",
        expected={"combo": expected_valid_for(combo_reqs)},
        actual={"combo": valid_map(rec_cb)},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-RESET")
async def test_valid_reset(uca_dtlb_load_env, ut_check):
    """Async reset qualification clear, same-edge reset priority and recovery."""
    env = uca_dtlb_load_env
    ctx = model.make_context(priv_dmode=0)
    await h.configure(env, ctx)

    # --- M-VALID-ASYNC-RESET ---
    req = model.make_request(lane=0, vaddr=0x1000, fullva=0x1000)
    rec = await h.drive_cycle(env, requests=[req])
    before = valid_map(rec)
    snap = await env.assert_reset_between_edges()
    after = valid_map(snap, from_record=False)
    ut_check(
        "M-VALID-ASYNC-RESET",
        expected={
            "before": expected_valid_for([req]),
            "after_reset": {f"lane{lane}_resp_valid": 0 for lane in LANES},
        },
        actual={"before": before, "after_reset": after},
    )
    await env.release_reset_between_edges()

    # --- M-VALID-RESET-PRIORITY: reset asserted on the sampling edge ---
    req_p = model.make_request(lane=0, vaddr=0x2000, fullva=0x2000)
    overrides = h.lane_off_overrides()
    overrides.update(model.request_port_fields(req_p))
    rec_p = await env.step(overrides, reset=1)
    ut_check(
        "M-VALID-RESET-PRIORITY",
        expected={
            "reset_edge": {f"lane{lane}_resp_valid": 0 for lane in LANES},
        },
        actual={"reset_edge": valid_map(rec_p)},
    )

    # Reestablish a clean epoch for the recovery assessment.
    await env.reset()

    # --- M-VALID-RESET-RECOVER ---
    idle = await env.step()
    req_r = model.make_request(lane=1, vaddr=0x3000, fullva=0x3000)
    rec_r = await h.drive_cycle(env, requests=[req_r])
    ut_check(
        "M-VALID-RESET-RECOVER",
        expected={
            "idle": {f"lane{lane}_resp_valid": 0 for lane in LANES},
            "new_request": expected_valid_for([req_r]),
        },
        actual={
            "idle": valid_map(idle),
            "new_request": valid_map(rec_r),
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-VALID-STARTUP")
async def test_valid_startup_precondition(uca_dtlb_load_env, ut_check):
    """CK-ENV startup window: two idle cycles, zero direct, no return/fence,
    stable Context, and async reset qualification clear."""
    env = uca_dtlb_load_env
    ctx = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=0,
        priv_sum=1, priv_mxr=0,
    )
    env.clear_context()
    env.set_context(**ctx)
    reset = await env.reset()
    records = reset["startup_records"]
    assert len(records) == 2
    csr_ports = [f"io_csr_{name}" for name in model.CSR_FIELDS]
    contexts = [reset["hold_record"].inputs] + [r.inputs for r in records]
    context_stable = int(all(
        ctx_map[port] == contexts[0][port]
        for ctx_map in contexts[1:]
        for port in csr_ports
    ))
    actual = {
        "startup_cycles": len(records),
        "req_valid_sum": sum(
            rec.inputs[f"io_requestor_{lane}_req_valid"]
            for rec in records for lane in LANES
        ),
        "no_translate_sum": sum(
            rec.inputs[f"io_requestor_{lane}_req_bits_no_translate"]
            for rec in records for lane in LANES
        ),
        "return_sum": sum(
            rec.inputs["io_ptw_resp_valid"] for rec in records),
        "fence_sum": sum(
            rec.inputs["io_sfence_valid"] for rec in records),
        "startup_resp_sum": sum(
            len(rec.resp_valid) for rec in records),
        "context_stable": context_stable,
        "async_valid_sum": sum(reset["async_valid"]),
    }
    expected = {
        "startup_cycles": 2,
        "req_valid_sum": 0,
        "no_translate_sum": 0,
        "return_sum": 0,
        "fence_sum": 0,
        "startup_resp_sum": 0,
        "context_stable": 1,
        "async_valid_sum": 0,
    }
    ut_check("M-ENV-STARTUP", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)
