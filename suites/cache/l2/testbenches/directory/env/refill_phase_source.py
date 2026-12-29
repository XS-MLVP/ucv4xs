"""Check the historical refill phase controls without running or crediting a DUT."""

from collections import Counter
from hashlib import sha256
import json

from suites.cache.l2.testbenches.directory.transactions import PREFETCH_SOURCE8_LOOKUP, Read

from .multislot_source import _PREFIXES, _ROOT, _SLICE_PATHS, _ParentWave, _digest
from .occupancy_source import (
    _check_chi_word,
    _hot_macro_write,
    _hot_window,
    _later_ordinary_reads,
    _sample_feedback,
    address_key,
    prior_entries,
    sample_live,
    sample_request,
    sample_writes,
)

_PACKAGE = _ROOT.parent / "directory-refill-phase-20261224"
_MANIFEST = "f999239fe3afa80910e549ed6814a87b747d4c21e10818d87a647bce3ee2bbb5"
_TARGET = 0x81023100
_NEIGHBOR = 0x81023000
_ANCHORS = {"many2": 137043, "many5": 137081, "many3": 137081}
_EVENT_OFFSET = 12


def _read_log(history):
    """Resolve recycled TxnIDs and DBIDs to unique address generations."""
    demand = [0x81000000 + 64 * j for j in range(2216)]
    demand += [0x810B6000 + 64 * j for j in range(28)]
    prefetch = [*range(0x81022E00, 0x81023200, 64), *range(0x810B6800, 0x810B6F00, 64)]
    indexes = {address: i for i, address in enumerate(prefetch)}
    events = history["events"]
    assert history["completed"] == len(demand) == 2244
    assert history["requests"] == len(demand) + len(prefetch) == 2288
    assert len(set(demand) | set(prefetch)) == 2288
    assert [row[2:] for row in events if row[1] == "a"] == [
        [i, address, address + 0x7F80000000] for i, address in enumerate(demand)
    ]
    for kind in ("e", "c"):
        assert [row[2] for row in events if row[1] == kind] == list(range(len(demand)))
    assert all(a[0] <= b[0] for a, b in zip(events, events[1:]))

    requests, data, acks = {}, {}, {}
    live, dbids, tails = {}, {}, []
    for cycle, event, *fields in events:
        if event == "req":
            raw, address, opcode, txn = fields
            word = int(raw, 16)
            assert ((word >> 72) & ((1 << 48) - 1), (word >> 62) & 127, (word >> 26) & 4095) == (
                address, opcode, txn
            )
            assert opcode == 38 and txn not in live and address not in requests
            live[txn] = address
            requests[address] = (cycle, word, txn)
            data[address] = []
        elif event == "dat":
            word = int(fields[0], 16)
            txn = (word >> 26) & 4095
            dbid = (word >> 65) & 4095
            beat = (word >> 79) & 3
            address = live[txn]
            beats = data[address]
            assert (word >> 49) & 15 == 4 and beat == 2 * len(beats)
            assert (word >> 130) & ((1 << 256) - 1) == 0
            if not beats:
                assert dbid not in dbids
                dbids[dbid] = address
            else:
                assert (beats[0][1] >> 65) & 4095 == dbid and cycle > beats[0][0]
                del live[txn]
                if address in indexes:
                    tails.append([cycle, txn, indexes[address], hex(address)])
            beats.append((cycle, word))
        elif event == "ack":
            word = int(fields[0], 16)
            assert (word >> 38) & 31 == 2
            address = dbids.pop((word >> 26) & 4095)
            assert address not in acks
            acks[address] = (cycle, word)

    assert not live and not dbids and requests.keys() == acks.keys() == set(demand + prefetch)
    start = tails[0][0]
    assert len(tails) == len({row[1] for row in tails}) == len(prefetch) == 44
    assert [row[0] for row in tails] == list(range(start, start + len(prefetch)))
    assert all(len(data[address]) == 2 for address in requests)
    assert all(requests[address][0] < data[address][0][0] < start for address in prefetch)
    prefix = [row for row in events if row[0] < start]
    digest = sha256(json.dumps(prefix).encode()).hexdigest()
    return requests, data, acks, tails, prefix, digest


def _macro_accesses(wave, edge):
    accesses = {}
    for group, halves in (("metaArray", 1), ("tagArray", 2)):
        for bank in range(2):
            for half in range(halves):
                path = f"directory.{group}.array_{bank}_{half}_0.array.array_ext."
                prefix = ("RW0_en", "RW0_wmode", "RW0_addr", "RW0_wmask")
                row = wave.values(path, prefix, edge)
                if row[0]:
                    accesses[group, bank, half] = row
    return accesses


def source8_first_lookup():
    """Bind the exact ordinary leaf stimulus to one previously audited generation."""
    manifest = _PACKAGE / "SHA256SUMS"
    assert _digest(manifest) == _MANIFEST
    digests = dict(tuple(reversed(line.split())) for line in manifest.read_text().splitlines())
    name = "many2-parent.fst"
    path = _PACKAGE / name
    assert _digest(path) == digests[name]
    wave = _ParentWave(path, _PREFIXES[0], _SLICE_PATHS[0], edges=None)
    accept_tick, clear_tick = 134871, 943
    e0 = wave.rising.index(accept_tick)
    clear = wave.rising.index(clear_tick)
    assert wave.rising[e0 - 1:e0 + 4] == tuple(range(accept_tick - 2, accept_tick + 8, 2))
    set_index, tag = address_key(_TARGET)
    assert sample_request(wave, e0) == (
        1, 1, set_index, tag, 255, *PREFETCH_SOURCE8_LOOKUP, 0, 0, 0, 0
    )
    assert _macro_accesses(wave, clear)["metaArray", 1, 0] == (1, 1, 280, 255)
    assert wave.leaf("directory.metaArray.array_1_0_0.array.array_ext.RW0_wdata", clear) == 0
    return Read(set_index, tag, PREFETCH_SOURCE8_LOOKUP)


def _check_ordinary_consumer(wave, edge, response):
    assert wave.values("mainPipe.io_dirResp_s3_", ("hit", "set", "tag", "way"), edge) == response[1:5]


def _check_generation(wave, address, handoff, ledger, writes):
    requests, data, acks = ledger
    req, word, txn = requests[address]
    source = "sinkA.io_prefetchReq_"
    bank, _, entrance, hint, pop, arbiter = handoff
    assert bank == 0 and entrance < req + _EVENT_OFFSET < hint and hint <= pop < arbiter
    assert wave.values(source, ("valid", "ready", "bits_pfSource"), entrance) == (1, 1, 8)
    tag, set_index = wave.values(source, ("bits_tag", "bits_set"), entrance)
    assert (tag << 16) | (set_index << 6) == address

    _check_chi_word(wave, "io_chi_tx_req_", req + _EVENT_OFFSET, word, step_input=False)
    ack_cycle, ack_word = acks[address]
    _check_chi_word(wave, "io_chi_tx_rsp_", ack_cycle + _EVENT_OFFSET, ack_word, step_input=False)
    slot = _ordinary_txreq_slot(word, 0, address)
    _check_slot_data(wave, slot, address, data[address])

    key = address_key(address)
    first = [edge for edge in range(entrance, req + _EVENT_OFFSET)
             if (request := sample_request(wave, edge))[:2] == (1, 1)
             and request[2:4] == key and not request[9]]
    assert len(first) == 1, (address, first)
    initial = sample_request(wave, first[0])
    ordinary, replacement, _, consumers = _sample_feedback(wave, first[0] + 2)
    assert ordinary and ordinary[1:3] == (0, key[0]) and ordinary[6:10] == initial[5:9]
    assert replacement is None and not consumers
    _check_ordinary_consumer(wave, first[0] + 2, ordinary)
    assert not any(set_index == key[0] for set_index, _ in prior_entries(writes, first[0]))

    accepted, feedback = hint - 2, hint
    actual = sample_request(wave, accepted)
    assert actual[:4] == (1, 1, *key) and actual[9:11] == (1, slot)
    row = _hot_window(wave, feedback, writes)
    assert row["s3"] == ("refill", *key, slot) and row["consumers"] == [slot]
    assert row["repl"][1] == key[0] and row["repl"][4:6] == (slot, 0)
    assert row["ordinary"][2] == key[0] and row["ordinary"][6:10] == actual[5:9]
    assert row["hold"] and wave.leaf("directory.io_retryFastFwd", accepted + 1) == 0
    _check_ordinary_consumer(wave, feedback, row["ordinary"])
    tag, meta = row["write"]
    assert tag[1:4:2] == key and meta[1:3] == tag[1:3] and meta[4] != 0
    _hot_macro_write(wave, feedback, (tag, meta))
    phases = tuple(wave.rising[cycle + _EVENT_OFFSET]
                   for cycle in (req, data[address][0][0], ack_cycle, data[address][1][0]))
    print(hex(address), "slot/TxnID/DBID", (slot, txn, (data[address][0][1] >> 65) & 4095),
          "REQ/DAT0/ACK/DAT2", phases, "first", (wave.rising[first[0]], initial[5:9]),
          "accept", (wave.rising[accepted], actual[5:11]), "feedback/way", (wave.rising[feedback], row["repl"][3]),
          "meta", meta[3:])
    return first[0], accepted, feedback, slot, tag[2]


def _check_window(wave, anchor, writes, target):
    for edge in range(anchor - 2, anchor + 5):
        row = _hot_window(wave, edge, writes)
        req = sample_request(wave, edge)
        active_writes = tuple((group, bank, half, address, mask)
                              for (group, bank, half), (_, mode, address, mask) in _macro_accesses(wave, edge).items()
                              if mode)
        stage = row["s3"][1:] if row["s3"][0] == "refill" else row["s3"][0]
        read = (*req[:4], *req[9:11]) if req[0] else req[:2]
        print(row["tick"], read, stage, row["hold"], row["consumers"], active_writes)
        if edge in (anchor - 1, anchor):
            print("slots", [(slot, data[1], data[-2], data[-1]) for slot, data in row["live"].items()])
        if edge == anchor:
            assert row["live"][target[3]][1:3] == address_key(_TARGET)
            assert not row["occupancy"]["unbound"] and not row["occupancy"]["same_ways"]
        if edge == target[2] + 1:
            assert not row["repl"] and not row["consumers"] and row["hold"]
            assert not any(write and write[1] == address_key(_TARGET)[0] for write in (row["write"] or ()))
    return _hot_window(wave, anchor, writes)["s3"]


def refill_phase_sources():
    """Bind prefix identity and compare three physically distinct source windows."""
    manifest = _PACKAGE / "SHA256SUMS"
    assert _digest(manifest) == _MANIFEST
    digests = dict(line.split()[::-1] for line in manifest.read_text().splitlines())
    prefixes, hashes, observed, builds = {}, {}, {}, set()

    print("windows: tick, read(valid/ready/set/tag/refill/ID), S3, hold, consumers, macro writes")
    for trial, tick in _ANCHORS.items():
        def file(name):
            relative = f"{trial}-{name}"
            path = _PACKAGE / relative
            assert _digest(path) == digests[relative], relative
            return path

        history = json.loads(file("events.json").read_bytes())
        audit = json.loads(file("audit.json").read_bytes())
        handoffs = {int(row[1], 16): row for row in json.loads(file("handoff.json").read_bytes())}
        reqs, data, acks, tails, prefix, digest = _read_log(history)
        assert tails == audit["tail_cy_tx_index_addr"] and [row[2] for row in tails] == audit["order"]
        assert handoffs.keys() == {int(row[3], 16) for row in tails}
        assert digest == audit["prefix_sha"]
        prefixes[trial], hashes[trial] = prefix, digest
        builds.add(history["build"])

        wave = _ParentWave(file("parent.fst"), _PREFIXES[0], _SLICE_PATHS[0], edges=history["end"] + 13)
        assert [edge for edge in range(len(wave.rising)) if wave.before("reset", edge)] == list(range(6))
        reset_edge, anchor = 943 // 2, tick // 2
        assert wave.rising[reset_edge] == 943 and wave.rising[anchor] == tick
        reset = _macro_accesses(wave, reset_edge)
        assert reset["metaArray", 1, 0] == (1, 1, 280, 255)
        reset_data = wave.leaf("directory.metaArray.array_1_0_0.array.array_ext.RW0_wdata", reset_edge)
        assert not any((reset_data >> (16 * way + 13)) & 3 for way in range(8))
        writes = sample_writes(wave, 6, len(wave.rising))
        if trial == "many2":
            print("prefix event counts", dict(Counter(row[1] for row in prefix)))
        print(trial, "prefix", (tails[0][0], len(prefix), digest),
              "first tail indexes", [row[2] for row in tails[:6]], "reset", reset, hex(reset_data))
        target, neighbor = (_check_generation(wave, address, handoffs[address], (reqs, data, acks), writes)
                            for address in (_TARGET, _NEIGHBOR))
        assert wave.rising[target[0]] == 134871 and target[1] == anchor
        key = address_key(_TARGET)
        old_writes = [(wave.rising[edge], row) for edge, row in writes.items()
                      if edge < anchor and any(item and item[1] == key[0] for item in row)]
        entries = {position: row for position, row in prior_entries(writes, anchor).items() if position[0] == key[0]}
        print("earlier target-set writes", old_writes, "old live lines", entries)
        assert not entries
        assert [(tick, meta[2], meta[4]) for tick, (_, meta) in old_writes] == [(943, 255, 0)]
        stage = _check_window(wave, anchor, writes, target)
        if trial == "many3":
            stalled = sample_request(wave, anchor - 1)
            assert stalled == (1, 0, *sample_request(wave, anchor)[2:])
            following = _hot_window(wave, anchor + 1, writes)
            assert following["s3"] == ("bubble",) and following["repl"] is None and not following["consumers"]
        else:
            assert sample_request(wave, anchor - 1)[0] == 0
        readbacks = _later_ordinary_reads(wave, writes, {key: target[2], address_key(_NEIGHBOR): neighbor[2]})
        print("post-install ordinary/readbacks", readbacks)
        fixed_tick = 137043
        fixed_edge = fixed_tick // 2
        fixed = _hot_window(wave, fixed_edge, writes)
        print("same tick", fixed_tick, fixed["read"], fixed["request"], fixed["s3"],
              "slot/sets", [(slot, data[1]) for slot, data in fixed["live"].items()])
        observed[trial] = (stage, target[4], neighbor[2])
    assert len(builds) == 1 and len(set(hashes.values())) == 1
    assert prefixes["many2"] == prefixes["many5"] == prefixes["many3"]
    assert observed["many2"][0][:3] == ("refill", *address_key(_NEIGHBOR))
    assert observed["many2"][2] == _ANCHORS["many2"] // 2
    assert observed["many3"][0] == observed["many5"][0] == ("bubble",)
    return observed


def _ordinary_txreq_slot(word, expected_slice, address):
    txn_id = (word >> 26) & 0xFFF
    mmio, slice_id, stash, slot = txn_id >> 11, (txn_id >> 9) & 3, (txn_id >> 8) & 1, txn_id & 0xFF
    assert (mmio, stash, slice_id) == (0, 0, expected_slice), ("ordinary TXREQ class", txn_id)
    assert ((word >> 72) & ((1 << 48) - 1), (word >> 62) & 127) == (address, 0x26)
    assert ((address >> 6) & 3) == expected_slice and slot < 16, ("slice or slot range", txn_id)
    return slot


def _check_slot_data(wave, slot, address, beats):
    for cycle, word in beats:
        edge = cycle + _EVENT_OFFSET
        _check_chi_word(wave, "io_chi_rx_dat_", edge, word, step_input=False)
        received = wave.values("mshrCtl.io_resps_rxdat_", (
            "valid", "mshrId", "respInfo_chiOpcode", "respInfo_dbID", "respInfo_last"
        ), edge + 1)
        assert received == (1, slot, 4, (word >> 65) & 4095, (word >> 80) & 1), (address, edge, received)
        assert wave.leaf(f"mshrCtl.mshrs_{slot}.io_resps_rxdat_valid", edge + 1), (slot, edge)
    return beats[-1][0] + _EVENT_OFFSET + 1


def _slot_generation(wave, slot, address, bound_at, entrance, tx_edge):
    ctl = f"mshrCtl.io_msInfo_{slot}_"
    core = f"mshrCtl.mshrs_{slot}.io_"
    alloc = core + "alloc_valid"
    allocation_fields = ("channel", "opcode", "reqSource", "set", "tag")
    set_index, tag = address_key(address)
    candidates = [edge for edge in range(entrance, tx_edge)
                  if wave.leaf(alloc, edge)]
    assert len(candidates) == 1, ("allocation", slot, address, [wave.rising[n] for n in candidates])
    allocated = candidates[0]
    first = allocated - 2
    assert sample_request(wave, first) == (1, 1, set_index, tag, 255, 1, 5, 8, 0, 0, 0, 0, 0), (
        "ordinary accepted", slot, address, wave.rising[first], sample_request(wave, first)
    )
    observed = wave.values(core + "alloc_bits_task_", allocation_fields, allocated)
    assert observed == (1, 5, 8, set_index, tag), ("allocation payload", slot, address, observed)
    normal, replacement, _, _ = _sample_feedback(wave, allocated)
    assert normal and normal[1:3] == (0, set_index) and not replacement
    _check_ordinary_consumer(wave, allocated, normal)
    _require_live_generation(wave, slot, address, allocated, bound_at)

    permission = ("willFree", "needRelease", "isAcqOrPrefetch", "isPrefetch", "w_grantfirst",
                  "w_grantlast", "w_grant", "s_release", "s_refill", "w_releaseack",
                  "w_replResp", "w_rprobeacklast")
    state = dict(zip(permission, wave.values(ctl + "bits_", permission, bound_at), strict=True))
    live = sample_live(wave, bound_at)[slot]
    assert live[:3] == (1, set_index, tag)
    for field in ("dirHit", "way", "blockRefill"):
        producer = wave.leaf(core + "msInfo_bits_" + field, bound_at)
        assert producer == wave.leaf(ctl + "bits_" + field, bound_at), (slot, field)
    release_history = tuple(wave.leaf(ctl + "bits_s_release", edge) for edge in range(bound_at - 2, bound_at + 1))
    assert live[-1] == int(not all(release_history)), ("release history", slot, release_history)
    return first, allocated, live, state, release_history


def _require_live_generation(wave, slot, address, allocated, bound_at):
    ctl = f"mshrCtl.io_msInfo_{slot}_"
    alloc = f"mshrCtl.mshrs_{slot}.io_alloc_valid"
    set_index, tag = address_key(address)
    assert allocated < bound_at and wave.leaf(alloc, allocated), ("same generation", slot, allocated, bound_at)
    for edge in range(allocated + 1, bound_at + 1):
        row = wave.values(ctl, ("valid", "bits_set", "bits_reqTag"), edge)
        assert row == (1, set_index, tag) and not wave.leaf(alloc, edge), (
            "same generation", slot, hex(address), wave.rising[edge], row
        )
    if bound_at > allocated + 1:
        assert not any(wave.leaf(ctl + "bits_willFree", edge)
                       for edge in range(allocated + 1, bound_at)), ("early free", slot, allocated, bound_at)


def _txreq_slice_handshake(wave, word, address, slot, start, external):
    cut = "io_out_tx_req_"
    fields = ("valid", "ready", "bits_addr", "bits_opcode", "bits_txnID")
    local = "mshrCtl.io_toTXREQ_"
    set_index, tag = address_key(address)
    compact = (tag << 16) | (set_index << 6)
    local_row = (1, 1, compact, (word >> 62) & 127, slot)
    local_edges = [edge for edge in range(start, external + 1)
                   if wave.values(local, fields, edge) == local_row]
    assert len(local_edges) == 1, ("MSHR TXREQ handshake", slot, address, local_edges)
    fired = [edge for edge in range(local_edges[0], external + 1)
             if wave.values(cut, fields, edge) == (1, 1, address, local_row[3], slot)]
    assert len(fired) == 1, ("slice 0 TXREQ handshake", slot, address, local_edges, fired)
    return local_edges[0], fired[0]


def _check_refill_enqueue(wave, slot, address, finished, accepted):
    set_index, tag = address_key(address)
    fields = ("valid", "ready", "bits_channel", "bits_opcode", "bits_reqSource", "bits_mshrId",
              "bits_set", "bits_tag", "bits_dsWen", "bits_replTask", "bits_denied", "bits_mshrRetry")
    desired = (1, 1, 1, 2, 8, slot, set_index, tag, 1, 1, 0, 0)
    matches = [edge for edge in range(finished + 1, accepted)
               if wave.values("reqArb.io_mshrTask_", fields, edge) == desired]
    assert len(matches) == 1, ("refill enqueue", slot, address, finished, accepted, matches)
    edge = matches[0]
    assert wave.values("mshrCtl.io_mshrTask_", fields, edge) == desired
    ctl = f"mshrCtl.io_msInfo_{slot}_bits_"
    assert wave.values(ctl, ("w_grantlast", "w_grant", "w_replResp", "dirHit"), edge) == (1, 1, 0, 0)
    return edge


def _slot_trace(trial):
    manifest = _PACKAGE / "SHA256SUMS"
    assert _digest(manifest) == _MANIFEST
    digests = dict(line.split()[::-1] for line in manifest.read_text().splitlines())

    def source(suffix):
        name = f"{trial}-{suffix}"
        path = _PACKAGE / name
        assert _digest(path) == digests[name], name
        return path

    history = json.loads(source("events.json").read_bytes())
    handoffs = {int(row[1], 16): row for row in json.loads(source("handoff.json").read_bytes()) if row[0] == 0}
    requests, data, acks, *_ = _read_log(history)
    wave = _ParentWave(source("parent.fst"), _PREFIXES[0], _SLICE_PATHS[0], edges=history["end"] + 13)
    return wave, handoffs, requests, data, acks


def refill_slot_generations(wrong_inputs):
    """Bind the nine live slots to real allocation, request, and consumer events."""

    package = _ROOT.parent / "request-buffer-slot-id-20261224"
    manifest = package / "SHA256SUMS"
    assert _digest(manifest) == "11b11cd2851d411d8f0cd36784fefef7a15da90fe37b91c03d37999658429303"
    for digest, name in map(str.split, manifest.read_text().splitlines()):
        assert _digest(package / name) == digest, name

    wave, handoffs, requests, data, acks = _slot_trace("many2")
    anchor = wave.rising.index(_ANCHORS["many2"])
    writes = sample_writes(wave, 6, len(wave.rising))
    active = sample_live(wave, anchor)
    assert tuple(active) == tuple(range(3, 12))
    candidates = {}
    for address, (bank, _, entrance, *_timing) in handoffs.items():
        assert bank == 0
        cycle, word, _ = requests[address]
        tx_edge = cycle + _EVENT_OFFSET
        slot = _ordinary_txreq_slot(word, 0, address)
        if (slot in active and address_key(address) == active[slot][1:3]
                and tx_edge < anchor):
            assert slot not in candidates
            candidates[slot] = (address, entrance, tx_edge, word)
    assert candidates.keys() == active.keys()

    for slot, (address, entrance, tx_edge, word) in sorted(candidates.items()):
        tag, set_index = wave.values("sinkA.io_prefetchReq_", ("bits_tag", "bits_set"), entrance)
        assert wave.values("sinkA.io_prefetchReq_", ("valid", "ready", "bits_pfSource"), entrance) == (1, 1, 8)
        assert (tag << 16) | (set_index << 6) == address
        _check_chi_word(wave, "io_chi_tx_req_", tx_edge, word, step_input=False)
        first, allocated, live, state, release_history = _slot_generation(
            wave, slot, address, anchor, entrance, tx_edge
        )
        local, slice_fire = _txreq_slice_handshake(wave, word, address, slot, allocated, tx_edge)
        last_dat = _check_slot_data(wave, slot, address, data[address])
        assert state["willFree"] == 0 and state["w_replResp"] == 0
        assert state["w_grantlast"] == (last_dat < anchor)
        print("slot", slot, hex(address), "A5/alloc/local/slice/link/lastDAT",
              tuple(wave.rising[n] for n in (first, allocated, local, slice_fire, tx_edge, last_dat)),
              "channel/set/tag/way/metaTag/dirHit/blockRefill", live, "permissions", state,
              "s_release history", release_history)

        if address in (_NEIGHBOR, _TARGET):
            _, accept, feedback, actual_slot, _ = _check_generation(
                wave, address, handoffs[address], (requests, data, acks), writes
            )
            assert (accept, feedback, actual_slot) == (
                (anchor - 2, anchor, 3) if address == _NEIGHBOR else (anchor, anchor + 2, 4)
            )
            enqueue = _check_refill_enqueue(wave, slot, address, last_dat, accept)
            _require_live_generation(wave, slot, address, allocated, feedback)
            for edge in (accept - 1, feedback + 1):
                assert slot not in _sample_feedback(wave, edge)[3], (slot, wave.rising[edge])
            print("refill enqueue/accept/feedback", slot, tuple(wave.rising[n] for n in (enqueue, accept, feedback)))

        if address == _TARGET:
            wrong_inputs.extend((
                ("same generation", _require_live_generation, (wave, slot, _NEIGHBOR, allocated, anchor)),
                ("ordinary TXREQ class", _ordinary_txreq_slot, (word ^ (1 << 35), 0, address)),
            ))

    control, handoffs, requests, data, _ = _slot_trace("many3")
    accepted = control.rising.index(_ANCHORS["many3"])
    cycle, raw, _ = requests[_TARGET]
    slot = _ordinary_txreq_slot(raw, 0, _TARGET)
    tx_edge = cycle + _EVENT_OFFSET
    _check_chi_word(control, "io_chi_tx_req_", tx_edge, raw, step_input=False)
    _, allocated, _, _, _ = _slot_generation(control, slot, _TARGET, accepted, handoffs[_TARGET][2], tx_edge)
    blocked = accepted - 1
    actual = sample_request(control, accepted)
    assert actual == (1, 1, *address_key(_TARGET), 255, 1, 2, 8, 1, 1, slot, 0, 0)
    assert sample_request(control, blocked) == (1, 0, *actual[2:])
    assert slot not in _sample_feedback(control, blocked + 2)[3]
    assert _sample_feedback(control, accepted + 2)[3] == [slot]
    assert slot not in _sample_feedback(control, accepted + 3)[3]
    assert data[_TARGET][-1][0] + _EVENT_OFFSET + 1 < blocked
    print("many3 allocation, blocked, accepted, no feedback, feedback, no duplicate",
          tuple(control.rising[n] for n in (allocated, blocked, accepted,
                                          blocked + 2, accepted + 2, accepted + 3)), "slot", slot)
