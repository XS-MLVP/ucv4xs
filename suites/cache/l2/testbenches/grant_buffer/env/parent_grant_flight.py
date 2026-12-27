"""Bind the controlled L1/Home flight pair to GrantBuffer transaction intents."""

from dataclasses import dataclass
from functools import cache
import json

from suites.cache.l2.testbenches.grant_buffer.checker import GrantBufferChecker
from suites.cache.l2.testbenches.grant_buffer.transactions import (
    HALF_BITS, SLOT_COUNT, Address, CycleIntent, DFields, GrantAck, MainPipeTask, Observation,
    Opcode, PipeStage, ResponseFields, SlotState,
)

from .bundle import PORTS
from .driver import encode_task
from .parent_h_trace import _LEAF_SHA, _PARENT, _TOP, _WORKSPACE, _capture_signals, _check_digest


_CAPTURE = _WORKSPACE / "operator_inputs" / "grant-buffer-flight16-20261224"
_PORTS_CSV = _WORKSPACE / "inputs" / "rtl2spec" / "evidence" / "ports.csv"
_EDGE_COUNT = 1922
_INPUTS = {alias: port for alias, port in PORTS.items() if port.owner and alias != "clock"}
_D_NAMES = ("opcode", "param", "source", "sink", "denied", "echo_isKeyword", "data", "corrupt")
_WINDOW = range(1062, _EDGE_COUNT)
_MASK = (1 << HALF_BITS) - 1


@dataclass(frozen=True)
class FlightEdge:
    edge: int
    intent: CycleIntent
    ack_uid: int | None
    ack_sink: int | None
    d_receipt: tuple[int, int] | None


def _pa(index):
    return 0x80200100 + index * 0x100


def _block(pa):
    return Address(pa >> 8 & 1023, pa >> 18)


def _beats(index):
    # Controlled Home pattern from parent.md; the hot line retains its warm-up data.
    return 0x2100 + index, 0x3900 + index


def _transfers(ticks, before, prefix, fields):
    return [(tick // 2, *(before(prefix + "bits_" + name, tick) for name in fields))
            for tick in ticks if before(prefix + "valid", tick) and before(prefix + "ready", tick)]


def _outer_transactions(ticks, before, deferred):
    # Locate the active controlled DCache lane by actual A handshakes. Source
    # and sink are checked in that port's native width, before remapping.
    lanes = [f"auto_inner_l1_l2_fabric_in_{i}_" for i in (0, 1)]
    fields = ("opcode", "param", "size", "source", "address")
    active = [(lane, rows) for lane in lanes
              if (rows := _transfers(ticks, before, lane + "a_", fields))]
    assert len(active) == 1
    lane, acquired = active[0]
    indices = [15, *range(16)]
    assert [row[1:] for row in acquired] == [(6, 1, 6, i, _pa(i)) for i in indices], acquired
    [(c_edge, *release)] = _transfers(ticks, before, lane + "c_", (*fields, "corrupt"))
    assert release == [6, 1, 6, 17, _pa(15), 0], release  # Release TtoN after warm-up E.

    returned = _transfers(ticks, before, lane + "d_",
                          ("opcode", "param", "size", "source", "sink", "denied", "corrupt", "data"))
    acked = _transfers(ticks, before, lane + "e_", ("sink",))
    grants = [row for row in returned if row[1] == Opcode.GRANT_DATA]
    [(release_d, op, _, size, source, _, denied, corrupt, _)] = [
        row for row in returned if row[1] != Opcode.GRANT_DATA
    ]
    assert (op, size, source, denied, corrupt) == (Opcode.RELEASE_ACK, 6, 17, 0, 0), returned
    assert acquired[0][0] < grants[0][0] < grants[1][0] < acked[0][0] < c_edge < release_d < acquired[1][0]

    expected_ack = {}
    for ordinal, ((a_edge, *_), index) in enumerate(zip(acquired, indices, strict=True)):
        pair = grants[2 * ordinal:2 * ordinal + 2]
        assert len(pair) == 2
        sink = 768 + (index if deferred and ordinal else 0)
        assert [row[1:] for row in pair] == [
            (Opcode.GRANT_DATA, 0, 6, index, sink, 0, 0, word) for word in _beats(index)
        ], pair
        assert a_edge < pair[0][0] < pair[1][0]
        due = 1792 + (15 - index) if deferred and ordinal else pair[1][0] + 1
        assert pair[1][0] < due
        expected_ack[due] = ordinal, sink
    assert len(grants) == 34 and len(acked) == 17
    assert acked == sorted((edge, sink) for edge, (_, sink) in expected_ack.items()), acked
    return acquired, c_edge, release_d, expected_ack


def _check_home(ticks, before, acquired):
    """Associate accepted two-beat CompData with the cold ReadUnique, then settle CompAck."""
    addresses = {_pa(i): i for i in range(16)}
    cold = {row[-1]: (row[0], 0xa0 + ordinal) for ordinal, row in enumerate(acquired[:-1])}
    assert set(cold) == set(addresses)
    outstanding, pending_ack, seen = {}, {}, set()
    counts = [0, 0, 0]
    for tick in ticks:
        edge = tick // 2
        for kind in ("rx_snp", "rx_rsp", "tx_dat"):
            assert not before(f"io_chi_{kind}_flitv", tick)
        if before("io_chi_tx_req_flitv", tick):
            req = before("io_chi_tx_req_flit", tick)
            address, opcode, txn = req >> 72 & ((1 << 48) - 1), req >> 62 & 127, req >> 26 & 4095
            assert opcode == 0x07 and address in cold and cold[address][0] <= edge, (edge, opcode, hex(address))
            assert address not in seen and txn not in outstanding
            seen.add(address)
            outstanding[txn] = (addresses[address], 0, req >> 15 & 2047, cold[address][1])
            counts[0] += 1
        if before("io_chi_rx_dat_flitv", tick):
            dat = before("io_chi_rx_dat_flit", tick)
            txn, dbid = dat >> 26 & 4095, dat >> 65 & 4095
            index, beat, target, expected_dbid = outstanding[txn]
            assert dbid == expected_dbid
            data = _beats(index)[beat]
            parity = sum((1 ^ ((data >> (i * 8) & 255).bit_count() & 1)) << i for i in range(32))
            assert (dat >> 4 & 2047, dat >> 49 & 15, dat >> 79 & 3,
                    dat >> 98 & 0xffffffff, dat >> 130 & _MASK, dat >> 386 & 0xffffffff) == (
                        target, 4, 2 * beat, 0xffffffff, data, parity
                    ), (edge, hex(dat))
            if beat == 0:
                assert dbid not in pending_ack
                pending_ack[dbid] = dat >> 15 & 2047
                outstanding[txn] = index, 1, target, expected_dbid
            else:
                assert dbid in pending_ack and pending_ack[dbid] == dat >> 15 & 2047
                del outstanding[txn]
            counts[1] += 1
        if before("io_chi_tx_rsp_flitv", tick):
            rsp = before("io_chi_tx_rsp_flit", tick)
            assert rsp >> 38 & 31 == 2
            dbid = rsp >> 26 & 4095
            assert rsp >> 4 & 2047 == pending_ack.pop(dbid)
            counts[2] += 1
    assert counts == [16, 32, 16] and seen == set(addresses)
    assert not outstanding and not pending_ack


def _inputs(vector, ticks, before, prefix, fst_sha):
    assert vector["source_sha"] == fst_sha and vector["length"] == len(ticks)
    changes = vector["changes"]
    assert set(changes["0"]) == {port.name for port in _INPUTS.values()}
    current = {}
    for tick in ticks:
        edge = tick // 2
        current.update(changes.get(str(edge), ()))
        row = {alias: before(prefix + port.name, tick) for alias, port in _INPUTS.items()}
        for alias, port in _INPUTS.items():
            assert 0 <= row[alias] < 1 << port.width
            assert row[alias] == current[port.name], (edge, port.name)
        yield row


def _intent(pins, task):
    if task is not None:
        fields = encode_task(task)
        # Size/channel on an MSHR-generated response and ReleaseAck data
        # are outside the effective leaf ingress projection for these tasks.
        omit = {"task_size", "task_channel"}
        if not task.tracks_e:
            omit.add("task_data")
        for name, value in fields.items():
            if name not in omit and not name.startswith("task_aMergeTask_"):
                assert pins[name] == value, (task.uid, name, pins[name], value)
    return CycleIntent(
        task=task, d_ready=bool(pins["d_ready"]), h_ready=bool(pins["h_ready"]),
        query=Address(pins["query_set"], pins["query_tag"]),
        pipes=tuple(PipeStage(bool(pins[f"pipe_{i}_valid"]), pins[f"pipe_{i}_channel"])
                    for i in range(1, 5)),
    )


def _observe(before, tick, leaf, pins):
    def sample(name):
        return before(leaf + name, tick)

    slots = tuple(SlotState(
        bool(sample(f"io_grantStatus_{i}_valid")),
        sample(f"io_grantStatus_{i}_set"), sample(f"io_grantStatus_{i}_tag"),
    ) for i in range(SLOT_COUNT))
    d = DFields(*(sample("io_d_bits_" + field) for field in _D_NAMES)) if sample("io_d_valid") else None
    feedback = tuple(bool(sample(name)) for name in (
        "io_toReqArb_blockSinkReqEntrance_blockA_s1", "io_toReqArb_blockSinkReqEntrance_blockB_s1",
        "io_toReqArb_blockSinkReqEntrance_blockC_s1", "io_toReqArb_blockMSHRReqEntrance",
    ))
    return Observation(tick // 2, bool(pins["d_ready"]), d, bool(pins["h_ready"]),
                       bool(sample("io_prefetchResp_valid")), bool(pins["e_valid"]), pins["e_sink"],
                       slots, feedback)


def _tasks(acquired, release_edge):
    # Task ingress latency is the captured schedule. Address, full source,
    # opcode and data are derived from accepted A/C and the Home prescription.
    tasks = {}
    for uid, (edge, _, _, _, source, pa) in enumerate(acquired):
        lo, hi = _beats(source)
        latency = 5 if uid == 16 else 18
        tasks[edge + latency] = MainPipeTask(
            uid, _block(pa), ResponseFields(Opcode.GRANT_DATA, 64 + source, 0, False),
            hi << HALF_BITS | lo, req_source=3,
        )
    tasks[release_edge + 4] = MainPipeTask(
        17, _block(_pa(15)), ResponseFields(Opcode.RELEASE_ACK, 81, 0, False), 0,
    )
    return tasks


def _leaf_history(ticks, before, leaf, images, tasks, expected_ack, deferred):
    oracle = GrantBufferChecker()
    snapshots = [_observe(before, tick, leaf, pins) for tick, pins in zip(ticks, images, strict=True)]
    edges, adds, deletes, full, diagnostic = [], [], [], [], []
    d_count = 0
    for edge in _WINDOW:
        pins, obs = images[edge], snapshots[edge]
        task = tasks.get(edge)
        assert bool(pins["task_valid"]) == (task is not None)
        uid, sink = expected_ack.get(edge, (None, None))
        assert obs.e_fire == (uid is not None)
        if uid is not None:
            assert obs.e_sink == sink
        intent = _intent(pins, task)
        ack = None if uid is None else oracle.first_delivery(uid)
        work = CycleIntent(task, intent.d_ready, intent.h_ready,
                           None if ack is None else GrantAck(ack), intent.query, intent.pipes)
        qd, live_e, qh = oracle.model.occupancies
        a = sum(pipe.valid and pipe.channel == 1 for pipe in intent.pipes)
        if live_e == SLOT_COUNT:
            full.append(edge)
        assert live_e + a <= (SLOT_COUNT if deferred else 2), (edge, live_e, a)
        if deferred and edge in (1698, 1699, 1700, 1701, 1723, 1724, 1725, 1726, 1727, 1728, 1729, 1730, 1793, 1808, 1809):
            diagnostic.append((edge, qd, live_e, qh, a, tuple(p.channel if p.valid else 0 for p in intent.pipes),
                               task.uid if task else None, obs.feedback[0], obs.feedback[2], obs.feedback[3]))
        oracle.validate_ack_intent(work.ack)
        oracle.check_query(intent.query, obs.feedback[1])
        oracle.check_resources(intent.pipes, obs)
        after = snapshots[edge + 1].slots if edge + 1 < len(snapshots) else obs.slots
        checked, _, arrival = oracle.check_edge(work, obs, after)
        if arrival is not None and arrival.slot is not None:
            address = arrival.task.address
            adds.append([edge, arrival.slot, arrival.task.response.source - 64, address.tag << 18 | address.set_index << 8])
        if obs.e_fire:
            deletes.append([edge, obs.e_sink])
        d_count += obs.d_fire
        assert not obs.h_valid
        edges.append(FlightEdge(edge, intent, uid, sink, (checked.d_uid, checked.d_beat) if obs.d_fire else None))
    oracle.check_complete()
    assert d_count == 35 and len(adds) == len(deletes) == 17
    assert full == (list(range(1728, 1794)) if deferred else [])
    assert all(not obs.d and not obs.e_fire and not obs.h_valid for obs in snapshots[1809:])
    return tuple(edges), adds, deletes, diagnostic


def _admissions(before, ticks, parent, tasks):
    slice_path = parent + "slices_0."
    arb = slice_path + "reqArb."
    fields = ("sourceId", "set", "tag")
    sink = _transfers(ticks, before, arb + "io_sinkA_", fields)
    mshr = _transfers(ticks, before, arb + "io_mshrTask_", (*fields, "mshrId"))
    assert [(row[0], *row[1:4]) for row in sink if row[0] >= 1680] == [
        (1683, 78, 15, 8200), (1723, 79, 16, 8200),
    ]
    refill = [row for row in mshr if 1683 <= row[0] <= 1727]
    assert refill == [(1697, 78, 15, 8200, 0)], refill
    samples = []
    for edge in (1697, 1698, 1699, 1700, 1723, 1724, 1725, 1726, 1727, 1728, 1793):
        tick = ticks[edge]
        mshr_s1 = before(arb + "mshr_task_s1_valid", tick)
        s2 = before(arb + "io_taskToPipe_s2_valid", tick)
        samples.append((
            edge,
            [before(arb + "io_mshrTask_" + field, tick) for field in ("valid", "ready")],
            before(arb + "mshr_task_s1_bits_sourceId", tick) if mshr_s1 else None,
            [before(arb + "io_sinkA_" + field, tick) for field in ("valid", "ready")],
            before(arb + "io_taskToPipe_s2_bits_sourceId", tick) if s2 else None,
        ))
    assert samples[1][2] == samples[2][4] == 78
    assert samples[4][2] is None and samples[5][4] == 79
    main = slice_path + "mainPipe."
    for edge, stage, source in ((1700, 3, 78), (1725, 3, 79), (1726, 4, 79), (1727, 5, 79)):
        stage_prefix = main + f"task_s{stage}_"
        assert before(stage_prefix + "valid", ticks[edge]), (edge, stage)
        assert before(stage_prefix + "bits_sourceId", ticks[edge]) == source, (edge, stage)
        assert before(slice_path + f"grantBuf.io_pipeStatusVec_{stage - 1}_valid", ticks[edge])
    assert tasks[1700].response.source == 78 and tasks[1727].response.source == 79
    print("RequestArb edge/MSHR valid,ready/MSHR S1 source/A valid,ready/S2 source:", samples)
    print("MainPipe qualified sources: 1700 s3=78, 1725 s3=79, 1726 s4=79, 1727 s5=79")


@cache
def load_grant_flight(deferred):
    """Audit both captures and return only transaction-level leaf inputs."""
    _check_digest(_WORKSPACE / "inputs/rtl/GrantBuffer.sv", _LEAF_SHA)
    binding = json.loads((_CAPTURE / "binding.json").read_bytes())
    assert set(binding["rtl"].values()) == {_LEAF_SHA} and set(binding["rtl"]) == {"10", "76", "83"}
    _check_digest(_PORTS_CSV, binding["ports_sha"])
    _check_digest(_CAPTURE / "parent.sha256", binding["parent_manifest_sha"])
    sums = {name: digest for digest, name in (
        row.split() for row in (_CAPTURE / "SHA256SUMS").read_text().splitlines()
    )}
    for name, digest in sums.items():
        _check_digest(_CAPTURE / name, digest)

    flight = f"flight{int(deferred)}"
    outer, inner = (f"{flight}-{layer}" for layer in ("outer", "inner"))
    captures = (
        (outer, _TOP, _PARENT),
        (inner, "TOP.coupled_l2_top.CoupledL2.", ""),
    )
    ledger = json.loads((_CAPTURE / f"{flight}-ledger.json").read_bytes())
    for name, prefix, parent in captures:
        leaf = parent + "slices_0.grantBuf."
        ticks, before, _ = _capture_signals(_CAPTURE / f"{name}.fst", _EDGE_COUNT, prefix=prefix)
        vector = json.loads((_CAPTURE / f"{name}.json").read_bytes())
        images = list(_inputs(vector, ticks, before, leaf, sums[f"{name}.fst"]))
        assert [i for i, pins in enumerate(images) if pins["reset"]] == list(range(9))
        assert not any(pins["task_valid"] or pins["e_valid"] for pins in images[9:_WINDOW.start])
        if name == outer:
            acquired, release, _, acks = _outer_transactions(ticks, before, deferred)
            _check_home(ticks, before, acquired)
            tasks = _tasks(acquired, release)
            leaf_acks = {edge + 1: (uid, sink - 768) for edge, (uid, sink) in acks.items()}
        if deferred:
            _admissions(before, ticks, parent, tasks)
        history, adds, deletes, diagnostic = _leaf_history(
            ticks, before, leaf, images, tasks, leaf_acks, deferred,
        )
        assert adds == ledger["add"] and deletes == ledger["delete"]
        if name == outer:
            reference = history
        else:
            for actual, expected in zip(history, reference, strict=True):
                assert (actual.edge, actual.ack_uid, actual.ack_sink, actual.d_receipt) == (
                    expected.edge, expected.ack_uid, expected.ack_sink, expected.d_receipt,
                )
                assert actual.intent.task == expected.intent.task
                assert actual.intent.d_ready == expected.intent.d_ready
                assert actual.intent.h_ready == expected.intent.h_ready
                assert [(p.valid, p.channel if p.valid else 0) for p in actual.intent.pipes] == [
                    (p.valid, p.channel if p.valid else 0) for p in expected.intent.pipes
                ]
        if diagnostic:
            print(name, "pre-edge resource and handoff", diagnostic)
    return reference
