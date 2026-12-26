"""Batch 2 active scenario implementations for BankedDataArray."""

import pytest


def addr_for(bank, set_index):
    return ((set_index & 0x3F) << 6) | ((bank & 0x1F) << 1)


def bank_map(value_by_bank, default=0):
    return {bank: value_by_bank.get(bank, default) for bank in range(32)}


async def write_all(
    uca_banked_data_array_env,
    *,
    wmask,
    data,
    dup_valid=None,
    dup_way_en=None,
    dup_addr=None,
):
    dup_valid = {bank: 1 for bank in range(32)} if dup_valid is None else dup_valid
    dup_way_en = (
        {bank: 0x1 for bank in range(32)} if dup_way_en is None else dup_way_en
    )
    dup_addr = (
        {bank: addr_for(bank, 0) for bank in range(32)}
        if dup_addr is None
        else dup_addr
    )
    return await uca_banked_data_array_env.write(
        wmask=wmask,
        data=bank_map(data),
        dup_valid=bank_map(dup_valid),
        dup_way_en=bank_map(dup_way_en),
        dup_addr=bank_map(dup_addr),
    )


async def init_old_set0(uca_banked_data_array_env, base=0x1000):
    old = {bank: base + bank for bank in range(32)}
    await write_all(uca_banked_data_array_env, wmask=0xFFFFFFFF, data=old)
    return old


async def read_all_banks(uca_banked_data_array_env, *, set_index=0, way=0):
    result = await uca_banked_data_array_env.readline(
        addr=addr_for(0, set_index),
        way=way,
        rmask=0xFFFFFFFF,
        can_go=1,
        stall=0,
        can_resp=1,
    )
    return result["resp"]


async def read_single_bank(uca_banked_data_array_env, *, bank, set_index, way):
    result = await uca_banked_data_array_env.read(
        port=0,
        addr=addr_for(bank, set_index),
        way=way,
        bank_mask=1 << bank,
    )
    return result["actual"][bank & 7]


def old_location_value(bank, set_index, way):
    return 0x2000 + (set_index << 8) + (way << 6) + bank


def new_location_value(bank, set_index, way):
    return 0x4000 + (set_index << 8) + (way << 6) + bank


@pytest.mark.scenario("SC-WR-STORE")
@pytest.mark.asyncio
async def test_sc_wr_store(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    data_by_location = {}
    for set_index in range(3):
        for way in range(4):
            data = {
                bank: 0x1000 + (set_index << 10) + (way << 8) + bank
                for bank in range(32)
            }
            data_by_location[(set_index, way)] = data
            await write_all(
                uca_banked_data_array_env,
                wmask=0xFFFFFFFF,
                data=data,
                dup_valid={bank: 1 for bank in range(32)},
                dup_way_en={bank: 1 << way for bank in range(32)},
                dup_addr={
                    bank: addr_for(bank, set_index) for bank in range(32)
                },
            )

    expected_data = []
    actual_data = []
    for set_index in range(3):
        for way in range(4):
            expected_data.extend(
                data_by_location[(set_index, way)][bank] for bank in range(32)
            )
            actual = await read_all_banks(uca_banked_data_array_env, set_index=set_index, way=way)
            actual_data.extend(actual)
    ut_check(
        "M-WR-STORE-DATA",
        expected=tuple(expected_data),
        actual=tuple(actual_data),
    )

    await write_all(
        uca_banked_data_array_env,
        wmask=1 << 5,
        data={bank: 0x7777 for bank in range(32)},
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 1 << 2 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 1) for bank in range(32)},
    )
    target = await read_single_bank(uca_banked_data_array_env, bank=5, set_index=1, way=2)
    neighbor_specs = [
        (5, 1, 1),
        (5, 1, 3),
        (5, 0, 2),
        (5, 2, 2),
        (4, 1, 2),
        (6, 1, 2),
    ]
    neighbor_actual = []
    neighbor_expected = []
    for bank, set_index, way in neighbor_specs:
        neighbor_actual.append(
            await read_single_bank(
                uca_banked_data_array_env, bank=bank, set_index=set_index, way=way
            )
        )
        neighbor_expected.append(
            data_by_location[(set_index, way)][bank]
        )
    ut_check(
        "M-WR-STORE-ISOLATION",
        expected=(0x7777, tuple(neighbor_expected)),
        actual=(target, tuple(neighbor_actual)),
    )


@pytest.mark.scenario("SC-WR-MASK")
@pytest.mark.asyncio
async def test_sc_wr_mask(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    expected = await init_old_set0(uca_banked_data_array_env)

    new_all = {bank: 0x2000 + bank for bank in range(32)}
    await write_all(uca_banked_data_array_env, wmask=0xFFFFFFFF, data=new_all)
    expected.update(new_all)
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-MASK-ALL1",
        expected=tuple(expected[bank] for bank in range(32)),
        actual=tuple(readback),
    )

    new_single = {bank: 0x3000 + bank for bank in range(32)}
    await write_all(uca_banked_data_array_env, wmask=1 << 5, data=new_single)
    expected[5] = new_single[5]
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-MASK-SINGLE",
        expected=tuple(expected[bank] for bank in range(32)),
        actual=tuple(readback),
    )

    multi_mask = 0x80010005
    new_multi = {bank: 0x4000 + bank for bank in range(32)}
    await write_all(uca_banked_data_array_env, wmask=multi_mask, data=new_multi)
    for bank in range(32):
        if (multi_mask >> bank) & 1:
            expected[bank] = new_multi[bank]
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-MASK-MULTI",
        expected=tuple(expected[bank] for bank in range(32)),
        actual=tuple(readback),
    )

    new_zero = {bank: 0x5000 + bank for bank in range(32)}
    await write_all(uca_banked_data_array_env, wmask=0, data=new_zero)
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-MASK-ZERO",
        expected=tuple(expected[bank] for bank in range(32)),
        actual=tuple(readback),
    )


@pytest.mark.scenario("SC-WR-DUP")
@pytest.mark.asyncio
async def test_sc_wr_dup(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    old = await init_old_set0(uca_banked_data_array_env)
    new_reject = {bank: 0x6000 + bank for bank in range(32)}
    dup_valid_reject = {
        bank: 1 if 4 <= bank < 8 else 0 for bank in range(32)
    }
    await write_all(
        uca_banked_data_array_env,
        wmask=0x000000FF,
        data=new_reject,
        dup_valid=dup_valid_reject,
    )
    expected_reject = {
        bank: new_reject[bank] if 4 <= bank < 8 else old[bank]
        for bank in range(32)
    }
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-DUP-REJECT",
        expected=tuple(expected_reject[bank] for bank in range(32)),
        actual=tuple(readback),
    )

    await uca_banked_data_array_env.reset()
    old = await init_old_set0(uca_banked_data_array_env)
    new_accept = {bank: 0x7000 + bank for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0x000000FF,
        data=new_accept,
        dup_valid={bank: 1 for bank in range(32)},
    )
    expected_accept = {
        bank: new_accept[bank] if bank < 8 else old[bank]
        for bank in range(32)
    }
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-DUP-ACCEPT",
        expected=tuple(expected_accept[bank] for bank in range(32)),
        actual=tuple(readback),
    )

    await uca_banked_data_array_env.reset()
    old = await init_old_set0(uca_banked_data_array_env)
    new_wmask0 = {bank: 0x8000 + bank for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0,
        data=new_wmask0,
        dup_valid={bank: 1 for bank in range(32)},
    )
    readback = await read_all_banks(uca_banked_data_array_env)
    ut_check(
        "M-WR-DUP-WMASK0",
        expected=tuple(old[bank] for bank in range(32)),
        actual=tuple(readback),
    )


@pytest.mark.scenario("SC-WR-ADDR")
@pytest.mark.asyncio
async def test_sc_wr_addr(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    old_by_location = {}
    for set_index in range(3):
        for way in range(4):
            data = {
                bank: old_location_value(bank, set_index, way)
                for bank in range(32)
            }
            old_by_location[(set_index, way)] = data
            await write_all(
                uca_banked_data_array_env,
                wmask=0xFFFFFFFF,
                data=data,
                dup_valid={bank: 1 for bank in range(32)},
                dup_way_en={bank: 1 << way for bank in range(32)},
                dup_addr={
                    bank: addr_for(bank, set_index) for bank in range(32)
                },
            )

    perbank_data = {
        bank: new_location_value(bank, bank % 3, bank % 4)
        for bank in range(32)
    }
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=perbank_data,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 1 << (bank % 4) for bank in range(32)},
        dup_addr={bank: addr_for(bank, bank % 3) for bank in range(32)},
    )

    target_actual = []
    target_expected = []
    for bank in range(32):
        target_actual.append(
            await read_single_bank(
                uca_banked_data_array_env, bank=bank, set_index=bank % 3, way=bank % 4
            )
        )
        target_expected.append(perbank_data[bank])
    ut_check(
        "M-WR-ADDR-PERBANK",
        expected=tuple(target_expected),
        actual=tuple(target_actual),
    )

    neighbor_set_actual = []
    neighbor_set_expected = []
    neighbor_way_actual = []
    neighbor_way_expected = []
    for bank in range(32):
        target_set = bank % 3
        target_way = bank % 4
        neighbor_set = (target_set + 1) % 3
        neighbor_way = (target_way + 1) % 4
        neighbor_set_actual.append(
            await read_single_bank(
                uca_banked_data_array_env, bank=bank, set_index=neighbor_set, way=target_way
            )
        )
        neighbor_set_expected.append(
            old_by_location[(neighbor_set, target_way)][bank]
        )
        neighbor_way_actual.append(
            await read_single_bank(
                uca_banked_data_array_env, bank=bank, set_index=target_set, way=neighbor_way
            )
        )
        neighbor_way_expected.append(
            old_by_location[(target_set, neighbor_way)][bank]
        )
    ut_check(
        "M-WR-ADDR-ISOLATE",
        expected=(
            tuple(neighbor_set_expected),
            tuple(neighbor_way_expected),
        ),
        actual=(
            tuple(neighbor_set_actual),
            tuple(neighbor_way_actual),
        ),
    )

    way_data = {
        bank: 0x6000 + ((bank % 4) << 6) + bank for bank in range(32)
    }
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=way_data,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 1 << (bank % 4) for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
    )
    way_actual = []
    for bank in range(32):
        way_actual.append(
            await read_single_bank(
                uca_banked_data_array_env, bank=bank, set_index=0, way=bank % 4
            )
        )
    ut_check(
        "M-WR-ADDR-WAY",
        expected=tuple(way_data[bank] for bank in range(32)),
        actual=tuple(way_actual),
    )


@pytest.mark.scenario("SC-WR-VIS")
@pytest.mark.asyncio
async def test_sc_wr_vis(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    old = await init_old_set0(uca_banked_data_array_env)
    new = {bank: 0x2000 + bank for bank in range(32)}
    write_maps = {
        "wmask": 0xFFFFFFFF,
        "data": new,
        "dup_valid": {bank: 1 for bank in range(32)},
        "dup_way_en": {bank: 0x1 for bank in range(32)},
        "dup_addr": {bank: addr_for(bank, 0) for bank in range(32)},
    }
    read_args = {
        "read_port": 0,
        "read_addr": addr_for(0, 0),
        "read_way": 0,
        "read_bank_mask": 0xFF,
    }

    old_read = await uca_banked_data_array_env.write_read_same_cycle(**write_maps, **read_args)
    ut_check(
        "M-WR-VIS-OLD",
        expected=(1, tuple(old[bank] for bank in range(8))),
        actual=(old_read["read_ready"], old_read["actual"][:8]),
    )

    new_read = await uca_banked_data_array_env.read(
        port=0,
        addr=addr_for(0, 0),
        way=0,
        bank_mask=0xFF,
        write_visibility="new",
    )
    ut_check(
        "M-WR-VIS-NEW",
        expected=(1, tuple(new[bank] for bank in range(8))),
        actual=(new_read["accept_ready"], new_read["actual"][:8]),
    )

    new2 = {bank: 0x3000 + bank for bank in range(32)}
    write_maps2 = {
        "wmask": 0xFFFFFFFF,
        "data": new2,
        "dup_valid": {bank: 1 for bank in range(32)},
        "dup_way_en": {bank: 0x1 for bank in range(32)},
        "dup_addr": {bank: addr_for(bank, 0) for bank in range(32)},
    }
    gated = await uca_banked_data_array_env.write_then_read(
        **write_maps2,
        read_port=0,
        read_addr=addr_for(0, 0),
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check(
        "M-WR-VIS-SAME-CYCLE",
        expected=(0, False, tuple(new[bank] for bank in range(8))),
        actual=(
            gated["read_ready"],
            gated["read_accepted"],
            gated["actual_at_ready"],
        ),
    )


@pytest.mark.scenario("SC-WR-RD")
@pytest.mark.asyncio
async def test_sc_wr_rd(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    old = await init_old_set0(uca_banked_data_array_env)
    baseline = await uca_banked_data_array_env.read(
        port=0,
        addr=addr_for(0, 0),
        way=0,
        bank_mask=0xFF,
    )
    previous_actual = baseline["actual"]

    new = {bank: 0x2000 + bank for bank in range(32)}
    write_maps = {
        "wmask": 0x0000000F,
        "data": new,
        "dup_valid": {bank: 1 for bank in range(32)},
        "dup_way_en": {bank: 0x1 for bank in range(32)},
        "dup_addr": {bank: addr_for(bank, 0) for bank in range(32)},
    }
    ready0 = await uca_banked_data_array_env.write_then_read(
        **write_maps,
        read_port=0,
        read_addr=addr_for(0, 0),
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check(
        "M-WR-RD-READY0",
        expected=(0, False),
        actual=(ready0["read_ready"], ready0["read_accepted"]),
    )

    ut_check(
        "M-WR-RD-HOLD",
        expected=previous_actual,
        actual=ready0["actual_at_ready"],
    )

    recover = await uca_banked_data_array_env.read(
        port=0,
        addr=addr_for(0, 0),
        way=0,
        bank_mask=0x0F,
    )
    ut_check(
        "M-WR-RD-RECOVER",
        expected=(1, tuple(new[bank] for bank in range(4))),
        actual=(recover["accept_ready"], recover["actual"][:4]),
    )

    new_no_intersect = {bank: 0x3000 + bank for bank in range(32)}
    write_maps_no_intersect = {
        "wmask": 0x0000000F,
        "data": new_no_intersect,
        "dup_valid": {bank: 1 for bank in range(32)},
        "dup_way_en": {bank: 0x1 for bank in range(32)},
        "dup_addr": {bank: addr_for(bank, 0) for bank in range(32)},
    }
    no_intersect = await uca_banked_data_array_env.write_then_read(
        **write_maps_no_intersect,
        read_port=0,
        read_addr=addr_for(0, 0),
        read_way=0,
        read_bank_mask=0xF0,
    )
    ut_check(
        "M-WR-RD-READY1-NO-INTERSECT",
        expected=(1, True, tuple(old[bank] for bank in range(4, 8))),
        actual=(
            no_intersect["read_ready"],
            no_intersect["read_accepted"],
            no_intersect["actual"][4:8],
        ),
    )

    no_write = await uca_banked_data_array_env.read(
        port=0,
        addr=addr_for(0, 0),
        way=0,
        bank_mask=0x0F,
    )
    wmask0 = await uca_banked_data_array_env.write_then_read(
        wmask=0,
        data={bank: 0x4000 + bank for bank in range(32)},
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
        read_port=0,
        read_addr=addr_for(0, 0),
        read_way=0,
        read_bank_mask=0x0F,
    )
    expected_banks = tuple(new_no_intersect[bank] for bank in range(4))
    ut_check(
        "M-WR-RD-READY1-NO-WRITE",
        expected=(1, True, expected_banks, 1, True, expected_banks),
        actual=(
            no_write["accept_ready"],
            no_write["accepted"],
            no_write["actual"][:4],
            wmask0["read_ready"],
            wmask0["read_accepted"],
            wmask0["actual"][:4],
        ),
    )


@pytest.mark.scenario("SC-WR-RD")
@pytest.mark.asyncio
@pytest.mark.parametrize("port", [1, 2])
async def test_sc_wr_rd_ports(uca_banked_data_array_env, ut_check, port):
    await uca_banked_data_array_env.reset()
    await init_old_set0(uca_banked_data_array_env)
    baseline = await uca_banked_data_array_env.read(
        port=port,
        addr=addr_for(0, 0),
        way=0,
        bank_mask=0x0F,
    )
    new = {bank: 0x2000 + bank for bank in range(32)}
    ready0 = await uca_banked_data_array_env.write_then_read(
        wmask=0x0000000F,
        data=new,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
        read_port=port,
        read_addr=addr_for(0, 0),
        read_way=0,
        read_bank_mask=0x0F,
    )
    ut_check(
        "M-WR-RD-READY0",
        expected=(0, False),
        actual=(ready0["read_ready"], ready0["read_accepted"]),
    )
    ut_check(
        "M-WR-RD-HOLD",
        expected=baseline["actual"],
        actual=ready0["actual_at_ready"],
    )
    recover = await uca_banked_data_array_env.read(
        port=port,
        addr=addr_for(0, 0),
        way=0,
        bank_mask=0x0F,
    )
    ut_check(
        "M-WR-RD-RECOVER",
        expected=(1, tuple(new[bank] for bank in range(4))),
        actual=(recover["accept_ready"], recover["actual"][:4]),
    )
