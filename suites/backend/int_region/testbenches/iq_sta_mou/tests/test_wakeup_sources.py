"""Wakeup-source sweeps over the exported IssueQueueStaMou controls."""

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou.transactions import FU_STU, IssueEntry


def _wakeup_control(kind: str, idx: int = 0) -> dict[str, int]:
    if kind == "wb":
        return {
            "wb_wakeup_valid": 1,
            "wb_wakeup_rfwen": 1,
            "wb_wakeup_pdest": 0xFF,
        }
    if kind == "wb_delayed":
        return {
            "wb_delayed_wakeup_valid": 1,
            "wb_delayed_wakeup_rfwen": 1,
            "wb_delayed_wakeup_pdest": 0xFF,
        }

    prefix = (
        "iq_wakeup"
        if kind == "iq" and idx == 0
        else "iq_delayed_wakeup"
        if kind == "iq_delayed" and idx == 0
        else f"{kind}_wakeup_{idx}"
    )
    control = {
        f"{prefix}_rfwen": 1,
        f"{prefix}_pdest": 0xFF,
        f"{prefix}_rc_dest": 0x3F,
    }
    if idx <= 5:
        control.update(
            {
                f"{prefix}_load_dep_0": 3,
                f"{prefix}_load_dep_1": 3,
                f"{prefix}_load_dep_2": 3,
                f"{prefix}_is0lat": 1,
            }
        )
    return control


def _waiting_entry(uid: int) -> IssueEntry:
    return IssueEntry(
        uid=uid,
        fu_type=FU_STU,
        src_state=0,
        psrc=0xFF,
        pdest=0xFF,
        rf_wen=1,
        src_type=1,
        use_reg_cache=1,
        reg_cache_idx=0x3F,
    )


async def _receive_after_control(env, control: dict[str, int]):
    for _ in range(4):
        view = await env.step(control=control)
        if view.deq_valid:
            return view
    return await env.receive(timeout_cycles=12)


@pytest.mark.scenario("S-WAKE-MATCH")
async def test_all_normal_wakeup_sources_release_waiting_entries(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    sources = [("wb", 0), *[("iq", idx) for idx in range(9)]]
    expected = {}
    actual = {}
    for offset, (kind, idx) in enumerate(sources):
        await env.reset()
        entry = _waiting_entry(uid=0xB0 + offset)
        await env.offer(entry)
        await env.idle(cycles=2)
        response = await _receive_after_control(env, _wakeup_control(kind, idx))
        key = f"{kind}-{idx}"
        expected[key] = entry.uid
        actual[key] = response.deq_rob_idx_value

    ut_check("M-WAKE-MATCH", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-WAKE-MATCH")
async def test_all_delayed_wakeup_sources_release_enq_delay(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    sources = [("wb_delayed", 0), *[("iq_delayed", idx) for idx in range(9)]]
    expected = {}
    actual = {}
    for offset, (kind, idx) in enumerate(sources):
        await env.reset()
        entry = _waiting_entry(uid=0xC0 + offset)
        control = _wakeup_control(kind, idx)
        await env.offer(entry, port=offset & 1, control=control)
        response = await _receive_after_control(env, control)
        key = f"{kind}-{idx}"
        expected[key] = entry.uid
        actual[key] = response.deq_rob_idx_value

    ut_check("M-WAKE-MATCH", expected=expected, actual=actual)
    await env.finish(cycles=2)


@pytest.mark.scenario("S-WAKE-MATCH")
async def test_full_queue_iq_wakeup_releases_every_slot(iq_sta_mou_env, iq_sta_mou_check):
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entries = []
    for offset in range(15):
        entry = _waiting_entry(uid=0xE0 + offset)
        await env.offer(entry, port=offset & 1)
        entries.append(entry)

    iq_wakeup = _wakeup_control("iq", 0)
    iq_wakeup["s2_resp_final_success"] = 1
    final_entry = _waiting_entry(uid=0xEF)
    await env.offer(final_entry, port=0, timeout_cycles=60, control=iq_wakeup)
    entries.append(final_entry)
    await env.step(control=iq_wakeup)
    await env.idle(cycles=40, control={"s2_resp_final_success": 1})

    dequeued = [view.deq_rob_idx_value for view in env.dequeued_views()]
    ut_check(
        "M-WAKE-MATCH",
        expected={"dequeued": sorted(entry.uid for entry in entries)},
        actual={"dequeued": sorted(dequeued)},
    )
    await env.finish(cycles=2)
