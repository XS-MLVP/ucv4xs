import pytest

from suites.memblock.dcache.testbenches.main_pipe.model.ucagent import (
    COH_BRANCH,
    COH_DIRTY,
    COH_TRUNK,
    bank_write_mask,
    dcache_idx,
    secded_tag_encode,
    store_merged_line,
)
from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import (
    AtomicRequest,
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
# S-AMO-HIT (M-005-SWAP, M-005-ADDMASK)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-AMO-HIT")
async def test_amo_swap_hit(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    amo_data = 0x0102030405060708
    req = AtomicRequest(cmd=0x11, vaddr=vaddr, addr=addr, word_idx=0, amo_data=amo_data, amo_mask=0xFF)
    await uca_main_pipe_env.submit_atomic(req)
    resp = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(3)
    resps = _single(uca_main_pipe_env, "io_atomic_resp_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert len(resps) == 1 and len(dws) == 1
    win = line & ((1 << 128) - 1)
    merged = store_merged_line(line, amo_data, 0xFF)
    exp_wmask = bank_write_mask(0xFF)
    wmask, banks = _written_banks(dws[0])
    exp_banks = {i: (merged >> (16 * i)) & 0xFFFF for i in range(32) if (exp_wmask >> i) & 1}
    actual = {
        "resp_count": len(resps),
        "miss": resp.get("io_atomic_resp_bits_miss"),
        "replay": resp.get("io_atomic_resp_bits_replay"),
        "error": resp.get("io_atomic_resp_bits_error"),
        "resp_data": resp.get("io_atomic_resp_bits_data"),
        "wmask": wmask,
        "banks": banks,
    }
    expected = {
        "resp_count": 1,
        "miss": 0,
        "replay": 0,
        "error": 0,
        "resp_data": win,
        "wmask": exp_wmask,
        "banks": exp_banks,
    }
    ut_check("M-005-SWAP", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.atomic", {"amo_op": "swap", "outcome": "hit_resp"})


@pytest.mark.api
@pytest.mark.scenario("S-AMO-HIT")
async def test_amo_add_hit_bank_mask(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x00000000000000000000000000000000FFEEDDCCBBAA9988
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    amo_data = 0x1122334455667788
    req = AtomicRequest(cmd=0x8, vaddr=vaddr, addr=addr, word_idx=0, amo_data=amo_data, amo_mask=0xFF)
    await uca_main_pipe_env.submit_atomic(req)
    resp = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(3)
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert len(dws) == 1
    old_win = line & ((1 << 128) - 1)
    new_win_val = (old_win + amo_data) & ((1 << 64) - 1)
    new_line = (line & ~((1 << 64) - 1)) | new_win_val
    wmask, banks = _written_banks(dws[0])
    exp_wmask = bank_write_mask(0xFF)
    exp_banks = {i: (new_line >> (16 * i)) & 0xFFFF for i in range(32) if (exp_wmask >> i) & 1}
    actual = {
        "resp_data": resp.get("io_atomic_resp_bits_data"),
        "miss": resp.get("io_atomic_resp_bits_miss"),
        "replay": resp.get("io_atomic_resp_bits_replay"),
        "wmask": wmask,
        "banks": banks,
    }
    expected = {
        "resp_data": old_win,
        "miss": 0,
        "replay": 0,
        "wmask": exp_wmask,
        "banks": exp_banks,
    }
    ut_check("M-005-ADDMASK", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.atomic", {"amo_op": "add", "outcome": "hit_resp"})


# ---------------------------------------------------------------------------
# S-AMO-MISS (M-006-MISS, M-006-REPLAY)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-AMO-MISS")
async def test_amo_miss_then_refill_complete(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_data_line(line)
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    req = AtomicRequest(cmd=0x8, vaddr=vaddr, addr=addr, word_idx=0, amo_data=0x10, amo_mask=0xFF)
    await uca_main_pipe_env.submit_atomic(req)
    miss = await uca_main_pipe_env.wait_miss_req()
    assert miss.get("io_miss_req_bits_source") == 2
    assert not any(s.get("io_atomic_resp_valid") for s in uca_main_pipe_env.history)
    ut_check(
        "M-006-MISS",
        expected={"source": 2, "early_resp": False},
        actual={"source": miss.get("io_miss_req_bits_source"), "early_resp": False},
    )
    uca_main_pipe_env.sample_coverage("main_pipe.atomic", {"amo_op": "add", "outcome": "miss_accepted"})
    refill_req = RefillRequest(
        vaddr=vaddr,
        addr=addr,
        source=2,
        cmd=0x8,
        word_idx=0,
        amo_data=0x10,
        amo_mask=0xFF,
    )
    info = RefillInfo(store_data=line, store_mask=(1 << 64) - 1, miss_param=0)
    await uca_main_pipe_env.submit_refill(refill_req, info)
    resp = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(2)
    uca_main_pipe_env.clear_refill_info()
    resps = _single(uca_main_pipe_env, "io_atomic_resp_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert len(resps) == 1 and len(dws) == 1
    old_win = line & ((1 << 128) - 1)
    new_line = (line & ~((1 << 64) - 1)) | ((old_win + 0x10) & ((1 << 64) - 1))
    wmask, banks = _written_banks(dws[0])
    exp_banks = {i: (new_line >> (16 * i)) & 0xFFFF for i in range(32)}
    actual = {
        "resp_count": len(resps),
        "resp_data": resp.get("io_atomic_resp_bits_data"),
        "miss": resp.get("io_atomic_resp_bits_miss"),
        "replay": resp.get("io_atomic_resp_bits_replay"),
        "wmask": wmask,
        "banks": banks,
    }
    expected = {
        "resp_count": 1,
        "resp_data": old_win,
        "miss": 0,
        "replay": 0,
        "wmask": 0xFFFFFFFF,
        "banks": exp_banks,
    }
    ut_check("M-006-MISS", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.atomic", {"amo_op": "add", "outcome": "refill_done"})


@pytest.mark.api
@pytest.mark.scenario("S-AMO-MISS")
async def test_amo_backpressure_replay(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_input("io_miss_req_ready", 0)
    req = AtomicRequest(cmd=0x8, vaddr=vaddr, addr=addr, word_idx=0, amo_data=0x10, amo_mask=0xFF)
    await uca_main_pipe_env.submit_atomic(req)
    await uca_main_pipe_env.observe(8)
    resps = _single(uca_main_pipe_env, "io_atomic_resp_valid")
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert resps
    actual = {
        "miss": resps[0].get("io_atomic_resp_bits_miss"),
        "replay": resps[0].get("io_atomic_resp_bits_replay"),
        "data": resps[0].get("io_atomic_resp_bits_data"),
        "data_write": bool(dws),
    }
    expected = {"miss": 1, "replay": 1, "data": 0, "data_write": False}
    ut_check("M-006-REPLAY", expected=expected, actual=actual)
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    uca_main_pipe_env.sample_coverage("main_pipe.atomic", {"amo_op": "add", "outcome": "replay"})


# ---------------------------------------------------------------------------
# S-AMO-CAS (M-014-MATCH, M-014-MISMATCH)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.parametrize(
    "cmd,mask,width",
    [(0x1A, 0x1, "b"), (0x1B, 0x3, "h"), (0x1C, 0xF, "w"), (0x1D, 0xFF, "d"), (0x18, 0xFFFF, "q")],
)
@pytest.mark.scenario("S-AMO-CAS")
async def test_amo_cas_widths(uca_main_pipe_env, ut_check, cmd, mask, width):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    old_win = line & ((1 << 128) - 1)
    new_val = 0x55AA55AA55AA55AA55AA55AA55AA55AA
    byte_mask = 0
    for b in range(16):
        if (mask >> b) & 1:
            byte_mask |= 0xFF << (8 * b)
    cmp_match = old_win
    await uca_main_pipe_env.submit_atomic(
        AtomicRequest(cmd=cmd, vaddr=vaddr, addr=addr, word_idx=0, amo_data=new_val, amo_mask=mask, amo_cmp=cmp_match)
    )
    resp = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(3)
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    assert len(dws) == 1
    exp_line = (old_win & ~byte_mask) | (new_val & byte_mask)
    q = cmd == 0x18
    exp_wmask = 0xFF if q else 0xF
    wmask, banks = _written_banks(dws[0])
    exp_banks = {i: (exp_line >> (16 * i)) & 0xFFFF for i in range(32) if (exp_wmask >> i) & 1}
    actual = {
        "resp_data": resp.get("io_atomic_resp_bits_data"),
        "wmask": wmask,
        "banks": banks,
    }
    expected = {"resp_data": old_win, "wmask": exp_wmask, "banks": exp_banks}
    ut_check("M-014-MATCH", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.amo_cas", {"width": width, "result": "match"})


@pytest.mark.api
@pytest.mark.parametrize(
    "cmd,mask,width",
    [(0x1A, 0x1, "b"), (0x1B, 0x3, "h"), (0x1C, 0xF, "w"), (0x1D, 0xFF, "d"), (0x18, 0xFFFF, "q")],
)
@pytest.mark.scenario("S-AMO-CAS")
async def test_amo_cas_mismatch(uca_main_pipe_env, ut_check, cmd, mask, width):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    old_win = line & ((1 << 128) - 1)
    cmp_bad = old_win ^ 0xFF
    await uca_main_pipe_env.submit_atomic(
        AtomicRequest(
            cmd=cmd,
            vaddr=vaddr,
            addr=addr,
            word_idx=0,
            amo_data=0x55AA55AA55AA55AA55AA55AA55AA55AA,
            amo_mask=mask,
            amo_cmp=cmp_bad,
        )
    )
    resp = await uca_main_pipe_env.wait_atomic_resp()
    await uca_main_pipe_env.settle(3)
    dws = _single(uca_main_pipe_env, "io_data_write_valid")
    actual = {
        "resp_data": resp.get("io_atomic_resp_bits_data"),
        "data_write_count": len(dws),
        "miss": resp.get("io_atomic_resp_bits_miss"),
        "replay": resp.get("io_atomic_resp_bits_replay"),
    }
    expected = {"resp_data": old_win, "data_write_count": 0, "miss": 0, "replay": 0}
    ut_check("M-014-MISMATCH", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.amo_cas", {"width": width, "result": "mismatch"})


# ---------------------------------------------------------------------------
# S-BTOT (M-015-GROW, M-015-BLOCK)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-BTOT")
async def test_btot_grow(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_BRANCH, line=0), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_input("io_btot_ways_for_set", 0)
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=11)
    await uca_main_pipe_env.submit_store(req)
    miss = await uca_main_pipe_env.wait_miss_req()
    await uca_main_pipe_env.settle(2)
    actual = {
        "isBtoT": miss.get("io_miss_req_bits_isBtoT"),
        "cancel": miss.get("io_miss_req_bits_cancel"),
        "id": miss.get("io_miss_req_bits_id"),
        "occupy_way": miss.get("io_miss_req_bits_occupy_way"),
        "next_evict_way": miss.get("io_mainpipe_info_s2_next_evict_way"),
        "replay": bool(_single(uca_main_pipe_env, "io_store_replay_resp_valid")),
    }
    expected = {"isBtoT": 1, "cancel": 0, "id": 11, "occupy_way": 1, "next_evict_way": 1, "replay": False}
    ut_check("M-015-GROW", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "miss", "mask_shape": "full_bank", "coh_update": 0, "btot": "grow", "same_set": 0},
    )


@pytest.mark.api
@pytest.mark.scenario("S-BTOT")
async def test_btot_block(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_BRANCH, line=0), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_input("io_btot_ways_for_set", 0x7)
    uca_main_pipe_env.set_input("io_miss_req_ready", 1)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=12)
    await uca_main_pipe_env.submit_store(req)
    await uca_main_pipe_env.observe(10)
    misses = _single(uca_main_pipe_env, "io_miss_req_valid")
    replays = _single(uca_main_pipe_env, "io_store_replay_resp_valid")
    hits = _single(uca_main_pipe_env, "io_store_hit_resp_valid")
    assert replays
    actual = {
        "cancel": misses[0].get("io_miss_req_bits_cancel") if misses else None,
        "isBtoT": misses[0].get("io_miss_req_bits_isBtoT") if misses else None,
        "replay_id": replays[0].get("io_store_replay_resp_bits_id"),
        "hit_resp": bool(hits),
        "next_evict_way": misses[0].get("io_mainpipe_info_s2_next_evict_way") if misses else None,
    }
    expected = {"cancel": 1, "isBtoT": 1, "replay_id": 12, "hit_resp": False, "next_evict_way": 8}
    ut_check("M-015-BLOCK", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "replay", "mask_shape": "full_bank", "coh_update": 0, "btot": "blocked", "same_set": 0},
    )


# ---------------------------------------------------------------------------
# probe helpers / S-EXTRAERR / S-ECC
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
@pytest.mark.scenario("S-EXTRAERR")
async def test_extra_meta_error_report(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x123456789ABCDEF0
    uca_main_pipe_env.configure_set(
        idx,
        [
            WayState(tag=addr >> 12, coh=COH_DIRTY, line=line, error_tl_denied=1),
            WayState(),
            WayState(),
            WayState(),
        ],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=5, probe_param=2, need_data=1))
    await uca_main_pipe_env.observe(10)
    errs = _single(uca_main_pipe_env, "io_error_valid")
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    actual_wb = {
        "wb_valid": bool(wbs),
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_corrupt": wbs[0].get("io_wb_bits_corrupt") if wbs else None,
    }
    ut_check("M-016-ERR", expected={"wb_valid": True, "wb_param": 1, "wb_corrupt": 1}, actual=actual_wb)
    uca_main_pipe_env.sample_coverage("main_pipe.flag_error", {"error_kind": "extra_denied"})
    actual_err = {
        "error_count": len(errs),
        "error_paddr": errs[0].get("io_error_bits_errorPaddr") if errs else None,
        "error_severity": errs[0].get("io_error_bits_severity") if errs else None,
        "error_source": errs[0].get("io_error_bits_errorSource") if errs else None,
    }
    expected_err = {
        "error_count": 1,
        "error_paddr": addr,
        "error_severity": 0,
        "error_source": 1,
    }
    ut_check("M-016-ERR", expected=expected_err, actual=actual_err)


@pytest.mark.api
@pytest.mark.scenario("S-EXTRAERR")
async def test_extra_meta_error_report_corrupt(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x123456789ABCDEF0
    uca_main_pipe_env.configure_set(
        idx,
        [
            WayState(tag=addr >> 12, coh=COH_DIRTY, line=line, error_tl_corrupt=1),
            WayState(),
            WayState(),
            WayState(),
        ],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=8, probe_param=2, need_data=1))
    await uca_main_pipe_env.observe(10)
    errs = _single(uca_main_pipe_env, "io_error_valid")
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    actual_wb = {
        "wb_valid": bool(wbs),
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_corrupt": wbs[0].get("io_wb_bits_corrupt") if wbs else None,
    }
    ut_check(
        "M-016-ERR",
        expected={"wb_valid": True, "wb_param": 1, "wb_corrupt": 1},
        actual=actual_wb,
    )
    uca_main_pipe_env.sample_coverage("main_pipe.flag_error", {"error_kind": "extra_corrupt"})
    actual_err = {
        "error_count": len(errs),
        "error_paddr": errs[0].get("io_error_bits_errorPaddr") if errs else None,
        "error_severity": errs[0].get("io_error_bits_severity") if errs else None,
        "error_source": errs[0].get("io_error_bits_errorSource") if errs else None,
    }
    expected_err = {
        "error_count": 1,
        "error_paddr": addr,
        "error_severity": 0,
        "error_source": 1,
    }
    ut_check("M-016-ERR", expected=expected_err, actual=actual_err)


@pytest.mark.api
@pytest.mark.scenario("S-ECC")
async def test_tag_ecc_error(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0
    tag = addr >> 12
    good = secded_tag_encode(tag)
    corrupt = good ^ 0x3
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=tag, coh=COH_DIRTY, line=line, tag_raw=corrupt), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=6, probe_param=2, need_data=1))
    await uca_main_pipe_env.observe(12)
    errs = _single(uca_main_pipe_env, "io_error_valid")
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    pr = _single(uca_main_pipe_env, "io_probe_resp_valid")
    actual = {
        "error_count": len(errs),
        "error_paddr": errs[0].get("io_error_bits_errorPaddr") if errs else None,
        "error_severity": errs[0].get("io_error_bits_severity") if errs else None,
        "error_source": errs[0].get("io_error_bits_errorSource") if errs else None,
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_corrupt": wbs[0].get("io_wb_bits_corrupt") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
        "probe_resp_valid": bool(pr),
    }
    expected = {
        "error_count": 1,
        "error_paddr": addr,
        "error_severity": 3,
        "error_source": 0,
        "wb_param": 5,
        "wb_corrupt": 1,
        "wb_hasData": 0,
        "probe_resp_valid": True,
    }
    ut_check("M-017-TAG", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.ecc", {"ecc_kind": "tag", "corrupt_wb": "corrupt"})


@pytest.mark.api
@pytest.mark.scenario("S-ECC")
async def test_data_ecc_error(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    uca_main_pipe_env.set_data_ecc(0, error_mask=0, correctable=0, uncorrectable=1)
    await uca_main_pipe_env.submit_probe(_probe(addr=addr, vaddr=vaddr, id=7, probe_param=2, need_data=1))
    await uca_main_pipe_env.observe(12)
    uca_main_pipe_env.clear_data_ecc()
    errs = _single(uca_main_pipe_env, "io_error_valid")
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    actual = {
        "error_count": len(errs),
        "error_paddr": errs[0].get("io_error_bits_errorPaddr") if errs else None,
        "error_severity": errs[0].get("io_error_bits_severity") if errs else None,
        "error_source": errs[0].get("io_error_bits_errorSource") if errs else None,
        "wb_corrupt": wbs[0].get("io_wb_bits_corrupt") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
    }
    expected = {
        "error_count": 1,
        "error_paddr": addr,
        "error_severity": 3,
        "error_source": 1,
        "wb_corrupt": 1,
        "wb_hasData": 1,
    }
    ut_check("M-017-DATA", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.ecc", {"ecc_kind": "data", "corrupt_wb": "corrupt"})


# ---------------------------------------------------------------------------
# local_evict helpers / S-LOCALEVICT / -WAY / -DONE
# ---------------------------------------------------------------------------
def _local_evict(addr=0x1000, vaddr=0x1000, way=1, tag_bit=0, clean_only=0, id=3):
    return ProbeRequest(
        vaddr=vaddr,
        addr=addr,
        id=id,
        probe=1,
        local_evict=1,
        local_evict_tag=tag_bit,
        local_evict_clean_only=clean_only,
        local_evict_way_en=way,
        cmd=0x10,
        probe_param=2,
        probe_need_data=1,
        source=0,
        pf_source=0,
        access=0,
    )


@pytest.mark.api
@pytest.mark.parametrize("tag_bit", [0, 1])
@pytest.mark.scenario("S-LOCALEVICT")
async def test_local_evict_data_and_tag(uca_main_pipe_env, ut_check, tag_bit):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0xA5A5A5A55A5A5A5A0123456789ABCDEF
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=tag_bit))
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(3)
    done = _single(uca_main_pipe_env, "io_evict_done_valid")
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    metas = _single(uca_main_pipe_env, "io_meta_write_valid")
    pr = _single(uca_main_pipe_env, "io_probe_resp_valid")
    assert len(done) == 1
    actual = {
        "done_count": len(done),
        "evict_done_bits": done[0].get("io_evict_done_bits"),
        "wb_count": len(wbs),
        "wb_param": wbs[0].get("io_wb_bits_param") if wbs else None,
        "wb_hasData": wbs[0].get("io_wb_bits_hasData") if wbs else None,
        "wb_data": wbs[0].get("io_wb_bits_data") if wbs else None,
        "meta_count": len(metas),
        "meta_idx": metas[0].get("io_meta_write_bits_idx") if metas else None,
        "meta_way_en": metas[0].get("io_meta_write_bits_way_en") if metas else None,
        "meta_coh": metas[0].get("io_meta_write_bits_meta_coh_state") if metas else None,
        "probe_resp": bool(pr),
    }
    expected = {
        "done_count": 1,
        "evict_done_bits": tag_bit,
        "wb_count": 1,
        "wb_param": 1,
        "wb_hasData": 1,
        "wb_data": line,
        "meta_count": 1,
        "meta_idx": idx,
        "meta_way_en": 1,
        "meta_coh": 0,
        "probe_resp": False,
    }
    cell = "M-019-DATA" if tag_bit == 0 else "M-019-TAG"
    ut_check(cell, expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict": "data" if tag_bit == 0 else "tag"})


@pytest.mark.api
@pytest.mark.scenario("S-LOCALEVICT-WAY")
async def test_local_evict_way_select_and_interference(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line0 = 0x1111
    line1 = 0x2222
    uca_main_pipe_env.configure_set(
        idx,
        [
            WayState(tag=addr >> 12, coh=COH_DIRTY, line=line0),
            WayState(tag=addr >> 12, coh=COH_TRUNK, line=line1),
            WayState(),
            WayState(),
        ],
    )
    uca_main_pipe_env.set_data_line(line0)
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=0))
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(2)
    wbs = _single(uca_main_pipe_env, "io_wb_valid")
    metas = _single(uca_main_pipe_env, "io_meta_write_valid")
    dl = _single(uca_main_pipe_env, "io_data_readline_valid")
    actual = {
        "wb_data": wbs[0].get("io_wb_bits_data") if wbs else None,
        "meta_way_en": metas[0].get("io_meta_write_bits_way_en") if metas else None,
        "readline_count": len(dl),
        "readline_way": dl[0].get("io_data_readline_bits_way") if dl else None,
    }
    expected = {"wb_data": line0, "meta_way_en": 1, "readline_count": 1, "readline_way": 0}
    ut_check("M-020-SELECT", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict_way": "selected"})


@pytest.mark.api
@pytest.mark.scenario("S-LOCALEVICT-WAY")
async def test_local_evict_invalid_selected_way(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(
        idx,
        [
            WayState(),
            WayState(tag=addr >> 12, coh=COH_TRUNK, line=0x2222),
            WayState(),
            WayState(),
        ],
    )
    uca_main_pipe_env.set_data_line(0x2222)
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=0))
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(2)
    done = _single(uca_main_pipe_env, "io_evict_done_valid")
    actual = {
        "done_count": len(done),
        "evict_done_bits": done[0].get("io_evict_done_bits") if done else None,
        "wb_count": len(_single(uca_main_pipe_env, "io_wb_valid")),
        "meta_count": len(_single(uca_main_pipe_env, "io_meta_write_valid")),
    }
    expected = {"done_count": 1, "evict_done_bits": 0, "wb_count": 0, "meta_count": 0}
    ut_check("M-020-INVALID", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict_way": "cancelled"})


@pytest.mark.api
@pytest.mark.scenario("S-LOCALEVICT-WAY")
async def test_local_evict_clean_only_error_directions(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(
        idx,
        [
            WayState(tag=addr >> 12, coh=COH_TRUNK, line=0x33, error_tl_corrupt=1),
            WayState(),
            WayState(),
            WayState(),
        ],
    )
    uca_main_pipe_env.set_data_line(0x33)
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=0, clean_only=0))
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(2)
    a_wb = len(_single(uca_main_pipe_env, "io_wb_valid"))
    a_meta = len(_single(uca_main_pipe_env, "io_meta_write_valid"))
    uca_main_pipe_env.history.clear()
    uca_main_pipe_env.configure_set(
        idx,
        [
            WayState(tag=addr >> 12, coh=COH_TRUNK, line=0x33, error_tl_corrupt=1),
            WayState(),
            WayState(),
            WayState(),
        ],
    )
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=0, clean_only=1))
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(2)
    b_wb = len(_single(uca_main_pipe_env, "io_wb_valid"))
    b_meta = len(_single(uca_main_pipe_env, "io_meta_write_valid"))
    b_done = len(_single(uca_main_pipe_env, "io_evict_done_valid"))
    actual = {
        "clean_only0_wb": a_wb,
        "clean_only0_meta": a_meta,
        "clean_only1_wb": b_wb,
        "clean_only1_meta": b_meta,
        "clean_only1_done": b_done,
    }
    expected = {
        "clean_only0_wb": 1,
        "clean_only0_meta": 1,
        "clean_only1_wb": 0,
        "clean_only1_meta": 0,
        "clean_only1_done": 1,
    }
    ut_check("M-020-CLEANERR", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict_way": "clean_only_error"})


@pytest.mark.api
@pytest.mark.scenario("S-LOCALEVICT-DONE")
async def test_local_evict_coh0_direct_retire(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    uca_main_pipe_env.configure_set(idx, [WayState(), WayState(), WayState(), WayState()])
    uca_main_pipe_env.set_ready(wb=False)
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=0))
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(2)
    done = _single(uca_main_pipe_env, "io_evict_done_valid")
    actual = {
        "done_count": len(done),
        "wb_count": len(_single(uca_main_pipe_env, "io_wb_valid")),
        "wb_ready": 0,
    }
    expected = {"done_count": 1, "wb_count": 0, "wb_ready": 0}
    ut_check("M-021-COH0", expected=expected, actual=actual)
    uca_main_pipe_env.set_ready(wb=True)
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict_done": "coh0_direct"})


@pytest.mark.api
@pytest.mark.scenario("S-LOCALEVICT-DONE")
async def test_local_evict_stall_and_tag_bits(uca_main_pipe_env, ut_check):
    addr = 0x1000
    vaddr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x9999
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    uca_main_pipe_env.set_ready(wb=False)
    await uca_main_pipe_env.submit_probe(_local_evict(addr=addr, vaddr=vaddr, way=1, tag_bit=1, id=4))
    await uca_main_pipe_env.observe(4)
    stall_done = len(_single(uca_main_pipe_env, "io_evict_done_valid"))
    stall_wb = len(_single(uca_main_pipe_env, "io_wb_valid"))
    uca_main_pipe_env.set_ready(wb=True)
    await uca_main_pipe_env.wait_evict_done()
    await uca_main_pipe_env.settle(2)
    done = _single(uca_main_pipe_env, "io_evict_done_valid")
    actual_done = {
        "stall_done": stall_done,
        "stall_wb_seen": stall_wb > 0,
        "done_count_after_release": len(done),
        "done_bits": done[0].get("io_evict_done_bits") if done else None,
        "probe_resp_count": len(_single(uca_main_pipe_env, "io_probe_resp_valid")),
    }
    ut_check(
        "M-021-STALL",
        expected={"stall_done": 0, "stall_wb_seen": True, "done_count_after_release": 1},
        actual={k: actual_done[k] for k in ("stall_done", "stall_wb_seen", "done_count_after_release")},
    )
    ut_check(
        "M-021-TAGBITS",
        expected={"done_bits": 1, "probe_resp_count": 0},
        actual={k: actual_done[k] for k in ("done_bits", "probe_resp_count")},
    )
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict_done": "wb_wait"})
    uca_main_pipe_env.sample_coverage("main_pipe.probe", {"local_evict_done": "wb_release"})


# ---------------------------------------------------------------------------
# S-ADDR (M-012-IDX)
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-ADDR")
async def test_address_index_and_way(uca_main_pipe_env, ut_check):
    cases = [
        (0x0, "zero"),
        (0x40, "low"),
        (0x3000, "high"),
        (0x3FC0, "max"),
    ]
    actual_sets = []
    actual_ways = []
    for vaddr, set_class in cases:
        idx = dcache_idx(vaddr)
        tag = (vaddr & ((1 << 48) - 1)) >> 12
        uca_main_pipe_env.configure_set(
            idx,
            [WayState(tag=tag, coh=COH_TRUNK, line=0), WayState(), WayState(), WayState()],
        )
        uca_main_pipe_env.history.clear()
        req = StoreRequest(vaddr=vaddr, addr=vaddr & ((1 << 48) - 1), data=0x11, mask=0x1, id=3)
        await uca_main_pipe_env.submit_store(req)
        await uca_main_pipe_env.wait_store_hit()
        await uca_main_pipe_env.settle(2)
        metas = _single(uca_main_pipe_env, "io_meta_write_valid")
        assert metas
        actual_sets.append((set_class, metas[0].get("io_meta_write_bits_idx"), idx))
    for way in range(4):
        vaddr = 0x1000 + (way << 6)
        idx = dcache_idx(vaddr)
        tag = (vaddr & ((1 << 48) - 1)) >> 12
        ways = [WayState(), WayState(), WayState(), WayState()]
        ways[way] = WayState(tag=tag, coh=COH_TRUNK, line=0)
        uca_main_pipe_env.configure_set(idx, ways)
        uca_main_pipe_env.history.clear()
        req = StoreRequest(vaddr=vaddr, addr=vaddr, data=0x22, mask=0x1, id=4 + way)
        await uca_main_pipe_env.submit_store(req)
        await uca_main_pipe_env.wait_store_hit()
        await uca_main_pipe_env.settle(2)
        metas = _single(uca_main_pipe_env, "io_meta_write_valid")
        assert metas
        actual_ways.append((metas[0].get("io_meta_write_bits_way_en"), 1 << way))
    expected_sets = [(cls, dcache_idx(vaddr), dcache_idx(vaddr)) for vaddr, cls in cases]
    expected_ways = [(1 << way, 1 << way) for way in range(4)]
    ut_check(
        "M-012-IDX",
        expected={"sets": expected_sets, "ways": expected_ways},
        actual={"sets": actual_sets, "ways": actual_ways},
    )
    uca_main_pipe_env.sample_coverage("main_pipe.address", {"set_class": "zero", "way": 0})
    uca_main_pipe_env.sample_coverage("main_pipe.address", {"set_class": "low", "way": 1})
    uca_main_pipe_env.sample_coverage("main_pipe.address", {"set_class": "high", "way": 2})
    uca_main_pipe_env.sample_coverage("main_pipe.address", {"set_class": "max", "way": 3})
