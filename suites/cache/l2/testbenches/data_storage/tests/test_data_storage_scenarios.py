"""Native DataStorage scenario checks through semantic transactions."""

from dataclasses import replace
from itertools import product

import pytest

from .mbist_history import MbistHistory, command, mark_word
from suites.cache.l2.testbenches.data_storage.model import SLICE_MASK
from .scenario_history import _DFT_BASIS, ScenarioHistory, local_address, row, segment_of, update
from .test_data_storage_api import _read, _write
from suites.cache.l2.testbenches.data_storage.transactions import SliceControls


@pytest.mark.scenario("S-INGRESS-QUAL")
async def test_qualified_ingress_and_idle_payload_have_exact_targets(data_storage_env, data_storage_reference_model):
    """In isolated legal mode, prewrite distinct guard rows in both banks.
    Offer explicit 00 and 11 MainRequests with read/write directions, nonzero
    addresses and distinctive data. Check unique ingress at N for 11 only;
    use planned bank and four slice targets, then read N+1 and read back
    writes/guards against the input ledger. Observe 00 through N+1 for no new
    tags, target or write. Settle all accepted UIDs and reject idle UIDs.
    Add target-edge observation via monitor/signed wave; two-state X/Z is OPEN.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for bank in range(2):
        a, guard = row(f"q{bank}-a", 2, 26 + bank, 10 + bank), row(f"q{bank}-g", 2, 28 + bank, 12 + bank)
        await h.initialize(a, guard)
        for write in (False, True):
            idle = replace(a, uid=f"q{bank}-idle-{write}", write=write,
                           enable=False, valid=False, payload=a.payload ^ SLICE_MASK)
            await h.step(idle)
            await h.step()
        await h.verify_rows(f"q{bank}-unchanged", a, guard)
        b = update(a, f"q{bank}-write", 14 + bank)
        await h.initialize(b)
        await h.verify_rows(f"q{bank}-new", b, guard)
    await h.finish()


@pytest.mark.scenario("S-INGRESS-MIXED")
async def test_mixed_qualification_never_creates_new_access(data_storage_env, data_storage_reference_model):
    """From separately prewritten A/guard rows and quiet mode, present 01 and 10
    for both read/write and both banks using request(diagnostic=True).
    Compare corresponding isolated 11 controls against the input ledger.
    At N check rejected ingress and no new hold/tag or target, at N+1 no
    corresponding read response. Read back old data and guards; account for
    every offered UID without pretending mixed inputs are producer legal.
    Obtain per-slice edge evidence through the monitor or signed wave.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for bank in range(2):
        a = row(f"mixed{bank}-a", 3, 71 + bank, 21 + bank)
        guard = row(f"mixed{bank}-g", 3, 73 + bank, 23 + bank)
        await h.initialize(a, guard)
        for enable, valid in ((False, True), (True, False)):
            for write in (False, True):
                uid = f"mixed{bank}-{int(enable)}{int(valid)}-{write}"
                offered = replace(a, uid=uid, enable=enable, valid=valid, write=write,
                                  payload=a.payload ^ SLICE_MASK)
                with pytest.raises(ValueError, match="mixed ordinary qualification"):
                    await data_storage_env.request(offered)
                await h.step(offered, diagnostic=True)
                await h.step()
                await h.verify_rows(f"{uid}-guard", a, guard)
        b = update(a, f"mixed{bank}-legal", 28 + bank)
        await h.initialize(b)
        await h.verify_rows(f"mixed{bank}-qualified", b, guard)
    await h.finish()


@pytest.mark.scenario("S-INGRESS-ADDR")
async def test_bank_way_and_local_address_endpoints(data_storage_env, data_storage_reference_model):
    """Use legal isolated or alternating requests for way 0/7 with set
    0/1/1022/1023, plus adjacent way/local addresses and asymmetric midpoints.
    Prewrite distinct four-slice guard and target rows, overwrite one at a
    time. From input coordinates compute bank=set%2 and word=512*way+set//2
    as candidate mapping; compare four actual target addresses/modes at N,
    then N+1 payload/error and all guard readbacks with independent inputs.
    Settle each write and read UID, reject aliased or extra slice writes.
    Extend target observation where public readbacks cannot resolve mapping.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    points = [(way, set_index) for way in (0, 7) for set_index in (0, 1, 1022, 1023)]
    points += [(1, 0), (1, 1), (6, 1022), (6, 1023), (0, 2), (0, 3),
               (7, 1020), (7, 1021), (3, 470), (5, 791)]
    rows = [row(f"addr-{i}", way, set_index, 32 + i)
            for i, (way, set_index) in enumerate(points)]
    await h.initialize(*rows)
    await h.verify_rows("addr-first", *rows)
    for i, a in enumerate(rows):
        b = update(a, f"addr-update-{i}", 90 + i)
        await h.initialize(b)
        rows[i] = b
        await h.verify_rows(f"addr-guard-{i}", *rows)
    await h.finish()


@pytest.mark.scenario("S-HOLD-EXPIRY")
async def test_single_request_hold_expires_without_replay(data_storage_env, data_storage_reference_model):
    """Prewrite A and guards in both banks. Issue isolated legal R and W, then
    explicit idle with changed fields at N+1. Candidate one-cycle hold must
    present the original A identity/direction/data until expiry. Record hold
    qualification and presented fields after N, before/after N+1 plus both
    banks' target events. Compare expected read window/guard readbacks with
    input history; forbid replayed target or response after expiry and close
    read/write UIDs. Internal hold/target monitoring still needs binding.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for bank in range(2):
        a = row(f"hold{bank}-a", 4, 301 + bank, 121 + bank)
        guard = row(f"hold{bank}-g", 2, 547 + bank, 123 + bank)
        b = update(a, f"hold{bank}-b", 125 + bank)
        idle = replace(guard, enable=False, valid=False, payload=guard.payload ^ SLICE_MASK)
        await h.initialize(a, guard)
        await h.step(_read(f"hold{bank}-read", a))
        await h.step(replace(idle, uid=f"hold{bank}-read-expire", write=True))
        await h.step()
        await h.step(b)
        await h.step(replace(idle, uid=f"hold{bank}-write-expire", write=False))
        await h.step()
        await h.verify_rows(f"hold{bank}-result", b, guard)
    await h.finish()


@pytest.mark.scenario("S-HOLD-ALTERNATE")
async def test_alternating_banks_all_read_write_direction_pairs(data_storage_env, data_storage_reference_model):
    """Extend the existing R/R and initial W/W API history to both directions
    bank0->bank1 and bank1->bank0 across R/R, R/W, W/R, W/W. Prewrite
    different four-slice rows and guards. The independent A/B history
    expects concurrent old/new presentations before N+1, only B new target
    at N+1, and any A/B reads in N+1/N+2 respectively. Check actual per-bank
    address/mode/enable and edge; compare read and subsequent write readback.
    Drain every UID and reject stale duplicate targets/guard changes.
    Add hold/target observation independent of the public response.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    # Positions include the actual opposing-bank sequence and its reverse.
    for first_bank, first_write, second_write in product(range(2), (False, True), (False, True)):
        prefix = f"alt-{first_bank}-{int(first_write)}{int(second_write)}"
        first_set = 888 if first_bank == 0 else 867
        second_set = 867 if first_bank == 0 else 888
        a, b = row(f"{prefix}-a", 3, first_set, 131), row(f"{prefix}-b", 6, second_set, 132)
        guard_a = row(f"{prefix}-ga", 3, first_set - 2, 133)
        guard_b = row(f"{prefix}-gb", 6, second_set + 2, 134)
        await h.initialize(a, b, guard_a, guard_b)
        first = update(a, f"{prefix}-first", 135) if first_write else _read(f"{prefix}-first", a)
        second = update(b, f"{prefix}-second", 136) if second_write else _read(f"{prefix}-second", b)
        await h.step(first)
        response = await h.step(second)
        assert (response.uid if response else None) == (None if first_write else first.uid)
        response = await h.step()
        assert (response.uid if response else None) == (None if second_write else second.uid)
        await h.step()
        await h.verify_rows(f"{prefix}-result", first if first_write else a,
                            second if second_write else b, guard_a, guard_b)
    await h.finish()


@pytest.mark.scenario("S-HOLD-SAME-BANK")
async def test_adjacent_same_bank_current_request_priority_diagnostic(data_storage_env, data_storage_reference_model):
    """For each bank create distinct A/B and guard rows. First isolate requests
    with a bubble; then use explicit diagnostic=True for all adjacent R/W
    pairs at different local addresses. Candidate presentation priority at
    N+1 selects B, and any target there must carry B address and mode.
    Track actual per-slice edges at N and N+1; compare input ledger readbacks
    of A/B/guards and conditional hazard windows, with no A replay.
    Account for both offered UIDs and any denied/affected target separately.
    Preserve historical 20261222T022528Z-a8b409ae FAIL; if first target is
    missing, retain that difference. This is a leaf diagnostic, not a legal
    MainPipe history. Add internal edge/presentation observations.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for bank, first_write, second_write in product(range(2), (False, True), (False, True)):
        prefix = f"same-{bank}-{int(first_write)}{int(second_write)}"
        a, b = row(f"{prefix}-a", 1, 870 + bank, 141), row(f"{prefix}-b", 6, 874 + bank, 142)
        guard = row(f"{prefix}-g", 3, 876 + bank, 143)
        await h.initialize(a, b, guard)
        await h.verify_rows(f"{prefix}-isolated", a, b, guard)
        first = update(a, f"{prefix}-first", 144) if first_write else _read(f"{prefix}-first", a)
        second = update(b, f"{prefix}-second", 145) if second_write else _read(f"{prefix}-second", b)
        await h.step(first, diagnostic=True)
        with pytest.raises(ValueError, match="adjacent same-bank"):
            await data_storage_env.request(second)
        replacement = second.payload if second_write else b.payload
        await h.step(second, diagnostic=True, diagnostic_response=None if first_write else replacement,
                     read_checkpoint="C-READ-HAZARD")
        await h.step(diagnostic_response=None if second_write else b.payload,
                     read_checkpoint="C-READ-HAZARD")
        await h.step()
        await h.verify_rows(f"{prefix}-result", first if first_write else a,
                            second if second_write else b, guard)
    await h.finish()


@pytest.mark.scenario("S-STORAGE-COMMIT")
async def test_four_slice_commit_and_neighbor_guard_readback(data_storage_env, data_storage_reference_model):
    """In legal ordinary mode, prewrite distinguishable rows in both banks at
    equal local address and neighboring words. Overwrite each bank in turn
    with four independent 128-bit segments. Determine desired coordinates
    and segment values from inputs; on actual enabled write edges check
    all four target identities, address and full 137-bit actual word.
    Read back whole rows/guards at N+1 with raw input payload and clean
    candidate error; account for write UID's four targets and read UIDs,
    with no extra writes. Exact codeword comparison needs product mapping,
    while target edges and payload isolation remain actionable.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    targets = [row(f"commit-{bank}", 6, 154 + bank, 151 + bank) for bank in range(2)]
    guards = [row(f"commit-guard-{bank}", 6, 152 + bank, 153 + bank) for bank in range(2)]
    await h.initialize(*targets, *guards)
    for bank, a in enumerate(targets):
        targets[bank] = update(a, f"commit-rewrite-{bank}", 155 + bank)
        await h.initialize(targets[bank])
        await h.verify_rows(f"commit-rb-{bank}", *targets, *guards)
    await h.finish()


@pytest.mark.scenario("S-STORAGE-HOLD")
async def test_single_slice_write_inhibit_release_and_explicit_reissue(data_storage_env, data_storage_reference_model):
    """Rotate all eight slices from known old A, guard word and last address.
    Stage SliceControls hold at low phase and issue distinct B as a leaf
    diagnostic. Planned mixed row uses A for the held slice and B for three
    peers. Check effective edge/en/mode/address and held address before/after;
    release, idle, read mixed row and guards, then explicitly reissue B
    with new UID and read full B. Close per-slice suppressed/commit and read
    obligations, reject spontaneous fill or neighboring changes. Need target
    edge and address-latch sample independent of agent's ingress result.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for index in range(8):
        bank = index // 4
        a = row(f"inhibit{index}-old", 4, 630 + bank, 161 + index)
        guard = row(f"inhibit{index}-guard", 5, 636 + bank, 171 + index)
        b = update(a, f"inhibit{index}-new", 181 + index)
        await h.initialize(a, guard)
        h.stage(SliceControls(index, hold=True))
        await h.step(b, diagnostic=True)
        assert data_storage_env.observed_controls(index).hold
        h.stage(SliceControls(index))
        await h.step()
        mask = SLICE_MASK << (128 * segment_of(index))
        mixed = replace(a, payload=(a.payload & mask) | (b.payload & ~mask))
        await h.verify_rows(f"inhibit{index}-partial", mixed, guard)
        retry = replace(b, uid=f"inhibit{index}-retry")
        await h.initialize(retry)
        await h.verify_rows(f"inhibit{index}-full", retry, guard)
    await h.finish()


@pytest.mark.scenario("S-READ-WINDOW")
async def test_read_tags_target_edges_and_first_response_window(data_storage_env, data_storage_reference_model):
    """Extend existing isolated/alternating N+1 API comparisons with both
    banks' distinct prewrites and multiple read UIDs. Check planned four
    read targets at N, s4 after N and s5 after N+1 against issue history.
    Compare same-snapshot payload and error at each first window, including
    adjacent opposite-bank read and trailing idle. Account once per UID;
    check no new target or extra tag/window and guards unchanged.
    Internal tag/target binding remains needed; no parent s5 consume claim.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    a, b = row("window-a", 2, 340, 220), row("window-b", 2, 341, 221)
    guards = [row(f"window-guard-{bank}", 3, 340 + bank, 222 + bank) for bank in range(2)]
    await h.initialize(a, b, *guards)
    await h.verify_rows("window-isolated", a, b)
    for first, second in ((a, b), (b, a)):
        r1, r2 = _read(f"window-{first.uid}-first", first), _read(f"window-{first.uid}-second", second)
        await h.step(r1)
        assert (await h.step(r2)).uid == r1.uid
        assert h.env.outstanding == {r2.uid}
        assert (await h.step()).uid == r2.uid
        await h.step()
        assert not h.env.outstanding
    await h.verify_rows("window-guards", *guards)
    await h.finish()


@pytest.mark.scenario("S-READ-EMPTY")
async def test_read_zero_identity_write_and_idle_selection_windows(data_storage_env, data_storage_reference_model):
    """Extend existing zero/nonzero read history with an immediate legal
    subsequent write to the other bank and explicit 00 idle carrying fields.
    Use known zero and distinct nonzero rows, input UID schedule determines
    which 0/0 window is a real read. Check actual s5 selection and same
    window data/error after each main edge; check write readback and guards.
    Close each read once, never infer validity from value; idle/write
    creates no new read UID or extra write. Add selection/target sampling.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for bank in range(2):
        zero = _write(f"zero{bank}", 7, 1022 + bank, 0)
        a = row(f"empty{bank}", 6, 620 + (1 - bank), 251 + bank)
        guard = row(f"empty-guard{bank}", 7, 1020 + bank, 253 + bank)
        await h.initialize(zero, a, guard)
        reread = _read(f"selected-zero-{bank}", zero)
        b = update(a, f"while-reading-zero-{bank}", 255 + bank)
        await h.step(reread)
        response = await h.step(b, read_checkpoint="C-READ-EMPTY")
        assert (response.uid, response.payload, response.error) == (reread.uid, 0, False)
        assert await h.step(replace(guard, uid=f"explicit-idle-{bank}", enable=False, valid=False)) is None
        await h.step()
        await h.verify_rows(f"empty-result-{bank}", b, guard, zero)
    await h.finish()


@pytest.mark.scenario("S-READ-HAZARD")
async def test_blocked_slice_and_same_bank_interposition_read_diagnostic(data_storage_env, data_storage_reference_model):
    """Prewrite distinct four-slice A/B and neighboring guards; record known
    last-read addresses. Compare isolated B and alternating banks with
    one mcp_hold slice during B, and same bank A-read then B-read/B-write
    using diagnostic mode; rotate the affected slice. Verify actual
    N/N+1 target events and candidate N+1 bank tag. Expected segments come
    from input ledger at separately verified addresses (A for blocked
    slice, B where new access happened); compare raw payload and error
    within applicable clean domain. Close successful and affected read
    obligations distinctly, read back guards for no unexpected write.
    Need per-slice target history; do not assume atomic/corrected row.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for index in range(8):
        bank = index // 4
        a, b = row(f"hazard{index}-a", 1, 666 + bank, 271 + index), row(f"hazard{index}-b", 3, 668 + bank, 281 + index)
        guard = row(f"hazard{index}-g", 3, 670 + bank, 291 + index)
        await h.initialize(a, b, guard)
        await h.verify_rows(f"hazard{index}-baseline", b, a)
        h.stage(SliceControls(index, memory_clock_hold=True))
        await h.step(_read(f"hazard{index}-blocked", b), diagnostic=True)
        h.stage(SliceControls(index))
        mask = SLICE_MASK << (128 * segment_of(index))
        await h.step(diagnostic_response=(a.payload & mask) | (b.payload & ~mask),
                     read_checkpoint="C-READ-HAZARD")
        await h.step()
        for write in (False, True):
            uid = f"hazard{index}-overtake-{write}"
            second = update(b, uid, 301 + index) if write else _read(uid, b)
            await h.step(_read(f"{uid}-first-read", a), diagnostic=True)
            await h.step(second, diagnostic=True, diagnostic_response=second.payload if write else b.payload,
                         read_checkpoint="C-READ-HAZARD")
            await h.step(diagnostic_response=None if write else b.payload, read_checkpoint="C-READ-HAZARD")
            await h.step()
        await h.verify_rows(f"hazard{index}-result", a, second, guard)
    await h.finish()


@pytest.mark.scenario("S-ECC-CLEAN")
async def test_clean_rows_both_banks_all_slice_write_and_read_observations(data_storage_env, data_storage_reference_model):
    """Extend clean public read checks to zero and asymmetric nonzero rows
    in both banks, each with four known independent segments. Use legal
    ordinary issuance and actual slice write/target observations. For each
    N+1 read compare input payload and clean candidate error together, plus
    empty next window and opposite-bank guards. Account for four write
    targets and each read UID. Record 137-bit actual words for later
    independently bound codeword comparison; S-ECC-MATH alone cannot
    establish product bit mapping or authorize raw fault injection.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    zeros = [_write(f"clean-zero-{bank}", 0, bank, 0) for bank in range(2)]
    nonzero = [row(f"clean-nz-{bank}", 7, 1022 + bank, 315 + bank) for bank in range(2)]
    for written in (*zeros, *nonzero):
        await h.step(written)
        bank = written.set_index % 2
        raw = h.last.rising.fabric.slices[bank * 4:bank * 4 + 4]
        h.events.append(f"{written.uid} t{h.last.rising.tick} physical raw words "
                        f"{[f'{target.latched_word:035x}' for target in raw]}")
        await h.step()
    for bank in range(2):
        await h.verify_rows(f"clean{bank}", zeros[bank], nonzero[bank],
                            nonzero[1 - bank], checkpoint="C-ECC-CLEAN")
        await h.step()
    await h.finish()


@pytest.mark.scenario("S-MBIST-ACK")
async def test_mbist_ack_direction_stretch_refresh_and_miss_controls(data_storage_env, data_storage_reference_model):
    """In isolated leaf test mode, prewrite known per-slice words using verified
    target events. Compare isolated read/write direction, same-direction
    refresh, held req without refresh, misses 0x1A/0x23, and req=0 broadcast
    control. Expected ACK follows command req sampled at M, candidate
    direction valid M/M+1 then expires M+2 unless refreshed.
    Sample ACK and actual dispatch/target events each edge through at least
    two edges after final sampling. Track command UID and target pulses,
    check no target on clean miss/no takeover, guards unchanged; do not
    settle new data by ACK. Extend monitor for dispatch/edge observations;
    controller protocol remains OPEN.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    for code in (0x1A, 0x23):
        miss = command(f"ack-miss-{code}", 0, 125, array=code, read=True)
        await h.single(miss, ())
    index = 3
    for address in (125, 126):
        write = command(f"ack-setup-{address}", index, address, write=True, data=mark_word(index, address))
        await h.single(write, (index,))
    for is_write in (False, True):
        first = command(f"ack-first-{is_write}", index, 125, read=not is_write,
                        write=is_write, data=mark_word(index, 127))
        again = command(f"ack-refresh-{is_write}", index, 126, read=not is_write,
                        write=is_write, data=mark_word(index, 128))
        operation = "write" if is_write else "read"
        starts = () if is_write else (index,)
        await h.level(first)
        await h.level(again, target_level=first, targets=h.target_plan(first, (index,), operation),
                      read_starts=starts)
        await h.level(replace(again, uid=f"ack-stretch-{is_write}", read=False, write=False))
        await h.level(target_level=again, targets=h.target_plan(again, (index,), operation),
                      read_starts=starts)
        await h.level()
        await h.level()
        await h.withdraw(f"ack-withdraw-{is_write}")
    for address in (125, 126):
        await h.single(command(f"ack-readback-{address}", index, address, read=True), (index,))

    # Leaf-only contrast for DS-STATIC-MBIST-STRETCH. No ordinary request
    # or DFT override is present. The carried-write hypothesis predicts a
    # second commit only when B replaces A before the tail target edge.
    a, b = 4, 5
    address, neighbor = 242, 243
    initial = {(slot, row): mark_word(slot, row) for slot in (a, b) for row in (address, neighbor)}
    new_word = mark_word(a, 260)
    for label, switch_edge in (("switch-early", 1), ("stay", None), ("switch-expired", 3)):
        uid = f"stretch-{label}"
        early = switch_edge == 1
        for (slot, row), word in initial.items():
            await h.single(command(f"{uid}-seed-{slot}-{row}", slot, row, write=True, data=word), (slot,))
        write = command(f"{uid}-offer", a, address, write=True, data=new_word)
        offer = await h.level(write)
        hold = replace(write, uid=f"{uid}-no-new-direction", write=False)
        if early:
            hold = replace(hold, array=0x1B + b)
        first = await h.level(hold, target_level=write, targets=h.target_plan(write, (a,), "write"))
        h.check_mode(first, f"{uid}-first", writes=(a,), write_starts=(a,))

        tail = await h.level(target_level=write, targets=h.target_plan(write, (b,), "write") if early else {})
        qualified = b if early else a
        h.check_mode(tail, f"{uid}-tail", writes=(qualified,), write_starts=(b,) if early else ())
        for slot in (a, b):
            leaf = tail.before.fabric.slices[slot]
            h.compare(tail.before, (slot == qualified,) * 2, (leaf.enabled, leaf.write),
                      f"{uid}-tail-rw0/s{slot}", "C-MBIST-MODE", "planned tail-write contrast")
        expired = replace(hold, uid=f"{uid}-after-expiry", array=0x1B + b) if switch_edge == 3 else None
        quiet = await h.level(expired)
        h.check_mode(quiet, f"{uid}-quiet")
        await h.withdraw(f"{uid}-withdraw")

        expected = dict(initial)
        expected[a, address] = new_word
        if early:
            expected[b, address] = new_word
        readbacks = {}
        for (slot, row), word in expected.items():
            read_uid = f"{uid}-readback-{slot}-{row}"
            await h.single(command(read_uid, slot, row, read=True), (slot,))
            sample = h.last.rising
            data_storage_env.check_outputs(sample, basis="independent raw input and guard words in the tail-write contrast",
                              checkpoint="C-MBIST-SELECT", uid=read_uid, mbist_ack=False, mbist_data=word)
            readbacks[slot, row] = sample.outputs.mbist_data

        def target_sample(interval, slot):
            before = interval.before.fabric.slices[slot]
            after = interval.rising.fabric.slices[slot]
            return int(not before.clock and after.clock), int(before.enabled), int(before.write), before.address

        print(f"{uid} c{offer.rising.cycle}/t{offer.rising.tick} "
              f"M+1 c{first.rising.cycle}/t{first.rising.tick} "
              f"sel={first.rising.fabric.selected_array:#x} stretch={first.rising.fabric.write_stretch} "
              f"M+2 c{tail.rising.cycle}/t{tail.rising.tick} "
              f"A/B(edge,en,mode,addr)={target_sample(tail, a)}/{target_sample(tail, b)} "
              f"M+3 c{quiet.rising.cycle}/t{quiet.rising.tick} sel={quiet.rising.fabric.selected_array:#x} "
              f"writes={new_word:#x} readback={[hex(word) for word in readbacks.values()]}")
    await h.finish()


@pytest.mark.scenario("S-MBIST-SELECT")
async def test_mbist_all_slice_ids_broadcast_and_stale_selection(data_storage_env, data_storage_reference_model):
    """In isolated MBIST leaf diagnostic, prewrite uniquely marked 137-bit
    words for all eight slices at one address with guards. Single-select
    0x1B..0x22, misses 0x1A/0x23 from reset and old selected capture, all=1
    with matching/missing ID and req=0 all. Use the candidate selection
    table and independent input words: correct single/broadcast targets,
    multiplex locked ID (zero on unselected broadcast), old ID where
    applicable, no takeover at req=0. Observe M ACK, actual ID/dispatch
    including narrow fields, each actual edge and subsequent R+2 word.
    Settle each command, target/capture and guarded slice independently;
    need internal routing/capture samples, controller semantics OPEN.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    await h.single(command("select-reset-miss", 0, 43, array=0x1A, read=True), ())
    for index in range(8):
        for address in (43, 44):
            await h.single(command(f"select-write-{index}-{address}", index, address, write=True,
                                   data=mark_word(index, address)), (index,))
    for index in range(8):
        await h.single(command(f"select-one-{index}", index, 43, read=True), (index,))
    for code in (0x1A, 0x23):
        await h.single(command(f"select-stale-{code}", 0, 44, array=code, read=True), ())
    await h.single(command("select-broadcast-valid", 6, 44, all_slices=True, read=True), tuple(range(8)))
    await h.single(command("select-broadcast-miss", 0, 43, array=0x23,
                           all_slices=True, read=True), tuple(range(8)))
    await h.single(command("select-broadcast-no-req", 2, 44, all_slices=True, request=False,
                           write=True, data=mark_word(2, 99)), (), hold_request=False)
    for index in range(8):
        await h.single(command(f"select-guard-{index}", index, 44, read=True), (index,))
    # Contrast the req=0 broadcast write with an active broadcast write.
    # The original distinct words at address 43 remain independent guards.
    broadcast_word = mark_word(6, 177)
    await h.single(command("select-broadcast-write", 6, 44, all_slices=True,
                           write=True, data=broadcast_word), tuple(range(8)))
    for index in range(8):
        await h.single(command(f"select-broadcast-written-{index}", index, 44, read=True), (index,))
        await h.single(command(f"select-broadcast-neighbor-{index}", index, 43, read=True), (index,))
    await h.finish()


@pytest.mark.scenario("S-MBIST-WAIT")
async def test_mbist_ack_while_waiting_or_target_clock_blocked(data_storage_env, data_storage_reference_model):
    """At one slice with isolated commands and verified target writes, establish
    known A and B raw words and old captured A. Compare normal B read
    against mcp_hold-blocked target, plus reset/miss control. Use prewritten
    words and command schedule: ACK high may show zero on miss or old A;
    B only follows actual access and fresh R+2 capture. Compare M/ACK,
    select, R qualification, target edge and capture before/after R+2;
    deadline final planned R+2. Track target and stale/blocked/fresh
    capture per UID, check no unrelated access or writes. Missing edge/
    capture observer and controller consume contract remain open.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    index = 5
    await h.single(command("waiting-miss", index, 119, array=0x23, read=True), ())
    for address in (117, 118, 119):
        await h.single(command(f"waiting-write-{address}", index, address, write=True,
                               data=mark_word(index, address)), (index,))
    await h.single(command("waiting-prime-a", index, 117, read=True), (index,))
    h.stage(SliceControls(index, memory_clock_hold=True))
    await h.single(command("waiting-block-b", index, 118, read=True), (index,), blocked=(index,))
    h.stage(SliceControls(index))
    await h.single(command("waiting-fresh-b", index, 118, read=True), (index,))
    await h.single(command("waiting-guard-c", index, 119, read=True), (index,))
    await h.finish()


@pytest.mark.scenario("S-MBIST-ADDRESS")
async def test_mbist_address_endpoints_and_full_width_differential_fields(data_storage_env, data_storage_reference_model):
    """Use isolated MBIST leaf commands at local 0/4095 for both slice-template
    families, distinct full 137-bit words including top bits and guards.
    Matched low addresses are control; independently vary addr, addr_rd
    bit12 and be with all other fields held, including different low
    addr_rd and neighbor address controls. Candidate target follows
    addr_rd low 12 and whole input word, irrespective of other toggles.
    At M verify full inputs/dispatch widths, selectedOH/be; at actual RW0
    edges compare target address/mode/word; at R+2 and subsequent read
    compare input history and protected addresses/slices. Settle each
    target/capture and no stray write. Product field/mask meanings OPEN;
    internal target binding needed.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    for index in range(8):
        for address in (0, 1, 4094, 4095):
            await h.single(command(f"mb-address-write-{index}-{address}", index, address,
                                   write=True, data=mark_word(index, address)), (index,))
            await h.single(command(f"mb-address-read-{index}-{address}", index, address,
                                   read=True), (index,))
        cases = ((0, 4095, True), (4095, 0, True), (0, 4096, True),
                 (4095, 8191, True), (0, 0, False), (4095, 4095, False),
                 (0, 0, True), (4095, 4095, True),
                 (4096, 0, True), (8191, 4095, True))
        for ordinal, (address, read_address, be) in enumerate(cases):
            uid = f"mb-differential-{index}-{ordinal}"
            level = command(uid, index, address, write=True, read_address=read_address,
                            byte_enable=be, data=mark_word(index, 4500 + ordinal))
            await h.single(level, (index,))
            # The corresponding diagnostic read must also use addr_rd even
            # when addr, bit 12, or be disagree with the matched control.
            await h.single(replace(level, uid=f"{uid}-read", read=True, write=False), (index,))
            for check_address in (0, 1, 4094, 4095):
                await h.single(command(f"{uid}-guard-{check_address}", index, check_address,
                                       read=True), (index,))
    await h.finish()


@pytest.mark.scenario("S-MBIST-TAKEOVER")
async def test_mbist_direction_conflict_hold_and_ordinary_overlap(data_storage_env, data_storage_reference_model):
    """Build independently marked ordinary guards and raw MBIST targets.
    In explicit leaf diagnostic compare isolated read/write, both direction
    qualifiers with ram_hold 0/1, and qualified ordinary request during
    sampled ACK high. Candidate MBIST source wins actual target; when both
    qualified, write wins unless held, then remaining read may access.
    Use independent input schedules and raw words to compare M/N, ACK,
    ramRen/Wen, rckEn/wckEn and actual target address/mode/data. Count each
    real pulse including stretched vs separated qualification, settle
    read/write/cancel per UID and read back guards for no ordinary miswrite.
    Need dispatch and per-slice edges; product mutual exclusion remains OPEN.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    a, guard = row("takeover-a", 2, 400, 491), row("takeover-guard", 2, 401, 492)
    await h.initialize(a, guard)
    for index in (2, 6):
        address = 133
        await h.single(command(f"takeover-setup-{index}", index, address, write=True,
                               data=mark_word(index, address)), (index,))
        await h.single(command(f"takeover-read-{index}", index, address, read=True), (index,))
        for hold in (False, True):
            prefix = f"takeover-{index}-{hold}"
            both = command(prefix, index, address, read=True, write=True, data=mark_word(index, address + 1))
            h.stage(SliceControls(index, hold=hold))
            await h.level(both)
            remaining = replace(both, uid=f"{prefix}-hold", read=False, write=False)
            target = await h.level(remaining, target_level=both, read_starts=(index,),
                                   targets=h.target_plan(both, (index,), "read" if hold else "write"))
            h.check_mode(target, f"{prefix}-start", reads=(index,), writes=(index,),
                         read_starts=(index,), write_starts=(index,))
            h.stage(SliceControls(index))
            stretched = await h.level()
            h.check_mode(stretched, f"{prefix}-stretch", reads=(index,), writes=(index,))
            expired = await h.level()
            h.check_mode(expired, f"{prefix}-expired")
            await h.withdraw(f"{prefix}-withdraw")
        overlap = command(f"takeover-overlap-{index}", index, address, write=True, data=mark_word(index, 141))
        attempt = update(a if index < 4 else guard, f"ordinary-overlap-{index}", 499 + index)
        await h.level(overlap)
        target = await h.level(ordinary=attempt, target_level=overlap,
                               targets=h.target_plan(overlap, (index,), "write"))
        h.check_mode(target, f"{overlap.uid}-start", writes=(index,), write_starts=(index,))
        # R sampled the unchanged write qualifier while ordinary ingress was
        # driven. The two-sample command history has a second pulse at R+2.
        stretched = await h.level(replace(overlap, uid=f"takeover-overlap-held-{index}", write=False))
        h.check_mode(stretched, f"{overlap.uid}-stretch", writes=(index,))
        second = await h.level(target_level=overlap, targets=h.target_plan(overlap, (index,), "write"))
        h.check_mode(second, f"{overlap.uid}-second", writes=(index,), write_starts=(index,))
        await h.withdraw(f"takeover-overlap-withdraw-{index}")
        await h.single(command(f"takeover-check-{index}", index, address, read=True), (index,))
    await h.verify_rows("takeover-ordinary-guards", a, guard)
    await h.step()
    await h.finish()


@pytest.mark.scenario("S-MBIST-CAPTURE")
async def test_mbist_capture_phase_with_withdrawal_and_intervening_address(data_storage_env, data_storage_reference_model):
    """Establish known A/B/C 137-bit words and captured A in isolated leaf
    context. Pair B read with missing target edge, req withdrawn after R,
    and C actually accessed before capture; retain selected ID for an
    ACK-low ordinary read control. Oracle uses independently known words
    and target-event/address history: candidate R+2 captures pre-edge array
    word (A/B/C according to verified history). Compare pre/post capture
    register and multiplex output separately from ordinary N+1 window;
    ordinary raw word must have an independent source or remain unknown.
    Settle each R-derived capture by R+2, distinguish blocked target and
    old output, ensure no extra write/capture. Need calibrated observer
    for pre-edge state; product raw mapping and consumer remain OPEN.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    for index in range(8):
        for address in (92, 93, 94):
            await h.single(command(f"capture-write-{index}-{address}", index, address, write=True,
                                   data=mark_word(index, address)), (index,))
        await h.single(command(f"capture-prime-{index}", index, 92, read=True), (index,))
        h.stage(SliceControls(index, memory_clock_hold=True))
        await h.single(command(f"capture-no-target-{index}", index, 93, read=True), (index,), blocked=(index,))
        h.stage(SliceControls(index))
        await h.single(command(f"capture-withdraw-{index}", index, 93, read=True),
                       (index,), hold_request=False)
        read_b = command(f"capture-b-before-c-{index}", index, 93, read=True)
        write_c = command(f"capture-c-interposed-{index}", index, 94, write=True, data=mark_word(index, 95))
        await h.level(read_b)
        await h.level(write_c, target_level=read_b, targets=h.target_plan(read_b, (index,), "read"),
                      read_starts=(index,))
        await h.level(replace(write_c, uid=f"capture-c-held-{index}", write=False),
                      target_level=write_c, targets=h.target_plan(write_c, (index,), "write"))
        await h.level()
        await h.withdraw(f"capture-c-withdraw-{index}")

    # Keep a distinct nonzero capture selected in each bank before an
    # ACK-low ordinary read, and check the same public routing after R+2.
    for bank in range(2):
        index = bank * 4 + 3
        zero = _write(f"capture-ordinary-zero-{bank}", 7, 1022 + bank, 0)
        await h.initialize(zero)
        await h.level(command(f"capture-select-old-{bank}", index, 94))
        await h.withdraw(f"capture-select-withdraw-{bank}")
        await h.ordinary_zero_capture(zero, f"capture-ordinary-read-{bank}",
                                      old_word=mark_word(index, 95))
        await h.level(command(f"capture-select-new-{bank}", index, 94))
        await h.withdraw(f"capture-select-new-withdraw-{bank}")
    await h.finish()


@pytest.mark.scenario("S-DFT-GATE")
async def test_slice_main_clock_gate_and_cgen_cross(data_storage_env, data_storage_reference_model):
    """Rotate all eight slices; prewrite distinct A rows and guards. Stage
    mcp_hold/cgen 00,01,10,11 with aux source low and unselected, setting
    controls at main low. Pair ordinary diagnostic reads/writes, no
    request/no hold, and isolated MBIST direction pulses. Candidate
    gate blocks functional source with mcp_hold, cgen may pass CK; a test
    edge without en changes no word. Compare time-aligned real gate and
    slice edges/en/mode/addr, input ledger readbacks and guard values.
    Settle actual access, blocked, and bare-clock events separately for
    each UID/slice; no neighboring activity. Need edge monitor/wave and
    entity macro behavior remains OPEN.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for index, hold, cgen in product(range(8), (False, True), (False, True)):
        bank = index // 4
        prefix = f"gate-{index}-{int(hold)}{int(cgen)}"
        a = row(f"{prefix}-a", 2, 650 + bank, 401 + index)
        guard = row(f"{prefix}-g", 5, 650 + bank, 411 + index)
        b = update(a, f"{prefix}-write", 421 + index)
        await h.initialize(a, guard)
        controls = SliceControls(index, memory_clock_hold=hold, clock_generate_enable=cgen)
        h.stage(controls)
        await h.step()
        assert data_storage_env.observed_controls(index) == controls
        await h.step(b, diagnostic=True)
        h.stage(SliceControls(index))
        await h.step()
        mask = (SLICE_MASK << (128 * segment_of(index))) if hold and not cgen else 0
        mixed = replace(a, payload=(a.payload & mask) | (b.payload & ~mask))
        await h.verify_rows(f"{prefix}-written", mixed, guard)
        h.stage(controls)
        await h.step(_read(f"{prefix}-read", mixed), diagnostic=True)
        h.stage(SliceControls(index))
        retained = (guard.payload & mask) | (mixed.payload & ~mask)
        await h.step(diagnostic_response=retained, read_checkpoint="C-DFT-GATE")
        await h.step()
        await h.verify_rows(f"{prefix}-preserved", mixed, guard)
    await h.step()
    for index in range(8):
        for address in (318, 319):
            await h.single(command(f"gate-mbist-write-{index}-{address}", index, address,
                                   write=True, data=mark_word(index, address)), (index,))
        await h.single(command(f"gate-mbist-baseline-{index}", index, 318, read=True), (index,))
        h.stage(SliceControls(index, memory_clock_hold=True))
        await h.single(command(f"gate-mbist-blocked-{index}", index, 319, read=True),
                       (index,), blocked=(index,))
        h.stage(SliceControls(index))
        await h.single(command(f"gate-mbist-released-{index}", index, 319, read=True), (index,))
    await h.finish()


@pytest.mark.scenario("S-DFT-AUX")
async def test_slice_aux_source_selection_and_independent_pulse(data_storage_env, data_storage_reference_model):
    """For all eight slices with distinct known old/new segments and guards,
    select auxiliary source only while both sources are low. Pair selected
    and unselected, request and idle, mcp_hold/cgen cross; give one
    auxiliary rise while main stays low, then a separate main pulse.
    Candidate source selection and independent input schedule determine
    which actual RW0 edge/en permits access. Time-align both clock sources
    and each slice edge, compare actual mode/address and later normal
    readback of planned changed/old slices and guards. Settle edge/access
    separately with bounded drain, no extra active target. Need a timed
    transaction/observer for auxiliary-only pulse; hot switching and
    real macro safety stay outside this diagnostic domain.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for index, selected, hold, cgen in product(range(8), (False, True), (False, True), (False, True)):
        bank = index // 4
        prefix = f"aux-{index}-{int(selected)}{int(hold)}{int(cgen)}"
        a = row(f"{prefix}-a", 1, 712 + bank, 431 + index)
        guard = row(f"{prefix}-g", 3, 716 + bank, 441 + index)
        b = update(a, f"{prefix}-b", 451 + index)
        await h.initialize(a, guard)

        controlled = SliceControls(index, auxiliary_clock_bypass=selected,
                                   memory_clock_hold=hold, clock_generate_enable=cgen)
        h.stage(controlled)
        idle_pulse = await data_storage_env.pulse_auxiliary(index)
        h.check_targets(idle_pulse, f"{prefix}-idle", auxiliary_slice=index,
                        expected={index: ("clock_only", None, None, 0)} if selected else {},
                        checkpoint="C-DFT-AUX", basis=_DFT_BASIS)
        pulse = await data_storage_env.pulse_auxiliary(index, b)
        word = b.payload >> (128 * segment_of(index)) & SLICE_MASK
        h.check_targets(pulse, b.uid, auxiliary_slice=index,
                        expected={index: ("write", local_address(b), word, SLICE_MASK)} if selected else {},
                        checkpoint="C-DFT-AUX", basis=_DFT_BASIS)
        await h.step(b, diagnostic=True, auxiliary_access=index if selected else None)
        assert data_storage_env.observed_controls(index) == controlled
        h.stage(SliceControls(index))
        await h.step()
        mask = SLICE_MASK << (128 * segment_of(index)) if not selected and hold and not cgen else 0
        expected = replace(a, payload=(a.payload & mask) | (b.payload & ~mask))
        await h.verify_rows(f"{prefix}-result", expected, guard)
    await h.finish()


@pytest.mark.scenario("S-DFT-BYPASS")
async def test_slice_bypass_controls_equivalent_in_behavioral_shell(data_storage_env, data_storage_reference_model):
    """Rotate all eight slices, restore identical prewritten row and guards
    for each ram_bypass/ram_bp_clken 00/01/10/11 pair; keep other controls
    and input schedule fixed. Candidate shell equivalence is judged
    against 00 plus independently planned A/B values. Verify stage
    controls at wrapper and actual slice edge/en/mode/address, repeat
    same legal read/write histories in explicit diagnostic mode, compare
    N+1 payload/error and guard rows. Settle all UID targets/read windows
    and check no extra edges/writes. Wrapper binding evidence is needed;
    equivalent public behavior cannot certify real macro bypass.
    """
    h = ScenarioHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    for index, bypass, bp_clken in product(range(8), (False, True), (False, True)):
        bank = index // 4
        prefix = f"bypass-{index}-{int(bypass)}{int(bp_clken)}"
        a = row(f"{prefix}-a", 7, 910 + bank, 461 + index)
        guard = row(f"{prefix}-g", 7, 912 + bank, 471 + index)
        b = update(a, f"{prefix}-b", 481 + index)
        await h.initialize(a, guard)
        controls = SliceControls(index, bypass=bypass, bypass_clock_enable=bp_clken)
        h.stage(controls)
        await h.step(b, diagnostic=True)
        target = h.last.before.fabric.slices[index]
        h.compare(h.last.rising, (bypass, bp_clken), (target.bypass, target.bypass_clock_enable),
                  b.uid, "C-DFT-BYPASS", _DFT_BASIS)
        assert data_storage_env.observed_controls(index) == controls
        await h.step()
        await h.step(_read(f"{prefix}-read", b), diagnostic=True)
        await h.step(diagnostic_response=b.payload, read_checkpoint="C-DFT-BYPASS")
        h.stage(SliceControls(index))
        await h.verify_rows(f"{prefix}-result", b, guard)
    await h.finish()


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_quiet_reset_clears_control_in_each_pending_phase(data_storage_env, data_storage_reference_model):
    """Extend existing ordinary pending-read cancellation to idle, N-held,
    M-before-target and R-before-capture histories with known stored
    guards. Assert reset off main edge with all stimuli/clocks quiet;
    candidate clearing of public data/error, ACK/outdata before next
    main edge, no stale tags or future pending capture. Record actual
    pre/post reset samples and target/capture events; old committed data
    retained by input ledger. Cancel only not-yet-due UIDs, track already
    committed events, release and idle then re-read guards to detect
    replay. Need pre-main-edge observation and MBIST obligation tracking.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    a, guard = row("reset-clear-a", 2, 136, 511), row("reset-clear-guard", 3, 137, 512)
    await h.initialize(a, guard)
    for phase in ("idle", "ordinary", "mbist-command", "mbist-capture"):
        cancel = ()
        if phase == "ordinary":
            read = _read("reset-clear-cancelled-read", a)
            await h.step(read)
            cancel = (read.uid,)
        elif phase == "mbist-command":
            # An actual M sample is live, but asserting before the next edge
            # must prevent the raw write from touching this known guard.
            await h.single(command("reset-prewrite-raw", 5, 232, write=True, data=mark_word(5, 232)), (5,))
            await h.level(command("reset-cancel-write", 5, 232, write=True, data=mark_word(5, 233)))
        elif phase == "mbist-capture":
            await h.single(command("reset-prime-captured", 5, 232, read=True), (5,))
            await h.single(command("reset-prewrite-b", 5, 234, write=True, data=mark_word(5, 234)), (5,))
            probe = command("reset-cancel-capture", 5, 234, read=True)
            await h.level(probe)
            await h.level(replace(probe, uid="reset-capture-held", read=False),
                          target_level=probe, targets=h.target_plan(probe, (5,), "read"), read_starts=(5,))
        await h.reset_verify(f"reset-clear-{phase}", cancel=cancel)
        await h.step()
        if phase == "mbist-command":
            await h.single(command("reset-cancelled-write-check", 5, 232, read=True), (5,))
        await h.verify_rows(f"reset-clear-{phase}-guards", a, guard)
        await h.step()
    await h.finish()


@pytest.mark.scenario("S-RESET-RECOVER")
async def test_reset_keeps_committed_and_suppresses_uncommitted_actions(data_storage_env, data_storage_reference_model):
    """Extend ordinary retention history with prewritten A/B, committed A
    update and observably suppressed B update, then known old isolated
    MBIST capture. Quiet reset and release. Independent ledger expects
    new A, old B, new ordinary read UID at N+1; reselect old raw capture
    and then issue actual new MBIST read of independently known raw B.
    Compare pre/post target commit and cancellation, new ordinary window
    and R+2 capture separately; verify no automatic write/capture/reused
    UID and guard preservation. Need target/capture observer and separate
    MBIST ledger; controller consumption remains OPEN.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    a = row("reset-recover-a", 1, 154, 521)
    b = row("reset-recover-b", 3, 155, 522)
    guard = row("reset-recover-guard", 3, 153, 523)
    zero = _write("reset-recover-zero", 7, 1023, 0)
    await h.initialize(a, b, guard, zero)
    new_a = update(a, "reset-recover-commit-a", 524)
    await h.initialize(new_a)
    for index in range(4, 8):
        h.stage(SliceControls(index, hold=True))
    await h.step(update(b, "reset-recover-suppressed-b", 525), diagnostic=True)
    for index in range(4, 8):
        h.stage(SliceControls(index))
    await h.step()
    await h.verify_rows("reset-before-controls", new_a, b, guard)
    await h.step()

    for address in (109, 110):
        await h.single(command(f"reset-recover-raw-{address}", 7, address,
                               write=True, data=mark_word(7, address)), (7,))
    await h.single(command("reset-recover-old-capture", 7, 109, read=True), (7,))
    await h.reset_verify("reset-recover")
    reselect = command("reset-select-old-capture", 7, 109)
    await h.level(reselect)
    await h.withdraw("reset-select-old-withdraw")
    await h.single(command("reset-first-new-capture", 7, 110, read=True), (7,))
    h.recovery_evidence(slice_index=7)
    await h.verify_rows("reset-first-new-read", new_a, checkpoint="C-RESET-RECOVER")
    first_read, sample = h.last_read_observation, h.last.rising
    # Drain the first ordinary read (other bank), then demonstrate that
    # the selected post-reset MBIST capture is overwritten by a later
    # ordinary read. The old/new full words have independent input bases.
    await h.step()
    await h.ordinary_zero_capture(zero, "reset-ordinary-overwrites-capture",
                                  old_word=mark_word(7, 110))
    await h.level(command("reset-select-after-ordinary", 7, 109))
    await h.withdraw("reset-select-after-ordinary-withdraw")
    await h.verify_rows("reset-suppressed-unchanged", b, checkpoint="C-RESET-RECOVER")
    h.recovery_evidence(first_read=first_read, sample=sample)
    await h.verify_rows("reset-recover-neighbor", guard)
    await h.step()
    await h.finish()


@pytest.mark.scenario("S-RESET-EDGE")
async def test_reset_and_capture_same_timestamp_order_diagnostic(data_storage_env, data_storage_reference_model):
    """Pair identical known A/B capture histories with reset before and at
    R+2; explicitly schedule stable ordinary qualification during reset
    and isolated auxiliary edge as separate non-quiet diagnostics.
    Input history determines potential word and guard contents. Candidate
    old resp qualification sampled at R+2 permits old pre-edge array
    word; sampled cleared qualification implies no capture. Compare actual
    time/order, pre-edge qualifier, target en/edge/mode and capture before
    and after, then stable public zero selection plus guard readback.
    Settle each cancellation/commit/capture UID and forbid unwarranted
    replay or writes. Need calibrated ordered transaction/monitor or
    signed waveform; indistinguishable same-timestamp samples remain
    phase gap, no product reset legality implied.
    """
    h = MbistHistory(data_storage_env, data_storage_reference_model)
    await h.step()
    guard = row("reset-order-guard", 2, 622, 531)
    await h.initialize(guard)
    index = 6
    for address in (180, 181):
        await h.single(command(f"reset-order-write-{address}", index, address,
                               write=True, data=mark_word(index, address)), (index,))
    for after in (False, True):
        await h.single(command(f"reset-order-prime-{after}", index, 180, read=True), (index,))
        read_b = command(f"reset-order-pending-{after}", index, 181, read=True)
        await h.level(read_b)
        await h.level(replace(read_b, uid=f"reset-order-held-{after}", read=False),
                      target_level=read_b, targets=h.target_plan(read_b, (index,), "read"),
                      read_starts=(index,))
        await h.level()
        await h.reset_verify(f"reset-order-{after}", after_rising=after)
        selected = command(f"reset-order-reselect-{after}", index, 180)
        await h.level(selected)
        await h.withdraw(f"reset-order-release-{after}")

    await h.reset_verify("reset-order-qualified",
                         qualified_probe=_read("reset-asserted-read-only", guard))
    await h.reset_verify("reset-order-aux", auxiliary_slice=3)
    await h.verify_rows("reset-order-final-guard", guard)
    await h.step()
    await h.finish()
