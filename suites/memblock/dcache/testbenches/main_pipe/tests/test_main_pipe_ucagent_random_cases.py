import random

import pytest

from suites.memblock.dcache.testbenches.main_pipe.model.ucagent import (
    COH_DIRTY,
    bank_write_mask,
    dcache_idx,
    store_merged_banks,
    store_merged_line,
)
from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import AtomicRequest, StoreRequest, WayState


def _written_banks(snap):
    wmask = snap.get("io_data_write_bits_wmask")
    banks = {}
    for i in range(32):
        if (wmask >> i) & 1:
            banks[i] = snap.get(f"io_data_write_bits_data_{i}")
    return wmask, banks


@pytest.mark.random
@pytest.mark.scenario("S-STORE-HIT")
async def test_random_store_hit_merge(uca_main_pipe_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    for iteration in range(3):
        addr = (rng.getrandbits(36) << 12) & ((1 << 48) - 1)
        vaddr = addr
        idx = dcache_idx(vaddr)
        line = rng.getrandbits(512)
        store_data = rng.getrandbits(512)
        mask = rng.getrandbits(64)
        if mask == 0:
            mask = 1 << rng.randrange(64)
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(
            idx,
            [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
        )
        uca_main_pipe_env.set_data_line(line)
        await uca_main_pipe_env.submit_store(
            StoreRequest(vaddr=vaddr, addr=addr, data=store_data, mask=mask, id=(iteration + 1) & 0x3F)
        )
        await uca_main_pipe_env.wait_store_hit()
        await uca_main_pipe_env.settle(2)
        dws = [s for s in uca_main_pipe_env.history if s.get("io_data_write_valid")]
        assert len(dws) == 1
        wmask, banks = _written_banks(dws[0])
        old_banks = [(line >> (16 * i)) & 0xFFFF for i in range(32)]
        merged = store_merged_banks(old_banks, store_data, mask)
        exp_wmask = bank_write_mask(mask)
        exp_banks = {i: merged[i] for i in range(32) if (exp_wmask >> i) & 1}
        ut_check(
            "M-001-MERGE",
            expected={"wmask": exp_wmask, "banks": exp_banks, "hit_id": (iteration + 1) & 0x3F},
            actual={
                "wmask": wmask,
                "banks": banks,
                "hit_id": [s for s in uca_main_pipe_env.history if s.get("io_store_hit_resp_valid")][0].get(
                    "io_store_hit_resp_bits_id"
                ),
            },
        )


@pytest.mark.random
@pytest.mark.scenario("S-AMO-CAS")
async def test_random_amo_cas(uca_main_pipe_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    widths = [
        (0x1A, 0x1, "b"),
        (0x1B, 0x3, "h"),
        (0x1C, 0xF, "w"),
        (0x1D, 0xFF, "d"),
        (0x18, 0xFFFF, "q"),
    ]
    for iteration in range(4):
        cmd, mask, label = rng.choice(widths)
        addr = (rng.getrandbits(36) << 12) & ((1 << 48) - 1)
        vaddr = addr
        idx = dcache_idx(vaddr)
        line = rng.getrandbits(512)
        new_val = rng.getrandbits(128)
        old_win = line & ((1 << 128) - 1)
        byte_mask = 0
        for b in range(16):
            if (mask >> b) & 1:
                byte_mask |= 0xFF << (8 * b)
        match = rng.randrange(2) == 0
        selected_bytes = [b for b in range(16) if (mask >> b) & 1]
        cmp_val = old_win if match else (old_win ^ (1 << (8 * rng.choice(selected_bytes))))
        uca_main_pipe_env.history.clear()
        uca_main_pipe_env.configure_set(
            idx,
            [WayState(tag=addr >> 12, coh=COH_DIRTY, line=line), WayState(), WayState(), WayState()],
        )
        uca_main_pipe_env.set_data_line(line)
        await uca_main_pipe_env.submit_atomic(
            AtomicRequest(
                cmd=cmd,
                vaddr=vaddr,
                addr=addr,
                word_idx=0,
                amo_data=new_val,
                amo_mask=mask,
                amo_cmp=cmp_val,
            )
        )
        resp = await uca_main_pipe_env.wait_atomic_resp()
        await uca_main_pipe_env.settle(2)
        dws = [s for s in uca_main_pipe_env.history if s.get("io_data_write_valid")]
        if match:
            assert len(dws) == 1
            wmask, banks = _written_banks(dws[0])
            exp_line = (old_win & ~byte_mask) | (new_val & byte_mask)
            exp_wmask = 0xFF if cmd == 0x18 else 0xF
            exp_banks = {i: (exp_line >> (16 * i)) & 0xFFFF for i in range(32) if (exp_wmask >> i) & 1}
            ut_check(
                "M-014-MATCH",
                expected={"resp_data": old_win, "wmask": exp_wmask, "banks": exp_banks},
                actual={"resp_data": resp.get("io_atomic_resp_bits_data"), "wmask": wmask, "banks": banks},
            )
        else:
            ut_check(
                "M-014-MISMATCH",
                expected={"resp_data": old_win, "data_write_count": 0},
                actual={"resp_data": resp.get("io_atomic_resp_bits_data"), "data_write_count": len(dws)},
            )
        uca_main_pipe_env.sample_coverage("main_pipe.amo_cas", {"width": label, "result": "match" if match else "mismatch"})
