"""Explicitly inferred MBIST single-array characterization.

The MBIST/DFT system contract remains open. These checks only characterize the
public boreChildrenBd_bore_* path with functional ports driven idle and all
sigFromSrams_bore_* DFT controls driven to zero.

Expected read latency and mask mapping are justified from the actual SRAM RTL:
SRAMTemplate uses bore_addr_rd[7:0] on the ack cycle, maps the 88-bit be mask
one-to-one onto the 88-bit SRAM word, and array_256x88 registers the read
address on that edge; SRAMTemplate then captures rdataReg one edge later.
"""

import pytest

ADDR = 0x5A
FULL_MASK = (1 << 88) - 1
DATA0 = int("AA" * 11, 16)
DATA1 = int("55" * 11, 16)
MASK_A = int("0F" * 11, 16)
MASK_B = FULL_MASK ^ MASK_A


def addr_for(bank, set_index):
    return ((set_index & 0x3F) << 6) | ((bank & 0x1F) << 1)


def assert_ack_pair(result):
    assert result["ack_capture"] == 1, result
    assert result["ack_release"] == 0, result


def merge_mask(old, new, be):
    return (old & (FULL_MASK ^ be)) | (new & be)


async def write_array(uca_banked_data_array_env, array, addr, data, be=FULL_MASK):
    write = await uca_banked_data_array_env.mbist_write(array=array, addr=addr, data=data, be=be)
    assert_ack_pair(write)
    return write


async def read_array(uca_banked_data_array_env, array, addr, expected):
    read = await uca_banked_data_array_env.mbist_read(array=array, addr=addr)
    assert_ack_pair(read)
    assert read["ack_final"] == 0, read
    assert read["outdata"] == expected, (array, addr, expected, read)
    return read


async def write_read_array(uca_banked_data_array_env, array, addr, data):
    await write_array(uca_banked_data_array_env, array, addr, data)
    return await read_array(uca_banked_data_array_env, array, addr, data)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_array01_full_mask_write_read(uca_banked_data_array_env):
    await uca_banked_data_array_env.reset()
    assert DATA0 != DATA1
    assert 0 <= ADDR < 256

    write0 = await uca_banked_data_array_env.mbist_write(array=0, addr=ADDR, data=DATA0, be=FULL_MASK)
    assert_ack_pair(write0)
    write1 = await uca_banked_data_array_env.mbist_write(array=1, addr=ADDR, data=DATA1, be=FULL_MASK)
    assert_ack_pair(write1)

    read0 = await uca_banked_data_array_env.mbist_read(array=0, addr=ADDR)
    assert_ack_pair(read0)
    assert read0["ack_final"] == 0, read0
    assert read0["outdata"] == DATA0, read0

    read1 = await uca_banked_data_array_env.mbist_read(array=1, addr=ADDR)
    assert_ack_pair(read1)
    assert read1["ack_final"] == 0, read1
    assert read1["outdata"] == DATA1, read1

    assert read0["outdata"] != read1["outdata"]
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_all_array_selectors_full_mask_write_read(uca_banked_data_array_env):
    await uca_banked_data_array_env.reset()
    assert 0 <= ADDR < 256

    for array in range(32):
        data = (DATA0 + array) & FULL_MASK
        await write_read_array(uca_banked_data_array_env, array, ADDR, data)
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_complementary_address_mask_write_read(uca_banked_data_array_env):
    await uca_banked_data_array_env.reset()
    assert MASK_A != MASK_B
    assert MASK_A | MASK_B == FULL_MASK

    for array in range(32):
        data0 = (DATA0 + array) & FULL_MASK
        data1 = data0 ^ FULL_MASK
        addr_a = 0x05A
        addr_b = 0x0A5
        addr_hi = 0x15A
        await write_array(uca_banked_data_array_env, array, addr_a, data0)
        await read_array(uca_banked_data_array_env, array, addr_a, data0)
        await write_array(uca_banked_data_array_env, array, addr_a, data1, be=0)
        await read_array(uca_banked_data_array_env, array, addr_a, data0)
        await write_array(uca_banked_data_array_env, array, addr_b, data1)
        await read_array(uca_banked_data_array_env, array, addr_a, data0)
        await read_array(uca_banked_data_array_env, array, addr_b, data1)
        await read_array(uca_banked_data_array_env, array, addr_hi, data0)

        addr_c = 0x033
        await write_array(uca_banked_data_array_env, array, addr_c, data0)
        await write_array(uca_banked_data_array_env, array, addr_c, data1, be=MASK_A)
        expected = merge_mask(data0, data1, MASK_A)
        await read_array(uca_banked_data_array_env, array, addr_c, expected)
        await write_array(uca_banked_data_array_env, array, addr_c, data0, be=MASK_B)
        expected = merge_mask(expected, data0, MASK_B)
        await read_array(uca_banked_data_array_env, array, addr_c, expected)
    await read_array(uca_banked_data_array_env, 0, 0x05A, DATA0)
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_single_bit_ecc_characterization(uca_banked_data_array_env):
    # MBIST array 0 connects functional bank 0; way0 occupies bits [21:0].
    # Start with a functional write, then inject a single data-bit error
    # into exactly one encoded word. Compare real public error indicators.
    await uca_banked_data_array_env.reset()
    set_index = 5
    addr = set_index << 6
    value = 0xA5A5
    await uca_banked_data_array_env.write(
        wmask=1, data={i: value if i == 0 else 0 for i in range(32)},
        dup_valid={i: int(i == 0) for i in range(32)},
        dup_way_en={i: 1 for i in range(32)},
        dup_addr={i: addr for i in range(32)},
    )
    control = await uca_banked_data_array_env.read(port=0, addr=addr, way=0, bank_mask=1, response_cycles=2)
    assert control["actual"][0] == value
    assert control["correctable"] == 0 and control["uncorrectable"] == 0
    clean = await uca_banked_data_array_env.mbist_read(array=0, addr=set_index)
    assert_ack_pair(clean)
    encoded = clean["outdata"]
    assert encoded & 0xFFFF == value, clean
    for bit in range(16):
        await write_array(uca_banked_data_array_env, 0, set_index, encoded ^ (1 << bit))
        observed = await uca_banked_data_array_env.read(port=0, addr=addr, way=0, bank_mask=1, response_cycles=2)
        assert observed["actual"][0] == value ^ (1 << bit), (bit, observed)
        assert observed["correctable"] == 1, (bit, observed)
        assert observed["uncorrectable"] == 0, (bit, observed)
    await write_array(uca_banked_data_array_env, 0, set_index, encoded)
    restored = await uca_banked_data_array_env.read(port=0, addr=addr, way=0, bank_mask=1, response_cycles=2)
    assert restored["actual"][0] == value
    assert restored["correctable"] == 0 and restored["uncorrectable"] == 0
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_readline_ecc_bank0_characterization(uca_banked_data_array_env):
    await uca_banked_data_array_env.reset()
    set_index = 5
    addr = set_index << 6
    value = 0xA5A5
    await uca_banked_data_array_env.write(
        wmask=1, data={i: value if i == 0 else 0 for i in range(32)},
        dup_valid={i: int(i == 0) for i in range(32)},
        dup_way_en={i: 1 for i in range(32)},
        dup_addr={i: addr for i in range(32)},
    )
    clean = await uca_banked_data_array_env.mbist_read(array=0, addr=set_index)
    assert_ack_pair(clean)
    encoded = clean["outdata"]
    assert encoded & 0xFFFF == value, clean

    await write_array(uca_banked_data_array_env, 0, set_index, encoded ^ 1)
    single = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=1, can_go=1, stall=0, can_resp=1
    )
    assert single["accept_ready"] == 1, single
    assert single["resp"][0] == value ^ 1, single
    assert single["ecc_error_mask"][0] == 1, single
    assert single["ecc_correctable"][0] == 1, single
    assert single["ecc_uncorrectable"][0] == 0, single

    await write_array(uca_banked_data_array_env, 0, set_index, encoded ^ 3)
    double = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=1, can_go=1, stall=0, can_resp=1
    )
    assert double["accept_ready"] == 1, double
    assert double["resp"][0] == value ^ 3, double
    assert double["ecc_error_mask"][0] == 0, double
    assert double["ecc_correctable"][0] == 0, double
    assert double["ecc_uncorrectable"][0] == 1, double

    await write_array(uca_banked_data_array_env, 0, set_index, encoded)
    restored = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=1, can_go=1, stall=0, can_resp=1
    )
    assert restored["accept_ready"] == 1, restored
    assert restored["resp"][0] == value, restored
    assert restored["ecc_error_mask"][0] == 0, restored
    assert restored["ecc_correctable"][0] == 0, restored
    assert restored["ecc_uncorrectable"][0] == 0, restored
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_readline_ecc_all_banks_characterization(uca_banked_data_array_env):
    await uca_banked_data_array_env.reset()
    set_index = 5
    addr = addr_for(0, set_index)
    values = {bank: 0xA500 + bank for bank in range(32)}
    await uca_banked_data_array_env.write(
        wmask=0xFFFFFFFF,
        data=values,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, set_index) for bank in range(32)},
    )
    encoded = {}
    for bank in range(32):
        clean = await uca_banked_data_array_env.mbist_read(array=bank, addr=set_index)
        assert_ack_pair(clean)
        assert clean["outdata"] & 0xFFFF == values[bank], (bank, clean)
        encoded[bank] = clean["outdata"]

    baseline = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1
    )
    assert baseline["accept_ready"] == 1, baseline
    assert baseline["resp"] == tuple(values[bank] for bank in range(32)), baseline
    assert baseline["ecc_error_mask"] == (0,) * 32, baseline
    assert baseline["ecc_correctable"] == (0,) * 32, baseline
    assert baseline["ecc_uncorrectable"] == (0,) * 32, baseline

    for bit in range(16):
        mask = 1 << bit
        for bank in range(32):
            await write_array(uca_banked_data_array_env, bank, set_index, encoded[bank] ^ mask)
        line = await uca_banked_data_array_env.readline(
            addr=addr, way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1
        )
        assert line["accept_ready"] == 1, (bit, line)
        assert line["resp"] == tuple(
            values[bank] ^ mask for bank in range(32)
        ), (bit, line)
        assert line["ecc_error_mask"] == (mask,) * 32, (bit, line)
        assert line["ecc_correctable"] == (1,) * 32, (bit, line)
        assert line["ecc_uncorrectable"] == (0,) * 32, (bit, line)

    for bank in range(32):
        await write_array(uca_banked_data_array_env, bank, set_index, encoded[bank])
    restored = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1
    )
    assert restored["accept_ready"] == 1, restored
    assert restored["resp"] == tuple(values[bank] for bank in range(32)), restored
    assert restored["ecc_error_mask"] == (0,) * 32, restored
    assert restored["ecc_correctable"] == (0,) * 32, restored
    assert restored["ecc_uncorrectable"] == (0,) * 32, restored

    for bank in range(32):
        await write_array(uca_banked_data_array_env, bank, set_index, encoded[bank] ^ 3)
    double = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1
    )
    assert double["accept_ready"] == 1, double
    assert double["resp"] == tuple(values[bank] ^ 3 for bank in range(32)), double
    assert double["ecc_error_mask"] == (0,) * 32, double
    assert double["ecc_correctable"] == (0,) * 32, double
    assert double["ecc_uncorrectable"] == (1,) * 32, double

    for bank in range(32):
        await write_array(uca_banked_data_array_env, bank, set_index, encoded[bank])
    final = await uca_banked_data_array_env.readline(
        addr=addr, way=0, rmask=0xFFFFFFFF, can_go=1, stall=0, can_resp=1
    )
    assert final["accept_ready"] == 1, final
    assert final["resp"] == tuple(values[bank] for bank in range(32)), final
    assert final["ecc_error_mask"] == (0,) * 32, final
    assert final["ecc_correctable"] == (0,) * 32, final
    assert final["ecc_uncorrectable"] == (0,) * 32, final
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_mbist_ecc_read_ports_characterization(uca_banked_data_array_env):
    await uca_banked_data_array_env.reset()
    set_index = 5
    addr = addr_for(0, set_index)
    value = 0xA5A5
    await uca_banked_data_array_env.write(
        wmask=1, data={i: value if i == 0 else 0 for i in range(32)},
        dup_valid={i: int(i == 0) for i in range(32)},
        dup_way_en={i: 1 for i in range(32)},
        dup_addr={i: addr for i in range(32)},
    )
    clean = await uca_banked_data_array_env.mbist_read(array=0, addr=set_index)
    assert_ack_pair(clean)
    encoded = clean["outdata"]
    assert encoded & 0xFFFF == value, clean

    await write_array(uca_banked_data_array_env, 0, set_index, encoded ^ 1)
    for port in range(3):
        observed = await uca_banked_data_array_env.read(
            port=port, addr=addr, way=0, bank_mask=1, response_cycles=2
        )
        assert observed["actual"][0] == value ^ 1, (port, observed)
        assert observed["correctable"] == 1, (port, observed)
        assert observed["uncorrectable"] == 0, (port, observed)

    await write_array(uca_banked_data_array_env, 0, set_index, encoded ^ 3)
    for port in range(3):
        observed = await uca_banked_data_array_env.read(
            port=port, addr=addr, way=0, bank_mask=1, response_cycles=2
        )
        assert observed["actual"][0] == value ^ 3, (port, observed)
        assert observed["correctable"] == 0, (port, observed)
        assert observed["uncorrectable"] == 1, (port, observed)

    await write_array(uca_banked_data_array_env, 0, set_index, encoded)
    restored = await uca_banked_data_array_env.read(port=0, addr=addr, way=0, bank_mask=1, response_cycles=2)
    assert restored["actual"][0] == value
    assert restored["correctable"] == 0 and restored["uncorrectable"] == 0
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_dft_ram_hold_preserves_functional_word(uca_banked_data_array_env):
    # SRAMTemplate finalRamWen = wckEn & ~io_broadcast_ram_hold.
    # Check both hold and legal non-hold controls at a known address.
    await uca_banked_data_array_env.reset()
    address = {bank: (9 << 6) | (bank << 1) for bank in range(32)}
    old = {bank: 0x1200 + bank for bank in range(32)}
    new = {bank: 0xE100 + bank for bank in range(32)}
    controls = dict(wmask=(1 << 32) - 1,
                    dup_valid={bank: 1 for bank in range(32)},
                    dup_way_en={bank: 1 for bank in range(32)},
                    dup_addr=address)
    await uca_banked_data_array_env.write(data=old, **controls)
    await uca_banked_data_array_env.dft_hold_all(1)
    await uca_banked_data_array_env.write(data=new, update_model=False, **controls)
    await uca_banked_data_array_env.dft_hold_all(0)
    for bank in range(32):
        response = await uca_banked_data_array_env.read(port=0, addr=address[bank], way=0,
                                  bank_mask=1 << bank)
        assert response["actual"][bank & 7] == old[bank], (bank, response)
    await uca_banked_data_array_env.write(data=new, **controls)
    for bank in range(32):
        response = await uca_banked_data_array_env.read(port=0, addr=address[bank], way=0,
                                  bank_mask=1 << bank)
        assert response["actual"][bank & 7] == new[bank], (bank, response)
    await uca_banked_data_array_env.finish(observe_cycles=1)


@pytest.mark.characterization
@pytest.mark.asyncio
async def test_dft_behavioral_sram_controls(uca_banked_data_array_env):
    # In the generated behavioral SRAM macro ram_bypass and ram_bp_clken
    # are declared but have no fanout; aux_clk, aux_ckbp, and mcp_hold are
    # unused in SRAMTemplate. cgen is a clock-gate test enable. Verify a
    # bounded functional transaction for each control independently.
    await uca_banked_data_array_env.reset()
    address = {bank: (11 << 6) | (bank << 1) for bank in range(32)}
    controls = dict(wmask=(1 << 32) - 1,
                    dup_valid={bank: 1 for bank in range(32)},
                    dup_way_en={bank: 1 for bank in range(32)},
                    dup_addr=address)
    fields = ("ram_bypass", "ram_bp_clken", "ram_aux_clk",
              "ram_aux_ckbp", "ram_mcp_hold", "cgen")
    for index, field in enumerate(fields):
        values = {bank: (0x9000 + index * 0x100 + bank) for bank in range(32)}
        await uca_banked_data_array_env.dft_characterization_control(field, 1)
        await uca_banked_data_array_env.write(data=values, **controls)
        for bank in range(32):
            response = await uca_banked_data_array_env.read(port=0, addr=address[bank], way=0,
                                      bank_mask=1 << bank)
            assert response["actual"][bank & 7] == values[bank], (field, bank, response)
        await uca_banked_data_array_env.dft_characterization_control(field, 0)
        for bank in range(32):
            response = await uca_banked_data_array_env.read(port=0, addr=address[bank], way=0,
                                      bank_mask=1 << bank)
            assert response["actual"][bank & 7] == values[bank], (field, bank, response)
    await uca_banked_data_array_env.finish(observe_cycles=1)
