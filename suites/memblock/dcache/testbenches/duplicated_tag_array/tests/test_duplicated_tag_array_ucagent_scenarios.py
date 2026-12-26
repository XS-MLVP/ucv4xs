import pytest

from suites.memblock.dcache.testbenches.duplicated_tag_array.coverage.ucagent import sample_conflict
from suites.memblock.dcache.testbenches.duplicated_tag_array.model.ucagent import RawBankModel, TagMemoryModel, encode_codeword, encode_ecc


def _words(result):
    return list(result.words)


@pytest.mark.scenario("S-RESET")
async def test_reset_scan_and_clear(uca_duplicated_tag_array_env, ut_check):
    snapshots = await uca_duplicated_tag_array_env.reset_with_probe(probe_cycles=8, probe_port=3, probe_idx=0, sweep_cycles=256)
    probe_ready = [snapshot["io_read_3_ready"].as_int() for snapshot in snapshots[2:10]]
    final_ready = snapshots[-1]["io_read_3_ready"].as_int()
    ut_check("M-RESET-SCAN", expected=([0] * 8, 1), actual=(probe_ready, final_ready))
    results = await uca_duplicated_tag_array_env.read_sequence(0, range(256))
    actual = [_words(result) for result in results]
    ut_check("M-RESET-CLEAR", expected=[[0, 0, 0, 0] for _ in range(256)], actual=actual)


@pytest.mark.scenario("S-READ-CONSIST")
async def test_read_consistency_and_no_side_effect(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    await uca_duplicated_tag_array_env.write(0, 0xF, 0x111111111)
    model.write(0, 0xF, 0x111111111)
    await uca_duplicated_tag_array_env.write(1, 0xF, 0x222222222)
    model.write(1, 0xF, 0x222222222)

    port_results = [await uca_duplicated_tag_array_env.read(port, 0) for port in range(4)]
    expected = [list(model.read(0)) for _ in range(4)]
    actual = [_words(result) for result in port_results]
    ut_check("M-READ-PORT-EQUAL", expected=expected, actual=actual)

    same_set = await uca_duplicated_tag_array_env.read_ports([(0, 0), (1, 0), (2, 0), (3, 0)])
    expected_same_set = [list(model.read(0)) for _ in range(4)]
    actual_same_set = [_words(result) for result in same_set]
    ut_check("M-READ-SAME-CYCLE", expected=expected_same_set, actual=actual_same_set)
    same_cycle = await uca_duplicated_tag_array_env.read_ports([(0, 0), (1, 0), (2, 1), (3, 1)])
    expected_same = [list(model.read(0)), list(model.read(0)), list(model.read(1)), list(model.read(1))]
    actual_same = [_words(result) for result in same_cycle]
    ut_check("M-READ-SAME-CYCLE", expected=expected_same, actual=actual_same)

    before = list((await uca_duplicated_tag_array_env.read(0, 0)).words)
    await uca_duplicated_tag_array_env.write(2, 0xF, 0x333333333)
    model.write(2, 0xF, 0x333333333)
    after = list((await uca_duplicated_tag_array_env.read(0, 0)).words)
    ut_check("M-READ-NO-SIDE-EFFECT", expected=before, actual=after)


@pytest.mark.scenario("S-SET-INDEP")
async def test_set_independence(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    selected = [0, 1, 63, 64, 127, 128, 254, 255]
    writes = []
    for pos, idx in enumerate(selected):
        tag = 0x1000 + pos
        writes.append((idx, 0xF, tag))
        model.write(idx, 0xF, tag)
    await uca_duplicated_tag_array_env.write_sequence(writes)
    results = await uca_duplicated_tag_array_env.read_sequence(0, range(256))
    actual = [_words(result) for result in results]
    expected = [list(model.read(idx)) for idx in range(256)]
    ut_check("M-SET-ISOLATION", expected=expected, actual=actual)
    ut_check("M-SET-BOUNDARY", expected=[expected[0], expected[255]], actual=[actual[0], actual[255]])


@pytest.mark.scenario("S-WAY-MASK")
async def test_way_mask(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    await uca_duplicated_tag_array_env.write(5, 0xF, 0x555555555)
    model.write(5, 0xF, 0x555555555)
    update_expected = []
    update_actual = []
    zero_expected = None
    zero_actual = None
    for mask in range(16):
        tag = 0x600000000 + mask
        before = list(model.read(5))
        write_result = await uca_duplicated_tag_array_env.write(5, mask, tag)
        model.write(5, mask, tag)
        result = await uca_duplicated_tag_array_env.read(0, 5)
        if mask == 0:
            zero_expected = (before, 0)
            zero_actual = (_words(result), write_result.ready)
        else:
            update_expected.append(list(model.read(5)))
            update_actual.append(_words(result))
    ut_check("M-WAY-MASK-UPDATE", expected=update_expected, actual=update_actual)
    ut_check("M-WAY-MASK-ZERO", expected=zero_expected, actual=zero_actual)


@pytest.mark.scenario("S-RW-CONFLICT")
async def test_read_write_conflict(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    await uca_duplicated_tag_array_env.write(0, 0xF, 0x101010101)
    model.write(0, 0xF, 0x101010101)
    await uca_duplicated_tag_array_env.write(1, 0xF, 0x202020202)
    model.write(1, 0xF, 0x202020202)

    b2b = await uca_duplicated_tag_array_env.read_sequence(0, [0, 1, 0])
    expected_b2b = [list(model.read(0)), list(model.read(1)), list(model.read(0))]
    actual_b2b = [_words(result) for result in b2b]
    ut_check("M-READ-LATENCY-B2B", expected=expected_b2b, actual=actual_b2b)
    sample_conflict(0)
    sample_conflict(4)

    same_set = await uca_duplicated_tag_array_env.conflict(0, 0x1, 0x303030303, 3, 0)
    model.write(0, 0x1, 0x303030303)
    after_same = await uca_duplicated_tag_array_env.read(0, 0)
    block_expected = [(0, False), (0, False)]
    block_actual = [
        (same_set.snapshot["io_read_3_ready"].as_int(), same_set.read_result.accepted),
    ]
    no_half_expected = [list(model.read(0))]
    no_half_actual = [_words(after_same)]

    diff_set = await uca_duplicated_tag_array_env.conflict(2, 0x2, 0x404040404, 1, 1)
    model.write(2, 0x2, 0x404040404)
    after_diff = await uca_duplicated_tag_array_env.read(0, 2)
    block_actual.append((diff_set.snapshot["io_read_3_ready"].as_int(), diff_set.read_result.accepted))
    no_half_expected.append(list(model.read(2)))
    no_half_actual.append(_words(after_diff))
    ut_check("M-CONFLICT-BLOCK", expected=block_expected, actual=block_actual)
    ut_check("M-CONFLICT-NO-HALF", expected=no_half_expected, actual=no_half_actual)
    sample_conflict(1)
    sample_conflict(5)


@pytest.mark.scenario("S-WRITE-VISIBILITY")
async def test_write_visibility_and_consecutive(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    await uca_duplicated_tag_array_env.write(4, 0xF, 0x777777777)
    model.write(4, 0xF, 0x777777777)
    results = [await uca_duplicated_tag_array_env.read(port, 4) for port in range(4)]
    expected_visible = [list(model.read(4)) for _ in range(4)]
    actual_visible = [_words(result) for result in results]
    ut_check("M-WRITE-VISIBLE", expected=expected_visible, actual=actual_visible)

    writes = [(4, 0x1, 0xA1), (4, 0x2, 0xA2), (4, 0x4, 0xA3), (4, 0x8, 0xA4)]
    for idx, mask, tag in writes:
        model.write(idx, mask, tag)
    await uca_duplicated_tag_array_env.write_sequence(writes)
    result = await uca_duplicated_tag_array_env.read(0, 4)
    ut_check("M-WRITE-CONSECUTIVE", expected=list(model.read(4)), actual=_words(result))


@pytest.mark.scenario("S-ECC")
async def test_ecc_codeword_generation(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    await uca_duplicated_tag_array_env.write(36, 0x1, 0)
    zero_result = await uca_duplicated_tag_array_env.read(0, 36)
    ut_check("M-ECC-ZERO", expected=0, actual=zero_result.words[0])

    a = 0x123456789
    b = 0x0ABCDEF01
    c = a ^ b
    await uca_duplicated_tag_array_env.write_sequence([(37, 0x1, a), (38, 0x1, b), (39, 0x1, c)])
    linear_results = await uca_duplicated_tag_array_env.read_sequence(0, [37, 38, 39])
    actual_linear = [result.words[0] for result in linear_results]
    expected_linear = [encode_codeword(a), encode_codeword(b), encode_codeword(c)]
    ut_check("M-ECC-LINEAR", expected=expected_linear, actual=actual_linear)
    assert encode_ecc(c) == (encode_ecc(a) ^ encode_ecc(b))

    single_writes = [(bit, 0x1, 1 << bit) for bit in range(36)]
    await uca_duplicated_tag_array_env.write_sequence(single_writes)
    single_results = await uca_duplicated_tag_array_env.read_sequence(0, range(36))
    actual_single = [result.words[0] for result in single_results]
    expected_single = [encode_codeword(1 << bit) for bit in range(36)]
    ut_check("M-ECC-SINGLE-BIT", expected=expected_single, actual=actual_single)
    ecc_values = [word >> 36 for word in actual_single]
    assert all(value != 0 for value in ecc_values)
    assert len(set(ecc_values)) == 36

    tag = 0x0FEDCBA98
    await uca_duplicated_tag_array_env.write_sequence([(40 + port, 0xF, tag) for port in range(4)])
    place_results = [await uca_duplicated_tag_array_env.read(port, 40 + port) for port in range(4)]
    actual_place = [word for result in place_results for word in result.words]
    ut_check("M-ECC-PLACE-INDEP", expected=[encode_codeword(tag)] * 16, actual=actual_place)


@pytest.mark.scenario("S-MBIST")
async def test_mbist_access(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    raw = RawBankModel()
    ack_actual = []

    # 8 banks written with alternating and complement 86-bit payloads covering all data bits.
    alt = int("55" * 11, 16) & ((1 << 86) - 1)
    comp = alt ^ ((1 << 86) - 1)
    read_rows = []
    expected_rows = []
    for bank in range(8):
        array_id = 0x20 + bank
        addr = 0x88 + bank
        for payload in (alt, comp):
            result = await uca_duplicated_tag_array_env.mbist_write(array_id, addr, payload, 0x3)
            ack_actual.append(result.ack)
            raw.write(array_id, addr, payload, 0x3)
            read_result = await uca_duplicated_tag_array_env.mbist_read(array_id, addr)
            ack_actual.append(read_result.ack)
            read_rows.append(read_result.outdata)
            expected_rows.append(raw.read(array_id, addr))
    ut_check("M-MBIST-8BANK", expected=expected_rows, actual=read_rows)
    ut_check("M-MBIST-READ", expected=expected_rows, actual=read_rows)

    # Write mask behavior on bank 0x20.
    mask_expected = []
    mask_actual = []
    addr = 0x60
    for wmask, payload in [(0, 0x0), (1, 0x1ABCDEF0123456789ABCD), (2, 0x123456789ABCDEF01234), (3, 0xFEDCBA9876543210FEDC)]:
        write_result = await uca_duplicated_tag_array_env.mbist_write(0x20, addr, payload, wmask)
        ack_actual.append(write_result.ack)
        raw.write(0x20, addr, payload, wmask)
        read_result = await uca_duplicated_tag_array_env.mbist_read(0x20, addr)
        ack_actual.append(read_result.ack)
        mask_expected.append(raw.read(0x20, addr))
        mask_actual.append(read_result.outdata)
    ut_check("M-MBIST-WRITE-MASK", expected=mask_expected, actual=mask_actual)

    # Functional visibility: all 8 banks at one address, then read all 4 ports.
    func_addr = 0x50
    func_payloads = [0x101010101010101010 + bank * 0x100 for bank in range(8)]
    for bank in range(8):
        array_id = 0x20 + bank
        result = await uca_duplicated_tag_array_env.mbist_write(array_id, func_addr, func_payloads[bank], 0x3)
        ack_actual.append(result.ack)
        raw.write(array_id, func_addr, func_payloads[bank], 0x3)
    func_results = [await uca_duplicated_tag_array_env.read(port, func_addr) for port in range(4)]
    expected_func = [list(raw.functional_words(port, func_addr)) for port in range(4)]
    actual_func = [_words(result) for result in func_results]
    ut_check("M-MBIST-FUNC-VISIBLE", expected=expected_func, actual=actual_func)
    ut_check("M-MBIST-ACK", expected=[1] * len(ack_actual), actual=ack_actual)


@pytest.mark.scenario("S-MBIST-PIPE")
async def test_mbist_pipeline(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    payload = 0x123456789ABCDEF012345
    write_result = await uca_duplicated_tag_array_env.mbist_write(0x20, 0x70, payload, 0x3)
    read_result = await uca_duplicated_tag_array_env.mbist_read(0x20, 0x70)
    ack_pattern = [snapshot["boreChildrenBd_bore_ack"].as_int() for snapshot in read_result.snapshots]
    out_pattern = [snapshot["boreChildrenBd_bore_outdata"].as_int() for snapshot in read_result.snapshots]
    ut_check(
        "M-MBIST-TIMING",
        expected=([1, 0, 0, 0], [payload, payload]),
        actual=(ack_pattern, out_pattern[2:]),
    )

    addr_write = 0x11
    addr_rd = 0x22
    addr_payload = int("55" * 11, 16) & ((1 << 86) - 1)
    await uca_duplicated_tag_array_env.mbist_write(0x20, addr_write, addr_payload, 0x3, addr_rd=addr_rd)
    read_at_addr = await uca_duplicated_tag_array_env.mbist_read(0x20, addr_write, addr_rd=addr_write)
    read_at_addr_rd = await uca_duplicated_tag_array_env.mbist_read(0x20, addr_write, addr_rd=addr_rd)
    ut_check("M-MBIST-ADDR", expected=(0, addr_payload), actual=(read_at_addr.outdata, read_at_addr_rd.outdata))

    all_payload = 0xAAAAAAAAAAAAAAAAAAAAA
    await uca_duplicated_tag_array_env.mbist_write(0x20, 0x33, all_payload, 0x3, all_mode=1)
    all_reads = [await uca_duplicated_tag_array_env.mbist_read(0x20 + bank, 0x33) for bank in range(8)]
    all_expected = [all_payload] * 8
    all_actual = [result.outdata for result in all_reads]
    all_mode_read = await uca_duplicated_tag_array_env.mbist_read(0x20, 0x33, all_mode=1)
    ut_check("M-MBIST-ALL", expected=(all_expected, all_payload), actual=(all_actual, all_mode_read.outdata))


@pytest.mark.scenario("S-MBIST-CONCURRENCY")
async def test_dft_functional_mode(uca_duplicated_tag_array_env, ut_check):
    await uca_duplicated_tag_array_env.reset()
    model = TagMemoryModel()
    await uca_duplicated_tag_array_env.write(6, 0xF, 0x888888888)
    model.write(6, 0xF, 0x888888888)
    result = await uca_duplicated_tag_array_env.read(0, 6)
    ut_check("M-DFT-CONST-FUNC", expected=list(model.read(6)), actual=_words(result))
