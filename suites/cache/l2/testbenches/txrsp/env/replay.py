"""Decode frozen L2Top captures for the two TXRSP replay scenarios.

This module binds the capture format to logical observations and drive
records. The scenarios own the protocol, FIFO and completion checks.
"""

import csv
import hashlib
import json
from bisect import bisect_left
from dataclasses import dataclass, fields
from functools import cache
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.txrsp.transactions import Drive, MshrPayload, Offer, PipePayload, PipeStatus

from .bundle import DRIVER_INPUTS, PORTS


_WORKSPACE = historical_path("l2", "txrsp")
_TOP = "TOP.l2top_top.L2Top."
_SLICE = _TOP + "inner_l2cache.slices_0."
_MSHR_0 = _SLICE + "mshrCtl.mshrs_0."
_TILELINK = _TOP + "auto_inner_l1_l2_fabric_in_0_"
_LEAF = _SLICE + "txrsp."
_FIRST_PACKET_BUILD = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"
_PORTS_SHA = "93e9f9d252fdb29418147a9648c87ac82c595e9442491d6c6672e875b9e848ac"


_FIRST_PACKET_CAPTURES = {
    "ack-adj": (
        "a53598ca4dfc7f87e4c729a6abf570927cdff47e0805cbe71d2d5ac17739bbfd",
        "2f6121410874d35a206e2f50a6d50012514c960230329c1025bd719255417df7",
        (2195, 2197, 2197, 2199),
    ),
    "ack-gap": (
        "9907c37c1bd230664a37978bdc374a7ff9497405e7877dcb958afbd13a1ac709",
        "ceb1ba478cbe2da7a22a8f5f52a8481dc2d1265f0ff60cbb34603ed21d7612c8",
        (2195, 2229, 2197, 2199),
    ),
    "ack-late": (
        "0f851c2d7383586e45229ecb020cbf8fdbd0c06fbd7b168098ade2e9d0d289c0",
        "22e15686d2b027e20e13e717496d05ce6fc46964cd8b18a5ab0db8e1e004e3bc",
        (2227, 2229, 2229, 2231),
    ),
}

_Q14_CAPTURES = {
    "q14-14-1214": (
        "08fa337a59014a2fc8d9901479e0f5c5d3ff9c45aa32e5b9a3891a640420ddcb",
        "13e398311b69c77239188a2542e5303610cedb1efee54dcc26e87ef532b97aa6",
        "884fa0287824d6cb0a178fb8922c2901f8fc58a087b5c94272693ed5fbe2dd6b",
    ),
    "q14-14-1220": (
        "b5773b1a270022cc7734ee9d7ac8060e3e6986931a59c6253ec846e38b745cd8",
        "1998d048ce520074bcdfeaa2fe0c3d37af75d506b705a8159ed18c4ed3071515",
        "3383e1a3d0a2f4da5e06c4230a11d08abd8032fbf474ac09ac7e896fc6ed285b",
    ),
    "q14-try": (
        "507afb79f73ace660dd3902e3df8efdabe198caa45995017711b005408a307bf",
        "26960de0a3ccf8e6cacfe9d2997cde525a12c6a7d8e92893eacd2a9c5eb17807",
        "a569919b4445031af3a150bcbe6f975a524698017ac852d4d5156892579cf8eb",
    ),
    "q14-16-1214": (
        "71e50ca5f99a5cccb83963e520b47f51cd7399dd639d9f6b696366bce257e900",
        "8362f8594fcdc11ed195d2dd2fea9ba3eee175ee3f757184d031818ee0b06a2c",
        "05571fec355d1743a3aa12120457eb4530f9c7b8ed4865e45d8df0d2348e0ce9",
    ),
}

FIRST_PACKET_CAPTURES = tuple(_FIRST_PACKET_CAPTURES)
Q14_CAPTURES = tuple(_Q14_CAPTURES)


@dataclass(frozen=True)
class ReadBeat:
    edge: int
    data_id: int
    home: int
    dbid: int
    data: int


@dataclass(frozen=True)
class ParentRead:
    beats: tuple[ReadBeat, ...]
    grants: tuple[tuple[int, int, int], ...]  # Edge, sink, data
    grant_ack: tuple[int, int]  # Edge, sink


@dataclass(frozen=True)
class FirstPacketReplay:
    read: ParentRead
    accepted: tuple[int, MshrPayload]
    delivered: tuple[int, MshrPayload]  # Projection onto the same four fields
    link_edge: int
    link_identity: tuple[int, int, int]
    ready_edges: tuple[tuple[int, bool], ...]


@dataclass(frozen=True)
class ReplayInput:
    tick: int
    reset: bool
    out_ready: bool
    pipe_valid: bool
    pipe_payload: PipePayload
    mshr_valid: bool
    mshr_payload: MshrPayload
    status: tuple[PipeStatus, ...]

    def drive(self, pipe: Offer | None, compack: Offer) -> Drive:
        """Attach the scenario's UIDs to the valid captured offers."""
        assert self.pipe_valid == (pipe is not None)
        mshr = compack if self.mshr_valid else None
        if pipe is not None:
            assert pipe.payload == self.pipe_payload
        if mshr is not None:
            assert mshr.payload == self.mshr_payload
        return Drive(
            pipe=pipe, mshr=mshr, status=self.status, out_ready=self.out_ready,
            reset=self.reset, invalid_pipe_payload=self.pipe_payload if pipe is None else None,
            invalid_mshr_payload=self.mshr_payload if mshr is None else None,
        )


@dataclass(frozen=True)
class SnoopAdmission:
    tick: int
    offered_txn: int
    requester: int
    txn: int
    opcode: int
    address: int
    tag: int


@dataclass(frozen=True)
class ReleaseSample:
    occupancy: int
    control: tuple[int, int, int]
    status: tuple[PipeStatus, ...]
    pipe_valid: bool
    mshr_valid: bool
    mshr_payload: MshrPayload
    out_valid: bool
    out_ready: bool
    out_txn: int | None


@dataclass(frozen=True)
class Release:
    tick: int
    pre: ReleaseSample
    post: ReleaseSample
    next_pre: ReleaseSample


@dataclass(frozen=True)
class LinkResponse:
    tick: int
    fields: tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class Q14Replay:
    read: ParentRead
    inputs: tuple[ReplayInput, ...]
    snoops: tuple[SnoopAdmission, ...]
    accepted_mshr: tuple[int, ...]
    releases: tuple[Release, ...]
    pops: tuple[tuple[int, int], ...]
    link: tuple[LinkResponse, ...]
    occupancy: int


def _verified_bytes(path, digest):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest, path
    return raw


def _wave_reader(path):
    from pywellen import Waveform

    wave = Waveform(str(path))
    signals = {var.full_name: var for var in wave.all_vars()}

    @cache
    def changes(name):
        assert name in signals, f"missing FST signal {name}"
        return tuple(zip(*signals[name].signal, strict=True))

    def pre(name, tick):
        ticks, values = changes(name)
        index = bisect_left(ticks, tick) - 1
        assert index >= 0, f"{name} has no value before edge {tick}"
        return values[index]

    def sample_fields(prefix, names, tick):
        return tuple(pre(prefix + name, tick) for name in names)

    return changes, pre, sample_fields


def load_first_packet(name: str) -> FirstPacketReplay:
    """Bind the three isolated-read captures to the leaf replay schedule."""
    root = _WORKSPACE / "operator_inputs" / "chi-first-packet-20261216" / name
    fst_digest, events_digest, expected_edges = _FIRST_PACKET_CAPTURES[name]
    fst_path = root / "cdp.fst"
    _verified_bytes(fst_path, fst_digest)
    record = json.loads(_verified_bytes(root / "events.json", events_digest))
    assert record["build_sha256"] == _FIRST_PACKET_BUILD
    events = record["events"]
    changes, pre, sample_fields = _wave_reader(fst_path)

    clock, levels = changes(_SLICE + "clock")
    edges = tuple(edge for edge, level in zip(clock, levels, strict=True) if level and edge > 2158)

    def fires(prefix, edge):
        return pre(prefix + "valid", edge) and pre(prefix + "ready", edge)

    # Bind the isolated read to the actual L1 A handshake and outgoing CHI REQ.
    address = 0x80020000
    req, = (row for row in events if row["event"] == "chi_req" and int(row["addr"], 0) == address)
    assert int(req["opcode"], 0) == 0x26
    req_flit = int(req["flit"], 0)
    req_edge, = (edge for edge in edges if pre(_TOP + "io_chi_tx_req_flitv", edge)
                 and pre(_TOP + "io_chi_tx_req_flit", edge) == req_flit)
    a_edge, = (edge for edge in edges if fires(_TILELINK + "a_", edge)
               and pre(_TILELINK + "a_bits_address", edge) == address)
    assert a_edge < req_edge
    assert sample_fields(_TILELINK + "a_bits_", ("opcode", "param", "size"), a_edge) == (6, 0, 6)
    source = pre(_TILELINK + "a_bits_source", a_edge)
    a_row, = (row for row in events if row["event"] == "dcache_a" and int(row["pa"], 0) == address)
    assert a_row["source"] == source
    assert (req_flit >> 72) & ((1 << 48) - 1) == address
    assert (req_flit >> 62) & 0x7f == 0x26
    txn_id = (req_flit >> 26) & 0xfff
    assert txn_id == 0  # This isolated slice transaction uses MSHR 0.
    slice_req = _SLICE + "io_out_tx_req_"
    local_req, = (edge for edge in edges if a_edge < edge <= req_edge and fires(slice_req, edge)
                  and pre(slice_req + "bits_addr", edge) == address)
    assert sample_fields(slice_req + "bits_", ("txnID", "opcode", "expCompAck"), local_req) == (
        txn_id, 0x26, 1)
    record_offset = req_edge - 2 * req["cycle"]

    # The MSHR lane is a Valid event, without a ready. Slice RXDAT carries the
    # DataID that is dropped on the lane. Match at the same pre-edge.
    beats = []
    for edge in edges:
        if edge <= req_edge or not pre(_MSHR_0 + "io_resps_rxdat_valid", edge):
            continue
        rx = _SLICE + "io_out_rx_dat_"
        assert pre(rx + "valid", edge)
        opcode, txn, home, dbid, resp, error, data_id, data = sample_fields(
            rx + "bits_", ("opcode", "txnID", "homeNID", "dbID", "resp", "respErr", "dataID", "data"), edge)
        assert (opcode, txn, resp, error) == (4, txn_id, 2, 0)
        assert sample_fields(_MSHR_0 + "io_resps_rxdat_bits_",
                      ("chiOpcode", "homeNID", "dbID", "resp", "respErr", "corrupt"), edge) == (
                          opcode, home, dbid, resp, error, 0)
        beats.append(ReadBeat(edge, data_id, home, dbid, data))

    # Correlate external credit-link injections to the accepted Slice data.
    # Bit offsets are from the fixed L2Top CHI binding cited in the input review.
    injections = [row for row in events if row["event"] == "chi_rxdat"
                  and int(row["address"], 0) == address]
    for beat, row in zip(beats, injections, strict=True):
        edge = 2 * row["cycle"] + record_offset
        raw = int(row["flit"], 0)
        assert edge < beat.edge and pre(_TOP + "io_chi_rx_dat_flitv", edge)
        assert pre(_TOP + "io_chi_rx_dat_flit", edge) == raw
        assert ((raw >> 26) & 0xfff, (raw >> 65) & 0xfff, (raw >> 79) & 3,
                (raw >> 130) & ((1 << 256) - 1)) == (txn_id, beat.dbid, beat.data_id, beat.data)

    def responses(prefix):
        return tuple((edge, sample_fields(prefix + "bits_", ("tgtID", "txnID", "opcode", "traceTag"), edge))
                     for edge in edges if edge > req_edge and fires(prefix, edge))

    parent_in = responses(_LEAF + "io_mshrRsp_")
    parent_out = responses(_LEAF + "io_out_")
    (offer_edge, mshr_word), = parent_in
    (out_edge, out_word), = parent_out
    assert tuple(beat.edge for beat in beats) + (offer_edge, out_edge) == expected_edges
    assert not pre(_MSHR_0 + "state_w_grantlast", offer_edge)
    rsp_row, = (row for row in events if row["event"] == "chi_rsp" and row["cycle"] > req["cycle"])
    link_edge = 2 * rsp_row["cycle"] + record_offset
    rsp_flit = int(rsp_row["flit"], 0)
    assert sample_fields(_TOP + "io_chi_tx_rsp_", ("flitv", "flit"), link_edge) == (1, rsp_flit)
    link_identity = ((rsp_flit >> 4) & 0x7ff, (rsp_flit >> 26) & 0xfff, (rsp_flit >> 38) & 0x1f)

    grants = []
    for edge in edges:
        if edge <= a_edge or not fires(_TILELINK + "d_", edge):
            continue
        opcode, owner, sink, data, denied, corrupt = sample_fields(
            _TILELINK + "d_bits_", ("opcode", "source", "sink", "data", "denied", "corrupt"), edge)
        assert (opcode, owner, denied, corrupt) == (5, source, 0, 0)
        grants.append((edge, sink, data))
    grant_ack, = ((edge, pre(_TILELINK + "e_bits_sink", edge)) for edge in edges
                  if edge > a_edge and fires(_TILELINK + "e_", edge))
    # The operator event log observes both GrantData beats before recording one
    # pointer_grant record. Reconcile its cycle/sink with the actual D/E fires.
    grant_row, = (row for row in events if row["event"] == "pointer_grant")
    e_row, = (row for row in events if row["event"] == "dcache_e")
    assert grants[-1][:2] == (2 * grant_row["cycle"] + record_offset, grant_row["sink"])
    assert grant_ack == (2 * e_row["cycle"] + record_offset, e_row["sink"])
    window = tuple(edge for edge in edges if req_edge <= edge <= grant_ack[0] + 4)
    assert not any(pre(_LEAF + "io_pipeRsp_valid", edge) for edge in window)
    return FirstPacketReplay(
        read=ParentRead(tuple(beats), tuple(grants), grant_ack),
        accepted=(offer_edge, MshrPayload(*mshr_word)),
        delivered=(out_edge, MshrPayload(*out_word)),
        link_edge=link_edge, link_identity=link_identity,
        ready_edges=tuple((edge, bool(pre(_LEAF + "io_out_ready", edge))) for edge in window),
    )


def _q14_parent_read(path, report, events):
    changes, pre, sample_fields = _wave_reader(path)

    def expect_fire(channel, tick):
        assert sample_fields(_TILELINK + channel + "_", ("valid", "ready"), tick) == (1, 1)

    clocks, levels = changes(_TOP + "clock")
    assert [t for t, level in zip(clocks, levels, strict=True) if level] == list(
        range(1, report["last"] + 1, 2)
    )
    first_rsp = next(row for row in events if row[1] == "rsp")
    offset = report["external"][0][0] - 2 * first_rsp[0]

    a_row, = (row for row in events if row[1] == "a")
    req_row, = (row for row in events if row[1] == "req")
    a_tick, req_tick = (2 * row[0] + offset for row in (a_row, req_row))
    expect_fire("a", a_tick)
    address, opcode, param, size, source = sample_fields(
        _TILELINK + "a_bits_", ("address", "opcode", "param", "size", "source"), a_tick,
    )
    raw_req = int(req_row[2], 16)
    assert a_tick < req_tick and (address, opcode, param, size) == (0x80020000, 6, 0, 6)
    assert sample_fields(_TOP + "io_chi_tx_req_", ("flitv", "flit"), req_tick) == (1, raw_req)
    assert (raw_req >> 72) & ((1 << 48) - 1) == address
    assert (raw_req >> 62) & 0x7f == 0x26
    req_txn = (raw_req >> 26) & 0xfff
    assert req_txn == 0

    beats = []
    for tick, row in zip(report["rxdat"], (row for row in events if row[1] == "dat"), strict=True):
        rx = _SLICE + "io_out_rx_dat_"
        assert req_tick < tick and pre(rx + "valid", tick)
        assert pre(_MSHR_0 + "io_resps_rxdat_valid", tick)
        txn, opcode, home, dbid, data_id, data = sample_fields(
            rx + "bits_", ("txnID", "opcode", "homeNID", "dbID", "dataID", "data"), tick,
        )
        raw = int(row[2], 16)
        injection = 2 * row[0] + offset
        assert req_tick < injection < tick
        assert sample_fields(_TOP + "io_chi_rx_dat_", ("flitv", "flit"), injection) == (1, raw)
        assert (txn, opcode) == (req_txn, 4)
        assert ((raw >> 65) & 0xfff, (raw >> 79) & 3, (raw >> 130) & ((1 << 256) - 1)) == (
            dbid, data_id, data,
        )
        beats.append(ReadBeat(tick, data_id, home, dbid, data))

    grants = []
    for cycle, _, sink in (row for row in events if row[1] == "d"):
        tick = 2 * cycle + offset
        expect_fire("d", tick)
        assert sample_fields(_TILELINK + "d_bits_", ("opcode", "source", "sink", "denied", "corrupt"), tick) == (
            5, source, sink, 0, 0,
        )
        grants.append((tick, sink, pre(_TILELINK + "d_bits_data", tick)))
    (cycle, _, sink), = (row for row in events if row[1] == "e")
    ack_tick = 2 * cycle + offset
    expect_fire("e", ack_tick)
    assert pre(_TILELINK + "e_bits_sink", ack_tick) == sink
    return ParentRead(tuple(beats), tuple(grants), (ack_tick, sink))


def _q14_inputs(inputs):
    ports = _WORKSPACE / "inputs" / "rtl2spec" / "evidence" / "ports.csv"
    raw = _verified_bytes(ports, _PORTS_SHA)
    widths = {row["name"]: int(row["width"]) for row in csv.DictReader(raw.decode().splitlines())
              if row["direction"] == "input" and row["name"] != "clock"}
    assert len(widths) == 34 and widths == {name: PORTS[name][1] for name in DRIVER_INPUTS}
    updates = {int(index): changes for index, changes in inputs["changes"].items()}
    edge_count = inputs["edges"]
    assert updates[0].keys() == widths.keys()
    for index, changes in updates.items():
        assert 0 <= index < edge_count
        assert all(type(value) is int and 0 <= value < 1 << widths[name]
                   for name, value in changes.items())

    state = {}
    for index in range(edge_count):
        state.update(updates.get(index, {}))
        yield _q14_input(2 * index + 1, state)


def _q14_input(tick, values):
    def payload(prefix, payload_type):
        return payload_type(*(values[f"{prefix}_bits_{field.name}"] for field in fields(payload_type)))

    status = tuple(
        PipeStatus(values[f"{name}_valid"], values[f"{name}_bits_channel"],
                   values[f"{name}_bits_txChannel"], values[f"{name}_bits_mshrTask"])
        for name in (f"io_pipeStatusVec_{slot}" for slot in range(1, 5))
    )
    return ReplayInput(
        tick=tick, reset=bool(values["reset"]), out_ready=bool(values["io_out_ready"]),
        pipe_valid=bool(values["io_pipeRsp_valid"]),
        pipe_payload=payload("io_pipeRsp", PipePayload),
        mshr_valid=bool(values["io_mshrRsp_valid"]),
        mshr_payload=payload("io_mshrRsp", MshrPayload),
        status=status,
    )


def _release_sample(row):
    mshr_valid, *mshr_payload = row["mshr"]
    out_valid, out_ready, out_txn = row["out"]
    return ReleaseSample(
        occupancy=row["q"], control=tuple(row["ctrl"]),
        status=tuple(PipeStatus(*slot) for slot in row["slots"]),
        pipe_valid=bool(row["pipe"]), mshr_valid=bool(mshr_valid),
        mshr_payload=MshrPayload(*mshr_payload),
        out_valid=bool(out_valid), out_ready=bool(out_ready), out_txn=out_txn,
    )


def load_q14(name: str) -> Q14Replay:
    """Bind a parent capture and its complete non-clock input history."""
    root = _WORKSPACE / "operator_inputs" / "txrsp-q14-20261216"
    capture_dir = root / name
    with (root / "SHA256SUMS").open() as stream:
        sums = {path: digest for digest, path in map(str.split, stream)}

    def verified(filename, digest):
        assert sums[f"{name}/{filename}"] == digest
        return _verified_bytes(capture_dir / filename, digest)

    fst_sha, report_sha, events_sha = _Q14_CAPTURES[name]
    verified("flow.fst", fst_sha)
    report = json.loads(verified("report.json", report_sha))
    events = json.loads(verified("events.json", events_sha))["events"]
    inputs = json.loads(verified("txrsp-inputs.json", report["inputs_sha"]))
    assert inputs["parent_sha"] == report["sha"] == fst_sha
    assert report["last"] == 2 * inputs["edges"] - 1

    return Q14Replay(
        read=_q14_parent_read(capture_dir / "flow.fst", report, events),
        inputs=tuple(_q14_inputs(inputs)),
        snoops=tuple(
            SnoopAdmission(tick, offered_txn, requester, txn, opcode, address, tag)
            for (tick, offered_txn), (_, requester, txn, opcode, address, tag)
            in zip(report["pipes"], report["snoops"], strict=True)
        ),
        accepted_mshr=tuple(report["accepted_mshr"]),
        releases=tuple(
            Release(row["tick"], _release_sample(row["pre"]), _release_sample(row["post"]),
                    _release_sample(row["next"]))
            for row in report["release"]
        ),
        pops=tuple(tuple(pop) for pop in report["pops"]),
        link=tuple(LinkResponse(tick, tuple(response)) for tick, *response in report["external"]),
        occupancy=report["n"],
    )
