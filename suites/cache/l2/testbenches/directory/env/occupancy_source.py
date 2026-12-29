"""Classify source windows from accepted identities and earlier MainPipe writes."""

from collections import Counter
from dataclasses import dataclass

from .cold_refill_source import _PARENT_META, _PARENT_REQUEST, _PARENT_RESP, _PARENT_TAG


@dataclass(frozen=True)
class OldWayOrigin:
    channel: int
    source: int
    address: int
    accepted_edge: int
    old_address: int


def address_key(address):
    return (address >> 8) & 1023, address >> 18


def prior_entries(writes, edge):
    """Rebuild live entries from writes strictly before the sampled edge."""
    tags = {}
    metas = {}
    for n, (tag, meta) in sorted(writes.items()):
        if n >= edge:
            break
        for write, table in ((tag, tags), (meta, metas)):
            if write is None:
                continue
            valid, set_index, way_mask, *value = write
            assert valid and 0 < way_mask < 256, (n, write)
            for way in range(8):
                if way_mask & (1 << way):
                    table[set_index, way] = (n, tuple(value))
    return {key: (tag[1][0], metas[key][1], tag[0], metas[key][0])
            for key, tag in tags.items() if key in metas and metas[key][1][1]}


def sample_writes(wave, start, stop):
    writes = {}
    for edge in range(start, stop):
        tag = wave.bound("tagWReq_", "mainPipe.io_tagWReq_", ("valid",), edge)[0]
        meta = wave.bound("metaWReq_", "mainPipe.io_metaWReq_", ("valid",), edge)[0]
        if tag or meta:
            writes[edge] = (
                wave.bound("tagWReq_", "mainPipe.io_tagWReq_", _PARENT_TAG, edge) if tag else None,
                wave.bound("metaWReq_", "mainPipe.io_metaWReq_", _PARENT_META, edge) if meta else None,
            )
    return writes


def sample_request(wave, edge):
    return wave.bound("read_", "reqArb.io_dirRead_s1_", _PARENT_REQUEST, edge)


def classify_window(request, live, origins, entries, edge):
    """Classify the source; never use the slot's observed way to select a ledger row.

    The caller binds each origin to a live generation from external events.
    For pending release, the old address comes from the independent victim
    and release ledger, and can differ from the request address.
    """
    accepted = bool(request[0] and request[1])
    refill = accepted and bool(request[9])
    target_set = request[2] if accepted else None
    same, other, unpaired, unqualified, unbound = [], [], [], [], []
    for slot, (channel, set_index, tag, way, meta_tag, hit, block) in live.items():
        if not (hit or block):
            unqualified.append(slot)
            continue
        origin = origins.get(slot)
        if (origin is None or origin.accepted_edge >= edge or origin.channel != channel
                or address_key(origin.address) != (set_index, tag)):
            unbound.append(slot)
            continue
        old_set, old_tag = address_key(origin.old_address)
        matches = [(index, row) for (group, index), row in entries.items()
                   if group == old_set and row[0] == old_tag]
        if old_set != set_index or len(matches) != 1:
            unbound.append(slot)
            continue
        old_way, row = matches[0]
        if way != old_way or meta_tag != old_tag:
            unbound.append(slot)
            continue
        qualified = (slot, set_index, old_way, old_tag, origin.source, origin.accepted_edge, row[2:])
        if target_set is None:
            unpaired.append(qualified)
        elif set_index == target_set:
            same.append(qualified)
        else:
            other.append(qualified)

    ways = Counter(row[2] for row in same)
    return {
        "accepted": accepted,
        "refill": refill,
        "same": tuple(same),
        "other": tuple(other),
        "unpaired": tuple(unpaired),
        "unqualified": tuple(unqualified),
        "unbound": tuple(unbound),
        "same_ways": tuple(sorted(ways)),
        "duplicate_ways": tuple(sorted(way for way, count in ways.items() if count > 1)),
        "refill_witness": refill and bool(same) and not unbound,
    }


def sample_live(wave, edge):
    fields = ("channel", "set", "reqTag", "way", "metaTag", "dirHit", "blockRefill")
    return {
        slot: wave.bound(f"msInfo_{slot}_bits_", f"mshrCtl.io_msInfo_{slot}_bits_", fields, edge)
        for slot in range(16)
        if wave.bound(f"msInfo_{slot}_", f"mshrCtl.io_msInfo_{slot}_", ("valid",), edge)[0]
    }


def prior_stage(wave, edge, writes):
    """Identify the current S3 request from its earlier accepted input."""
    earlier = sample_request(wave, edge - 2)
    valid = wave.leaf("directory.reqValid_s3", edge)
    assert valid == bool(earlier[0] and earlier[1]), (edge, earlier, valid)
    if not valid:
        return ("bubble",)
    set_index, tag, refill, identity = wave.values(
        "directory.req_s3_", ("set", "tag", "refill", "mshrId"), edge
    )
    assert (set_index, tag, refill, identity) == (*earlier[2:4], *earlier[9:11])
    if refill:
        assert wave.leaf("directory.io_replResp_valid", edge), edge
        kind = "retry" if wave.leaf("directory.io_replResp_bits_retry", edge) else "refill"
        return (kind, set_index, tag, identity)

    actual = wave.values("directory.io_resp_", _PARENT_RESP, edge)
    assert actual[0] and actual[2] == set_index, (edge, actual)
    matches = [(way, row) for (group, way), row in prior_entries(writes, edge - 2).items()
               if group == set_index and row[0] == tag]
    assert len(matches) <= 1 and actual[1] == bool(matches), (edge, matches, actual)
    if not matches:
        return ("miss", set_index, tag)
    way, row = matches[0]
    assert (actual[3], actual[4], actual[10:]) == (tag, way, row[1]), (edge, actual, row)
    return ("hit", set_index, tag, way, *row[2:])


def multislot_occupancy_windows():
    """Search accepted 15-slot source requests and the separately held B probe."""
    from .multislot_source import (
        _MANIFEST_SHA, _PREFIXES, _ROOT, _SLICE_PATHS, _ParentWave, _digest, _source, load_multislot_history,
    )

    accepted_a, _, accepts, _, writes, _ = load_multislot_history(15, trace=False)
    manifest = _ROOT / "SHA256SUMS"
    assert _digest(manifest) == _MANIFEST_SHA
    digests = dict(tuple(reversed(line.split())) for line in manifest.read_text().splitlines())
    wave = _ParentWave(_source("15/cdp.fst", digests), _PREFIXES[0], _SLICE_PATHS[0])
    snp = "io_chi_rx_snp_"
    valid, raw = (wave.before(snp + field, 1182) for field in ("flitv", "flit"))
    address = ((raw >> 55) & ((1 << 46) - 1)) << 3
    txn_id = (raw >> 15) & 4095
    assert (valid, txn_id, (raw >> 50) & 31, address) == (1, 0x633, 7, 0x80200000)
    probe = OldWayOrigin(2, txn_id, address, 1182, address)

    a_requests = {}
    for generation, (ordinary, _, _, _, source, address) in enumerate(accepted_a):
        refill = 1078 if generation == 0 else 1236 + 8 * (generation - 1)
        for accepted in (ordinary, refill):
            assert accepts[accepted][2:4] == address_key(address)
            a_requests[accepted] = (source, address, ordinary)
    assert set(a_requests) | {1184} == set(accepts)

    reports = {}
    for edge in sorted(accepts.keys() | {1190}):
        request = sample_request(wave, edge)
        origins = {15: probe} if 1187 <= edge <= 1204 else {}
        report = classify_window(request, sample_live(wave, edge), origins, prior_entries(writes, edge), edge)
        stage = prior_stage(wave, edge, writes)
        reports[edge] = report, stage
        print("15-slot", edge, "read", request[:4], request[9:11], "generation", a_requests.get(edge),
              "S3", stage, "same/other/unpaired/unbound",
              (report["same"], report["other"], report["unpaired"], report["unbound"]))
    return reports


def historical_occupancy_control(trial, edge):
    """Sample one prior cold or warm control using the parent's pinned inputs."""
    import json

    from .cold_refill_source import _PARENT_SLICE, _PARENT_TOP, _PARENT_TRIALS, _pinned_bytes
    from .multislot_source import _ROOT, _ParentWave, _digest

    _, relative, wave_sha, events_sha = next(row for row in _PARENT_TRIALS if row[0] == trial)
    path = _ROOT.parent / relative
    history = json.loads(_pinned_bytes(path / "events.json", events_sha))
    assert _digest(path / "parent.fst") == wave_sha
    wave = _ParentWave(path / "parent.fst", _PARENT_TOP, _PARENT_SLICE, edges=history["end"] + 13)
    writes = sample_writes(wave, 12, edge + 1)
    request = sample_request(wave, edge)
    lane = "auto_inner_l1_l2_fabric_in_0_a_"
    accepted_a = [(n + 12, data[1]) for n, channel, *data in history["events"] if channel == "a"]
    link = [(n, address) for n, address in accepted_a if n <= edge and address_key(address) == request[2:4]]
    outer, address = link[-1]
    assert all(wave.before(lane + flag, outer) for flag in ("valid", "ready"))
    assert wave.before(lane + "bits_address", outer) == address
    source = wave.before(lane + "bits_source", outer)
    live = sample_live(wave, edge)
    entries = prior_entries(writes, edge)
    report = classify_window(request, live, {}, entries, edge)
    stage = prior_stage(wave, edge, writes)
    print(trial, edge, "A-generation", (source, hex(address), outer), "request", request,
          "S3", stage, "old entries", {key: row for key, row in entries.items() if key[0] == request[2]},
          "live", live, "qualification", report)
    return report, stage, entries

_HOT_PACKAGE = "directory-s3-refills-20261224"
_HOT_MANIFEST = "f5ba83880fed6b52901a026d441783e9e48131c0ae609e13a5b7d813679e41ce"
_HOT_WAVES = ("76-269-dut-83.fst", "83-309-dut-64.fst")
_HOT_ANCHORS = (137541, 137540)


def _hot_source(package, digests, filename, layer, anchor):
    import json

    from .multislot_source import _PREFIXES, _SLICE_PATHS, _ParentWave, _digest

    def read(name):
        path = package / name
        assert _digest(path) == digests[name], name
        return json.loads(path.read_bytes())

    bound = read("binding.json")[filename]
    stem = filename.split("-dut-", 1)[0]
    receipt = read(f"{stem}-receipt.json")
    manifest = read(f"{stem}-manifest.json")
    cases = read(f"{stem}-cases.json")
    case = cases["cases"][bound["node"]]
    for artifact in ("manifest.json", "cases.json"):
        assert receipt["files"][artifact] == digests[f"{stem}-{artifact}"]
    assert receipt["full_selection"] and receipt["order"] == bound["order"]
    assert receipt["seed"] == cases["requested_seed"] == 1
    assert receipt["returncode"] == cases["exitstatus"] == manifest["pytest_exitstatus"]
    assert receipt["run"] == "results/" + bound["run"]
    assert manifest["state"] == "committed" and case["status"] == "PASS"
    assert [row["path"] for row in case["waveforms"]] == [bound["source"]]
    path = package / filename
    assert path.stat().st_size == receipt["waveforms"][bound["source"]][2]
    assert _digest(path) == digests[filename] == bound["sha256"]
    wave = _ParentWave(path, _PREFIXES[layer], _SLICE_PATHS[layer], edges=None)
    rising = tuple(tick for tick in wave.rising if tick > 0)
    for clock in ("clock", "directory.clock"):
        assert tuple(tick for tick, value in wave.signals[wave.slice + clock].signal
                     if tick > 0 and value == 1) == rising, (filename, clock)
    wave.rising = rising
    edge = rising.index(anchor)
    assert rising[edge - 4:edge + 5] == tuple(range(anchor - 8, anchor + 10, 2)), filename
    return wave, edge


def _sample_feedback(wave, edge):
    from .cold_refill_source import _PARENT_REPL

    ordinary_valid = wave.leaf("directory.io_resp_valid", edge)
    repl_valid = wave.leaf("directory.io_replResp_valid", edge)
    hold = wave.leaf("directory.io_replResp_bits_validHold", edge)
    assert hold == wave.leaf("mainPipe.io_replResp_bits_validHold", edge), edge
    consumers = [slot for slot in range(16) if wave.leaf(f"mshrCtl.mshrs_{slot}.io_replResp_valid", edge)]
    ordinary = wave.values("directory.io_resp_", _PARENT_RESP, edge) if ordinary_valid else None
    replacement = wave.values("directory.io_replResp_", _PARENT_REPL, edge) if repl_valid else None
    if replacement:
        slot = replacement[4]
        assert consumers == [slot], (edge, consumers)
        assert wave.leaf("mainPipe.io_replResp_bits_set", edge) == replacement[1], edge
        keys = ("bits_tag", "bits_way", "bits_retry", *_PARENT_REPL[7:])
        assert wave.values(f"mshrCtl.mshrs_{slot}.io_replResp_", keys, edge) == (
            replacement[2], replacement[3], replacement[5], *replacement[7:]
        ), (edge, slot)
    else:
        assert not consumers, (edge, consumers)
    return ordinary, replacement, hold, consumers


def _hot_window(wave, edge, writes):
    request = sample_request(wave, edge)
    stage = prior_stage(wave, edge, writes)
    live = sample_live(wave, edge)
    report = classify_window(request, live, {}, prior_entries(writes, edge), edge)
    ordinary, replacement, hold, consumers = _sample_feedback(wave, edge)
    return {
        "tick": wave.rising[edge], "edge": edge, "read": request[:2],
        "request": request[2:] if all(request[:2]) else None,
        "s3": stage, "ordinary": ordinary, "repl": replacement, "hold": hold,
        "consumers": consumers, "write": writes.get(edge), "occupancy": report, "live": live,
    }


def _hot_readback(wave, edge, writes, targets):
    prior = {key: value for key, value in prior_entries(writes, edge - 2).items() if key[0] in targets}
    earlier_writes = [(wave.rising[n], row) for n, row in writes.items()
                      if n < edge and any(write and write[1] in targets for write in row)]
    matches = []
    for index in range(edge + 1, len(wave.rising) - 2):
        if not all(wave.leaf("directory.io_read_" + flag, index) for flag in ("valid", "ready")):
            continue
        request = sample_request(wave, index)
        if request[2] in targets and not request[9]:
            matches.append((wave.rising[index], request[2:4], prior_stage(wave, index + 2, writes)))
    print("prior target entries/writes", prior, earlier_writes[-4:])
    print("later ordinary accepts at either target set", len(matches), matches[:8])


def _hot_macro_write(wave, edge, intent):
    tag, meta = intent
    _, set_index, mask, label = tag
    assert meta[1:3] == tag[1:3] and mask.bit_count() == 1
    tag_half, way_in_half = divmod(mask.bit_length() - 1, 4)
    bank = set_index & 1
    fields = ("RW0_en", "RW0_wmode", "RW0_addr", "RW0_wmask", "RW0_wdata")
    writes = {}
    for group, halves in (("metaArray", 1), ("tagArray", 2)):
        for b in range(2):
            for h in range(halves):
                prefix = f"directory.{group}.array_{b}_{h}_0.array.array_ext."
                actual = wave.values(prefix, fields, edge)
                if actual[0] and actual[1]:
                    writes[group, b, h] = actual[2:]
    assert writes.keys() == {("metaArray", bank, 0), ("tagArray", bank, tag_half)}, (edge, writes)
    row, tag_mask, data = writes["tagArray", bank, tag_half]
    assert (row, tag_mask, (data >> (37 * way_in_half)) & ((1 << 30) - 1)) == (
        set_index >> 1, 1 << way_in_half, label
    ), (edge, writes)
    from .bundle import META_PORTS

    packed = 0
    for value, (_, width) in zip(meta[3:], META_PORTS.values(), strict=True):
        packed = (packed << width) | value
    row, meta_mask, data = writes["metaArray", bank, 0]
    assert (row, meta_mask, data >> (16 * (mask.bit_length() - 1)) & 0xFFFF) == (
        set_index >> 1, mask, packed,
    ), (edge, writes, meta)
    print("macro write", wave.rising[edge], set_index, label, mask, hex(packed))


def _chi_word(wave, pin, edge, *, step_input):
    """Read a CHI flit at its documented drive or observation phase."""
    from bisect import bisect_right

    def sample(field):
        name = pin + field
        if not step_input:
            return wave.before(name, edge)
        times, values = wave.changes(name)
        index = bisect_right(times, wave.rising[edge]) - 1
        assert index >= 0, (name, edge)
        return int(values[index])

    return sample("flitv"), sample("flit")


def _projected_dat(projection, pin, cycles):
    """Apply cumulative Step-before input changes at the exact requested cycles."""
    changes = iter(sorted((int(cycle), update) for cycle, update in projection["changes"].items()))
    pending = next(changes, None)
    state = {}
    result = {}
    for cycle in sorted(cycles):
        while pending is not None and pending[0] <= cycle:
            state.update(pending[1])
            pending = next(changes, None)
        result[cycle] = state[pin + "flitv"], state[pin + "flit"]
    return result


def _check_chi_word(wave, pin, edge, expected, *, step_input):
    actual = _chi_word(wave, pin, edge, step_input=step_input)
    assert actual == (1, expected), ("CHI fixed phase", pin, wave.rising[edge], hex(expected), actual)


def _hot_chi_generations(wave, anchor, layer, handoffs, events, projection, *, reversed_controls):
    historical_anchor = handoffs[0][3]
    assert wave.rising[anchor] == 2 * historical_anchor + (layer == 0)
    event_offset = 12
    chi = "io_chi_" if layer == 0 else "io_lcreditCHI_"
    result = []
    for _, address, _, install, _, _ in handoffs:
        reqs = [(edge + event_offset, int(raw, 16), txn)
                for edge, kind, *values in events if kind == "req"
                for raw, pa, _, txn in [values] if pa == int(address, 16)]
        assert len(reqs) == 1, (address, reqs)
        req_edge, word, txn = reqs[0]
        assert (word >> 26) & 0xFFF == txn, (address, req_edge, txn)
        dat = [(edge + event_offset, int(raw, 16)) for edge, kind, raw, *_ in events
               if kind == "dat" and req_edge < edge + event_offset < install
               and (int(raw, 16) >> 26) & 0xFFF == txn]
        assert [bits >> 79 & 3 for _, bits in dat] == [0, 2], (address, txn, dat)
        dbid = dat[0][1] >> 65 & 0xFFF
        acks = [(edge + event_offset, int(raw, 16)) for edge, kind, raw, *_ in events
                if kind == "ack" and dat[0][0] < edge + event_offset < dat[1][0]
                and (int(raw, 16) >> 26) & 0xFFF == dbid]
        assert len(acks) == 1 and dat[1][1] >> 65 & 0xFFF == dbid, (address, dat, acks)
        projection_words = _projected_dat(projection, chi + "rx_dat_", {n for n, _ in dat})
        channels = [(req_edge, "tx_req", word), *[(n, "rx_dat", x) for n, x in dat],
                    (acks[0][0], "tx_rsp", acks[0][1])]
        wires = []
        data_consume_ticks = []
        for hist, channel, expected in sorted(channels):
            edge = anchor + hist - historical_anchor
            pin = chi + channel + "_"
            # 076 dumps the input before its rising tick. CacheReplay in 083
            # sets the projection before Step, but the dump coalesces it with
            # the rising tick. The 083 TX outputs and both leaf cuts use the
            # stable pre-edge snapshot, independently of this RX input rule.
            step_input = layer == 1 and channel == "rx_dat"
            if channel == "rx_dat":
                assert projection_words[hist] == (1, expected), (address, hist, pin)
                consume = edge + 1
                fields = ("valid", "mshrId", "respInfo_chiOpcode", "respInfo_dbID", "respInfo_last")
                received = wave.values("mshrCtl.io_resps_rxdat_", fields, consume)
                slot = txn & 0xF
                last = int(hist == dat[1][0])
                assert received == (1, slot, 4, dbid, last), (address, hist, received)
                consumers = [i for i in range(16)
                             if wave.leaf(f"mshrCtl.mshrs_{i}.io_resps_rxdat_valid", consume)]
                assert consumers == [slot], (address, hist, consumers)
                assert wave.leaf(f"mshrCtl.mshrs_{slot}.io_resps_rxdat_bits_dbID", consume) == dbid
                data_consume_ticks.append(wave.rising[consume])
                if reversed_controls is not None and address == "0x81023000" and hist == dat[0][0]:
                    assert hist == 67326 and wave.rising[edge] == 134652 + (layer == 0)
                    assert projection["changes"][str(hist)][pin + "flitv"] == 1
                    times, values = wave.changes(pin + "flitv")
                    assert [pair for pair in zip(times, values) if 134652 <= pair[0] <= 134654] == [
                        (134652, 1), (134654, 0)
                    ]
                    if step_input:
                        # A different tick or TxnID must fail the same comparison.
                        reversed_controls.extend((wave, pin, edge + shift, expected, True)
                                                 for shift in (-1, 1))
                        reversed_controls.append((wave, pin, edge, expected ^ (1 << 26), True))
            _check_chi_word(wave, pin, edge, expected, step_input=step_input)
            wires.append((channel, hist, wave.rising[edge]))
        print("CHI", address, "TxnID/DBID", (txn, dbid), wires, "MSHR DAT0/DAT2", data_consume_ticks)
        req_index = anchor + req_edge - historical_anchor
        initial = []
        for edge in range(req_index - 12, req_index):
            request = sample_request(wave, edge)
            if all(request[:2]) and request[2:4] == address_key(int(address, 16)) and not request[9]:
                initial.append((edge, request))
        assert len(initial) == 1, (address, req_edge, initial)
        edge, request = initial[0]
        ordinary, replacement, _, consumers = _sample_feedback(wave, edge + 2)
        assert ordinary and ordinary[1:3] == (0, request[2]) and ordinary[6:10] == request[5:9]
        assert replacement is None and not consumers
        print("initial Directory miss", address, wave.rising[edge], request[5:9])
        result.append((address, txn, dbid, req_edge, dat[0][0], acks[0][0], dat[1][0], install))
    return result


def hot_get_s3_source_pair(reversed_controls):
    """Reconcile the first hot-get overlap at both accepted parent cuts."""
    import json

    from .multislot_source import _ROOT, _digest

    package = _ROOT.parent / _HOT_PACKAGE
    manifest = package / "SHA256SUMS"
    assert _digest(manifest) == _HOT_MANIFEST
    digests = dict(tuple(reversed(line.split())) for line in manifest.read_text().splitlines())
    directory = package.parents[1] / "inputs/rtl/Directory.sv"
    assert _digest(directory) == "15a3e83ca95aadf06db8ed172b0aabe125b7f8aab0ad36b6aabaf0983d0f41e7"

    for name in ("hot-handoff.json", "hot-get-audit.json", "hot-events.json", "hot-outer.json", "hot-inner.json"):
        assert _digest(package / name) == digests[name], name
    addresses = (0x81023000, 0x81023100)
    handoffs = [row for row in json.loads((package / "hot-handoff.json").read_bytes())
                if int(row[1], 16) in addresses]
    assert [int(row[1], 16) for row in handoffs] == list(addresses)
    events = json.loads((package / "hot-events.json").read_bytes())["events"]
    projections = [json.loads((package / f"hot-{layer}.json").read_bytes()) for layer in ("outer", "inner")]
    pairs = []
    identity_ledgers = []
    for layer, (filename, tick) in enumerate(zip(_HOT_WAVES, _HOT_ANCHORS, strict=True)):
        wave, anchor = _hot_source(package, digests, filename, layer, tick)
        print(filename, "initial rising ticks", wave.rising[:4])
        identity_ledgers.append(_hot_chi_generations(
            wave, anchor, layer, handoffs, events, projections[layer], reversed_controls=reversed_controls,
        ))
        writes = sample_writes(wave, 12, len(wave.rising))
        rows = tuple(_hot_window(wave, anchor + offset, writes) for offset in range(-2, 5))
        for offset, row in zip(range(-2, 5), rows, strict=True):
            live = row["live"]
            slots = [(slot, data[1], data[-2], data[-1]) for slot, data in live.items()
                     if data[1] in (560, 561, 872)]
            ordinary, repl = row["ordinary"], row["repl"]
            print(f"E0{offset:+}", row["tick"], row["read"], row["request"], row["s3"],
                  ordinary[1:3] + ordinary[6:10] if ordinary else None,
                  repl[1:2] + repl[3:6] + repl[8:9] if repl else None,
                  row["hold"], row["consumers"], row["write"], len(live), slots)
        for offset, generation in zip((-2, 0), identity_ledgers[-1], strict=True):
            accepted = rows[offset + 2]
            feedback = rows[offset + 4]
            request = accepted["request"]
            address, slot, *_, install = generation
            assert accepted["read"] == (1, 1) and request[:2] == address_key(int(address, 16))
            assert request[7:9] == (1, slot) and accepted["live"][slot][1:3] == request[:2]
            assert feedback["consumers"] == [slot] and feedback["s3"] == ("refill", *request[:2], slot)
            assert feedback["ordinary"][2] == request[0] and feedback["ordinary"][6:10] == request[3:7]
            assert feedback["repl"][1] == request[0] and feedback["repl"][4] == slot and feedback["hold"]
            assert feedback["edge"] == anchor + install - handoffs[0][3]
            assert feedback["write"][0][1] == request[0] and feedback["write"][0][3] == request[1]
            _hot_macro_write(wave, feedback["edge"], feedback["write"])
            bubble = rows[offset + 5]
            assert bubble["read"] == (0, 1) and bubble["s3"] == ("bubble",)
            assert bubble["ordinary"] is bubble["repl"] is bubble["write"] is None
            assert bubble["hold"] and not bubble["consumers"]
        assert all(not row["occupancy"]["same_ways"] and not row["occupancy"]["unbound"] for row in rows)
        _hot_readback(wave, anchor, writes, {560, 561})
        pairs.append(rows)

    assert identity_ledgers[0] == identity_ledgers[1]
    for outer, inner in zip(*pairs, strict=True):
        for key in ("read", "request", "s3", "hold", "consumers", "write"):
            assert outer[key] == inner[key], (outer["tick"], inner["tick"], key)
    return tuple(pairs)


_LATER_S3_WINDOWS = {
    "hot": (
        (68777, "0x810b6c00", "0x810b6f00"),
        (68808, "0x810b6e00", "0x810b6b00"),
    ),
    "burst": ((67781, "0x81023000", "0x81022f00"),),
}


def _later_ordinary_reads(wave, writes, installs):
    """Search after each installation, distinguishing same-set from same-address requests."""
    sets = {key[0] for key in installs}
    counts = {set_index: 0 for set_index in sets}
    readbacks = []
    for edge in range(min(installs.values()) + 1, len(wave.rising)):
        if not all(wave.leaf("directory.io_read_" + flag, edge) for flag in ("valid", "ready")):
            continue
        request = sample_request(wave, edge)
        key = request[2:4]
        if request[9] or key[0] not in sets:
            continue
        counts[key[0]] += 1
        if key in installs and edge > installs[key]:
            if edge + 2 >= len(wave.rising):
                readbacks.append((wave.rising[edge], ("response outside source trace",), ()))
                continue
            stage = prior_stage(wave, edge + 2, writes)
            response, replacement, _, consumers = _sample_feedback(wave, edge + 2)
            assert response[6:10] == request[5:9] and replacement is None and not consumers
            readbacks.append((wave.rising[edge], stage, response[10:] if stage[0] == "hit" else ()))
    return counts, readbacks


def _later_s3_window(wave, e0, generations, writes):
    rows = {offset: _hot_window(wave, e0 + offset, writes) for offset in range(-2, 5)}
    installs = {}
    for offset, (address, slot, *_) in zip((-2, 0), generations, strict=True):
        accept, feedback = rows[offset], rows[offset + 2]
        key = address_key(int(address, 16))
        request = accept["request"]
        assert accept["read"] == (1, 1) and request[:2] == key and request[7:9] == (1, slot)
        assert accept["live"][slot][1:3] == key
        assert feedback["s3"] == ("refill", *key, slot) and feedback["consumers"] == [slot]
        assert feedback["ordinary"][2] == key[0] and feedback["ordinary"][6:10] == request[3:7]
        assert feedback["repl"][1] == key[0] and feedback["repl"][4] == slot and feedback["hold"]
        tag, meta = feedback["write"]
        assert tag[1] == meta[1] == key[0] and tag[3] == key[1]
        _hot_macro_write(wave, feedback["edge"], (tag, meta))
        prior = prior_entries(writes, accept["edge"])
        prior_writes = [(wave.rising[n], pair) for n, pair in writes.items() if n < accept["edge"]
                        and any(write and write[1] == key[0] for write in pair)]
        print("install", address, slot, accept["tick"], feedback["tick"], request[3:7], meta[3:],
              "prior write", prior_writes[-1:], "prior entries",
              [(way, entry) for (group, way), entry in prior.items() if group == key[0]])
        installs[key] = feedback["edge"]
        bubble = rows[offset + 3]
        assert bubble["read"] == (0, 1) and bubble["s3"] == ("bubble",)
        assert bubble["ordinary"] is bubble["repl"] is bubble["write"] is None
        assert bubble["hold"] and not bubble["consumers"]
    for row in rows.values():
        report = row["occupancy"]
        request = row["request"]
        print("window", row["tick"], row["read"], (*request[:2], *request[7:9]) if request else None,
              row["s3"], row["hold"], row["consumers"], len(row["live"]),
              report["same_ways"], report["unbound"])
    readbacks = _later_ordinary_reads(wave, writes, installs)
    print("ordinary reads after install", readbacks)
    return rows, readbacks


def later_s3_source_pairs(trace):
    """Audit later hot-get or burst overlaps and scan for observable target readback."""
    import json

    from .multislot_source import _ROOT, _digest

    package = _ROOT.parent / _HOT_PACKAGE
    manifest = package / "SHA256SUMS"
    assert _digest(manifest) == _HOT_MANIFEST
    digests = dict(tuple(reversed(line.split())) for line in manifest.read_text().splitlines())

    def read(name):
        path = package / name
        assert _digest(path) == digests[name], name
        return json.loads(path.read_bytes())

    if trace == "hot":
        filenames = _HOT_WAVES
        handoffs = read("hot-handoff.json")
    else:
        filenames = ("76-269-dut-82.fst", "83-309-dut-74.fst")
        handoffs = read("burst-bound.json")["handovers"]
    e0_hist, _, _ = _LATER_S3_WINDOWS[trace][0]
    events = read(f"{trace}-events.json")["events"]
    pairs = []
    for layer, (filename, cut) in enumerate(zip(filenames, ("outer", "inner"), strict=True)):
        projection = read(f"{trace}-{cut}.json")
        wave, e0 = _hot_source(package, digests, filename, layer, 2 * e0_hist + (layer == 0))
        writes = sample_writes(wave, 12, len(wave.rising))
        windows = []
        for cycle, previous, current in _LATER_S3_WINDOWS[trace]:
            selected = sorted((row for row in handoffs if row[1] in (previous, current)), key=lambda row: row[3])
            assert [row[1] for row in selected] == [previous, current]
            assert [row[3] for row in selected] == [cycle, cycle + 2]
            edge = e0 + cycle - e0_hist
            generations = _hot_chi_generations(wave, edge, layer, selected, events, projection,
                                               reversed_controls=None)
            windows.append(_later_s3_window(wave, edge, generations, writes))
        pairs.append(windows)
    for (outer, outer_reads), (inner, inner_reads) in zip(*pairs, strict=True):
        for offset in outer:
            for key in ("read", "request", "s3", "hold", "consumers", "write", "occupancy"):
                assert outer[offset][key] == inner[offset][key], (offset, key)
        assert outer_reads[0] == inner_reads[0]
        assert [(tick - 1, *row) for tick, *row in outer_reads[1]] == [
            (tick, *row) for tick, *row in inner_reads[1]
        ]
