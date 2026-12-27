"""Audit the archived four-bank captures and project their isolated H windows."""

from collections import Counter, deque
import csv
from dataclasses import dataclass
from hashlib import sha256
import json
from functools import cache

from suites.cache.l2.testbenches.grant_buffer.transactions import Address, CycleIntent, MainPipeTask, Opcode, PipeStage, ResponseFields

from .bundle import PORTS
from .driver import encode_task
from .parent_h_trace import (
    _LEAF_SHA, _PARENT, _WORKSPACE, _capture_signals, _check_digest,
)


_CAPTURE = _WORKSPACE / "operator_inputs" / "h-multibank-20261217"
_HOT = _WORKSPACE / "operator_inputs" / "h-hot8-20261218"
_HOT_CONTROL = _WORKSPACE / "operator_inputs" / "h-48-20261218"
_HOT_WINDOW = range(68658, 68696)
_PORTS = _WORKSPACE / "inputs" / "rtl2spec" / "evidence" / "ports.csv"
_WINDOW = range(68500, 68656)
_BANK = 1
_PEAKS = {"many2": 0, "many3": 3, "many5": 5}


@dataclass(frozen=True)
class HWindow:
    intents: tuple
    parent_edges: tuple


def _check_transfer_log(capture, before, clock, *, demands=2244, start=68500):
    data = json.loads((capture / "events.json").read_bytes())
    events = data["events"]
    demand = [0x81000000 + i * 64 for i in range(2216)]
    demand += [0x810b6000 + i * 64 for i in range(demands - 2216)]
    prefetch = list(range(0x81022e00, 0x81023200, 64))
    prefetch += [0x810b6800 + i * 64 for i in range(demands - 2216)]
    assert data["completed"] == len(demand) == demands
    assert data["end"] + 13 == len(clock)
    assert data["requests"] == len(demand) + len(prefetch)
    assert [row[2:] for row in events if row[1] == "a"] == [
        [index, address, address + 0x7f80000000] for index, address in enumerate(demand)
    ]
    for kind in ("e", "c"):
        assert [row[2] for row in events if row[1] == kind] == list(range(len(demand)))

    _check_demand_traffic(before, clock, events, demand)

    # At the actual CHI boundary, bind each completion beat to a live REQ and DBID.
    # No outstanding transaction may survive the recorded CompAck history.
    chi = {
        "req": "io_chi_tx_req_flit",
        "dat": "io_chi_rx_dat_flit",
        "ack": "io_chi_tx_rsp_flit",
    }
    for kind, pin in chi.items():
        raw = [(tick // 2 - 12, before(pin, tick))
               for tick in clock[12:] if before(pin + "v", tick)]
        assert raw == [(row[0], int(row[2], 16)) for row in events if row[1] == kind]

    live, awaiting_ack, requested, acknowledged, tails = {}, {}, set(), set(), []
    for cy, kind, *fields in events:
        if kind == "req":
            raw_req, addr, op, txn = fields
            word = int(raw_req, 16)
            assert (addr, op, txn) == (word >> 72 & ((1 << 48) - 1), word >> 62 & 127,
                                       word >> 26 & 4095)
            assert op == 0x26 and addr not in requested and txn not in live
            live[txn] = (addr, None)
            requested.add(addr)
        elif kind == "dat":
            word = int(fields[0], 16)
            txn, dbid, beat = word >> 26 & 4095, word >> 65 & 4095, word >> 79 & 3
            addr, first = live[txn]
            assert word >> 49 & 15 == 4 and word >> 130 & ((1 << 256) - 1) == 0
            if first is None:
                assert beat == 0 and dbid not in awaiting_ack
                live[txn] = addr, dbid
                awaiting_ack[dbid] = addr
            else:
                assert beat == 2 and dbid == first
                del live[txn]
                if addr in prefetch:
                    tails.append((cy, txn, prefetch.index(addr), hex(addr), word))
        elif kind == "ack":
            word = int(fields[0], 16)
            assert word >> 38 & 31 == 2
            addr = awaiting_ack.pop(word >> 26 & 4095)
            # The response and data channels have independent completion obligations.
            assert addr not in acknowledged
            acknowledged.add(addr)
    assert not live and not awaiting_ack
    assert requested == acknowledged == set(demand + prefetch)
    assert len({tail[1] for tail in tails}) == len(tails) == len(prefetch)
    assert [tail[0] for tail in tails] == list(range(start, start + len(prefetch)))
    prefix = [row for row in events if row[0] < tails[0][0]]
    return data["build"], prefix, tails


def _check_demand_traffic(before, clock, events, addresses):
    traffic = []
    for lane in range(2):
        prefix = f"auto_inner_l1_l2_fabric_in_{lane}_"
        for channel in "adec":
            base = prefix + channel + "_"
            for tick in clock[12:]:
                if before(base + "valid", tick) and before(base + "ready", tick):
                    def fields(*names):
                        return tuple(before(base + "bits_" + name, tick) for name in names)
                    if channel == "a":
                        payload = fields("opcode", "param", "size", "source", "address")
                    elif channel == "d":
                        payload = fields("opcode", "source", "sink", "param", "data", "denied", "corrupt")
                    elif channel == "e":
                        payload = fields("sink")
                    else:
                        payload = fields("opcode", "param", "size", "source", "address", "corrupt")
                    traffic.append((tick // 2 - 12, lane, channel, payload))
    rows = iter(sorted(traffic))
    projected = []
    for index, address in enumerate(addresses):
        a, first, last, e, c, reply = (next(rows) for _ in range(6))
        assert [row[2] for row in (a, first, last, e, c, reply)] == list("addecd")
        assert all(row[1] == index % 2 for row in (a, first, last, e, c, reply))
        assert a[3] == (6, 0, 6, 0, address)
        opcode, source, sink, cap, data, denied, corrupt = first[3]
        assert (opcode, source, data, denied, corrupt) == (5, 0, 0, 0, 0) and cap in (0, 1)
        assert last[3] == first[3] and e[3] == (sink,)
        assert c[3] == (6, 1 if cap == 0 else 2, 6, 17, address, 0)
        assert reply[3][:2] == (6, 17) and reply[3][-2:] == (0, 0)
        projected.extend(([a[0], "a", index, address, address + 0x7f80000000],
                          [e[0], "e", index, sink, cap], [c[0], "c", index]))
    assert next(rows, None) is None
    assert projected == [row for row in events if row[1] in ("a", "e", "c")]


def _check_banks(capture, before, clock, tails, *, window=_WINDOW, per_bank=11):
    handoff = json.loads((capture / "handoff.json").read_bytes())
    tail_by_address = {int(addr, 16): cy + 12 for cy, _, _, addr, _ in tails}
    retired, records = [], []
    for bank in range(4):
        base = f"{_PARENT}slices_{bank}."
        leaf = base + "grantBuf."
        task = leaf + "io_d_task_bits_task_"
        req = base + "sinkA.io_prefetchReq_"
        sink = base + "sinkA.io_task_"
        arb = f"{_PARENT}prefetcher.prefetch_resp_arb.io_in_{bank}_"
        h = leaf + "io_prefetchResp_"
        ingress, pending, slot = {}, deque(), None
        for tick in clock[6:]:
            edge = tick // 2
            if (before(req + "valid", tick) and before(req + "ready", tick)
                    and before(req + "bits_pfSource", tick) == 8):
                addr = before(req + "bits_tag", tick) << 16 | before(req + "bits_set", tick) << 6
                assert addr in tail_by_address and addr not in ingress and (addr >> 6) & 3 == bank
                assert before(sink + "valid", tick) and before(sink + "ready", tick)
                assert before(sink + "bits_fromL2pft", tick) and before(sink + "bits_reqSource", tick) == 8
                assert (before(sink + "bits_tag", tick), before(sink + "bits_set", tick)) == (
                    addr >> 18, (addr >> 8) & 1023
                )
                ingress[addr] = edge
            hint = int(bool(before(leaf + "io_d_task_valid", tick)
                            and before(task + "fromL2pft", tick)
                            and before(task + "opcode", tick) == 2))
            depth = before(leaf + "pftRespQueue.io_count", tick)
            valid, ready = before(h + "valid", tick), before(h + "ready", tick)
            arb_valid = before(arb + "valid", tick)
            assert before(leaf + "pftRespQueue.io_enq_valid", tick) == hint
            assert depth == len(pending) and arb_valid == (slot is not None)
            if edge not in window:
                assert not (depth or slot or hint or valid or arb_valid), (capture.name, bank, edge)
                continue

            pop, grant = valid & ready, arb_valid & before(arb + "ready", tick)
            if grant:
                retired.append([*slot, edge])
                slot = None
            if hint:
                assert before(task + "reqSource", tick) == 8 and not before(task + "mergeA", tick)
                addr = before(task + "tag", tick) << 18 | before(task + "set", tick) << 8 | bank << 6
                arrival = ingress.pop(addr)
                assert arrival < tail_by_address[addr] < edge
                pending.append([bank, hex(addr), arrival, edge])
            assert valid == bool(pending)
            if pop:
                assert slot is None
                slot = [*pending.popleft(), edge]
            pipes = tuple(before(leaf + f"io_pipeStatusVec_{i}_{field}", tick)
                          for i in range(1, 5) for field in ("valid", "bits_channel"))
            stages = tuple(zip(pipes[::2], pipes[1::2], strict=True))
            a = sum(bool(v and ch & 1) for v, ch in stages)
            c_or_a = sum(bool(v and ch & 5) for v, ch in stages)
            d = before(leaf + "grantQueue.io_count", tick)
            e = sum(before(leaf + f"io_grantStatus_{i}_valid", tick) for i in range(16))
            blocks = tuple(before(leaf + "io_toReqArb_block" + bit, tick) for bit in (
                "SinkReqEntrance_blockA_s1", "SinkReqEntrance_blockC_s1", "MSHRReqEntrance"
            ))
            records.append((edge, bank, depth, arb_valid, hint, valid, ready, pop, grant,
                            len(pending), a, depth + a, d + c_or_a, e + a, *blocks, *pipes))
        assert not ingress and not pending and slot is None

    assert sorted(retired) == sorted(handoff)
    assert Counter(row[0] for row in retired) == {bank: per_bank for bank in range(4)}
    assert len({row[-1] for row in retired}) == per_bank * 4
    assert {int(row[1], 16) for row in retired} == tail_by_address.keys()
    with (capture / "cycles.csv").open(newline="") as stream:
        table = csv.reader(stream)
        next(table)
        assert sorted(records) == [tuple(map(int, row)) for row in table]
    return tuple(row for row in records if row[1] == _BANK), records


def _input_images(vector, series, clock, fst_sha):
    leaf = f"{_PARENT}slices_{_BANK}.grantBuf."
    inputs = {port.name: port.width for alias, port in PORTS.items()
              if alias != "clock" and port.owner}
    assert vector["ports"] == sha256(_PORTS.read_bytes()).hexdigest()
    assert vector["fst"] == fst_sha and vector["edges"] == len(clock)
    assert vector["inputs"] == len(inputs) == 115
    with _PORTS.open(newline="") as stream:
        assert inputs == {row["name"]: int(row["width"]) for row in csv.DictReader(stream)
                          if row["direction"] == "input" and row["name"] != "clock"}

    # A change at tick 2*edge+1 is at the sampling edge and applies to the next pre-edge.
    from_fst = {}
    for pin, width in inputs.items():
        timestamps, values = series(leaf + pin)
        for tick, value in zip(timestamps, values, strict=True):
            i = (tick + 1) // 2
            if i < len(clock):
                assert 0 <= value < 1 << width
                from_fst.setdefault(str(i), {})[pin] = value
    changes = vector["changes"]
    assert changes == from_fst and changes["0"].keys() == inputs.keys()

    image = {}
    for edge, tick in enumerate(clock):
        image.update(changes.get(str(edge), {}))
        yield edge, tick, {alias: image[port.name] for alias, port in PORTS.items()
                           if port.name in inputs}


def _window_inputs(capture, vector, before, series, clock, fst_sha):
    leaf = f"{_PARENT}slices_{_BANK}.grantBuf."
    intents, reset_edges, omitted_metadata = [], [], set()
    first_missing_metadata = None
    for edge, tick, pins in _input_images(vector, series, clock, fst_sha):
        assert pins["reset"] == before(leaf + "reset", tick)
        if pins["reset"]:
            reset_edges.append(edge)
        if edge < _WINDOW.start and pins["task_valid"] and first_missing_metadata is None:
            unbound = pins.keys() - encode_task(None).keys()
            metadata = tuple((pin, pins[pin]) for pin in sorted(unbound)
                             if pin.startswith("task_") and pins[pin])
            if metadata:
                first_missing_metadata = (edge, pins["task_opcode"], pins["task_sourceId"], metadata)
        if edge not in _WINDOW:
            continue
        assert all(value == before(leaf + PORTS[alias].name, tick) for alias, value in pins.items())
        assert not pins["reset"] and not pins["e_valid"]
        # The complete D FIFO, held D beat, E allocation and H prefix must be settled
        # at the cut. In the suffix no D/E event or allocated slot may be dropped.
        assert not before(leaf + "io_d_valid", tick)
        assert not before(leaf + "grantQueue.io_count", tick)
        assert not any(before(leaf + f"io_grantStatus_{i}_valid", tick) for i in range(16))
        if edge == _WINDOW.start:
            assert not before(leaf + "pftRespQueue.io_count", tick)
        task = None
        if pins["task_valid"]:
            assert pins["task_opcode"] == Opcode.HINT_ACK and pins["task_fromL2pft"] == 1
            assert pins["task_reqSource"] == 8 and not pins["task_mergeA"]
            addr = Address(pins["task_set"], pins["task_tag"])
            uid = addr.tag << 18 | addr.set_index << 8 | _BANK << 6
            response = ResponseFields(Opcode.HINT_ACK, pins["task_sourceId"], pins["task_param"],
                                      bool(pins["task_isKeyword"]))
            task = MainPipeTask(uid, addr, response, pins["task_data"], bool(pins["task_denied"]),
                                bool(pins["task_corrupt"]), from_local_prefetch=True, req_source=8)
            encoded = encode_task(task)
            # P-PREFETCH uses the standalone HintAck qualification. The D and E
            # enqueue gates are off, so remaining task-bus metadata is unconsumed.
            # Still retain the agreed address, source and qualification at ingress.
            for field, value in encoded.items():
                if field not in ("task_size", "task_channel") and not field.startswith("task_aMergeTask_"):
                    assert pins[field] == value, (capture.name, edge, field)
            omitted_metadata.update(field for field in pins if field.startswith("task_")
                                    and pins[field] != encoded.get(field, 0))
        pipes = tuple(PipeStage(bool(pins[f"pipe_{i}_valid"]), pins[f"pipe_{i}_channel"])
                      for i in range(1, 5))
        assert all(not stage.valid or stage.channel in (1, 4) for stage in pipes)
        intents.append(CycleIntent(task=task, d_ready=bool(pins["d_ready"]), h_ready=bool(pins["h_ready"]),
                                   query=Address(pins["query_set"], pins["query_tag"]), pipes=pipes))
    assert reset_edges and reset_edges == list(range(reset_edges[-1] + 1))
    assert first_missing_metadata is not None and reset_edges[-1] < first_missing_metadata[0]
    print(f"{capture.name} leaf reset held on edges 0..{reset_edges[-1]}; "
          f"earliest active task metadata beyond managed encoding: {first_missing_metadata}")
    print(f"{capture.name} isolated HintAck non-consumed metadata differences: {sorted(omitted_metadata)}")
    return tuple(intents)


@cache
def load_h_multibank():
    """Recheck the independently reset parent captures before reusing two leaf windows."""
    _check_digest(_WORKSPACE / "inputs" / "rtl" / "GrantBuffer.sv", _LEAF_SHA)
    sums = {}
    for row in (_CAPTURE / "SHA256SUMS").read_text().splitlines():
        digest, name = row.split()
        name = name.removeprefix("./")
        _check_digest(_CAPTURE / name, digest)
        sums[name] = digest

    baseline, orders, projections = None, set(), {}
    for name, peak in _PEAKS.items():
        capture = _CAPTURE / name
        clock, before, series = _capture_signals(capture / "parent.fst", 69033)
        assert [tick for tick in clock if before("reset", tick)] == clock[:6]
        build, prefix, tails = _check_transfer_log(capture, before, clock)
        audit = json.loads((capture / "audit.json").read_bytes())
        assert audit["prefix_sha"] == sha256(json.dumps(prefix).encode()).hexdigest()
        assert audit["tail_cy_tx_index_addr"] == [list(tail[:-1]) for tail in tails]
        order = tuple(tail[2] for tail in tails)
        assert tuple(audit["order"]) == order and order not in orders
        orders.add(order)
        identity = (build, prefix, {tail[-1] for tail in tails})
        if baseline is None:
            baseline = identity
        assert identity == baseline
        bank, rows = _check_banks(capture, before, clock, tails)
        assert max(row[9] for row in bank) == peak
        assert max(row[11] for row in rows) == {"many2": 1, "many3": 3, "many5": 5}[name]
        assert all(not any(row[14:17]) for row in rows)
        if name == "many5":
            for edge, old, new in ((68542, 1, 2), (68554, 4, 5)):
                first = next(row for row in bank if row[9] == new)
                assert first[:10] == (edge, _BANK, old, 1, 1, 1, 0, 0, 0, new)
        vector = json.loads((capture / "bank1-inputs.json").read_bytes())
        intents = _window_inputs(capture, vector, before, series, clock, sums[f"{name}/parent.fst"])
        if name != "many3":
            assert [intent.task.uid for intent in intents if intent.task] == [
                int(address, 16) for bank_id, address, _, _, _, _ in sorted(
                    json.loads((capture / "handoff.json").read_bytes()), key=lambda row: row[3]
                ) if bank_id == _BANK
            ]
            projections[name] = HWindow(intents, bank)
    return projections


def _capture_digests(directory, names=None):
    sums = {}
    for row in (directory / "SHA256SUMS").read_text().splitlines():
        digest, name = row.split()
        name = name.removeprefix("./")
        if names is None or name in names:
            _check_digest(directory / name, digest)
            sums[name] = digest
    if names is not None:
        assert sums.keys() == names
    return sums


def _handshakes(before, clock, port, fields, *, has_ready=True):
    return [
        [tick // 2, *(before(port + "bits_" + field, tick) for field in fields)]
        for tick in clock
        if before(port + "valid", tick) and (not has_ready or before(port + "ready", tick))
    ]


def _check_hot_gets(before, clock, data, baseline, selected, audit):
    events = data["events"]
    assert data["build"] == baseline["build"] and data["end"] == baseline["end"]
    assert data["requests"] == baseline["requests"] == 2296
    assert [row for row in events if row[1] not in ("get", "dget")] == baseline["events"]
    gets = [[row[0] + 12, *row[2:]] for row in events if row[1] == "get"]
    outer_d = [[row[0] + 12, *row[2:]] for row in events if row[1] == "dget"]
    assert gets == audit["gets"] and outer_d == audit["outerD"]
    released = {row[2]: row[0] + 12 for row in events if row[1] == "c"}
    trained = {row[3]: row[2] for row in events if row[1] == "a"}
    addresses = [address for _, address in selected["hot"]]
    assert len(set(addresses)) == len(gets) == 4
    for index, (edge, source, address) in enumerate(gets):
        assert (source, address) == (index, addresses[index])
        assert (address >> 6) & 3 == _BANK and address % 64 == 0
        # The training stream and ReleaseAck have already completed before this cut.
        assert released[trained[address]] < _HOT_WINDOW.start < edge
    outer = "auto_inner_l1_l2_fabric_in_2_"
    a_fields = ("opcode", "param", "size", "source", "address")
    assert _handshakes(before, clock, outer + "a_", a_fields) == [
        [edge, 4, 0, 6, source, address] for edge, source, address in gets
    ]
    assert _handshakes(before, clock, outer + "d_", (
        "source", "opcode", "param", "size", "denied", "corrupt", "data",
    )) == outer_d
    # The ICache lane exports A/D only. E is checked at the GrantBuffer port.
    suffix = clock[_HOT_WINDOW.start:]
    inner = _PARENT + "auto_in_1_a_"
    assert _handshakes(before, suffix, inner, a_fields) == [
        [edge + 1, 4, 0, 6, source + 144, address] for edge, source, address in gets
    ]
    leaf = f"{_PARENT}slices_{_BANK}."
    fields = ("opcode", "sourceId", "set", "tag", "param", "reqSource", "fromL2pft")
    for port, key in (("reqBuf.io_in_", "buffer"), ("reqArb.io_sinkA_", "arb")):
        rows = _handshakes(before, suffix, leaf + port, fields)
        assert rows == audit[key]
        assert [row[1:] for row in rows] == [
            [4, source + 144, (address >> 8) & 1023, address >> 18, 0, 1, 0]
            for _, source, address in gets
        ]
    return {source + 144: address for _, source, address in gets}


def _hot_window_inputs(vector, before, series, clock, fst_sha, audit, addresses):
    leaf = f"{_PARENT}slices_{_BANK}.grantBuf."
    intents, tasks, reset_edges = [], [], []
    omitted = {Opcode.HINT_ACK: set(), Opcode.ACCESS_ACK_DATA: set()}
    for edge, tick, pins in _input_images(vector, series, clock, fst_sha):
        assert pins["reset"] == before(leaf + "reset", tick)
        if pins["reset"]:
            reset_edges.append(edge)
        if edge < _HOT_WINDOW.start:
            continue
        assert not pins["reset"] and not pins["e_valid"], (edge, "reset/E")
        assert not any(before(leaf + f"io_grantStatus_{i}_valid", tick) for i in range(16))
        if edge in (_HOT_WINDOW.start, _HOT_WINDOW.stop):
            assert not any(before(leaf + name, tick) for name in (
                "grantQueue.io_count", "pftRespQueue.io_count", "io_d_valid", "io_prefetchResp_valid",
            )), (edge, "D FIFO, held D or H pending at window boundary")
        if edge not in _HOT_WINDOW:
            assert not pins["task_valid"]
            assert not before(leaf + "io_d_valid", tick)
            assert not before(leaf + "io_prefetchResp_valid", tick)
            continue

        assert all(value == before(leaf + PORTS[alias].name, tick) for alias, value in pins.items())
        task = None
        if pins["task_valid"]:
            opcode = Opcode(pins["task_opcode"])
            assert opcode in omitted and not pins["task_mergeA"], (edge, opcode, "mergeA")
            local = opcode == Opcode.HINT_ACK
            address = Address(pins["task_set"], pins["task_tag"])
            uid = address.tag << 18 | address.set_index << 8 | _BANK << 6
            response = ResponseFields(opcode, pins["task_sourceId"], pins["task_param"],
                                      bool(pins["task_isKeyword"]))
            assert (pins["task_fromL2pft"], pins["task_reqSource"]) == (local, 8 if local else 1)
            assert not (pins["task_denied"] or pins["task_corrupt"]) and pins["task_data"] == 0
            if not local:
                assert addresses[response.source] == uid and response.param == 0
            task = MainPipeTask(uid, address, response, pins["task_data"],
                                from_local_prefetch=local, req_source=pins["task_reqSource"])
            encoded = encode_task(task)
            # H's routing consumes valid/opcode/fromL2pft. For a non-merge
            # AccessAckData the frozen D task RAM retains opcode, param, source,
            # keyword and the error bits, plus the internal grantid. Compare
            # all corresponding encoded fields. Other bits cannot affect this
            # projection's public deliveries or E allocation.
            ignored = {"task_size", "task_channel"} if local else set()
            for field, value in encoded.items():
                if field not in ignored and not field.startswith("task_aMergeTask_"):
                    assert pins[field] == value, (edge, field, pins[field], value)
            omitted[opcode].update(field for field, value in pins.items()
                                   if field.startswith("task_") and value != encoded.get(field, 0))
            tasks.append([edge, int(opcode), response.source, address.set_index, address.tag,
                          response.param, task.req_source, int(local), 0, 0, 0, task.line])
        pipes = tuple(PipeStage(bool(pins[f"pipe_{i}_valid"]), pins[f"pipe_{i}_channel"])
                      for i in range(1, 5))
        assert all(not pipe.valid or pipe.channel == 1 for pipe in pipes)
        intents.append(CycleIntent(task=task, d_ready=bool(pins["d_ready"]), h_ready=bool(pins["h_ready"]),
                                   query=Address(pins["query_set"], pins["query_tag"]), pipes=pipes))
    # Leaf reset is distributed separately from the top-level six edges.
    assert reset_edges and reset_edges == list(range(reset_edges[-1] + 1)), reset_edges
    assert reset_edges[-1] < _HOT_WINDOW.start
    print(f"hot8 leaf reset held on edges 0..{reset_edges[-1]}")
    assert tasks == audit["tasks"]
    assert Counter(row[1] for row in tasks) == {Opcode.HINT_ACK: 12, Opcode.ACCESS_ACK_DATA: 4}
    d = _handshakes(before, clock[_HOT_WINDOW.start:], leaf + "io_d_", (
        "opcode", "source", "denied", "corrupt", "param", "data",
    ))
    assert d == audit["d"]
    assert [[edge + 1, source - 144, op, param, 6, denied, corrupt, data]
            for edge, op, source, denied, corrupt, param, data in d] == audit["outerD"]
    print(f"hot8 non-consumed MainPipe metadata: "
          f"{ {opcode.name: sorted(fields) for opcode, fields in omitted.items()} }")
    return tuple(intents)


@cache
def load_h_hot8():
    """Bind the minimum mixed H/D replay to the independently reset hot8 parent."""
    _check_digest(_WORKSPACE / "inputs" / "rtl" / "GrantBuffer.sv", _LEAF_SHA)
    sums = _capture_digests(_HOT)
    control = _HOT_CONTROL / "many48p"
    _capture_digests(_HOT_CONTROL, {"many48p/audit.json", "many48p/events.json", "many48p/handoff.json"})
    data = json.loads((_HOT / "events.json").read_bytes())
    baseline = json.loads((control / "events.json").read_bytes())
    vector = json.loads((_HOT / "bank1-inputs.json").read_bytes())
    selected = json.loads((_HOT / "selected.json").read_bytes())
    audit = json.loads((_HOT / "get-audit.json").read_bytes())
    parent = json.loads((_HOT / "audit.json").read_bytes())
    comparator = json.loads((control / "audit.json").read_bytes())
    clock, before, series = _capture_signals(_HOT / "parent.fst", data["end"] + 13)
    assert [tick for tick in clock if before("reset", tick)] == clock[:6]
    build, prefix, tails = _check_transfer_log(_HOT, before, clock, demands=2248, start=68620)
    assert build == baseline["build"]
    assert sha256(json.dumps(prefix).encode()).hexdigest() == parent["prefix_sha"] == comparator["prefix_sha"]
    assert [list(tail[:-1]) for tail in tails] == parent["tail_cy_tx_index_addr"] == comparator["tail_cy_tx_index_addr"]
    assert [tail[2] for tail in tails] == selected["order"] == comparator["order"]
    bank_edges, _ = _check_banks(_HOT, before, clock, tails, window=range(68620, 68780), per_bank=12)
    assert sums["handoff.json"] == sha256((control / "handoff.json").read_bytes()).hexdigest()
    assert [list(row) for row in bank_edges if row[11] >= 8] == audit["resource"]
    addresses = _check_hot_gets(before, clock, data, baseline, selected, audit)
    intents = _hot_window_inputs(vector, before, series, clock, sums["parent.fst"], audit, addresses)
    return HWindow(intents, tuple(row for row in bank_edges if row[0] in _HOT_WINDOW))
