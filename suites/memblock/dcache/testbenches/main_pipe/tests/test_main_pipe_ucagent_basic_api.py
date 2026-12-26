import pytest

from suites.memblock.dcache.testbenches.main_pipe.model.ucagent import COH_DIRTY, COH_TRUNK, dcache_idx, store_merged_banks, bank_write_mask
from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import StoreRequest, WayState


def _store_result(uca_main_pipe_env, hit, dw):
    wmask = dw.get("io_data_write_bits_wmask")
    banks = {}
    for i in range(32):
        if (wmask >> i) & 1:
            banks[i] = dw.get(f"io_data_write_bits_data_{i}")
    return {
        "hit_id": hit.get("io_store_hit_resp_bits_id"),
        "data_write_count": len([s for s in uca_main_pipe_env.history if s.get("io_data_write_valid")]),
        "wmask": wmask,
        "written_banks": banks,
    }


@pytest.mark.api
@pytest.mark.scenario("S-STORE-HIT")
async def test_store_hit_merge_and_id(uca_main_pipe_env, ut_check):
    vaddr = 0x1000
    addr = 0x1000
    idx = dcache_idx(vaddr)
    line = 0x112233445566778899AABBCCDDEEFF00
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0xAA, mask=0x3, id=7)
    accepted = await uca_main_pipe_env.submit_store(req)
    assert accepted["io_store_req_ready"] == 1
    hit = await uca_main_pipe_env.wait_store_hit()
    await uca_main_pipe_env.settle(3)
    hits = uca_main_pipe_env.flag_snapshots("io_store_hit_resp_valid")
    dws = uca_main_pipe_env.flag_snapshots("io_data_write_valid")
    assert len(hits) == 1 and len(dws) == 1
    merged = store_merged_banks([(line >> (16 * i)) & 0xFFFF for i in range(32)], 0xAA, 0x3)
    expected_wmask = bank_write_mask(0x3)
    expected_banks = {i: merged[i] for i in range(32) if (expected_wmask >> i) & 1}
    actual = _store_result(uca_main_pipe_env, hit, dws[0])
    expected = {
        "hit_id": 7,
        "data_write_count": 1,
        "wmask": expected_wmask,
        "written_banks": expected_banks,
    }
    ut_check("M-001-MERGE", expected=expected, actual=actual)
    assert hit.get("io_meta_write_valid") == 0
    assert hit.get("io_tag_write_valid") == 0
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "hit", "mask_shape": "full_bank", "coh_update": "unchanged", "btot": 0, "same_set": 0},
    )


@pytest.mark.api
@pytest.mark.scenario("S-STORE-HIT")
async def test_store_hit_trunk_to_dirty_meta(uca_main_pipe_env, ut_check):
    vaddr = 0x2000
    addr = 0x2000
    idx = dcache_idx(vaddr)
    line = 0
    uca_main_pipe_env.configure_set(
        idx,
        [WayState(tag=addr >> 12, coh=COH_TRUNK, line=line), WayState(), WayState(), WayState()],
    )
    uca_main_pipe_env.set_data_line(line)
    req = StoreRequest(vaddr=vaddr, addr=addr, data=0x55, mask=0x1, id=9)
    await uca_main_pipe_env.submit_store(req)
    hit = await uca_main_pipe_env.wait_store_hit()
    await uca_main_pipe_env.settle(3)
    meta = [s for s in uca_main_pipe_env.history if s.get("io_meta_write_valid")]
    assert len(meta) == 1
    actual = {
        "hit_id": hit.get("io_store_hit_resp_bits_id"),
        "meta_count": len(meta),
        "meta_idx": meta[0].get("io_meta_write_bits_idx"),
        "meta_way_en": meta[0].get("io_meta_write_bits_way_en"),
        "meta_coh": meta[0].get("io_meta_write_bits_meta_coh_state"),
        "tag_write": any(s.get("io_tag_write_valid") for s in uca_main_pipe_env.history),
    }
    expected = {
        "hit_id": 9,
        "meta_count": 1,
        "meta_idx": idx,
        "meta_way_en": 1,
        "meta_coh": COH_DIRTY,
        "tag_write": False,
    }
    ut_check("M-001-COH", expected=expected, actual=actual)
    uca_main_pipe_env.sample_coverage(
        "main_pipe.store",
        {"outcome": "hit", "mask_shape": "partial_bank", "coh_update": "to_dirty", "btot": 0, "same_set": 0},
    )
