"""VPN conflict, lookup and refresh templates for the native transaction API.

Drive VPN Training and Detection using env.cycle with explicit startup
and history. VtTrainPipeline and VpnTable signals below need read-only
bindings in the same monitor before source-to-consumer comparisons.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import VpnHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import candidate_line, select_internal, training
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs


def check_lookup(sample, port, main, sub):
    """Check the mux against the individually tracked tag and valid cells."""
    pre = sample.internal_before
    lookup, state = pre[f"vpn_lookup{port}"], pre["vpn_state"]
    assert (lookup["main"], lookup["sub"]) == (main, sub)
    for way in range(4):
        assert (lookup[f"tag{way}"], lookup[f"valid{way}"]) == (
            state[f"tag{main}{way}"], state[f"valid{main}{way}{sub}"],
        ), (sample.edge, port, main, sub, way)


async def train_edge(cdp_prefetcher_env, history, item=None):
    sample = await cdp_prefetcher_env.cycle(CycleInputs(enable=item is not None, vpn=item))
    history.observe(sample, item)
    pre = sample.internal_before
    if "vpn_lookup4" in pre and pre["vpn_pipe"]["valid1"]:
        check_lookup(sample, 4, pre["vpn_pipe"]["main1"], pre["vpn_pipe"]["sub1"])
    for port in range(4):
        if f"vpn_lookup{port}" in pre:
            slot = pre[f"slot{port}"]
            if slot["s1"]:
                check_lookup(sample, port, slot["main"], slot["sub"])
    return sample


async def start_vpn(cdp_prefetcher_env, *groups):
    select_internal(cdp_prefetcher_env, *VpnHistory.groups, *groups)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    return VpnHistory()


@pytest.mark.scenario("SC-CDP-VPN-CONFLICT")
@pytest.mark.parametrize(
    'cdp_prefetcher_native_dut,cdp_prefetcher_registered_cdp',
    [pytest.param("parent_reset", 1, id="mode1")],
    indirect=True,
)
async def test_cold_allocation_from_unreset_metadata(cdp_prefetcher_env, cdp_prefetcher_native_dut):
    """Check first-write clearing and isolation across all 64 leaf VPN cells."""
    select_internal(cdp_prefetcher_env, *VpnHistory.groups)
    assert cdp_prefetcher_native_dut.GetXClock().GetHalfTick() == 0
    # Match the nine reset rises in the pinned L2Top captures, then drain startup.
    await cdp_prefetcher_env.reset(cycles=9)
    await cdp_prefetcher_env.advance(68)

    history = VpnHistory()
    prefix = "CdpPrefetcherDut_top.CDPPrefetcher.vpnTable.metaArray_"
    cells = {
        (main, way, sub): cdp_prefetcher_native_dut.GetInternalSignal(f"{prefix}{main}_{way}_{sub}_prevRefCnt")
        for main in range(4) for way in range(4) for sub in range(4)
    }
    assert all(pin.mWidth == 10 for pin in cells.values())
    # Use the settled pre-training values for the untouched-cell control.
    initial = {cell: int(pin.value) for cell, pin in cells.items()}
    assert any(initial.values()), "cold-start metadata must exercise clearing"
    owners = {}
    allocated = set()
    for main in range(4):
        for tag in range(4):
            for sub in range(4):
                # Exercise every main, folded tag and subindex with low aligned addresses.
                address = (tag << 25) | ((main ^ tag) << 23) | ((sub ^ main) << 21) | 0x3040
                uid = f"startup-{main}-{tag}-{sub}"
                previous = len(history.dispositions)
                await train_edge(cdp_prefetcher_env, history, training(uid, address=address))
                for _ in range(8):
                    sample = await train_edge(cdp_prefetcher_env, history)
                assert len(history.dispositions) == previous + 1, uid
                _, actual_uid, row, seen_tag, index, way, write, new_main, new_sub = (
                    history.dispositions[-1]
                )
                assert (actual_uid, row, seen_tag, index, write) == (uid, main, tag, sub, True)
                assert (new_main, new_sub) == (sub == 0, sub != 0), uid
                # Bind the physical way at first use. Policy beyond this leaf history is OPEN.
                assert owners.setdefault((main, tag), way) == way
                key = main, way, sub
                assert key not in allocated, (uid, key)
                allocated.add(key)
                assert sample.internal_after["vpn_state"][f"valid{main}{way}{sub}"]
                for cell, pin in cells.items():
                    expected = 0 if cell in allocated else initial[cell]
                    assert int(pin.value) == expected, (uid, cell, int(pin.value), expected)

    history.require_complete()
    assert len(history.ingress.taken) == 64 and not history.ingress.rejected
    assert allocated == cells.keys()
    assert not history.refresh
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


@pytest.mark.scenario("SC-CDP-VPN-CONFLICT")
async def test_sv48_producer_vectors_track_address_state_with_enable_controls(cdp_prefetcher_env):
    """Replay accepted Sv48 producer vectors through the VPN transaction path.

    The production replay supplies positive, sign-extended negative, and positive
    Sv48 byte addresses with a fixed PA mapping. This unit-level entry consumes
    the corresponding 44-bit line vectors through the existing driver and checks
    their real FIFO take and address-state edge. Disabled offers must not enter
    the producer FIFO or change the state.
    """
    history = VpnHistory()
    select_internal(cdp_prefetcher_env, *VpnHistory.groups)
    await cdp_prefetcher_env.reset()

    vectors = (
        ("positive-first", 0x0000008000000000, 0x200000000, (0, 1)),
        ("sign-extended-negative", 0xFFFF800080000000, 0xE0002000000, (1, 2)),
        ("positive-final", 0x0000008000000000, 0x200000000, (2, 2)),
    )

    def transaction(uid, line_vector):
        byte_address = line_vector << 6
        return training(uid, address=byte_address)

    mask = (1 << 44) - 1
    expected_by_uid = {}

    def observe(sample, item):
        previous_takes = len(history.ingress.taken)
        history.observe(sample, item)
        if len(history.ingress.taken) == previous_takes:
            return
        accepted = history.ingress.taken[-1][1]
        expected_line, expected_state = expected_by_uid[accepted.uid]
        before = sample.internal_before["vpn_pipe"]["addr_state"]
        after = sample.internal_after["vpn_pipe"]["addr_state"]
        assert sample.internal_before["vpn"]["vaddr"] == expected_line
        assert (before, after) == expected_state, (sample.edge, accepted.uid, before, after)

    for uid, byte_address, expected_line, _ in vectors:
        producer_line = (byte_address >> 6) & mask
        assert producer_line == expected_line
        item = transaction(f"disabled-{uid}", producer_line)
        sample = await cdp_prefetcher_env.cycle(CycleInputs(enable=False, vpn=item))
        observe(sample, item)
        assert sample.internal_after["vpn_pipe"]["addr_state"] == 0
    for _ in range(6):
        observe(await cdp_prefetcher_env.cycle(), None)
    assert not history.ingress.taken
    assert len(history.ingress.rejected) == len(vectors)

    for uid, byte_address, expected_line, transition in vectors:
        producer_line = (byte_address >> 6) & mask
        item = transaction(uid, producer_line)
        expected_by_uid[uid] = expected_line, transition
        sample = await cdp_prefetcher_env.cycle(CycleInputs(enable=True, vpn=item))
        observe(sample, item)
        for _ in range(33):
            observe(await cdp_prefetcher_env.cycle(), None)

    history.require_complete()
    assert [item.uid for _, item in history.ingress.taken] == [entry[0] for entry in vectors]

    # Replay the sign-extended high-bit vector first after reset.  The address
    # state is still Sv39, so the independent producer transition is (0, 2).
    await cdp_prefetcher_env.reset()
    high = VpnHistory()
    high_item = transaction("sv39-high-bits-first", 0xE0002000000)
    sample = await cdp_prefetcher_env.cycle(CycleInputs(enable=True, vpn=high_item))
    high.observe(sample, high_item)
    seen = False
    for _ in range(33):
        sample = await cdp_prefetcher_env.cycle()
        previous_takes = len(high.ingress.taken)
        high.observe(sample, None)
        if len(high.ingress.taken) > previous_takes:
            assert sample.internal_before["vpn"]["vaddr"] == 0xE0002000000
            assert (sample.internal_before["vpn_pipe"]["addr_state"],
                    sample.internal_after["vpn_pipe"]["addr_state"]) == (0, 2)
            seen = True
    high.require_complete()
    assert seen
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


@pytest.mark.scenario("SC-CDP-VPN-CONFLICT")
@pytest.mark.uncertain(reason="Folded key and allocation policy have no independent specification",
                       reference="docs/spec/verification/cdp_prefetcher.md#阶段-14-动态证据边界")
async def test_vpn_inflight_conflict_distinguishes_folded_tags(cdp_prefetcher_env):
    """Distinguish same key from same index and new main from new subentry.

    Stimulus and history
    After startup, send VPN Training A and B with marked addresses.
    Place B inside and outside A's four-stage pending window. Pair equal
    main index/equal folded tag with equal index/different tag and test
    an existing main key with a new subindex versus an already matched key.

    Expected behavior and basis
    O-CDP-HISTORY/ISOLATION use input UIDs to check unique consumption
    and unaffected entries. Candidate conflict key, way choice, training
    classification and allocation policy lack independent VPN and encoding rules.

    First valid observation and binding
    At B's first eligible head edge bind the VPN FIFO
    consumer, s1–s4 valid and keys. Observe lookup and io_trainReq_valid with
    destination index/tag/way when a proposal occurs, then actual table write.

    Completion budget
    Within 128 edges account for each pending, consumed, written
    or covered update. Exclude other conflicts when checking the alias pair.
    """
    history = await start_vpn(cdp_prefetcher_env)
    base = 0x3040
    for uid, address, wait in (
        ("a", base, 0), ("same-folded-tag", base + (1 << 25) + (1 << 35), 8),
        ("new-sub", base + (1 << 21), 7),
        ("c", base, 0), ("same-index-different-tag", base + (1 << 25) + (1 << 27), 8),
        ("settled-repeat", base, 9),
    ):
        await train_edge(cdp_prefetcher_env, history, training(uid, address=address))
        for _ in range(wait):
            await train_edge(cdp_prefetcher_env, history)
    history.require_complete()
    dispositions = {item[1]: item for item in history.dispositions}
    assert dispositions["a"][2:4] == dispositions["same-folded-tag"][2:4] == (0, 0)
    assert dispositions["same-index-different-tag"][2:4] == (0, 5)
    assert any(uid == "same-folded-tag" and matches for _, uid, matches, _, _ in history.conflicts)
    assert not any(uid in ("same-index-different-tag", "settled-repeat")
                   for _, uid, _, _, _ in history.conflicts)
    assert dispositions["new-sub"][4] != dispositions["a"][4]
    assert dispositions["a"][-2:] == (True, False)
    assert dispositions["new-sub"][-2:] == (False, True)
    assert dispositions["settled-repeat"][-2:] == (False, False)
    print("VPN accepted update UIDs", history.dispositions, "same-key waits", history.conflicts)
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


@pytest.mark.scenario("SC-CDP-VPN-REFRESH")
@pytest.mark.uncertain(reason="Refresh threshold and lookup key policy lack independent specifications",
                       reference="docs/spec/verification/cdp_prefetcher.md#阶段-14-动态证据边界")
async def test_vpn_refresh_priority_and_settled_lookup_identity(cdp_prefetcher_env):
    """Compare adjacent ordinary writes, refresh overlap and both lookup uses.

    Stimulus and history
    Use VPN Training to build distinguishable main/subentries and
    actual updates near the candidate refresh count of 128. Place an update
    before, during and after refresh. Request known keys through both
    Detection and the VPN training lookup path.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/ISOLATION tie each settled read to its current
    address and controlled history. CP-CDP-VPN-STATE predicts refresh wins
    against that proposal. Threshold, hotness, replacement and exact refreshed
    values still lack an independent VPN table policy.

    First valid observation and binding
    At the overlap edge sample refresh/count, trainReq,
    actual write and destination. After combinational settle, associate each
    of four detector reads and the training read with its own key and tags.

    Completion budget
    Allow 2048 edges per replay to reach the threshold. Within
    128 more, record overwritten proposals, subsequent visible writes and
    unresolved UIDs. Classify permitted refresh-wide hotness changes separately.
    """
    slots = tuple(f"slot{i}" for i in range(4))
    lookups = tuple(f"vpn_lookup{port}" for port in range(5))
    history = await start_vpn(cdp_prefetcher_env, *slots, *lookups)
    for i in range(126):
        await train_edge(cdp_prefetcher_env, history, training(f"prime-{i}"))
        for _ in range(5):
            await train_edge(cdp_prefetcher_env, history)
    for index, address in enumerate((0x3040, 0x803040, 0x1003040, 0x1803040)):
        await train_edge(cdp_prefetcher_env, history, training(f"threshold-{index}", address=address))
    for _ in range(15):
        await train_edge(cdp_prefetcher_env, history)
    history.require_complete()
    assert len(history.refresh) == 1
    refresh_edge, blocked = history.refresh[0]
    assert blocked == "threshold-2", history.refresh
    adjacent = {item[0]: item for item in history.dispositions if item[0] in range(refresh_edge - 1, refresh_edge + 2)}
    assert [adjacent[edge][6] for edge in range(refresh_edge - 1, refresh_edge + 2)] == [True, False, True]

    # Marked cold probe words exercise four independent settled detector port keys.
    words = (0x0000, 0x200001, 0x800001, 0xA00001)
    frame = CycleInputs(enable=True, detections=(candidate_line("settled-vpn-reads", *words),))
    history.observe(await cdp_prefetcher_env.cycle(frame))
    for _ in range(12):
        sample = await train_edge(cdp_prefetcher_env, history)
        if all(sample.internal_before[slot]["s1"] for slot in slots):
            reads = tuple((sample.internal_before[slot]["s1_data"],
                           sample.internal_before[slot]["main"], sample.internal_before[slot]["sub"])
                          for slot in slots)
            assert reads == tuple(zip(words, (0, 0, 1, 1), (0, 1, 1, 0)))
            break
    else:
        pytest.fail("the marked half did not reach four detector VPN lookup ports")
    for _ in range(10):
        await train_edge(cdp_prefetcher_env, history)
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    print("VPN refresh adjacent writes", adjacent, "read coordinates", reads)


@pytest.mark.scenario("SC-CDP-VPN-CONFLICT", "SC-CDP-VPN-REFRESH")
async def test_vpn_storage_isolates_accepted_main_and_sub_writes(cdp_prefetcher_env):
    """Check storage identity on ordinary updates in the current local address domain."""
    slots = tuple(f"slot{i}" for i in range(4))
    lookups = tuple(f"vpn_lookup{i}" for i in range(5))
    history = await start_vpn(cdp_prefetcher_env, *slots, *lookups)

    # Fold only the low candidate coordinates described by the local model.
    # The test checks proposal-to-storage transport. The folded key and
    # replacement policy retain their separate UNCERTAIN scenarios.
    def address(main, tag, sub):
        return (tag << 25) | ((main ^ tag) << 23) | ((sub ^ main) << 21) | 0x3040

    physical_slots = {}
    valid_cells = {}
    updates = 0
    for repeat in (False, True):
        for main in range(4):
            for tag in range(4):
                for sub in range(4):
                    key = (main, tag)
                    uid = f"storage-{int(repeat)}-{main}-{tag}-{sub}"
                    await train_edge(cdp_prefetcher_env, history, training(uid, address=address(main, tag, sub)))
                    for _ in range(8):
                        sample = await train_edge(cdp_prefetcher_env, history)
                    assert len(history.dispositions) == updates + 1
                    _, consumed, proposed_main, proposed_tag, proposed_sub, way, written, _, _ = (
                        history.dispositions[-1]
                    )
                    assert consumed == uid and written
                    assert (proposed_main, proposed_tag, proposed_sub) == (main, tag, sub)
                    if key in physical_slots:
                        assert way == physical_slots[key]
                    else:
                        assert (main, way) not in {(row, slot) for (row, _), slot in physical_slots.items()}
                        physical_slots[key] = way
                    valid_cells.setdefault(key, set()).add(sub)

                    actual = sample.internal_after["vpn_state"]
                    for (row, expected_tag), slot in physical_slots.items():
                        assert actual[f"tag{row}{slot}"] == expected_tag
                        observed_subs = {i for i in range(4) if actual[f"valid{row}{slot}{i}"]}
                        assert observed_subs == valid_cells[row, expected_tag], (uid, row, slot, observed_subs)
                    updates += 1

    history.require_complete()
    assert len(physical_slots) == 16 and sum(map(len, valid_cells.values())) == 64
    assert len(history.ingress.taken) == updates == 128 and not history.ingress.rejected
    assert len(history.refresh) == 1

    # Keep the 16 established owners. Repeating a known address must not
    # allocate another slot, clear another subentry or create an output.
    async def revisit(main, tag, sub, *, cdp_hit):
        nonlocal updates
        uid = f"revisit-{updates}-{main}-{tag}-{sub}"
        item = training(uid, address=address(main, tag, sub))
        if not cdp_hit:
            # L2Top plain-miss training also presents hit=1 with source 0
            # and prefetched=0. Vary the local key, not the source encoding.
            item = replace(item, pf_source=0, prefetched=False)
        slot = physical_slots[main, tag]
        first = len(history.dispositions)
        for cycle in range(7):
            sample = await train_edge(cdp_prefetcher_env, history, item if cycle == 0 else None)
            assert not sample.before.tlb_request and not sample.before.l2_request
            if sample.internal_before["vpn_pipe"]["valid1"]:
                read = sample.internal_before["vpn_lookup4"]
                assert (read["main"], read["sub"]) == (main, sub)
                assert (read[f"tag{slot}"], read[f"valid{slot}"]) == (tag, 1)
        assert len(history.dispositions) == first + 1
        assert history.dispositions[-1][1:] == (uid, main, tag, sub, slot, True, False, False)
        updates += 1
        actual = sample.internal_after["vpn_state"]
        for (row, owner), way in physical_slots.items():
            assert actual[f"tag{row}{way}"] == owner, (uid, row, way)
            assert all(actual[f"valid{row}{way}{i}"] for i in range(4)), (uid, row, way)
        if updates % 128 == 0:
            assert len(history.refresh) == updates // 128
            assert history.refresh[-1][1] is None

    cells = [(main, tag, sub) for main, tag in physical_slots for sub in range(4)]
    for _ in range(2):
        for cell in cells:
            await revisit(*cell, cdp_hit=False)
    # Concentrate a whole observation interval on each cell, then revisit
    # every cell across a refresh. No expected private counter encoding.
    for cell in cells:
        for _ in range(128):
            await revisit(*cell, cdp_hit=True)
    # Contrast concentrated traffic with eight equally active subentries
    # per interval, covering intermediate histories on either side of refresh.
    for start in range(0, len(cells), 8):
        for _ in range(16):
            for cell in cells[start:start + 8]:
                await revisit(*cell, cdp_hit=True)
    for _ in range(2):
        for cell in reversed(cells):
            await revisit(*cell, cdp_hit=False)
    history.require_complete()
    assert len(history.ingress.accepted) == len(history.ingress.taken) == updates
    assert not history.ingress.rejected
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    print("VPN ordinary updates, compared slots and subentries", updates, physical_slots, valid_cells)


@pytest.mark.scenario("SC-CDP-VPN-CONFLICT")
async def test_vpn_known_tag_transport_on_four_readers(cdp_prefetcher_env):
    """Track actual accepted proposals through storage, then exercise each cold lookup port."""
    slots = tuple(f"slot{i}" for i in range(4))
    lookups = tuple(f"vpn_lookup{i}" for i in range(5))
    select_internal(cdp_prefetcher_env, *VpnHistory.groups, *slots, *lookups)
    for invert in (False, True):
        await cdp_prefetcher_env.reset()
        await cdp_prefetcher_env.advance(64)
        history = VpnHistory()
        cells = {}
        for main in range(4):
            for local in range(4):
                tag = local ^ (0x3FF if invert else 0)
                # Paired patterns preserve the same candidate row in this local domain.
                address = (tag << 25) | ((main ^ (tag & 3)) << 23) | (main << 21) | 0x3040
                uid = f"known-{main}-{tag}"
                await train_edge(cdp_prefetcher_env, history, training(uid, address=address))
                for _ in range(8):
                    sample = await train_edge(cdp_prefetcher_env, history)
                _, owner, row, proposed, sub, way, written, *_ = history.dispositions[-1]
                assert owner == uid and written and (row, proposed, sub) == (main, tag, 0)
                assert (row, way) not in cells
                cells[row, way] = tag
                for (index, slot), stored in cells.items():
                    assert sample.internal_after["vpn_state"][f"tag{index}{slot}"] == stored
        assert len(cells) == len(history.ingress.taken) == 16
        for main in range(4):
            # Odd words are cold controls. They must reach lookup without issuing traffic.
            words = tuple((main << 23) | (i << 21) | 1 for i in range(4))
            frame = CycleInputs(enable=True, detections=(candidate_line(f"read-{main}", *words),))
            history.observe(await cdp_prefetcher_env.cycle(frame))
            seen = set()
            for _ in range(12):
                sample = await train_edge(cdp_prefetcher_env, history)
                for port, name in enumerate(slots):
                    lane = sample.internal_before[name]
                    if lane["s1"] and lane["s1_data"] == words[port]:
                        assert lane["main"] == main and port not in seen
                        seen.add(port)
                        lookup = sample.internal_before[f"vpn_lookup{port}"]
                        for way in range(4):
                            assert lookup[f"tag{way}"] == cells[main, way]
            assert seen == set(range(4))
        history.require_complete()
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
