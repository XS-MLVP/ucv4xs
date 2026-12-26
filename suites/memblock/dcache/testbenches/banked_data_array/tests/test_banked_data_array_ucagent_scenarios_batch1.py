"""Batch 1 active scenario implementations for BankedDataArray."""

from random import Random

import pytest


def addr_for(bank, set_index):
    return ((set_index & 0x3F) << 6) | ((bank & 0x1F) << 1)


def bank_map(value_by_bank, default=0):
    return {bank: value_by_bank.get(bank, default) for bank in range(32)}


async def write_all(uca_banked_data_array_env, *, wmask, data, dup_valid, dup_way_en, dup_addr):
    return await uca_banked_data_array_env.write(
        wmask=wmask,
        data=bank_map(data),
        dup_valid=bank_map(dup_valid),
        dup_way_en=bank_map(dup_way_en),
        dup_addr=bank_map(dup_addr),
    )


async def write_set(uca_banked_data_array_env, *, set_index, way=0, base=0x1000):
    data = {bank: base + (set_index << 8) + bank for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=data,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 1 << way for bank in range(32)},
        dup_addr={bank: addr_for(bank, set_index) for bank in range(32)},
    )
    return data


def lq_fields(lq_idx):
    return {
        "lq_idx_flag": (lq_idx >> 7) & 1,
        "lq_idx_value": lq_idx & 0x7F,
    }


async def read_pair(
    uca_banked_data_array_env,
    *,
    addr0,
    lq0,
    addr1,
    lq1,
    mask0=0x0F,
    mask1=0x0F,
    way0=0,
    way1=0,
):
    return await uca_banked_data_array_env.read_ports(
        [
            {
                "port": 0,
                "addr": addr0,
                "addr_dup": addr0,
                "way": way0,
                "bank_mask": mask0,
                **lq_fields(lq0),
            },
            {
                "port": 1,
                "addr": addr1,
                "addr_dup": addr1,
                "way": way1,
                "bank_mask": mask1,
                **lq_fields(lq1),
            },
        ]
    )


def rr_bank_flags(result):
    return (
        (
            result[0]["rr_bank_conflict_slow"],
            result[0]["bank_conflict_slow"],
        ),
        (
            result[1]["rr_bank_conflict_slow"],
            result[1]["bank_conflict_slow"],
        ),
    )


@pytest.mark.scenario("SC-RD-MAP")
@pytest.mark.asyncio
async def test_sc_rd_map(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data0 = {bank: 0x1000 + bank for bank in range(32)}
    data1 = {bank: 0x2000 + bank for bank in range(32)}
    dup_valid = {bank: 1 for bank in range(32)}
    dup_way = {bank: 0x1 for bank in range(32)}
    addr0 = {bank: addr_for(bank, 0) for bank in range(32)}
    addr1 = {bank: addr_for(bank, 1) for bank in range(32)}
    await write_all(uca_banked_data_array_env, wmask=0xFFFFFFFF, data=data0, dup_valid=dup_valid, dup_way_en=dup_way, dup_addr=addr0)
    await write_all(uca_banked_data_array_env, wmask=0xFFFFFFFF, data=data1, dup_valid=dup_valid, dup_way_en=dup_way, dup_addr=addr1)

    full = await uca_banked_data_array_env.read(port=0, addr=addr_for(0, 0), way=0, bank_mask=0xFF)
    expected_full = tuple(data0[bank] for bank in range(8))
    ut_check("M-RD-MAP-FULL", expected=expected_full, actual=full["actual"])

    partial = await uca_banked_data_array_env.read(port=0, addr=addr_for(0, 1), way=0, bank_mask=0x0F)
    expected_partial = tuple(data1[bank] for bank in range(4)) + tuple(data0[bank] for bank in range(4, 8))
    ut_check("M-RD-MAP-PARTIAL", expected=(expected_partial,), actual=(partial["actual"],))

    hold = await uca_banked_data_array_env.read(port=0, addr=addr_for(0, 1), way=0, bank_mask=0x02)
    expected_hold = list(expected_partial)
    expected_hold[1] = data1[1]
    ut_check("M-RD-MAP-HOLD", expected=tuple(expected_hold), actual=hold["actual"])

    zero = await uca_banked_data_array_env.read(port=0, addr=addr_for(0, 0), way=0, bank_mask=0)
    ut_check("M-RD-MAP-PARTIAL", expected=(expected_partial, tuple(expected_hold)), actual=(partial["actual"], zero["actual"]))

    boundary = await uca_banked_data_array_env.read(port=0, addr=addr_for(24, 0), way=0, bank_mask=0xFF000000)
    expected_boundary = tuple(data0[bank] for bank in range(24, 32))
    ut_check("M-RD-MAP-BOUNDARY", expected=(expected_full, expected_boundary), actual=(full["actual"], boundary["actual"]))


@pytest.mark.scenario("SC-RD-ADDR")
@pytest.mark.asyncio
async def test_sc_rd_addr(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data = {}
    dup_addr = {}
    for bank in range(32):
        set_index = 0 if bank < 16 else 1
        data[bank] = (0x3000 + bank) if bank < 16 else (0x4000 + bank - 16)
        dup_addr[bank] = addr_for(bank, set_index)
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=data,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr=dup_addr,
    )

    low = await uca_banked_data_array_env.read(port=0, addr=addr_for(0, 1), addr_dup=addr_for(0, 0), way=0, bank_mask=0x000000FF)
    expected_low = tuple(data[bank] for bank in range(8))
    ut_check("M-RD-ADDR-LOW", expected=expected_low, actual=low["actual"])

    high = await uca_banked_data_array_env.read(port=0, addr=addr_for(16, 1), addr_dup=addr_for(16, 0), way=0, bank_mask=0x00FF0000)
    expected_high = tuple(data[bank] for bank in range(16, 24))
    ut_check("M-RD-ADDR-HIGH", expected=expected_high, actual=high["actual"])

    mixed_low = await uca_banked_data_array_env.read(port=0, addr=addr_for(8, 1), addr_dup=addr_for(8, 0), way=0, bank_mask=0x0000FF00)
    mixed_high = await uca_banked_data_array_env.read(port=0, addr=addr_for(24, 1), addr_dup=addr_for(24, 0), way=0, bank_mask=0xFF000000)
    expected_mixed_low = tuple(data[bank] for bank in range(8, 16))
    expected_mixed_high = tuple(data[bank] for bank in range(24, 32))
    ut_check(
        "M-RD-ADDR-MIXED",
        expected=(expected_mixed_low, expected_mixed_high),
        actual=(mixed_low["actual"], mixed_high["actual"]),
    )


@pytest.mark.scenario("SC-RD-WAY")
@pytest.mark.asyncio
async def test_sc_rd_way(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    for way in range(4):
        data = {bank: 0x6000 + (bank << 4) + way for bank in range(8)}
        await write_all(
            uca_banked_data_array_env,
            wmask=0x000000FF,
            data=data,
            dup_valid={bank: 1 for bank in range(8)},
            dup_way_en={bank: 1 << way for bank in range(8)},
            dup_addr={bank: addr_for(bank, 0) for bank in range(8)},
        )

    actual_by_way = []
    expected_by_way = []
    for way in range(4):
        result = await uca_banked_data_array_env.read(port=0, addr=addr_for(0, 0), way=way, bank_mask=0xFF)
        actual_by_way.append(result["actual"])
        expected_by_way.append(tuple(0x6000 + (bank << 4) + way for bank in range(8)))
    ut_check("M-RD-WAY-ALL", expected=tuple(expected_by_way), actual=tuple(actual_by_way))

    batch = await uca_banked_data_array_env.read_ports(
        [
            {"port": 0, "addr": addr_for(0, 0), "way": 0, "bank_mask": 0xFF},
            {"port": 1, "addr": addr_for(0, 0), "way": 1, "bank_mask": 0xFF},
            {"port": 2, "addr": addr_for(0, 0), "way": 2, "bank_mask": 0x0F},
        ]
    )
    expected0 = tuple(0x6000 + (bank << 4) + 0 for bank in range(8))
    expected1 = tuple(0x6000 + (bank << 4) + 1 for bank in range(8))
    expected2 = tuple(0x6000 + (bank << 4) + 2 for bank in range(4))
    ut_check(
        "M-RD-WAY-PORT-INDEP",
        expected=(expected0, expected1, expected2),
        actual=(batch[0]["actual"], batch[1]["actual"], batch[2]["actual"][:4]),
    )


@pytest.mark.scenario("SC-ECC-ROUNDTRIP")
@pytest.mark.asyncio
async def test_sc_ecc_roundtrip(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    random_value = rng.randrange(0, 1 << 16)
    while (
        random_value in (0, 0xFFFF, 0xAAAA, 0x5555)
        or random_value & (random_value - 1) == 0
    ):
        random_value = rng.randrange(0, 1 << 16)
    patterns = [0x0000, 0xFFFF, 0xAAAA, 0x5555, 0x0001, 0x8000, random_value]
    data = {bank: 0 for bank in range(32)}
    dup_way = {bank: 0 for bank in range(32)}
    dup_addr = {bank: addr_for(bank, 0) for bank in range(32)}
    for bank, value in enumerate(patterns):
        data[bank] = value
        dup_way[bank] = 1 << (bank % 4)
        dup_addr[bank] = addr_for(bank, bank % 3)
    await write_all(
        uca_banked_data_array_env,
        wmask=(1 << len(patterns)) - 1,
        data=data,
        dup_valid={bank: 1 if bank < len(patterns) else 0 for bank in range(32)},
        dup_way_en=dup_way,
        dup_addr=dup_addr,
    )

    actual_patterns = []
    for bank, value in enumerate(patterns):
        result = await uca_banked_data_array_env.read(
            port=0,
            addr=dup_addr[bank],
            way=bank % 4,
            bank_mask=1 << bank,
        )
        actual_patterns.append(result["actual"][bank & 7])
    ut_check("M-ECC-RT-PATTERNS", expected=tuple(patterns), actual=tuple(actual_patterns))

    batch = await uca_banked_data_array_env.read_ports(
        [
            {"port": 0, "addr": dup_addr[0], "way": 0, "bank_mask": 1 << 0},
            {"port": 1, "addr": dup_addr[1], "way": 1, "bank_mask": 1 << 1},
            {"port": 2, "addr": dup_addr[2], "way": 2, "bank_mask": 1 << 2},
        ]
    )
    ut_check(
        "M-ECC-RT-BANKWAY",
        expected=(patterns[0], patterns[1], patterns[2]),
        actual=(batch[0]["actual"][0], batch[1]["actual"][1], batch[2]["actual"][2]),
    )

    line_data = {bank: 0x7000 + bank for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=line_data,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
    )
    line = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1)
    ut_check(
        "M-ECC-RT-LINE",
        expected=tuple(line_data[bank] for bank in range(32)),
        actual=line["resp"],
    )


@pytest.mark.scenario("SC-LINE-RD")
@pytest.mark.asyncio
async def test_sc_line_rd(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    all_data = {}
    for way in range(4):
        data = {bank: 0x8000 + (way << 8) + bank for bank in range(32)}
        all_data[way] = data
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 1 << way for bank in range(32)},
            dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
        )

    full = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1)
    ut_check(
        "M-LINE-RD-RMASK-FULL",
        expected=tuple(all_data[0][bank] for bank in range(32)),
        actual=full["resp"],
    )

    zero = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=0, rmask=0, can_go=1, stall=0, can_resp=1)
    assert zero["accept_ready"] == 1

    single = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=0, rmask=0x00000001, can_go=1, stall=0, can_resp=1)
    multi = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=0, rmask=0x0000FFFF, can_go=1, stall=0, can_resp=1)
    ut_check(
        "M-LINE-RD-RMASK-PARTIAL",
        expected=(all_data[0][0], tuple(all_data[0][bank] for bank in range(16))),
        actual=(single["resp"][0], tuple(multi["resp"][bank] for bank in range(16))),
    )

    way_resps = []
    way_expected = []
    for way in range(4):
        result = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=way, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1)
        way_resps.append(result["resp"])
        way_expected.append(tuple(all_data[way][bank] for bank in range(32)))
    ut_check("M-LINE-RD-WAY", expected=tuple(way_expected), actual=tuple(way_resps))


@pytest.mark.scenario("SC-LINE-CTRL")
@pytest.mark.asyncio
async def test_sc_line_ctrl(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data0 = {bank: 0x9000 + bank for bank in range(32)}
    data1 = {bank: 0xA000 + bank for bank in range(32)}
    for addr_set, data in ((0, data0), (1, data1)):
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: addr_for(bank, addr_set) for bank in range(32)},
        )

    first = await uca_banked_data_array_env.readline(addr=addr_for(0, 0), way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1)
    expected0 = tuple(data0[bank] for bank in range(32))
    ut_check("M-LINE-CTRL-UPDATE", expected=expected0, actual=first["resp"])

    held = await uca_banked_data_array_env.readline_controls(can_go=0, stall=1, can_resp=0, cycles=1)
    ut_check("M-LINE-CTRL-HOLD", expected=expected0, actual=held["resp"])

    resumed = await uca_banked_data_array_env.readline(addr=addr_for(0, 1), way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1)
    expected1 = tuple(data1[bank] for bank in range(32))
    ut_check("M-LINE-CTRL-RESUME", expected=expected1, actual=resumed["resp"])


@pytest.mark.scenario("SC-RL-RD")
@pytest.mark.asyncio
async def test_sc_rl_rd(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data0 = await write_set(uca_banked_data_array_env, set_index=0, base=0x1000)
    data1 = await write_set(uca_banked_data_array_env, set_index=1, base=0x1100)
    line_addr = addr_for(0, 0)
    read_addr = addr_for(0, 1)

    conflict = await uca_banked_data_array_env.readline_with_read(
        line_addr=line_addr,
        line_way=0,
        line_rmask=0xFF,
        read_port=0,
        read_addr=read_addr,
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check("M-RL-RD-CONFLICT", expected=1, actual=conflict["bank_conflict_slow"])

    no_intersect = await uca_banked_data_array_env.readline_with_read(
        line_addr=line_addr,
        line_way=0,
        line_rmask=0xFF00,
        read_port=0,
        read_addr=read_addr,
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check("M-RL-RD-NO-INTERSECT", expected=0, actual=no_intersect["bank_conflict_slow"])

    same_set = await uca_banked_data_array_env.readline_with_read(
        line_addr=line_addr,
        line_way=0,
        line_rmask=0xFF,
        read_port=0,
        read_addr=line_addr,
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check("M-RL-RD-SAME-SET", expected=0, actual=same_set["bank_conflict_slow"])

    ready_data = await uca_banked_data_array_env.readline_with_read(
        line_addr=line_addr,
        line_way=0,
        line_rmask=0xFF,
        read_port=0,
        read_addr=read_addr,
        read_way=0,
        read_bank_mask=0x0F,
    )
    expected_read = tuple(data1[bank] for bank in range(4))
    expected_line = tuple(data0[bank] for bank in range(8))
    ut_check(
        "M-RL-RD-READY-DATA",
        expected=(1, 1, expected_read, expected_line),
        actual=(
            ready_data["line_ready"],
            ready_data["read_ready"],
            ready_data["read_actual"][:4],
            ready_data["line_resp"][:8],
        ),
    )


@pytest.mark.scenario("SC-RL-WR")
@pytest.mark.asyncio
async def test_sc_rl_wr(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data0 = await write_set(uca_banked_data_array_env, set_index=0, way=0, base=0x1000)
    line_addr = addr_for(0, 0)
    known = await uca_banked_data_array_env.readline(
        addr=line_addr,
        way=0,
        rmask=0xFFFFFFFF,
        can_go=1,
        stall=0,
        can_resp=1,
    )
    expected_full = tuple(data0[bank] for bank in range(32))

    write_data = {bank: 0x2000 + bank for bank in range(32)}

    def write_payload(wmask):
        return {
            "wmask": wmask,
            "data": {bank: write_data[bank] for bank in range(32)},
            "dup_valid": {bank: 1 for bank in range(32)},
            "dup_way_en": {bank: 0x1 for bank in range(32)},
            "dup_addr": {bank: line_addr for bank in range(32)},
        }

    ready0 = await uca_banked_data_array_env.write_then_readline(
        **write_payload(0x0F),
        line_addr=line_addr,
        line_way=0,
        line_rmask=0x03,
        line_can_go=0,
        line_stall=0,
        line_can_resp=0,
    )
    ut_check(
        "M-RL-WR-READY0",
        expected=(0, False, True, expected_full),
        actual=(
            ready0["line_ready"],
            ready0["line_accepted"],
            ready0["line_resp_before"] == ready0["line_resp"],
            ready0["line_resp"],
        ),
    )

    no_intersect = await uca_banked_data_array_env.write_then_readline(
        **write_payload(0x0F),
        line_addr=line_addr,
        line_way=0,
        line_rmask=0xF0,
        line_can_go=1,
        line_stall=0,
        line_can_resp=1,
    )
    expected_high = tuple(data0[bank] for bank in range(4, 8))
    ut_check(
        "M-RL-WR-READY1-NO-INTERSECT",
        expected=(1, True, expected_high),
        actual=(
            no_intersect["line_ready"],
            no_intersect["line_accepted"],
            tuple(no_intersect["line_resp"][bank] for bank in range(4, 8)),
        ),
    )

    no_write = await uca_banked_data_array_env.readline(
        addr=line_addr,
        way=0,
        rmask=0xFFFFFFFF,
        can_go=1,
        stall=0,
        can_resp=1,
    )
    expected_untouched = tuple(data0[bank] for bank in range(8, 16))
    ut_check(
        "M-RL-WR-READY1-NO-WRITE",
        expected=(1, expected_untouched),
        actual=(
            no_write["accept_ready"],
            tuple(no_write["resp"][bank] for bank in range(8, 16)),
        ),
    )


@pytest.mark.scenario("SC-RR-COND")
@pytest.mark.asyncio
async def test_sc_rr_cond(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    await write_set(uca_banked_data_array_env, set_index=0, base=0x1000)
    await write_set(uca_banked_data_array_env, set_index=1, base=0x1100)
    addr0 = addr_for(0, 0)
    addr1 = addr_for(0, 1)

    positive = await read_pair(uca_banked_data_array_env, addr0=addr0, lq0=1, addr1=addr1, lq1=2)
    ut_check(
        "M-RR-COND-POS",
        expected=((0, 0), (1, 1)),
        actual=rr_bank_flags(positive),
    )

    no_intersect = await read_pair(
        uca_banked_data_array_env,
        addr0=addr0,
        lq0=1,
        addr1=addr1,
        lq1=2,
        mask0=0x0F,
        mask1=0xF0,
    )
    ut_check(
        "M-RR-COND-NO-INTERSECT",
        expected=((0, 0), (0, 0)),
        actual=rr_bank_flags(no_intersect),
    )

    same_set = await read_pair(
        uca_banked_data_array_env,
        addr0=addr0,
        lq0=1,
        addr1=addr0,
        lq1=2,
        mask0=0x0F,
        mask1=0x0F,
    )
    ut_check(
        "M-RR-COND-SAME-SET",
        expected=((0, 0), (0, 0)),
        actual=rr_bank_flags(same_set),
    )

    same_lqidx = await read_pair(
        uca_banked_data_array_env,
        addr0=addr0,
        lq0=5,
        addr1=addr1,
        lq1=5,
        mask0=0x0F,
        mask1=0x0F,
    )
    ut_check(
        "M-RR-COND-SAME-LQIDX",
        expected=((0, 0), (0, 0)),
        actual=rr_bank_flags(same_lqidx),
    )


@pytest.mark.scenario("SC-RR-AGE")
@pytest.mark.asyncio
async def test_sc_rr_age(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data0 = await write_set(uca_banked_data_array_env, set_index=0, base=0x1000)
    data1 = await write_set(uca_banked_data_array_env, set_index=1, base=0x1100)
    addr0 = addr_for(0, 0)
    addr1 = addr_for(0, 1)

    older = await read_pair(uca_banked_data_array_env, addr0=addr0, lq0=1, addr1=addr1, lq1=2)
    ut_check(
        "M-RR-AGE-OLDER-WINS",
        expected=tuple(data0[bank] for bank in range(4)),
        actual=older[0]["actual"][:4],
    )
    ut_check(
        "M-RR-AGE-FAIL-FLAGS",
        expected=((0, 0), (1, 1)),
        actual=rr_bank_flags(older),
    )
    ut_check(
        "M-RR-AGE-READY",
        expected=(1, 1),
        actual=(older[0]["ready"], older[1]["ready"]),
    )

    swapped = await read_pair(uca_banked_data_array_env, addr0=addr0, lq0=2, addr1=addr1, lq1=1)
    ut_check(
        "M-RR-AGE-SWAP",
        expected=(tuple(data1[bank] for bank in range(4)), ((1, 1), (0, 0))),
        actual=(swapped[1]["actual"][:4], rr_bank_flags(swapped)),
    )

    boundary = await read_pair(uca_banked_data_array_env, addr0=addr0, lq0=0, addr1=addr1, lq1=0x80)
    ut_check(
        "M-RR-AGE-FLAG-BOUNDARY",
        expected=(tuple(data0[bank] for bank in range(4)), ((0, 0), (1, 1))),
        actual=(boundary[0]["actual"][:4], rr_bank_flags(boundary)),
    )


@pytest.mark.scenario("SC-RL-RD")
@pytest.mark.asyncio
@pytest.mark.parametrize("port", [1, 2])
async def test_sc_rl_rd_ports(uca_banked_data_array_env, ut_check, port):
    await uca_banked_data_array_env.reset()
    await write_set(uca_banked_data_array_env, set_index=0, base=0x1000)
    await write_set(uca_banked_data_array_env, set_index=1, base=0x1100)
    conflict = await uca_banked_data_array_env.readline_with_read(
        line_addr=addr_for(0, 0),
        line_way=0,
        line_rmask=0xFF,
        read_port=port,
        read_addr=addr_for(0, 1),
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check(
        "M-RL-RD-CONFLICT",
        expected=1,
        actual=conflict["bank_conflict_slow"],
    )
