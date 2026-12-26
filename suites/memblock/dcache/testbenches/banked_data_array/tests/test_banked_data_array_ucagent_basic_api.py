"""Basic real-DUT transaction through the public environment API."""

import pytest


@pytest.mark.api
@pytest.mark.scenario("SC-WR-STORE")
@pytest.mark.asyncio
async def test_basic_write_read_roundtrip(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    addr = 0x0
    data = {bank: 0 for bank in range(32)}
    data[0] = 0x1234
    dup_valid = {bank: 0 for bank in range(32)}
    dup_valid[0] = 1
    dup_way_en = {bank: 0 for bank in range(32)}
    dup_way_en[0] = 0x1
    dup_addr = {bank: addr for bank in range(32)}

    write_result = await uca_banked_data_array_env.write(
        wmask=0x1,
        data=data,
        dup_valid=dup_valid,
        dup_way_en=dup_way_en,
        dup_addr=dup_addr,
    )
    assert write_result["accepted"] is True

    read_result = await uca_banked_data_array_env.read(port=0, addr=addr, way=0, bank_mask=0x1)
    assert read_result["accepted"] is True
    ut_check(
        "M-WR-STORE-DATA",
        expected=0x1234,
        actual=read_result["actual"][0],
    )
    await uca_banked_data_array_env.finish(timeout_cycles=10, observe_cycles=1)
