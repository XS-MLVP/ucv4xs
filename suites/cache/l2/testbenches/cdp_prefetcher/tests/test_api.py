"""Basic native CDP transactions and separate API admission controls."""

from random import Random

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.model import OracleDomainError
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs, Identity, Mbist, PmpResponse


META = 0xA1234567890ABCDEF01234567


def assert_quiet(sample):
    before = sample.before
    assert not before.reset and not before.enable, sample
    assert before.offered == (), sample
    assert before.tlb_request is None and not before.tlb_ready, sample
    assert before.tlb_response is None and before.pmp == PmpResponse(), sample
    assert before.l2_request is None and not before.l2_ready, sample


def assert_next_edge(previous, current):
    assert current.edge == previous.edge + 1
    assert current.native_tick == previous.native_tick + 2


async def enter_sram_window(cdp_prefetcher_env):
    assert not cdp_prefetcher_env.observe_internal("sweep", "bank0", "bank1", "bank2")
    previous = await cdp_prefetcher_env.reset()
    assert_quiet(previous)
    for _ in range(64):
        current = await cdp_prefetcher_env.cycle()
        assert_next_edge(previous, current)
        assert_quiet(current)
        previous = current
    return previous


async def issue_sram(cdp_prefetcher_env, previous, *commands):
    sample = await cdp_prefetcher_env.cycle(CycleInputs(mbist=commands))
    assert_next_edge(previous, sample)
    assert sample.before.tlb_request is None and sample.before.l2_request is None
    assert sample.before.offered == tuple(
        (f"mbist{cmd.bank}", (int(cmd.read), int(not cmd.read), cmd.row, cmd.data, cmd.mask))
        for cmd in commands
    )
    return sample


@pytest.mark.api
@pytest.mark.scenario("SC-CDP-SRAM-ACCESS")
async def test_sram_full_word_first_readback(cdp_prefetcher_env, record_property):
    quiet = await enter_sram_window(cdp_prefetcher_env)
    write = Mbist("meta-write", bank=0, row=9, read=False, data=META, mask=0xF)
    read = Mbist("meta-read", bank=0, row=9, read=True)

    written = await issue_sram(cdp_prefetcher_env, quiet, write)
    read_edge = await issue_sram(cdp_prefetcher_env, written, read)
    write_id = Identity(1, "mbist0", write.uid)
    read_id = Identity(1, "mbist0", read.uid)
    pending = cdp_prefetcher_env.history()
    assert pending["offered"] == ((write_id, written.edge), (read_id, read_edge.edge))
    assert pending["outstanding"] == (read_id,)
    assert pending["responses"] == pending["completed"] == ()

    settled = await cdp_prefetcher_env.cycle()
    assert_next_edge(read_edge, settled)
    assert_quiet(settled)
    assert settled.mbist_readback[0] == META
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert report["responses"] == report["completed"] == ((read_id, settled.edge),)
    assert report["accepted"] == report["cancelled"] == report["outstanding"] == ()
    record_property("sram_first_readback", (
        f"{write.uid}@{written.edge}/{written.native_tick} "
        f"{read.uid}@{read_edge.edge}/{read_edge.native_tick} "
        f"old={read_edge.mbist_readback[0]:025x} "
        f"settled@{settled.edge}/{settled.native_tick} word={settled.mbist_readback[0]:025x}"
    ))


@pytest.mark.api
@pytest.mark.scenario("SC-CDP-SRAM-MASK")
async def test_sram_masked_full_words_and_unselected_bank(cdp_prefetcher_env, record_property):
    quiet = await enter_sram_window(cdp_prefetcher_env)
    # Fixed fragment-replacement answers from the verification specification.
    meta_before = 0x400002600000C200005010001
    data_before = 0x4000000000000004_FEDCBA9876543210_0123456789ABCDEF_8000000000000001
    untouched = 0xF000000000000004_9000000000000003_7000000000000002_1000000000000001
    original = (meta_before, data_before, untouched)
    expected = (
        0x400002010030C2000040100A1,
        0xA0000000000000D4_FEDCBA9876543210_B0000000000000B2_8000000000000001,
        untouched,
    )
    rows = (9, 63, 0)
    writes = tuple(
        Mbist(f"init-bank{bank}", bank, row, False, word, 0xF)
        for bank, (row, word) in enumerate(zip(rows, original, strict=True))
    )
    written = await issue_sram(cdp_prefetcher_env, quiet, *writes)
    baseline_reads = tuple(Mbist(f"before-bank{bank}", bank, row, True)
                           for bank, row in enumerate(rows))
    baseline_edge = await issue_sram(cdp_prefetcher_env, written, *baseline_reads)
    baseline = await cdp_prefetcher_env.cycle()
    assert_next_edge(baseline_edge, baseline)
    assert_quiet(baseline)
    assert baseline.mbist_readback == original

    patches = (
        Mbist("patch-meta", 0, rows[0], False, 0xD0006A010030FE001640100A1, 0x5),
        Mbist("patch-data", 1, rows[1], False,
              0xA0000000000000D4_50000000000000C3_B0000000000000B2_60000000000000A1, 0xA),
    )
    patched = await issue_sram(cdp_prefetcher_env, baseline, *patches)
    reads = tuple(Mbist(f"after-bank{bank}", bank, row, True)
                  for bank, row in enumerate(rows))
    read_edge = await issue_sram(cdp_prefetcher_env, patched, *reads)
    assert read_edge.mbist_readback == original

    settled = await cdp_prefetcher_env.cycle()
    assert_next_edge(read_edge, settled)
    assert_quiet(settled)
    assert settled.mbist_readback == expected
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert report["offered"] == tuple(
        (Identity(1, f"mbist{cmd.bank}", cmd.uid), edge)
        for commands, edge in ((writes, written.edge), (baseline_reads, baseline_edge.edge),
                               (patches, patched.edge), (reads, read_edge.edge))
        for cmd in commands
    )
    assert report["responses"] == report["completed"] == tuple(
        (Identity(1, f"mbist{cmd.bank}", cmd.uid), edge)
        for commands, edge in ((baseline_reads, baseline.edge), (reads, settled.edge))
        for cmd in commands
    )
    assert report["accepted"] == report["cancelled"] == report["outstanding"] == ()
    record_property("sram_mask_readback", (
        f"trigger@{read_edge.edge}/{read_edge.native_tick} "
        f"settled@{settled.edge}/{settled.native_tick} "
        f"words={settled.mbist_readback[0]:025x},"
        f"{settled.mbist_readback[1]:064x},{settled.mbist_readback[2]:064x}"
    ))


@pytest.mark.api
@pytest.mark.scenario("SC-CDP-SRAM-MASK")
async def test_sram_fragment_masks_cover_each_bank(cdp_prefetcher_env):
    quiet = await enter_sram_window(cdp_prefetcher_env)
    rows = (0, 29, 63)
    cdp_prefetcher_seed = tuple(sum((way + 1) << (way * width) for way in range(4))
                 for width in (25, 64, 64))
    neighbors = tuple((row + 1) % 64 for row in rows)
    initial = tuple(Mbist(f"seed-{bank}", bank, row, False, cdp_prefetcher_seed[bank], 15)
                    for bank, row in enumerate(rows))
    controls = tuple(Mbist(f"sentinel-{bank}", bank, neighbor, False, 0xFACE + bank, 15)
                     for bank, neighbor in enumerate(neighbors))
    written = await issue_sram(cdp_prefetcher_env, quiet, *initial)
    previous = await issue_sram(cdp_prefetcher_env, written, *controls)
    for name, mask, expected_slices in (("single", 0b0100, (1, 2, 0x12, 4)),
                                         ("alternate", 0b1010, (1, 0x11, 0x12, 0x13))):
        patches = tuple(Mbist(f"{name}-{bank}", bank, row, False,
                              sum((0x10 + way) << (way * width) for way in range(4)), mask,
                              addr=neighbors[bank])
                        for bank, (row, width) in enumerate(zip(rows, (25, 64, 64), strict=True)))
        written = await issue_sram(cdp_prefetcher_env, previous, *patches)
        for bank, command in enumerate(patches):
            actual = written.internal_before[f"bank{bank}"]
            assert (actual["en"], actual["write"], actual["row"], actual["mask"], actual["data"]) == (
                1, 1, command.row, mask, command.data,
            )
        reads = tuple(Mbist(f"{name}-read-{bank}", bank, row, True) for bank, row in enumerate(rows))
        trigger = await issue_sram(cdp_prefetcher_env, written, *reads)
        previous = await cdp_prefetcher_env.cycle()
        assert_next_edge(trigger, previous)
        expected = tuple(sum(value << (way * width) for way, value in enumerate(expected_slices))
                         for width in (25, 64, 64))
        assert previous.mbist_readback == expected, (name, previous)
    reads = tuple(Mbist(f"sentinel-read-{bank}", bank, row, True) for bank, row in enumerate(neighbors))
    trigger = await issue_sram(cdp_prefetcher_env, previous, *reads)
    settled = await cdp_prefetcher_env.cycle()
    assert_next_edge(trigger, settled)
    assert settled.mbist_readback == (0xFACE, 0xFACF, 0xFAD0)
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert len(report["completed"]) == 9 and not report["outstanding"]


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("override", "error", "message"),
    [
        pytest.param({"mask": None}, ValueError, "explicit data and mask", id="missing-mask"),
        pytest.param({"unknown": True}, TypeError, "unexpected keyword.*unknown", id="unknown-field"),
        pytest.param({"row": 64}, ValueError, "6-bit", id="row-64"),
    ],
)
def test_sram_write_constructor_boundary(override, error, message):
    valid = dict(uid="write", bank=0, row=9, read=False, data=META, mask=0xF)
    assert Mbist(**valid).mask == 0xF
    with pytest.raises(error, match=message):
        Mbist(**(valid | override))


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("rejected", "error", "message"),
    [
        pytest.param(Mbist("unknown-row", 0, 10, True), OracleDomainError,
                     r"unknown-row.*unwritten", id="unknown-row"),
        pytest.param(Mbist("first-read", 0, 9, True), ValueError,
                     r"duplicate transaction identity .*first-read", id="duplicate-uid"),
    ],
)
async def test_sram_read_rejection_leaves_next_edge_available(cdp_prefetcher_env, rejected, error, message):
    quiet = await enter_sram_window(cdp_prefetcher_env)
    written = await issue_sram(cdp_prefetcher_env, quiet, Mbist("write", 0, 9, False, META, 0xF))
    first = await issue_sram(cdp_prefetcher_env, written, Mbist("first-read", 0, 9, True))
    history = cdp_prefetcher_env.history()
    assert history["outstanding"] == (Identity(1, "mbist0", "first-read"),)
    with pytest.raises(error, match=message):
        await cdp_prefetcher_env.cycle(CycleInputs(mbist=(rejected,)))
    assert cdp_prefetcher_env.history() == history

    corrected = await issue_sram(cdp_prefetcher_env, first, Mbist("corrected-read", 0, 9, True))
    settled = await cdp_prefetcher_env.cycle()
    assert_next_edge(corrected, settled)
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert report["responses"] == report["completed"] == (
        (Identity(1, "mbist0", "first-read"), corrected.edge),
        (Identity(1, "mbist0", "corrected-read"), settled.edge),
    )
    assert report["outstanding"] == ()


@pytest.mark.random
@pytest.mark.scenario("SC-CDP-SRAM-ACCESS", "SC-CDP-SRAM-MASK", "SC-CDP-SRAM-SELECT-HOLD")
async def test_seeded_sram_mask_histories_across_banks_and_rows(cdp_prefetcher_env, cdp_prefetcher_seed, record_property):
    """Use full independent slice values, known sentinels and mixed parallel writes."""
    rng = Random(cdp_prefetcher_seed)
    widths = (25, 64, 64)
    rows = tuple((0, *rng.sample(range(1, 63), 2), 63) for _ in widths)
    # Each row starts with four independently generated fragments.
    words = {
        (bank, row): tuple(rng.getrandbits(width) for _ in range(4))
        for bank, (width, bank_rows) in enumerate(zip(widths, rows, strict=True))
        for row in bank_rows
    }
    writes = {}
    reads = {}
    previous = await enter_sram_window(cdp_prefetcher_env)

    def word(bank, slices):
        return sum(value << (way * widths[bank]) for way, value in enumerate(slices))

    async def write(*commands):
        nonlocal previous
        previous = await issue_sram(cdp_prefetcher_env, previous, *commands)
        by_bank = {cmd.bank: cmd for cmd in commands}
        for bank in range(len(widths)):
            actual = previous.internal_before[f"bank{bank}"]
            command = by_bank.get(bank)
            enabled = bool(command and command.selected and not command.hold and command.mask)
            assert bool(actual["en"] and actual["write"] and actual["mask"]) == enabled
            if enabled:
                assert (actual["row"], actual["mask"], actual["data"]) == (
                    command.row, command.mask, command.data,
                )
        writes.update((Identity(1, f"mbist{cmd.bank}", cmd.uid), previous.edge) for cmd in commands)

    async def read(label, bank_rows):
        nonlocal previous
        commands = tuple(Mbist(f"{label}-read-{bank}", bank, row, True)
                         for bank, row in enumerate(bank_rows))
        trigger = await issue_sram(cdp_prefetcher_env, previous, *commands)
        for cmd in commands:
            port = trigger.internal_before[f"bank{cmd.bank}"]
            assert (port["en"], port["write"], port["row"]) == (1, 0, cmd.row)
        previous = await cdp_prefetcher_env.cycle()
        assert_next_edge(trigger, previous)
        assert previous.mbist_readback == tuple(word(cmd.bank, words[cmd.bank, cmd.row])
                                               for cmd in commands), (label, bank_rows)
        reads.update((Identity(1, f"mbist{cmd.bank}", cmd.uid), (trigger.edge, previous.edge))
                     for cmd in commands)

    for i, bank_rows in enumerate(zip(*rows, strict=True)):
        await write(*(Mbist(f"seed-{i}-{bank}", bank, row, False, word(bank, words[bank, row]), 15)
                      for bank, row in enumerate(bank_rows)))
    await read("initial-boundaries", (0, 63, 0))
    await read("initial-interior", tuple(bank_rows[1] for bank_rows in rows))

    schedule = [
        ((0, 0, 0b0001, True, False), (1, 3, 0b1010, True, False), (2, 0, 0b1111, False, False)),
        ((0, 3, 0b1111, True, True), (1, 3, 0b0101, True, False)),
        ((0, 0, 0b1001, True, False), (2, 0, 0b1010, True, False)),
    ]
    for _ in range(8):
        selected_banks = sorted(rng.sample(range(len(widths)), rng.randint(1, len(widths))))
        schedule.append(tuple((bank, rng.randrange(4), rng.randint(1, 14), True, False)
                              for bank in selected_banks))
    record_property("cdp_random_stimulus_seed", cdp_prefetcher_seed)
    record_property("cdp_sram_rows", repr(rows))
    print("SRAM seed, bank rows and patch plan", cdp_prefetcher_seed, rows, schedule)

    for step, patch in enumerate(schedule):
        commands = []
        probe_rows = [rng.choice(bank_rows) for bank_rows in rows]
        alternate_rows = probe_rows.copy()
        for bank, row_index, mask, selected, hold in patch:
            row = rows[bank][row_index]
            other = rows[bank][(row_index + 1) % len(rows[bank])]
            old = words[bank, row]
            # XOR with a nonzero independently drawn value so every fragment changes.
            replacement = tuple(value ^ rng.randrange(1, 1 << widths[bank]) for value in old)
            commands.append(Mbist(f"patch-{step}-{bank}", bank, row, False, word(bank, replacement),
                                  mask, selected, hold, addr=other))
            if selected and not hold:
                words[bank, row] = tuple(replacement[way] if mask & 1 << way else value
                                        for way, value in enumerate(old))
            probe_rows[bank] = row
            alternate_rows[bank] = other
        await write(*commands)
        await read(f"patch-{step}", tuple(probe_rows))
        await read(f"alternate-{step}", tuple(alternate_rows))

    # Re-read every bank/row including alternate address pins and omitted banks.
    read_order = tuple(rng.sample(bank_rows, len(bank_rows)) for bank_rows in rows)
    for i, bank_rows in enumerate(zip(*read_order, strict=True)):
        await read(f"final-{i}", bank_rows)
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert dict(report["offered"]) == writes | {uid: edge for uid, (edge, _) in reads.items()}
    expected = {uid: settled for uid, (_, settled) in reads.items()}
    assert dict(report["responses"]) == dict(report["completed"]) == expected
    assert report["accepted"] == report["cancelled"] == report["outstanding"] == ()
    print("SRAM write proposals and compared read UIDs", len(writes), len(expected), "last edge", previous.edge)
