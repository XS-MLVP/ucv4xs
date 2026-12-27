"""Qualify the frozen CBOClean parent capture and project its leaf transactions."""

from dataclasses import replace
from functools import cache
from hashlib import sha256
import json

from suites.cache.l2.testbenches.grant_buffer.checker import GrantBufferChecker
from suites.cache.l2.testbenches.grant_buffer.transactions import GrantAck, MainPipeTask, Opcode, ResponseFields

from .parent_grant_flight import (
    FlightEdge, _MASK, _PORTS_CSV, _block, _inputs, _intent, _observe, _transfers,
)
from .parent_h_trace import _LEAF_SHA, _PARENT, _TOP, _WORKSPACE, _capture_signals, _check_digest


_CAPTURE = _WORKSPACE / "operator_inputs" / "grant-cboclean-quiet-20261224"
_LINE = 0x80200000
_SNOOP_LINE = 0x80200100
_ACQUIRE, _RELEASE, _CLEAN = range(3)
_TASK_EDGES = (1080, 1090, 1170)
_RETURN_EDGES = {1081: (_ACQUIRE, 0), 1082: (_ACQUIRE, 1),
                 1091: (_RELEASE, 0), 1171: (_CLEAN, 0)}


def _read(name):
    return json.loads((_CAPTURE / name).read_bytes())


def _binding():
    sums = {name: digest for digest, name in (
        row.split() for row in (_CAPTURE / "SHA256SUMS").read_text().splitlines()
    )}
    for name, digest in sums.items():
        _check_digest(_CAPTURE / name, digest)
    binding = _read("binding.json")
    assert binding["rtl"]["GrantBuffer.sv"] == _LEAF_SHA
    assert binding["rtl"]["Slice.sv"] == sums["Slice.sv"]
    _check_digest(_PORTS_CSV, binding["ports"])
    _check_digest(_WORKSPACE / "inputs/rtl/GrantBuffer.sv", _LEAF_SHA)
    for run, stem in zip(binding["runs"], ("76-269", "83-315"), strict=True):
        assert run["sha"] == sums[f"{stem}.fst"]
        receipt, cases = (_read(f"{stem}-{name}.json") for name in ("receipt", "cases"))
        assert receipt["run"] == f"results/{run['run']}" and receipt["order"] == run["order"]
        assert receipt["waveforms"][run["wave"]][2] == (_CAPTURE / f"{stem}.fst").stat().st_size
        assert cases["cases"][run["node"]]["phases"]["call"]["outcome"] == "passed"
    manifest = _read("76-269-manifest.json")
    native = next(row["build"] for row in manifest["artifacts"] if row["kind"] == "native")
    library, = (digest for path, digest in native["files"].items() if path.endswith("/libUTl2top.so"))
    assert library == _read("source-events.json")["build_sha256"]
    return binding


def _field(value, shift, mask):
    return (value >> shift) & mask


def _flits(ticks, before, lane):
    wire = "io_chi_" + lane + "_flit"
    return [(tick // 2, before(wire, tick)) for tick in ticks if before(wire + "v", tick)]


def _home(ticks, before, dirty):
    req = _flits(ticks, before, "tx_req")
    rxdat = _flits(ticks, before, "rx_dat")
    snoop = _flits(ticks, before, "rx_snp")
    rxrsp = _flits(ticks, before, "rx_rsp")
    txrsp = _flits(ticks, before, "tx_rsp")
    txdat = _flits(ticks, before, "tx_dat")

    assert [(edge, _field(flit, 62, 127), _field(flit, 72, (1 << 48) - 1))
            for edge, flit in req] == [(1068, 7, _LINE), (1102, 0x17, _LINE), (1155, 8, _LINE)]
    read_txn, write_txn, clean_txn = [_field(flit, 26, 4095) for _, flit in req]
    assert [(edge, _field(flit, 26, 4095), _field(flit, 49, 15), _field(flit, 79, 3))
            for edge, flit in rxdat] == [(1074, read_txn, 4, 0), (1075, read_txn, 4, 2)]
    # The prescribed Home CompData payload for these two input beats is zero.
    assert tuple(_field(flit, 130, _MASK) for _, flit in rxdat) == (0, 0)
    [(snp_edge, snp)] = snoop
    assert (snp_edge, _field(snp, 50, 31), _field(snp, 55, (1 << 45) - 1) << 3) == (
        1095, 7, _SNOOP_LINE,
    )
    assert [(edge, _field(flit, 38, 31), _field(flit, 26, 4095))
            for edge, flit in rxrsp] == [(1150, 5, write_txn), (1165, 4, clean_txn)]
    dbid = _field(rxrsp[0][1], 54, 4095)
    home = _field(rxrsp[0][1], 15, 2047)
    assert [(edge, _field(flit, 38, 31), _field(flit, 26, 4095),
             _field(flit, 4, 2047), _field(flit, 43, 7))
            for edge, flit in txrsp] == [
                (1078, 2, _field(rxdat[0][1], 65, 4095), _field(rxdat[0][1], 15, 2047), 0),
                (1103, 1, _field(snp, 15, 4095), _field(snp, 4, 2047), 0),
            ]
    assert [(edge, _field(flit, 26, 4095), _field(flit, 4, 2047), _field(flit, 49, 15),
             _field(flit, 55, 7), _field(flit, 79, 3), _field(flit, 98, 0xffffffff),
             _field(flit, 130, _MASK))
            for edge, flit in txdat] == [
                (1157 + beat, dbid, home, 2, 6, 2 * beat, 0xffffffff, word)
                for beat, word in enumerate(dirty)
            ]


def _tasks(ticks, before, arb):
    """Create independent D obligations from the accepted A/C and Home contract."""
    lane = "auto_inner_l1_l2_fabric_in_0_"
    request = ("opcode", "param", "size", "source", "address")
    acquired, released = (_transfers(ticks, before, lane + kind + "_", request + extra)
                          for kind, extra in (("a", ()), ("c", ("corrupt", "data"))))
    [(a_edge, *acquire), (cbo_edge, *clean)] = acquired
    assert acquire == [6, 1, 6, 0, _LINE] and clean == [12, 0, 6, 17, _LINE]
    dirty = tuple(int.from_bytes(sha256((_LINE + beat * 32).to_bytes(8, "little")).digest(), "little")
                  for beat in range(2))
    assert [row[1:] for row in released] == [(7, 1, 6, 17, _LINE, 0, word) for word in dirty]
    _home(ticks, before, dirty)

    [(grant0, *first), (grant1, *second), (release_ack, *release), (cbo_ack, *cbo)] = _transfers(
        ticks, before, lane + "d_", ("opcode", "source", "size", "denied", "corrupt", "sink", "data"),
    )
    [(e_edge, sink)] = _transfers(ticks, before, lane + "e_", ("sink",))
    assert first == second == [Opcode.GRANT_DATA, acquire[3], 6, 0, 0, sink, 0]
    assert release[:5] == [Opcode.RELEASE_ACK, released[0][4], 6, 0, 0]
    assert cbo[:2] == [Opcode.CBO_ACK, clean[3]] and cbo[3:5] == [0, 0]
    assert a_edge < grant0 < grant1 < e_edge < released[0][0] < released[1][0] < release_ack < cbo_edge
    assert 1165 < cbo_ack
    address = _block(acquire[-1])
    leaf_sources = (acquire[3] + 64, released[0][4] + 64, clean[3] + 64)
    assert _transfers(ticks, before, arb + "io_sinkA_", ("opcode", "sourceId", "set", "tag")) == [
        (1063, 6, leaf_sources[0], address.set_index, address.tag),
        (1094, 12, leaf_sources[2], address.set_index, address.tag),
    ]
    # Leaf param 1 for CBOAck is the bound input projection, independent of
    # the response opcode, status, and generation prescribed by the contract.
    return {
        1080: MainPipeTask(_ACQUIRE, address, ResponseFields(Opcode.GRANT_DATA, leaf_sources[0], 0, False),
                           0, req_source=3),
        1090: MainPipeTask(_RELEASE, address, ResponseFields(Opcode.RELEASE_ACK, leaf_sources[1], 0, False), 0),
        1170: MainPipeTask(_CLEAN, address, ResponseFields(Opcode.CBO_ACK, leaf_sources[2], 1, False), 0),
    }, (1085, sink - 768)


def _queue_state(before, leaf, tick):
    queue = leaf + "grantQueue."
    return tuple(before(queue + name, tick) for name in ("enq_ptr_value", "deq_ptr_value", "io_count"))


def _queue_steps(before, leaf, ticks, writes, reads):
    """Observe physical pointers and count on both sides of each actual queue edge."""
    for n, (tick, next_tick) in enumerate(zip(ticks, ticks[1:])):
        wr, rd, count = _queue_state(before, leaf, tick)
        put, get = int(n in writes), int(n in reads)
        assert (_queue_state(before, leaf, next_tick)
                == ((wr + put) % 16, (rd + get) % 16, count + put - get)), (n, wr, rd, count)


def _confirm_inner_completion():
    ticks, before, _ = _capture_signals(_CAPTURE / "83-315.fst", None, prefix="TOP.coupled_l2_top.CoupledL2.")
    leaf = "slices_0.grantBuf."
    assert {2340, 2342, 2344} <= set(ticks)
    assert tuple(before(leaf + key, 2340) for key in (
        "io_d_task_valid", "io_d_task_bits_task_opcode", "io_d_task_bits_task_sourceId",
    )) == (1, Opcode.CBO_ACK, 81)
    assert tuple(before(leaf + key, 2342) for key in (
        "io_d_valid", "io_d_ready", "io_d_bits_opcode", "io_d_bits_source",
        "io_d_bits_denied", "io_d_bits_corrupt",
    )) == (1, 1, Opcode.CBO_ACK, 81, 0, 0)
    _queue_steps(before, leaf, (2340, 2342, 2344), {0}, {1})


@cache
def load_quiet_clean():
    """Audit the parent histories and return only 076 transaction-level work."""
    binding = _binding()
    ticks, before, _ = _capture_signals(_CAPTURE / "76-269.fst", 1209)
    leaf = _PARENT + "slices_0.grantBuf."
    pins = tuple(_inputs(_read("76-269-input.json"), ticks, before, leaf, binding["runs"][0]["sha"]))
    tasks, (e_edge, sink) = _tasks(ticks, before, _PARENT + "slices_0.reqArb.")
    _confirm_inner_completion()
    assert tuple(tasks) == _TASK_EDGES
    assert [edge for edge, row in enumerate(pins) if row["task_valid"]] == list(_TASK_EDGES)
    assert [edge for edge, row in enumerate(pins) if row["e_valid"]] == [e_edge]
    snap = tuple(_observe(before, tick, leaf, row) for tick, row in zip(ticks, pins, strict=True))
    assert not any(obs.d or obs.h_valid or obs.e_fire for obs in snap[:1063])
    assert all(not slot.valid for slot in snap[1063].slots)
    _queue_steps(before, leaf, ticks[1063:], {n - 1063 for n in _TASK_EDGES},
                 {1081 - 1063, 1091 - 1063, 1171 - 1063})

    oracle = GrantBufferChecker()
    result = []
    for edge in range(1063, len(ticks)):
        obs, row = snap[edge], pins[edge]
        task = tasks.get(edge)
        if task:
            assert row["task_channel"] == (4 if task.uid == _RELEASE else 1)
        intent = _intent(row, task)
        ack_uid, ack_sink = (None, None)
        if edge == e_edge:
            ack_uid, ack_sink = _ACQUIRE, sink
            token = oracle.first_delivery(ack_uid)
            assert token.sink == ack_sink
            intent_with_e = GrantAck(token)
        else:
            intent_with_e = None
        checked_intent = replace(intent, ack=intent_with_e)
        assert not obs.h_valid and obs.e_fire == (edge == e_edge)
        oracle.validate_ack_intent(intent_with_e)
        oracle.check_query(intent.query, obs.feedback[1])
        oracle.check_resources(intent.pipes, obs)
        after = snap[min(edge + 1, len(ticks) - 1)].slots
        checked, _, _ = oracle.check_edge(checked_intent, obs, after)
        delivery = (checked.d_uid, checked.d_beat) if checked.d_fire else None
        assert delivery == _RETURN_EDGES.get(edge), (edge, delivery)
        result.append(FlightEdge(edge, intent, ack_uid, ack_sink, _RETURN_EDGES.get(edge)))
    oracle.check_complete()
    assert not any(obs.d or obs.e_fire or obs.h_valid or any(slot.valid for slot in obs.slots)
                   for obs in snap[1172:])
    return tuple(result)
