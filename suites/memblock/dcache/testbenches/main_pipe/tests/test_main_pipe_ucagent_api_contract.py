import pytest

from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import (
    AtomicRequest,
    PrefetchRequest,
    ProbeRequest,
    RefillInfo,
    RefillRequest,
    StoreRequest,
    WayState,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_store_request_validation():
    StoreRequest(vaddr=0, addr=0, data=0xAA, mask=0x1, id=1)
    with pytest.raises(TypeError):
        StoreRequest(vaddr=0, addr=0, data=0, mask=1, id=1, unknown=5)
    with pytest.raises(TypeError):
        StoreRequest(vaddr=0, addr=0, data=0, mask=1)
    with pytest.raises(ValueError):
        StoreRequest(vaddr=0, addr=0, data=0, mask=0, id=1)
    with pytest.raises(ValueError):
        StoreRequest(vaddr=1 << 50, addr=0, data=0, mask=1, id=1)
    with pytest.raises(ValueError):
        StoreRequest(vaddr=0, addr=0, data=0, mask=1, id=64)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_atomic_probe_refill_prefetch_validation():
    AtomicRequest(cmd=0x5, vaddr=0, addr=0, word_idx=0)
    with pytest.raises(ValueError):
        AtomicRequest(cmd=0x20, vaddr=0, addr=0, word_idx=0)
    with pytest.raises(ValueError):
        AtomicRequest(cmd=1, vaddr=0, addr=0, word_idx=8)

    ProbeRequest(vaddr=0, addr=0, probe=1, probe_param=2)
    with pytest.raises(ValueError):
        ProbeRequest(
            vaddr=0,
            addr=0,
            local_evict=1,
            local_evict_way_en=3,
            cmd=0x10,
            probe_param=2,
            probe_need_data=1,
        )
    with pytest.raises(ValueError):
        ProbeRequest(
            vaddr=1,
            addr=0,
            local_evict=1,
            local_evict_way_en=1,
            cmd=0x10,
            probe_param=2,
            probe_need_data=1,
        )
    with pytest.raises(ValueError):
        ProbeRequest(
            vaddr=0,
            addr=0,
            local_evict=1,
            local_evict_way_en=1,
            cmd=0x10,
            probe_param=1,
            probe_need_data=1,
        )
    ProbeRequest(
        vaddr=0,
        addr=0,
        local_evict=1,
        local_evict_way_en=1,
        local_evict_tag=1,
        local_evict_clean_only=1,
        cmd=0x10,
        probe_param=2,
        probe_need_data=1,
        id=7,
    )

    RefillRequest(vaddr=0, addr=0)
    RefillInfo(store_data=0, store_mask=(1 << 64) - 1)
    with pytest.raises(ValueError):
        RefillInfo(store_mask=1 << 64)
    PrefetchRequest(paddr=0, vaddr=0, pf_source=7)
    with pytest.raises(ValueError):
        PrefetchRequest(paddr=0, vaddr=0, pf_source=8)
    WayState(tag=0, coh=3, line=0)
    with pytest.raises(ValueError):
        WayState(coh=4)
