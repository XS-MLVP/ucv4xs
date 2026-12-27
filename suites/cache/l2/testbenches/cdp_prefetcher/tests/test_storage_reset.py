"""Native storage controls and reset boundary templates.

Keep test accesses and functional traffic in distinct CycleInputs windows.
Drive public controls through env.reset and env.cycle.
Use the same env monitor for proposed read-only SRAM and pipeline bindings.
Per-replay budgets bound the experiment. Reset and DFT policy retain their
existing OPEN dispositions.
"""

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import FilterHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import (
    ENTRY_GROUPS, PHYSICAL_PAGE, accept_candidate, close_filter, filter_edge, filter_training,
    select_internal, send_entries, start_filter, train_hot_vpn,
)
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import BANK_WIDTHS, CycleInputs, Mbist, TlbResponse


@pytest.mark.scenario("SC-CDP-SRAM-SELECT-HOLD")
async def test_sram_unselected_and_held_writes_preserve_data(cdp_prefetcher_env):
    """Separate selected/hold behavior from actual functional read returns.

    Stimulus and history
    After 64 quiet edges, seed distinct nonzero bank/row words.
    Repeat an Mbist patch unchanged except selected=False or hold=True,
    with selected/non-held as the write control. After separate readback
    and isolation, remove MBIST and use Training/sending histories to
    collide a functional query with a write and to obtain an accepted read.

    Expected behavior and basis
    O-CDP-STORE/ISOLATION derive complete old/new words from
    known writes. Functional write priority and readback phase are
    CP-CDP-SRAM-ACCESS candidates. The DFT controller and macro are open.

    First valid observation and binding
    Bind actual bank address/mask/en/wmode at each
    write. For functional traffic bind the read handshake and respReg,
    then inspect the first settled rdata. An explicit MBIST read at n
    has its own independent n+1 readback.

    Completion budget
    Check each explicit word and unselected bank on n+1.
    Allow 128 edges for the functional check and take two quiet tail edges.
    Keep functional acceptance, retry and response separate from Mbist UID.
    """
    select_internal(cdp_prefetcher_env, *FilterHistory.groups)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(65)
    row = 9
    original = tuple(int("a5" * (width // 8), 16) for width in BANK_WIDTHS)
    patch = tuple(int("5a" * (width // 8), 16) for width in BANK_WIDTHS)
    for name, data, selected, hold, expected in (
        ('cdp_prefetcher_seed', original, True, False, original),
        ("unselected", patch, False, False, original),
        ("held", patch, True, True, original),
        ("selected", patch, True, False, patch),
    ):
        writes = tuple(Mbist(f"{name}-{bank}", bank, row, False, word, 15, selected, hold)
                       for bank, word in enumerate(data))
        write = await cdp_prefetcher_env.cycle(CycleInputs(mbist=writes))
        for bank, word in enumerate(data):
            observed = write.internal_before[f"bank{bank}"]
            actual_write = bool(observed["en"] and observed["write"] and observed["mask"])
            assert actual_write == (selected and not hold), (name, bank, observed)
            if actual_write:
                assert (observed["row"], observed["mask"], observed["data"]) == (row, 15, word)
        reads = tuple(Mbist(f"read-{name}-{bank}", bank, row, True) for bank in range(3))
        read = await cdp_prefetcher_env.cycle(CycleInputs(mbist=reads))
        result = await cdp_prefetcher_env.cycle()
        assert result.edge == read.edge + 1 and result.mbist_readback == expected
        print("SRAM patch/read", name, write.edge, read.edge, result.edge, result.mbist_readback)
    history = FilterHistory()
    item = filter_training("functional-after-mbist", 0xCAFE, 0xC1, evict=True)
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, filtering=item))
    report = await close_filter(cdp_prefetcher_env, history)
    completed = {entry.uid for entry, _ in report["completed"] if entry.channel.startswith("mbist")}
    assert completed == {f"read-{name}-{bank}" for name in ('cdp_prefetcher_seed', "unselected", "held", "selected")
                         for bank in range(3)}
    assert [entry[-1] for entry in history.accepted] == [item]


@pytest.mark.scenario("SC-CDP-RESET-LOCAL")
async def test_local_reset_isolates_old_traffic_and_allows_new_identity(cdp_prefetcher_env):
    """Compare an empty reset with a reset that interrupts live transactions.

    Stimulus and history
    Use env.reset() for an idle control. Then use marked Detection
    and Training history to have actual queued entries and an accepted old
    TLB UID. Apply reset with no traffic, withholding the old response and
    allowing sweep before driving a distinct new accepted translation.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/ISOLATION separate old and new UIDs.
    CP-CDP-RESET-LOCAL gives candidate local valid clearing. Payload need
    only be inspected under valid. System epoch/late response policy is open.

    First valid observation and binding
    Bind first asserted/reset release and adjacent native
    edges to old queue validity, detector/VPN activity, shared query response
    valid and public TLB and L2 valid/ready. Observe old ledger cancellation.

    Completion budget
    Track the 64-edge initialization and up to 256 edges of
    new traffic. Explicitly reconcile cleared or residual old obligations,
    then observe a new real handshake and response without cross-epoch reuse.
    """
    groups = tuple(f"detect{lane}" for lane in range(4))
    select_internal(cdp_prefetcher_env, "send", "table", *groups, *ENTRY_GROUPS)
    await train_hot_vpn(cdp_prefetcher_env)
    old, accepted = await accept_candidate(cdp_prefetcher_env, response_uid="old")
    assert accepted.tlb_fire
    assert any(entry["valid"] for entry in send_entries(accepted, after=True))
    reset = await cdp_prefetcher_env.cycle(CycleInputs(reset=True))
    assert all(not entry["valid"] for entry in send_entries(reset, after=True))
    assert all(not reset.internal_after[group]["valid"] for group in groups)
    assert not reset.internal_after["table"]["response"]
    assert dict(cdp_prefetcher_env.history()["cancelled"])[old] == reset.edge
    for _ in range(66):
        sample = await cdp_prefetcher_env.cycle()
        assert not sample.before.tlb_request and not sample.before.l2_request
    await train_hot_vpn(cdp_prefetcher_env, address=0x3100, initialize=False)
    new, accepted = await accept_candidate(cdp_prefetcher_env, address=0x3100, response_uid="new", wait=4)
    await cdp_prefetcher_env.cycle(CycleInputs(translation=TlbResponse(new.uid, PHYSICAL_PAGE, gpf=True)))
    await cdp_prefetcher_env.cycle()
    await cdp_prefetcher_env.advance(8)
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert new.epoch == old.epoch + 1 and new != old
    assert report["cancelled"] == ((old, reset.edge),)
    assert report["completed"] == ((new, accepted.edge + 2),)
    print("reset old/new epochs", report["cancelled"], report["accepted"], report["completed"])


@pytest.mark.scenario("SC-CDP-RESET-SWEEP")
async def test_reset_sweep_writes_every_metadata_row_and_preserves_count_banks(cdp_prefetcher_env):
    """Distinguish 64-row control completion, real writes and neighbors.

    Stimulus and history
    In the isolated Mbist window prewrite 64 distinct nonzero
    metadata rows and known first/last/interior count-bank sentinels.
    Reset with default sidebands, then use a separate isolated replay with
    one metadata hold edge as a diagnostic of skipped physical writes.

    Expected behavior and basis
    O-CDP-STORE/ISOLATION use the prewritten words as independent
    controls. Candidate CP-CDP-RESET-LOCAL sweeps all metadata rows with
    all ways zero and preserves count rows. Isolated hold behavior is local.

    First valid observation and binding
    Bind filterTable.metaArray._resetState/_resetSet and
    array RW0 en/wmode/addr/wmask/wdata from the first sweep edge, and bind
    actual control exit after address 63. Inspect count-bank writes separately.

    Completion budget
    Compare each of 64 real sweep writes and later all metadata
    reads and sentinel words in up to 160 edges after the sweep. The current
    API clears SRAM known-write history at reset and rejects MBIST during sweep.
    An isolated supported hold entry and a sweep-aware readback expectation
    must be added at the env boundary to test those obligations.
    """
    select_internal(cdp_prefetcher_env, *FilterHistory.groups)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(65)
    sentinels = {}
    for row in range(64):
        meta = sum(((1 << 24) + 1000 + row + way * 100) << (25 * way) for way in range(4))
        commands = [Mbist(f"pre-meta-{row}", 0, row, False, meta, 15)]
        if row in (0, 29, 63):
            for bank in (1, 2):
                data = sum((row + bank * 0x101 + way * 0x10000) << (64 * way) for way in range(4))
                commands.append(Mbist(f"pre-count-{bank}-{row}", bank, row, False, data, 15))
                sentinels[bank, row] = data
        written = await cdp_prefetcher_env.cycle(CycleInputs(mbist=tuple(commands)))
        for command in commands:
            port = written.internal_before[f"bank{command.bank}"]
            assert (port["en"], port["write"], port["row"], port["mask"], port["data"]) == (
                1, 1, row, 15, command.data,
            )
    history = FilterHistory()
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(reset=True))
    for _ in range(66):
        sample = await filter_edge(cdp_prefetcher_env, history)
        for bank in (1, 2):
            port = sample.internal_before[f"bank{bank}"]
            assert not (port["en"] and port["write"] and port["mask"])
    assert [row for _, row in history.sweep] == list(range(64))
    for row in range(64):
        item = filter_training(f"read-row-{row}", 0xCA0000 | (row << 2), 0)
        await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, filtering=item))
    await close_filter(cdp_prefetcher_env, history)
    assert not history.writes
    assert [row for _, row, _ in history.readbacks] == list(range(64))
    for edge, row, words in history.readbacks:
        assert words[0] == 0, (edge, row, words)
        for bank in (1, 2):
            if (bank, row) in sentinels:
                assert words[bank] == sentinels[bank, row], (edge, bank, row, words[bank])
    print("reset sweep rows", history.sweep, "count bank sentinels", sentinels)


@pytest.mark.scenario("SC-CDP-RESET-READ-RESUME")
async def test_last_sweep_write_precedes_first_valid_functional_read(cdp_prefetcher_env):
    """Verify actual restart at the filter consumer observation point.

    Stimulus and history
    During a separate local early-training replay, aim a marked
    filtering Training query for group 63 and then another group at the
    last metadata write. Hold S3 train write invalid. Pair a matching
    query driven only after sweep and a quiet control.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/STORE require a separate actual accept
    and response. Metadata valid should be clear even when count data
    remains. The first legal system launch and timing are still OPEN-RESET.

    First valid observation and binding
    Bind address-63 write and all functional bank ready
    signals before and after that edge. Capture the first query valid/ready
    plus filterTable response valid and actual FtTrainPipeline consumption.

    Completion budget
    Observe 64 sweep edges plus 32 recovery edges. Associate
    the first real query and its next candidate consumer edge. Check no
    earlier read acceptance, stale metadata hit or test-port substitute.
    Record an unachieved boundary offer as a gap.
    """
    history = await start_filter(cdp_prefetcher_env, sweep_edges=61)
    early = filter_training("early-row63", 0xCAFE, 0xC1)
    late = filter_training("late-row62", 0xCAFA, 0xC1)
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, filtering=early))
    for _ in range(6):
        await filter_edge(cdp_prefetcher_env, history)
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, filtering=late))
    await close_filter(cdp_prefetcher_env, history)
    assert [row for _, row in history.sweep] == list(range(64))
    last_write = history.sweep[-1][0]
    assert any(edge <= last_write and sweep and not proposal for edge, proposal, sweep, _ in history.blocks)
    assert [(edge, row, item.uid) for edge, _, row, item in history.accepted] == [
        (last_write + 1, 63, early.uid), (history.accepted[1][0], 62, late.uid),
    ]
    assert all(words[0] == 0 for _, _, words in history.readbacks)
    assert history.readbacks[0][0] == last_write + 2


@pytest.mark.scenario("SC-CDP-RESET-SWEEP")
async def test_sweep_hold_advances_control_but_preserves_one_native_row(cdp_prefetcher_env):
    """Compare one held metadata row against zeroed neighbors after real reads."""
    select_internal(cdp_prefetcher_env, *FilterHistory.groups)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(65)
    rows = (16, 17, 18)
    seeds = tuple((row + 0xABC) << 75 | (row + 0x123) for row in rows)
    for row, word in zip(rows, seeds, strict=True):
        written = await cdp_prefetcher_env.cycle(CycleInputs(mbist=(Mbist(f"hold-seed-{row}", 0, row, False, word, 15),)))
        port = written.internal_before["bank0"]
        assert (port["en"], port["write"], port["row"], port["mask"], port["data"]) == (1, 1, row, 15, word)

    history = FilterHistory()
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(reset=True))
    for row in range(64):
        held = row == 17
        sample = await filter_edge(cdp_prefetcher_env, history, CycleInputs(sweep_hold=held))
        pre, post = sample.internal_before, sample.internal_after
        assert (pre["sweep"]["active"], pre["sweep"]["row"]) == (1, row)
        assert (post["sweep"]["active"], post["sweep"]["row"]) == (row != 63, (row + 1) % 64)
        assert not any(pre["query"][key] for key in ("valid", "train_valid", "send_valid"))
        port = pre["bank0"]
        if held:
            assert not port["en"] and not port["write"]
        else:
            assert (port["en"], port["write"], port["row"], port["mask"], port["data"]) == (1, 1, row, 15, 0)
        for bank in (1, 2):
            assert not (pre[f"bank{bank}"]["en"] and pre[f"bank{bank}"]["write"])
    for _ in range(2):
        await filter_edge(cdp_prefetcher_env, history)
    for row in rows:
        item = filter_training(f"hold-read-{row}", 0xCA0000 | (row << 2), 0)
        await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, filtering=item))
    await close_filter(cdp_prefetcher_env, history)
    assert [row for _, row in history.sweep] == [row for row in range(64) if row != 17]
    assert [(row, words[0]) for _, row, words in history.readbacks] == [(16, 0), (17, seeds[1]), (18, 0)]
    assert not history.writes
