import pytest
from toffee import ScoreboardMismatch

from suites.memblock.dcache.testbenches.main_pipe.model.ucagent import COH_DIRTY, dcache_idx, secded_tag_encode
from suites.memblock.dcache.testbenches.main_pipe.transactions.ucagent import StoreRequest, WayState


@pytest.mark.selftest
@pytest.mark.envcheck
def test_tag_encoder_selftest():
    """Independent tag encoding must produce zero syndromes for known tags."""
    for tag in (0, 1, 0x123456789, (1 << 36) - 1):
        word = secded_tag_encode(tag)
        assert word & ((1 << 36) - 1) == tag


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_positive_negative(ut_check):
    """Known-good sample passes; a single changed field is rejected."""
    expected = {"id": 7, "wmask": 1, "bank0": 0x00AA}
    actual = {"id": 7, "wmask": 1, "bank0": 0x00AA}
    ut_check("M-001-MERGE", expected=expected, actual=actual)
    with pytest.raises(ScoreboardMismatch, match="M-001-MERGE"):
        ut_check("M-001-MERGE", expected=expected, actual={"id": 7, "wmask": 1, "bank0": 0x00AB})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_store_hit_env_selftest(uca_main_pipe_env):
    """Drive one legal store hit and verify the sampled cycle and data merge."""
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
    seen = await uca_main_pipe_env.observe(8)
    hit = [s for s in seen if s.get("io_store_hit_resp_valid")]
    dw = [s for s in seen if s.get("io_data_write_valid")]
    assert len(hit) == 1, f"expected one store_hit_resp, got {hit}"
    assert hit[0].get("io_store_hit_resp_bits_id") == 7
    assert len(dw) == 1, f"expected one data_write, got {dw}"
    assert dw[0].get("io_data_write_bits_wmask") == 1
    assert dw[0].get("io_data_write_bits_data_0") == 0x00AA
    assert dw[0].get("io_meta_write_valid") == 0
    assert dw[0].get("io_tag_write_valid") == 0
