import pytest

from suites.memblock.dcache.testbenches.main_pipe.model.ucagent import (
    COH_BRANCH,
    COH_DIRTY,
    COH_TRUNK,
    bank_write_mask,
    dcache_idx,
    store_merged_line,
)
from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import (
    AtomicRequest,
    PrefetchRequest,
    ProbeRequest,
    RefillInfo,
    RefillRequest,
    StoreRequest,
    WayState,
)


def _single(uca_main_pipe_env, flag):
    return [s for s in uca_main_pipe_env.history if s.get(flag)]


def _written_banks(snap):
    wmask = snap.get("io_data_write_bits_wmask")
    banks = {}
    for i in range(32):
        if (wmask >> i) & 1:
            banks[i] = snap.get(f"io_data_write_bits_data_{i}")
    return wmask, banks


# ---------------------------------------------------------------------------
# S-STORE-MASK (M-002-NOREAD, M-002-PARTIAL, M-002-FULLLINE)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-STORE-MASK")
async def test_store_mask_full_bank_no_readline(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    data = 0x0102030405060708
    req = StoreRequest(vaddr=vaddr, addr=addr, data=data, mask=0xFF, id=10)
    await uca_main_pipe_env.submit_store(req)
    await uca_main_pipe_env.wait_store_hit()
    await uca_main_pipe_env.settle(3)
    dl = _single(uca_main_pipe_env, "io_data_readline_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert len(dws) == 1
    wmask, banks = _written_banks(dws[0])
    merged = store_merged_line(line, data, 0xFF)
    exp_banks = {i: (merged >> (16 * i)) & 0xFFFF for i in range(32) if (0xF >> i) & 1}
    ut_check(
        "M-002-NOREAD",
        expected={"readline_count": 0, "wmask": 0xF, "banks": exp_banks},
        actual={"readline_count": len(dl), "wmask": wmask, "banks": banks},
    )
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "hit", "mask_shape": "full_bank", "coh_update": "unchanged", "btot": 0, "same_set": 0},
    )


@pytest.mark.api
@pytest.mark.scenario("S-STORE-MASK")
async def test_store_mask_partial_bank_readline(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x1, id=13)
    await uca_main_pipe_env.submit_store(req)
    await uca_main_pipe_env.wait_store_hit()
    await uca_main_pipe_env.settle(3)
    dl = _single(uca_main_pipe_env, "io_data_readline_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert dl and dws
    wmask, banks = _written_banks(dws[0])
    merged = store_merged_line(line, 0xAA, 0x1)
    exp_banks = {0: merged & 0xFFFF}
    actual = {
        "readline_count": len(dl),
        "rmask": dl[0].get("io_data_readline_bits_rmask"),
        "addr": dl[0].get("io_data_readline_bits_addr"),
        "way": dl[0].get("io_data_readline_bits_way"),
        "wmask": wmask,
        "banks": banks,
    }
    expected = {
        "readline_count": 1,
        "rmask": 1,
        "addr": vaddr & ((1 << 48) - 1),
        "way": 0,
        "wmask": 1,
        "banks": exp_banks,
    }
    ut_check("M-002-PARTIAL", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "hit", "mask_shape": "partial_bank", "coh_update": "unchanged", "btot": 0, "same_set": 0},
    )


@pytest.mark.api
@pytest.mark.scenario("S-STORE-MASK")
async def test_store_mask_full_line(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    data = sum(((0xA0 + i) & 0xFF) << (8 * i) for i in range(64))
    req = StoreRequest(vaddr=vaddr, addr=addr, data=data, mask=(1 << 64) - 1, id=14)
    await uca_main_pipe_env.submit_store(req)
    await uca_main_pipe_env.wait_store_hit()
    await uca_main_pipe_env.settle(3)
    dl = _single(uca_main_pipe_env, "io_data_readline_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert len(dws) == 1
    wmask, banks = _written_banks(dws[0])
    exp_banks = {i: (data >> (16 * i)) & 0xFFFF for i in range(32)}
    ut_check(
        "M-002-FULLLINE",
        expected={"readline_count": 0, "wmask": 0xFFFFFFFF, "banks": exp_banks},
        actual={"readline_count": len(dl), "wmask": wmask, "banks": banks},
    )
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "hit", "mask_shape": "full_line", "coh_update": "unchanged", "btot": 0, "same_set": 0},
    )


# ---------------------------------------------------------------------------
# S-STORE-MISS (M-003-FIELDS)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-STORE-MISS")
async def test_store_miss_fields_and_hit_resp(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    store_data = 0x1122334455667788
    req = StoreRequest(vaddr=vaddr, addr=addr, data=store_data, mask=0xFF, id=17)
    await uca_main_pipe_env.submit_store(req)
    miss = await uca_main_pipe_env.wait_miss_req()
    hit = await uca_main_pipe_env.wait_store_hit()
    await uca_main_pipe_env.settle(2)
    actual = {
        "source": miss.get("io_miss_req_bits_source"),
        "cmd": miss.get("io_miss_req_bits_cmd"),
        "addr": miss.get("io_miss_req_bits_addr"),
        "vaddr": miss.get("io_miss_req_bits_vaddr"),
        "store_data": miss.get("io_miss_req_bits_store_data"),
        "store_mask": miss.get("io_miss_req_bits_store_mask"),
        "id": miss.get("io_miss_req_bits_id"),
        "full_overwrite": miss.get("io_miss_req_bits_full_overwrite"),
        "hit_id": hit.get("io_store_hit_resp_bits_id"),
        "data_write_count": len(_single(uca_main_pipe_env, "io_data_write_valid")),
    }
    expected = {
        "source": 1,
        "cmd": 1,
        "addr": addr,
        "vaddr": vaddr,
        "store_data": store_data,
        "store_mask": 0xFF,
        "id": 17,
        "full_overwrite": 0,
        "hit_id": 17,
        "data_write_count": 0,
    }
    ut_check("M-003-FIELDS", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "miss", "mask_shape": "full_bank", "coh_update": 0, "btot": 0, "same_set": 0},
    )


# ---------------------------------------------------------------------------
# S-STORE-REPLAY (M-004-MQBLOCK, M-004-WBQBLOCK)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-STORE-REPLAY")
async def test_store_replay_miss_ready_backpressure(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_miss_req_ready", 0)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=18)
    await uca_main_pipe_env.submit_store(req)
    await uca_main_pipe_env.wait_store_replay()
    await uca_main_pipe_env.settle(2)
    replays = _single(uca_main_pipe_env, "io_store_replay_resp_valid")
    actual = {
        "replay_count": len(replays),
        "replay_id": replays[0].get("io_store_replay_resp_bits_id"),
        "hit_resp": bool(_single(uca_main_pipe_env, "io_store_hit_resp_valid")),
        "data_write": bool(_single(uca_main_pipe_env, "io_data_write_valid")),
    }
    expected = {"replay_count": 1, "replay_id": 18, "hit_resp": False, "data_write": False}
    ut_check("M-004-MQBLOCK", expected=expected, actual=actual)
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "replay", "mask_shape": "full_bank", "coh_update": 0, "btot": 0, "same_set": 0},
    )


@pytest.mark.api
@pytest.mark.scenario("S-STORE-REPLAY")
async def test_store_replay_wbq_block(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    uca_main_pipe_env.set_input("io_wbq_block_miss_req", 1)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=19)
    await uca_main_pipe_env.submit_store(req)
    await uca_main_pipe_env.wait_store_replay()
    await uca_main_pipe_env.settle(2)
    replays = _single(uca_main_pipe_env, "io_store_replay_resp_valid")
    actual = {
        "replay_count": len(replays),
        "replay_id": replays[0].get("io_store_replay_resp_bits_id"),
        "hit_resp": bool(_single(uca_main_pipe_env, "io_store_hit_resp_valid")),
        "data_write": bool(_single(uca_main_pipe_env, "io_data_write_valid")),
    }
    expected = {"replay_count": 1, "replay_id": 19, "hit_resp": False, "data_write": False}
    ut_check("M-004-WBQBLOCK", expected=expected, actual=actual)
    uca_main_pipe_env.set_input("io_wbq_block_miss_req", 0)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "replay", "mask_shape": "full_bank", "coh_update": 0, "btot": 0, "same_set": 0},
    )


# ---------------------------------------------------------------------------
# probe helpers / S-PROBE-DEGRADE / S-PROBE-MISS
# ---------------------------------------------------------------------------
def _probe(addr=0x1000, vaddr=0x1000, id=5, probe_param=2, need_data=1):
    return ProbeRequest(
        vaddr=vaddr,
        addr=addr,
        id=id,
        probe=1,
        local_evict=0,
        probe_param=probe_param,
        probe_need_data=need_data,
        cmd=0,
        source=0,
    )


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-DEGRADE")
async def test_probe_degrade_dirty(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=5, probe_param=2, need_data=1))
    await uca_main_pipe_env.wait_probe_resp()
    await uca_main_pipe_env.settle(2)
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    metas = _single(uca_main_pipe_env, "io_meta_write_valid")
    pr = _single(uca_main_pipe_env, "io_probe_resp_valid")
    actual = {
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_voluntary": wbs[0].get("io_wb_bits_voluntary") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
        "wb_addr": wbs[0].get("io_wb_bits_addr") if wbs else None,
        "wb_data": wbs[0].get("io_wb_bits_data") if wbs else None,
        "meta_count": len(metas),
        "meta_idx": metas[0].get("io_meta_write_bits_idx") if metas else None,
        "meta_way_en": metas[0].get("io_meta_write_bits_way_en") if metas else None,
        "meta_coh": metas[0].get("io_meta_write_bits_meta_coh_state") if metas else None,
        "probe_resp": bool(pr),
        "probe_resp_id": pr[0].get("io_probe_resp_bits_id") if pr else None,
    }
    expected = {
        "wb_param": 1,
        "wb_voluntary": 0,
        "wb_hasData": 1,
        "wb_addr": addr,
        "wb_data": line,
        "meta_count": 1,
        "meta_idx": idx,
        "meta_way_en": 1,
        "meta_coh": 0,
        "probe_resp": True,
        "probe_resp_id": 5,
    }
    ut_check("M-007-DIRTY", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"outcome": "hit", "param": "toN", "has_data": "yes"})


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-DEGRADE")
async def test_probe_degrade_dirty_to_branch(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=4, probe_param=1, need_data=1))
    await uca_main_pipe_env.wait_probe_resp()
    await uca_main_pipe_env.settle(2)
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    metas = _single(uca_main_pipe_env, "io_meta_write_valid")
    actual = {
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
        "wb_data": wbs[0].get("io_wb_bits_data") if wbs else None,
        "meta_way_en": metas[0].get("io_meta_write_bits_way_en") if metas else None,
        "meta_coh": metas[0].get("io_meta_write_bits_meta_coh_state") if metas else None,
    }
    expected = {"wb_param": 0, "wb_hasData": 1, "wb_data": line, "meta_way_en": 1, "meta_coh": COH_BRANCH}
    ut_check("M-007-DIRTY", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"outcome": "hit", "param": "toB", "has_data": "yes"})


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-DEGRADE")
async def test_probe_clean_need_data(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x0102030405060708
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_TRUNK, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=6, probe_param=0, need_data=1))
    await uca_main_pipe_env.wait_probe_resp()
    await uca_main_pipe_env.settle(2)
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    metas = _single(uca_main_pipe_env, "io_meta_write_valid")
    actual_one = {
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
        "wb_data": wbs[0].get("io_wb_bits_data") if wbs else None,
        "meta_count": len(metas),
    }
    uca_main_pipe_env.history.clear()
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=6, probe_param=0, need_data=0))
    await uca_main_pipe_env.wait_probe_resp()
    await uca_main_pipe_env.settle(2)
    wbs2 = _single(uca_main_pipe_env, "io_wb_valid")
    metas2 = _single(uca_main_pipe_env, "io_meta_write_valid")
    actual_two = {
        "wb_hasData": wbs2[0].get("io_wb_bits_hasData") if wbs2 else None,
        "meta_count": len(metas2),
    }
    actual = {"need_data_1": actual_one, "need_data_0": actual_two}
    expected = {
        "need_data_1": {"wb_param": 3, "wb_hasData": 1, "wb_data": line, "meta_count": 0},
        "need_data_0": {"wb_hasData": 0, "meta_count": 0},
    }
    ut_check("M-007-CLEAN", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"outcome": "hit", "param": "toT", "has_data": "yes"})
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"outcome": "hit", "param": "toT", "has_data": "no"})


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-MISS")
async def test_probe_miss(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=0x1234), WayState(), WayState(), WayState()],
    )
    miss_addr = 0x2000
    miss_vaddr = 0x2000
    await uca_main_pipe_env.submit_probe(_probe(addr=miss_addr, vaddr=miss_vaddr, id=9, probe_param=2, need_data=0))
    await uca_main_pipe_env.wait_probe_resp()
    await uca_main_pipe_env.settle(2)
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    pr = _single(uca_main_pipe_env, "io_probe_resp_valid")
    actual = {
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
        "wb_corrupt": wbs[0].get("io_wb_bits_corrupt") if wbs else None,
        "wb_addr": wbs[0].get("io_wb_bits_addr") if wbs else None,
        "probe_resp": bool(pr),
        "probe_resp_id": pr[0].get("io_probe_resp_bits_id") if pr else None,
        "meta_count": len(_single(uca_main_pipe_env, "io_meta_write_valid")),
        "tag_write": bool(_single(uca_main_pipe_env, "io_tag_write_valid")),
        "data_write": bool(_single(uca_main_pipe_env, "io_data_write_valid")),
    }
    expected = {
        "wb_param": 5,
        "wb_hasData": 0,
        "wb_corrupt": 0,
        "wb_addr": miss_addr,
        "probe_resp": True,
        "probe_resp_id": 1,
        "meta_count": 0,
        "tag_write": False,
        "data_write": False,
    }
    ut_check("M-008-MISS", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"outcome": "miss", "param": "toN", "has_data": "no"})


# ---------------------------------------------------------------------------
# S-REFILL (M-009-LOAD, M-009-STORE) / S-REFILL-ERR (M-010-ERR, CLEAR)
# ---------------------------------------------------------------------------
def _refill_fields(addr=0x1000, vaddr=0x1000, replace_way=2, source=0, cmd=0, pf_source=0, access=1, id=0):
    return RefillRequest(
        vaddr=vaddr,
        addr=addr,
        source=source,
        cmd=cmd,
        pf_source=pf_source,
        access=access,
        id=id,
    )


@pytest.mark.api
@pytest.mark.parametrize(
    "source,cmd,exp_coh,cell,label",
    [(0, 0, COH_TRUNK, "M-009-LOAD", "load"), (1, 1, COH_DIRTY, "M-009-STORE", "store")],
)
@pytest.mark.scenario("S-REFILL")
async def test_refill_install(uca_main_pipe_env, ut_check, source, cmd, exp_coh, cell, label):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(coh=COH_DIRTY, tag=0xABC, line=0x55), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_replace_way_way", 2)
    line = 0x0123456789ABCDEF_FEDCBA9876543210_0011223344556677_8899AABBCCDDEEFF
    info = RefillInfo(store_data=line, store_mask=(1 << 64) - 1, miss_param=0, refill_latency=0)
    await uca_main_pipe_env.submit_refill(_refill_fields(addr, vaddr, source=source, cmd=cmd, access=1), info)
    await uca_main_pipe_env.observe(10)
    uca_main_pipe_env.clear_refill_info()
    tw = _single(uca_main_pipe_env, "io_tag_write_valid")
    dw = _single(uca_main_pipe_env, "io_data_write_valid")
    mw = _single(uca_main_pipe_env, "io_meta_write_valid")
    rr = _single(uca_main_pipe_env, "io_replace_access_valid")
    resp = _single(uca_main_pipe_env, "io_mainpipe_info_s3_refill_resp")
    assert tw and dw and mw
    wmask, banks = _written_banks(dw[0])
    exp_banks = {i: (line >> (16 * i)) & 0xFFFF for i in range(32)}
    actual = {
        "tag_write_count": len(tw),
        "tag_idx": tw[0].get("io_tag_write_bits_idx"),
        "tag_way_en": tw[0].get("io_tag_write_bits_way_en"),
        "tag_value": tw[0].get("io_tag_write_bits_tag"),
        "data_wmask": wmask,
        "data_banks": banks,
        "meta_count": len(mw),
        "meta_idx": mw[0].get("io_meta_write_bits_idx"),
        "meta_way_en": mw[0].get("io_meta_write_bits_way_en"),
        "meta_coh": mw[0].get("io_meta_write_bits_meta_coh_state"),
        "replace_access_valid": bool(rr),
        "replace_set": rr[0].get("io_replace_access_bits_set") if rr else None,
        "replace_way": rr[0].get("io_replace_access_bits_way") if rr else None,
        "s3_refill_resp": bool(resp),
    }
    expected = {
        "tag_write_count": 1,
        "tag_idx": idx,
        "tag_way_en": 1 << 2,
        "tag_value": addr >> 12,
        "data_wmask": 0xFFFFFFFF,
        "data_banks": exp_banks,
        "meta_count": 1,
        "meta_idx": idx,
        "meta_way_en": 1 << 2,
        "meta_coh": exp_coh,
        "replace_access_valid": True,
        "replace_set": idx,
        "replace_way": 2,
        "s3_refill_resp": True,
    }
    ut_check(cell, expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.refill", {"source_kind": label, "error_kind": "none"})
    uca_main_pipe_env.sample_coverage("main_pipe.refill_evict", {"victim": "nothing", "way_en": "w2"})


@pytest.mark.api
@pytest.mark.scenario("S-REFILL")
async def test_refill_way_and_victim_matrix(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    cases = [
        (0, WayState(), "nothing"),
        (1, WayState(), "nothing"),
        (2, WayState(tag=0xABC, coh=COH_TRUNK, line=0x11), "non_nothing"),
        (3, WayState(tag=0xABC, coh=COH_DIRTY, line=0x22), "non_nothing"),
    ]
    actual_list = []
    for way, selected, victim in cases:
        uca_main_pipe_env.history.clear()
        ways = [WayState(), WayState(), WayState(), WayState()]
        ways[way] = selected
        uca_main_pipe_env.configure_set(idx, ways)
        uca_main_pipe_env.set_input("io_replace_way_way", way)
        line = 0x100 + way
        info = RefillInfo(store_data=line, store_mask=(1 << 64) - 1, miss_param=0)
        await uca_main_pipe_env.submit_refill(_refill_fields(addr, vaddr, source=0, cmd=0, access=1), info)
        await uca_main_pipe_env.observe(10)
        uca_main_pipe_env.clear_refill_info()
        tw = _single(uca_main_pipe_env, "io_tag_write_valid")
        mw = _single(uca_main_pipe_env, "io_meta_write_valid")
        rr = _single(uca_main_pipe_env, "io_replace_access_valid")
        entry = {
            "tag_way_en": tw[0].get("io_tag_write_bits_way_en") if tw else None,
            "meta_way_en": mw[0].get("io_meta_write_bits_way_en") if mw else None,
            "replace_way": rr[0].get("io_replace_access_bits_way") if rr else None,
        }
        ut_check(
            "M-009-LOAD",
            expected={"tag_way_en": 1 << way, "meta_way_en": 1 << way, "replace_way": way},
            actual=entry,
        )
        uca_main_pipe_env.sample_coverage("main_pipe.refill_evict", {"victim": victim, "way_en": f"w{way}"})
        actual_list.append(entry)


@pytest.mark.api
@pytest.mark.scenario("S-REFILL-ERR")
async def test_refill_error_marks(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x1122334455667788
    combos = [(0, 1, "corrupt"), (1, 0, "denied"), (1, 1, "both")]
    actual_flags = []
    actual_errors = []
    for denied, corrupt, _label in combos:
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
        uca_main_pipe_env.set_input("io_replace_way_way", 1)
        info = RefillInfo(
            store_data=line,
            store_mask=(1 << 64) - 1,
            miss_param=0,
            error_tl_denied=denied,
            error_tl_corrupt=corrupt,
        )
        await uca_main_pipe_env.submit_refill(_refill_fields(addr, vaddr, source=0, cmd=0, access=1), info)
        await uca_main_pipe_env.observe(10)
        uca_main_pipe_env.clear_refill_info()
        ef = _single(uca_main_pipe_env, "io_error_flag_write_valid")
        er = _single(uca_main_pipe_env, "io_error_valid")
        actual_flags.append(
            {
                "denied": ef[0].get("io_error_flag_write_bits_error_tl_denied") if ef else None,
                "corrupt": ef[0].get("io_error_flag_write_bits_error_tl_corrupt") if ef else None,
            }
        )
        actual_errors.append(len(er))
    ut_check(
        "M-010-ERR",
        expected=[
            {"denied": 0, "corrupt": 1},
            {"denied": 1, "corrupt": 0},
            {"denied": 1, "corrupt": 1},
        ],
        actual=actual_flags,
    )
    for _denied, _corrupt, label in combos:
        uca_main_pipe_env.sample_coverage("main_pipe.refill", {"source_kind": "load", "error_kind": label})
    ut_check("M-010-ERR", expected=[1, 1, 1], actual=actual_errors)


@pytest.mark.api
@pytest.mark.scenario("S-REFILL-ERR")
async def test_refill_error_clear(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_replace_way_way", 1)
    info = RefillInfo(store_data=0x55, store_mask=(1 << 64) - 1, miss_param=0, error_tl_denied=0, error_tl_corrupt=0)
    await uca_main_pipe_env.submit_refill(_refill_fields(addr, vaddr, source=0, cmd=0, access=1), info)
    await uca_main_pipe_env.observe(10)
    uca_main_pipe_env.clear_refill_info()
    ef = _single(uca_main_pipe_env, "io_error_flag_write_valid")
    actual = {
        "error_flag_count": len(ef),
        "denied": ef[0].get("io_error_flag_write_bits_error_tl_denied") if ef else None,
        "corrupt": ef[0].get("io_error_flag_write_bits_error_tl_corrupt") if ef else None,
        "error_out_count": len(_single(uca_main_pipe_env, "io_error_valid")),
    }
    expected = {"error_flag_count": 1, "denied": 0, "corrupt": 0, "error_out_count": 0}
    ut_check("M-010-CLEAR", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.refill",
        {"source_kind": "load", "error_kind": "none", "clear_error": "clear"},
    )


# ---------------------------------------------------------------------------
# S-PREFETCH (M-011-HIT, M-011-MISS)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH")
async def test_prefetch_hit_access_flag(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=0), WayState(), WayState(), WayState()],
    )
    await uca_main_pipe_env.submit_prefetch(PrefetchRequest(paddr=addr, vaddr=vaddr, pf_source=3))
    await uca_main_pipe_env.wait_flag("io_access_flag_write_valid")
    await uca_main_pipe_env.settle(2)
    af = _single(uca_main_pipe_env, "io_access_flag_write_valid")
    actual = {
        "access_count": len(af),
        "idx": af[0].get("io_access_flag_write_bits_idx") if af else None,
        "way_en": af[0].get("io_access_flag_write_bits_way_en") if af else None,
        "flag": af[0].get("io_access_flag_write_bits_flag") if af else None,
        "tag_write": bool(_single(uca_main_pipe_env, "io_tag_write_valid")),
        "data_write": bool(_single(uca_main_pipe_env, "io_data_write_valid")),
        "meta_write": bool(_single(uca_main_pipe_env, "io_meta_write_valid")),
    }
    expected = {"access_count": 1, "idx": idx, "way_en": 1, "flag": 1, "tag_write": False, "data_write": False, "meta_write": False}
    ut_check("M-011-HIT", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.prefetch", {"outcome": "hit", "pf_source": 0, "access_flag": "written"})


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH")
async def test_prefetch_miss_and_refill_flags(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    await uca_main_pipe_env.submit_prefetch(PrefetchRequest(paddr=addr, vaddr=vaddr, pf_source=5))
    miss = await uca_main_pipe_env.wait_miss_req()
    await uca_main_pipe_env.settle(2)
    actual_miss = {
        "source": miss.get("io_miss_req_bits_source"),
        "cmd": miss.get("io_miss_req_bits_cmd"),
        "pf_source": miss.get("io_miss_req_bits_pf_source"),
        "addr": miss.get("io_miss_req_bits_addr"),
        "vaddr": miss.get("io_miss_req_bits_vaddr"),
        "full_overwrite": miss.get("io_miss_req_bits_full_overwrite"),
    }
    ut_check(
        "M-011-MISS",
        expected={
            "source": 3,
            "cmd": 2,
            "pf_source": 5,
            "addr": addr,
            "vaddr": vaddr,
            "full_overwrite": 0,
        },
        actual=actual_miss,
    )
    uca_main_pipe_env.history.clear()
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_replace_way_way", 0)
    info = RefillInfo(store_data=0x42, store_mask=(1 << 64) - 1, miss_param=0, refill_latency=7)
    await uca_main_pipe_env.submit_refill(
        _refill_fields(addr, vaddr, source=3, cmd=2, pf_source=5, access=1),
        info,
    )
    await uca_main_pipe_env.observe(10)
    uca_main_pipe_env.clear_refill_info()
    pf = _single(uca_main_pipe_env, "io_prefetch_flag_write_valid")
    af = _single(uca_main_pipe_env, "io_access_flag_write_valid")
    mw = _single(uca_main_pipe_env, "io_meta_write_valid")
    actual_flag = {
        "prefetch_flag_count": len(pf),
        "prefetch_source": pf[0].get("io_prefetch_flag_write_bits_source") if pf else None,
        "access_flag": af[0].get("io_access_flag_write_bits_flag") if af else None,
        "meta_coh": mw[0].get("io_meta_write_bits_meta_coh_state") if mw else None,
    }
    ut_check(
        "M-011-MISS",
        expected={"prefetch_flag_count": 1, "prefetch_source": 5, "access_flag": 1, "meta_coh": COH_TRUNK},
        actual=actual_flag,
    )
    uca_main_pipe_env.sample_coverage("main_pipe.prefetch", {"outcome": "miss", "pf_source": 5, "access_flag": "written"})


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH")
async def test_prefetch_source_sweep(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    for source in range(8):
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
        uca_main_pipe_env.set_input("io_replace_way_way", 0)
        info = RefillInfo(store_data=source, store_mask=(1 << 64) - 1, miss_param=0)
        await uca_main_pipe_env.submit_refill(
            _refill_fields(addr, vaddr, source=3, cmd=2, pf_source=source, access=1),
            info,
        )
        await uca_main_pipe_env.observe(10)
        uca_main_pipe_env.clear_refill_info()
        pf = _single(uca_main_pipe_env, "io_prefetch_flag_write_valid")
        af = _single(uca_main_pipe_env, "io_access_flag_write_valid")
        actual = {
            "prefetch_flag_count": len(pf),
            "source": pf[0].get("io_prefetch_flag_write_bits_source") if pf else None,
            "access_count": len(af),
            "access_flag": af[0].get("io_access_flag_write_bits_flag") if af else None,
        }
        ut_check(
            "M-011-MISS",
            expected={"prefetch_flag_count": 1, "source": source, "access_count": 1, "access_flag": 1},
            actual=actual,
        )
        uca_main_pipe_env.sample_coverage(
            "main_pipe.prefetch",
            {"outcome": "miss", "pf_source": source, "access_flag": "written"},
        )


# ---------------------------------------------------------------------------
# S-LRSC (M-013-LR, M-013-SC, M-013-SCFAIL)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-LRSC")
async def test_lrsc_lr_and_sc(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_atomic(AtomicRequest(cmd=0x6, vaddr=vaddr, addr=addr, word_idx=0, amo_mask=0xFF))
    resp_lr = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(2)
    lr_data_write = len(_single(uca_main_pipe_env, "io_data_write_valid"))
    update_resv = _single(uca_main_pipe_env, "io_update_resv_set")
    locked = _single(uca_main_pipe_env, "io_lrsc_locked_block_valid")
    block_lr = _single(uca_main_pipe_env, "io_block_lr")
    actual_lr = {
        "resp_data": resp_lr.get("io_atomic_resp_bits_data"),
        "miss": resp_lr.get("io_atomic_resp_bits_miss"),
        "replay": resp_lr.get("io_atomic_resp_bits_replay"),
        "data_write_count": lr_data_write,
        "update_resv_set": bool(update_resv),
        "locked_block": locked[-1].get("io_lrsc_locked_block_bits") if locked else None,
        "block_lr": bool(block_lr),
    }
    old_win = line & ((1 << 128) - 1)
    expected_lr = {
        "resp_data": old_win,
        "miss": 0,
        "replay": 0,
        "data_write_count": 0,
        "update_resv_set": True,
        "locked_block": addr & ~0x3F,
        "block_lr": True,
    }
    ut_check("M-013-LR", expected=expected_lr, actual=actual_lr)
    uca_main_pipe_env.history.clear()
    sc_data = 0x0102030405060708
    await uca_main_pipe_env.submit_atomic(
        AtomicRequest(cmd=0x7, vaddr=vaddr, addr=addr, word_idx=0, amo_data=sc_data, amo_mask=0xFF)
    )
    resp_sc = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(2)
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert dws
    wmask, banks = _written_banks(dws[0])
    merged = store_merged_line(line, sc_data, 0xFF)
    exp_banks = {i: (merged >> (16 * i)) & 0xFFFF for i in range(32) if (0xF >> i) & 1}
    actual_sc = {
        "resp_data": resp_sc.get("io_atomic_resp_bits_data"),
        "miss": resp_sc.get("io_atomic_resp_bits_miss"),
        "replay": resp_sc.get("io_atomic_resp_bits_replay"),
        "wmask": wmask,
        "banks": banks,
        "locked_after": bool(uca_main_pipe_env.history[-1].get("io_lrsc_locked_block_valid")),
    }
    expected_sc = {
        "resp_data": 0,
        "miss": 0,
        "replay": 0,
        "wmask": 0xF,
        "banks": exp_banks,
        "locked_after": False,
    }
    ut_check("M-013-SC", expected=expected_sc, actual=actual_sc)
    uca_main_pipe_env.sample_coverage("main_pipe.lrsc", {"op": "lr"})
    uca_main_pipe_env.sample_coverage("main_pipe.lrsc", {"op": "sc_ok"})


@pytest.mark.api
@pytest.mark.scenario("S-LRSC")
async def test_lrsc_fail_without_and_with_invalid_resv(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    # No reservation: SC must fail without writing data.
    await uca_main_pipe_env.submit_atomic(AtomicRequest(cmd=0x7, vaddr=vaddr, addr=addr, word_idx=0, amo_data=0x99, amo_mask=0xFF))
    resp_a = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(2)
    actual_a = {
        "resp_data": resp_a.get("io_atomic_resp_bits_data"),
        "data_write": bool(_single(uca_main_pipe_env, "io_data_write_valid")),
    }
    # Establish reservation, clear with invalid_resv_set, then SC must fail.
    uca_main_pipe_env.history.clear()
    await uca_main_pipe_env.submit_atomic(AtomicRequest(cmd=0x6, vaddr=vaddr, addr=addr, word_idx=0, amo_mask=0xFF))
    await uca_main_pipe_env.wait_atomic_resp()
    uca_main_pipe_env.set_input("io_invalid_resv_set", 1)
    await uca_main_pipe_env.observe(1)
    uca_main_pipe_env.set_input("io_invalid_resv_set", 0)
    await uca_main_pipe_env.observe(1)
    uca_main_pipe_env.history.clear()
    await uca_main_pipe_env.submit_atomic(AtomicRequest(cmd=0x7, vaddr=vaddr, addr=addr, word_idx=0, amo_data=0x99, amo_mask=0xFF))
    resp_b = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(2)
    actual_b = {
        "resp_data": resp_b.get("io_atomic_resp_bits_data"),
        "data_write": bool(_single(uca_main_pipe_env, "io_data_write_valid")),
    }
    ut_check(
        "M-013-SCFAIL",
        expected={"no_resv": {"resp_data": 1, "data_write": False}, "invalid_resv_set": {"resp_data": 1, "data_write": False}},
        actual={"no_resv": actual_a, "invalid_resv_set": actual_b},
    )
    uca_main_pipe_env.sample_coverage("main_pipe.lrsc", {"op": "sc_fail"})


# ---------------------------------------------------------------------------
# S-SAMESET (M-018-SKID)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-SAMESET")
async def test_same_set_back_to_back(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_store(StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=21))
    await uca_main_pipe_env.submit_store(StoreRequest(vaddr=vaddr, addr=addr, data=0xBB, mask=0x3, id=22))
    await uca_main_pipe_env.submit_store(StoreRequest(vaddr=vaddr, addr=addr, data=0xCC, mask=0x3, id=23))
    await uca_main_pipe_env.observe(16)
    hits = _single(uca_main_pipe_env, "io_store_hit_resp_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    stalls = 0
    for s in uca_main_pipe_env.history:
        inp = s.get("_inputs", {})
        if inp.get("io_store_req_valid") and inp.get("io_store_req_bits_id") == 23 and not s.get("io_store_req_ready"):
            stalls += 1
    actual = {
        "hit_ids": [s.get("io_store_hit_resp_bits_id") for s in hits],
        "data_write_count": len(dws),
        "stall_cycles": stalls > 0,
    }
    expected = {"hit_ids": [21, 22, 23], "data_write_count": 3, "stall_cycles": True}
    ut_check("M-018-SKID", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "hit", "mask_shape": "full_bank", "coh_update": "unchanged", "btot": 0, "same_set": "skid"},
    )


@pytest.mark.api
@pytest.mark.scenario("S-BTOT")
async def test_btot_next_way_selection(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    for btot_ways, expected_way in ((0x5, 2), (0x3, 4)):
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(
            idx,
            [WayState(tag=addr >> 12, coh=COH_BRANCH, line=0), WayState(), WayState(), WayState()],
        )
        uca_main_pipe_env.set_input("io_btot_ways_for_set", btot_ways)
        uca_main_pipe_env.set_input("io_miss_req_ready", 1)
        await uca_main_pipe_env.submit_store(StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=25))
        miss = await uca_main_pipe_env.wait_miss_req()
        await uca_main_pipe_env.settle(2)
        ut_check(
            "M-015-GROW",
            expected={"next_evict_way": expected_way, "isBtoT": 1},
            actual={
                "next_evict_way": miss.get("io_mainpipe_info_s2_next_evict_way"),
                "isBtoT": miss.get("io_miss_req_bits_isBtoT"),
            },
        )
        uca_main_pipe_env.sample_coverage(
            "main_pipe.store",
            {"outcome": "miss", "mask_shape": "full_bank", "coh_update": 0, "btot": "grow", "same_set": 0},
        )


@pytest.mark.api
@pytest.mark.scenario("S-REFILL")
async def test_refill_btot_occupy_way(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_replace_way_way", 0)
    info = RefillInfo(store_data=0x77, store_mask=(1 << 64) - 1, miss_param=0)
    req = RefillRequest(
        vaddr=vaddr,
        addr=addr,
        occupy_way=0x4,
        miss_fail_cause_evict_btot=1,
        source=0,
        cmd=0,
        access=1,
    )
    await uca_main_pipe_env.submit_refill(req, info)
    await uca_main_pipe_env.observe(10)
    uca_main_pipe_env.clear_refill_info()
    tw = _single(uca_main_pipe_env, "io_tag_write_valid")
    mw = _single(uca_main_pipe_env, "io_meta_write_valid")
    rr = _single(uca_main_pipe_env, "io_replace_access_valid")
    actual = {
        "tag_way_en": tw[0].get("io_tag_write_bits_way_en") if tw else None,
        "meta_way_en": mw[0].get("io_meta_write_bits_way_en") if mw else None,
        "replace_way": rr[0].get("io_replace_access_bits_way") if rr else None,
    }
    ut_check(
        "M-009-LOAD",
        expected={"tag_way_en": 4, "meta_way_en": 4, "replace_way": 2},
        actual=actual,
    )
    uca_main_pipe_env.sample_coverage("main_pipe.refill_evict", {"victim": "nothing", "way_en": "w2"})


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-DEGRADE")
async def test_probe_param_matrix(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x55AA55AA55AA55AA
    cases = [
        (COH_BRANCH, 0, 1, 4, 1, 0, None),
        (COH_BRANCH, 1, 1, 4, 1, 0, None),
        (COH_BRANCH, 2, 1, 2, 1, 1, 0),
        (COH_DIRTY, 0, 1, 3, 1, 1, COH_TRUNK),
    ]
    for coh, param, need_data, wb_param, has_data, meta_count, meta_coh in cases:
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(
            idx,
            [WayState(tag=addr >> 12, coh=coh, line=line), WayState(), WayState(), WayState()],
        )
        uca_main_pipe_env.set_data_line(line)
        await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=3, probe_param=param, need_data=need_data))
        await uca_main_pipe_env.wait_probe_resp()
        await uca_main_pipe_env.settle(2)
        wbs = _single(uca_main_pipe_env, "io_wb_valid")
        metas = _single(uca_main_pipe_env, "io_meta_write_valid")
        actual = {
            "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
            "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
            "wb_data": wbs[0].get("io_wb_bits_data") if wbs else None,
            "meta_count": len(metas),
            "meta_coh": metas[0].get("io_meta_write_bits_meta_coh_state") if metas else None,
        }
        expected = {
            "wb_param": wb_param,
            "wb_hasData": has_data,
            "wb_data": line,
            "meta_count": meta_count,
            "meta_coh": meta_coh,
        }
        ut_check("M-007-CLEAN", expected=expected, actual=actual)
        uca_main_pipe_env.sample_coverage(
            "main_pipe.probe",
            {
                "outcome": "hit",
                "param": {0: "toT", 1: "toB", 2: "toN"}[param],
                "has_data": "yes" if has_data else "no",
            },
        )


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-MISS")
async def test_probe_miss_param_matrix(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    for param in (0, 1):
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
        await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=2, probe_param=param, need_data=0))
        await uca_main_pipe_env.wait_probe_resp()
        await uca_main_pipe_env.settle(2)
        wbs = _single(uca_main_pipe_env, "io_wb_valid")
        actual = {
            "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
            "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
            "meta_count": len(_single(uca_main_pipe_env, "io_meta_write_valid")),
        }
        ut_check(
            "M-008-MISS",
            expected={"wb_param": 5, "wb_hasData": 0, "meta_count": 0},
            actual=actual,
        )
        uca_main_pipe_env.sample_coverage(
            "main_pipe.probe",
            {"outcome": "miss", "param": {0: "toT", 1: "toB", 2: "toN"}[param], "has_data": "no"},
        )
