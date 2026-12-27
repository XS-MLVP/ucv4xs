"""Read-only binding of the supplied DefaultConfig VBOP capture to leaf stimulus."""

from bisect import bisect_left
from collections import Counter, deque
import csv
from dataclasses import dataclass
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.grant_buffer.transactions import Address, MainPipeTask, Opcode, ResponseFields


_WORKSPACE = historical_path("l2", "grant_buffer")
_CAPTURE = _WORKSPACE / "operator_inputs" / "vbop-h-path-20261216"
_FST_SHA = "a6a2f72ffd584d6ed40989334047ae4a5e2a7acf3a1eab80b8c3ac43345509c6"
_ROWS_SHA = "6a0c60b1d2790001a3788cbc010f3c7ffcf8361e9910d4c304d7478c995ea59f"
_LEAF_SHA = "8c1f95fb3fcf36e7063456d55e72e4397368d62dd8f64e6eb04c8e92d267066c"
_TOP = "TOP.l2top_top.L2Top."
_PARENT = "inner_l2cache."


@dataclass(frozen=True)
class BankReplay:
    bank: int
    tasks: tuple[tuple[int, MainPipeTask], ...]
    ready: tuple[tuple[int, bool], ...]


def check_hint_identity(expected, observed):
    """Compare physical address and producer independently of H's untagged pulse."""
    assert observed == expected, f"parent HintAck identity: expected {expected}, got {observed}"


def _check_digest(path, digest):
    assert sha256(path.read_bytes()).hexdigest() == digest, f"capture binding changed: {path}"


def _capture_signals(fst, edge_count, *, prefix=_TOP):
    from pywellen import Waveform

    waveform = Waveform(str(fst))
    signals = {var.full_name[len(prefix):]: var for var in waveform.all_vars()
               if var.full_name.startswith(prefix)}

    @cache
    def series(name):
        return tuple(zip(*signals[name].signal, strict=True))

    def before(name, tick):
        times, values = series(name)
        index = bisect_left(times, tick) - 1
        assert index >= 0, (name, tick)
        return values[index]

    clock = [tick for tick, value in signals["clock"].signal if value]
    if edge_count is not None:
        assert clock == list(range(1, 2 * edge_count, 2))
    return clock, before, series


def _hint_task(before, task, hint, addr, source, local):
    response = ResponseFields(Opcode.HINT_ACK, before(task + "sourceId", hint),
                              before(task + "param", hint), bool(before(task + "isKeyword", hint)))
    assert not before(task + "mergeA", hint)
    return MainPipeTask(addr, local, response, 0,
                        from_local_prefetch=True, req_source=source)


@cache
def load_vbop_h_prefix():
    """Re-extract the supplied prefix before replaying its isolated H projection."""
    fst = _CAPTURE / "parent.fst"
    projection = _CAPTURE / "pf-trace.json"
    _check_digest(fst, _FST_SHA)
    _check_digest(projection, _ROWS_SHA)
    _check_digest(_WORKSPACE / "inputs" / "rtl" / "GrantBuffer.sv", _LEAF_SHA)
    clock, before, series = _capture_signals(fst, 67709)

    def events(valid, ready=None):
        return [tick for tick in clock
                if before(valid, tick) and (ready is None or before(ready, tick))]

    vbop = _PARENT + "prefetcher.vbop.io_train_"
    training = events(vbop + "valid", vbop + "ready")
    assert len(training) == 2209
    for index, tick in enumerate(training):
        pa = 0x81000000 + 64 * index
        want = (pa >> 16, (pa >> 6) & 1023, (pa + 0x7f80000000) >> 6)
        actual = tuple(before(vbop + "bits_" + field, tick) for field in ("tag", "set", "vaddr"))
        assert actual == want, (index, tick, actual, want)

    rows = []
    batches = []
    for bank in range(4):
        slice_path = f"{_PARENT}slices_{bank}."
        request = slice_path + "sinkA.io_prefetchReq_"
        sink = slice_path + "sinkA.io_task_"
        leaf = slice_path + "grantBuf."
        task = leaf + "io_d_task_bits_task_"
        h = leaf + "io_prefetchResp_"
        arbiter = f"{_PARENT}prefetcher.prefetch_resp_arb.io_in_{bank}_"
        queue_count = leaf + "pftRespQueue.io_count"

        requests = events(request + "valid", request + "ready")
        admitted = [tick for tick in events(sink + "valid", sink + "ready")
                    if before(sink + "bits_fromL2pft", tick)]
        hints = [tick for tick in events(leaf + "io_d_task_valid")
                 if before(task + "fromL2pft", tick) and before(task + "opcode", tick) == 2]
        h_fires = events(h + "valid", h + "ready")
        arbiter_fires = events(arbiter + "valid", arbiter + "ready")

        assert all(value == 0 for value in series(queue_count)[1]), f"bank {bank} aged H"
        assert len(requests) == (3, 2, 2, 2)[bank]
        tasks = []
        for req, accept, hint, fire, arb in zip(
            requests, admitted, hints, h_fires, arbiter_fires, strict=True
        ):
            src = before(request + "bits_pfSource", req)
            req_set = before(request + "bits_set", req)
            addr = (before(request + "bits_tag", req) << 16) | (req_set << 6)
            assert src == 8 and (req_set & 3) == bank, (bank, hex(addr), src)
            local = Address((addr >> 8) & 1023, addr >> 18)
            expected = (local.tag, local.set_index, src)
            check_hint_identity(expected, tuple(
                before(sink + "bits_" + field, accept) for field in ("tag", "set", "reqSource")
            ))
            fields = tuple(before(task + field, hint) for field in ("tag", "set", "reqSource"))
            check_hint_identity(expected, fields)
            assert req == accept < hint == fire and arb == fire + 2, (bank, addr, req, hint, fire, arb)
            assert before(leaf + "pftRespQueue.io_enq_valid", hint)
            rows.append(dict(slice=bank, address=hex(addr), pfSource=src, req=req, sink=accept,
                             hint=hint, delivered=fire, arb=arb, queue=before(queue_count, hint)))

            tasks.append((hint, _hint_task(before, task, hint, addr, src, local)))

        ready = tuple((tick, bool(before(h + "ready", tick)))
                      for tick in range(hints[0] - 2, hints[-1] + 8, 2))
        batches.append(BankReplay(bank, tuple(tasks), ready))

    rows.sort(key=lambda row: row["req"])
    assert rows == json.loads(projection.read_bytes()), "FST and frozen H projection differ"
    assert [int(row["address"], 16) for row in rows] == list(range(0x81022e00, 0x81023040, 64))
    assert max(Counter(row["arb"] for row in rows).values()) == 1
    return tuple(batches)


_BURST = _WORKSPACE / "operator_inputs" / "prefetch-burst-20261216" / "burst3"
_PRESSURE = _WORKSPACE / "operator_inputs" / "h-pressure-20261216"
_WINDOW = range(67770, 67810)


def _check_bound_files(capture, sums):
    for name in sums:
        _check_digest(capture / name, sums[name])


def _compdata_window(capture):
    record = json.loads((capture / "events.json").read_bytes())
    assert record["completed"] == 2220
    events = record["events"]
    stream = [row for row in events if row[1] == "recv"]
    assert len(stream) == 620 and all(row[-1] == 11 for row in stream)
    requests = {row[5]: row[3] for row in events if row[1] == "req" and
                0x81022e00 <= row[3] < 0x81023200}
    assert sorted(requests.values()) == list(range(0x81022e00, 0x81023200, 64))
    beats = [(row[0], int(row[2], 16)) for row in events
             if row[1] == "dat" and 67761 <= row[0] < 67777]
    assert [cycle for cycle, _ in beats] == list(range(67761, 67777))
    assert all((flit >> 79) & 3 == 2 for _, flit in beats)
    assert {(flit >> 26) & 4095 for _, flit in beats} == requests.keys()
    return (record["build"], [row for row in events if row[0] < 67761],
            [flit for _, flit in beats], [requests[(flit >> 26) & 4095] for _, flit in beats])


@cache
def load_h_competition():
    """Bind the two parent captures and return their decisive leaf input windows."""
    _check_digest(_WORKSPACE / "inputs" / "rtl" / "GrantBuffer.sv", _LEAF_SHA)
    _check_bound_files(_BURST, {
        "parent.fst": "1485cb0b650b592bc47a1eacdabd0743b3a06a06a6743d23c1ddb890da38e29c",
        "bound.json": "7dc976f2de4a1d8272b4128a99f3b05e03673b4d02bc500ff2a8d315d56adf67",
        "events.json": "6a856b03dd7e375bf6cbd0e3d75f5b6bb32b9dd4e858184a083a52fd1168dbc1",
    })
    _check_bound_files(_PRESSURE, {
        "parent.fst": "1ae8595d01f1317f971f3d6e13eaf57519936c1bdd04ede709e81fe8cf251a58",
        "handoff.json": "1fac82e5ebfc1620f9be0ea098488c5f04e15081b2f872c3a448203341e74217",
        "cycles.csv": "60d60597c888ffbc23040f622d9c75b06c5a1934c46a93825605c98c3ff140af",
        "events.json": "42d0936b6dd211c07405ddaf263450fa63a0ec95f3c6ac9ed2ffcd20a5cfb9ce",
        "selected.json": "b1dfe29b448dbfb4b305383c11e0aa1e1e7681670abb9a1a9bb71f46aa563d18",
    })
    burst_build, burst_prefix, burst_tails, burst_order = _compdata_window(_BURST)
    pressure_build, pressure_prefix, pressure_tails, pressure_order = _compdata_window(_PRESSURE)
    assert burst_build == pressure_build and burst_prefix == pressure_prefix
    assert burst_order != pressure_order and sorted(burst_tails) == sorted(pressure_tails)
    selected = json.loads((_PRESSURE / "selected.json").read_bytes())["order"]
    assert pressure_order == [0x81022e00 + 64 * index for index in selected]

    burst_rows = json.loads((_BURST / "bound.json").read_bytes())["handovers"]
    pressure_rows = json.loads((_PRESSURE / "handoff.json").read_bytes())
    with (_PRESSURE / "cycles.csv").open(newline="") as stream:
        pressure_cycles = [tuple(map(int, row)) for row in list(csv.reader(stream))[1:]]
    burst, burst_cycles = _read_competition(_BURST, burst_rows, projected_bank=3)
    pressure, captured_cycles = _read_competition(_PRESSURE, pressure_rows, projected_bank=2)
    assert captured_cycles == pressure_cycles
    assert all(row[-1] == 0 for row in burst_cycles)
    assert [row for row in captured_cycles if row[-1] > 0] == [
        (67794, 2, 0, 1, 1, 1, 0, 0, 0, 1),
    ]
    return {"burst3-bank3": burst, "pressure1-bank2": pressure}


def _read_competition(capture, handovers, projected_bank):
    clock, before, series = _capture_signals(capture / "parent.fst", 68325)
    reset = [tick for tick in clock if before("reset", tick)]
    assert reset == clock[:6]
    train = _PARENT + "prefetcher.vbop.io_train_"
    assert sum(bool(before(train + "valid", tick) and before(train + "ready", tick))
               for tick in clock) == 2220

    retired = []
    cycles = []
    for bank in range(4):
        base = f"{_PARENT}slices_{bank}."
        request = base + "sinkA.io_prefetchReq_"
        leaf = base + "grantBuf."
        task = leaf + "io_d_task_bits_task_"
        h = leaf + "io_prefetchResp_"
        arb = f"{_PARENT}prefetcher.prefetch_resp_arb.io_in_{bank}_"
        depth = leaf + "pftRespQueue.io_count"
        admissions = {}
        for tick in clock[6:]:
            if (before(request + "valid", tick) and before(request + "ready", tick)
                    and before(request + "bits_pfSource", tick) == 8):
                addr = (before(request + "bits_tag", tick) << 16) | (before(request + "bits_set", tick) << 6)
                assert (addr >> 6) & 3 == bank and addr not in admissions
                admissions[addr] = tick // 2

        assert len(admissions) == 4
        queued = deque()
        pipe = None
        tasks = []
        ready = []
        for tick in clock[6:]:
            edge = tick // 2
            hint = bool(before(leaf + "io_d_task_valid", tick) and
                        before(task + "fromL2pft", tick) and before(task + "opcode", tick) == 2)
            h_valid, h_ready = bool(before(h + "valid", tick)), bool(before(h + "ready", tick))
            h_fire = h_valid and h_ready
            arb_valid = bool(before(arb + "valid", tick))
            grant = arb_valid and bool(before(arb + "ready", tick))
            if edge not in _WINDOW:
                assert not (hint or h_valid or arb_valid), (edge, bank)
                continue

            q_before, pipe_before = len(queued), pipe is not None
            assert before(depth, tick) == q_before and arb_valid == pipe_before
            if grant:
                retired.append([*pipe, edge])
                pipe = None
            if hint:
                tag, index, source = (before(task + field, tick) for field in ("tag", "set", "reqSource"))
                addr = (tag << 18) | (index << 8) | (bank << 6)
                assert source == 8 and admissions[addr] < edge
                queued.append([bank, hex(addr), admissions.pop(addr), edge])
                tasks.append((edge, _hint_task(before, task, tick, addr, source, Address(index, tag))))
            assert h_valid == bool(queued), (edge, bank, "H queue")
            if h_fire:
                assert pipe is None, (edge, bank, "pipeline already occupied")
                pipe = [*queued.popleft(), edge]
            ready.append((edge, h_ready))
            cycles.append((edge, bank, q_before, int(pipe_before), int(hint), int(h_valid),
                           int(h_ready), int(h_fire), int(grant), len(queued)))

        assert not admissions and not queued and pipe is None
        assert max(series(depth)[1]) == max(row[-1] for row in cycles if row[1] == bank)
        if bank == projected_bank:
            replay = BankReplay(bank, tuple(tasks), tuple(ready))

    assert sorted(retired) == sorted(handovers), "parent H handoffs changed"
    assert len(retired) == len({row[-1] for row in retired}) == 16
    assert Counter(row[0] for row in retired) == {bank: 4 for bank in range(4)}
    return replay, sorted(cycles)
