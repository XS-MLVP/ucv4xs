"""Self-checks for the BankedDataArray transaction environment.

The positive control uses one independently known written row.  The negative
control reuses the same read snapshot and comparison path, changing only one
observed data bit so the failure must originate at the field comparison.
"""

import pytest
from toffee import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_comparison_rejects_single_field_error(ut_check):
    expected = (0x1234, 0xABCD)
    actual = (0x1234, 0xABCD)
    ut_check("M-ENV-SELFTEST", expected=expected, actual=actual)
    with pytest.raises(ScoreboardMismatch, match="M-ENV-SELFTEST"):
        ut_check("M-ENV-SELFTEST", expected=expected, actual=(0x1234, 0xABCC))


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_known_write_read_positive_and_negative(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    addr = 0x0
    data = {bank: 0 for bank in range(32)}
    data[0] = 0x1234
    dup_valid = {bank: 0 for bank in range(32)}
    dup_valid[0] = 1
    dup_way_en = {bank: 0 for bank in range(32)}
    dup_way_en[0] = 0x1
    dup_addr = {bank: addr for bank in range(32)}
    written = await uca_banked_data_array_env.write(
        wmask=0x1,
        data=data,
        dup_valid=dup_valid,
        dup_way_en=dup_way_en,
        dup_addr=dup_addr,
    )
    assert written["accepted"] is True
    result = await uca_banked_data_array_env.read(port=0, addr=addr, way=0, bank_mask=0x1)
    assert result["accepted"] is True
    expected = result["expected"][0]
    actual = result["actual"][0]
    ut_check("M-ENV-SELFTEST", expected=expected, actual=actual)
    with pytest.raises(ScoreboardMismatch, match="M-ENV-SELFTEST"):
        ut_check("M-ENV-SELFTEST", expected=expected, actual=actual ^ 0x1)
    finished = await uca_banked_data_array_env.finish(observe_cycles=1)
    assert finished["outstanding"] == 0
