"""Read digest-pinned L2Top histories without modifying external evidence."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from ucv.runtime import historical_path

from pywellen import Waveform

from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, FabricRequest, FabricReturn, RefillCommit, RefillRead, RefillStorageSample


_ROOT = historical_path("l2", "rxdat") / "operator_inputs/llc-ordinary-dat-20261211"
_TOP = "TOP.l2top_top.L2Top."
_SLICE = _TOP + "inner_l2cache.slices_0."


def _verified_inputs():
    manifest = (_ROOT / "witness.sha256").read_bytes()
    if sha256(manifest).hexdigest() != "f80a90f26ab99708499f21742972e9a541657f72b6f61b2c24ce019cf79f5092":
        raise ValueError("unexpected ordinary read witness")
    for row in manifest.decode().splitlines():
        digest, name = row.split()
        if sha256((_ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"changed ordinary read witness {name}")
    rows = (_ROOT / "run.log").read_text().splitlines()
    request = int(rows[0].split("original=")[1].split()[0], 16)
    routed = int(rows[0].split("routed=")[1].split()[0], 16)
    emitted = tuple(int(row.split()[-1], 16) for row in rows if row.startswith("RN DAT "))
    source = tuple(int(row.split("data=")[1], 16) for row in rows if row.startswith("AXI R "))
    if request ^ routed != 0x20 or len(emitted) != 2 or len(source) != 2:
        raise ValueError("unexpected request route or line length")
    return request, emitted, source


def _sample(trace, time):
    return next(value for when, value in reversed(trace) if when <= time)


@dataclass(frozen=True)
class Write:
    edge: int
    slot: int
    mask: int
    halves: tuple[int, int]
    before: tuple[int, int, int, int]
    after: tuple[int, int, int, int]
    response: tuple[int, int, int, int]


@dataclass(frozen=True)
class History:
    name: str
    request: int
    emitted: tuple
    source: tuple
    replayed: tuple
    writes: tuple
    lifetime: tuple
    other_writes: tuple
    req_edge: int
    requests: tuple[FabricRequest, ...]
    returns: tuple[FabricReturn, ...]
    last_edge: int
    acks: tuple

    @property
    def beats(self):
        return tuple(_project(word) for _, word in self.replayed)


def _project(word):
    """Leaf projection of the 422-bit external DAT format in receive.py."""
    return DatBeat(
        valid=1, txn_id=word >> 26 & 0xFFF, home_nid=word >> 38 & 0x7FF,
        opcode=word >> 49 & 15, resp_err=word >> 53 & 3, resp=word >> 55 & 7,
        db_id=word >> 65 & 0xFFF, data_id=word >> 79 & 3, trace_tag=word >> 93 & 1,
        data=word >> 130 & ((1 << 256) - 1), data_check=word >> 386 & 0xFFFFFFFF,
        poison=word >> 418 & 15,
    )


def _observe(wave, name, request, emitted, source):
    buf = _SLICE + "refillBuf."
    leaf = _SLICE + "rxdat."
    mshr = _SLICE + "mshrCtl.mshrs_0."
    fabric = _TOP + "auto_inner_l1_l2_fabric_in_"
    lane = 2
    paths = {
        "clock": _TOP + "clock", "buffer_clock": buf + "clock",
        "status": mshr + "io_status_valid", "accept": mshr + "io_resps_rxdat_valid",
        "response": leaf + "io_in_valid", "last": leaf + "io_in_respInfo_last",
        "position": leaf + "io_out_bits_dataID", "valid": leaf + "io_out_valid",
        "write": buf + "io_w_0_valid", "other": buf + "io_w_1_valid",
        "slot": buf + "io_w_0_bits_id", "mask": buf + "io_w_0_bits_beatMask",
        "payload": buf + "io_w_0_bits_data_data",
        "credit": _TOP + "io_chi_rx_dat_lcrdv", "active": _TOP + "io_chi_rx_linkactiveack",
    }
    cells = ("buffer_0_0", "buffer_0_1", "buffer_1_0", "buffer_1_1")
    paths.update({cell: buf + cell for cell in cells})
    for channel in ("tx_req", "rx_dat", "tx_rsp"):
        for suffix in ("_flitv", "_flit"):
            paths[channel + suffix] = _TOP + "io_chi_" + channel + suffix
    fields = {
        "a": ("opcode", "source", "size", "address", "corrupt"),
        "d": ("opcode", "source", "size", "data", "denied", "corrupt"),
    }
    for channel, payload in fields.items():
        prefix = f"{fabric}{lane}_{channel}_"
        for field in ("valid", "ready", *("bits_" + key for key in payload)):
            paths[f"{channel}_{field}"] = prefix + field
    signals = _read_traces(wave, paths)

    def at(key, time):
        return _sample(signals[key], time)

    def edges(clock):
        return tuple(t for t, value in signals[clock] if value and t > 0)

    # Pre-edge values establish acceptance. FST at the edge holds settled storage.
    rising = edges("clock")

    def transfers(channel):
        return tuple((t, at(channel + "_flit", t - 1)) for t in rising
                     if at(channel + "_flitv", t - 1))

    req, dat = transfers("tx_req"), transfers("rx_dat")
    if len(req) != 1 or req[0][1] != request or len(dat) != 2 or req[0][0] >= dat[0][0]:
        raise ValueError("unexpected request or replay length")
    credits = 0
    for t in rising:
        if at("rx_dat_flitv", t - 1):
            if not credits or not at("active", t - 1):
                raise ValueError(f"replay without credit or link at {t}")
            credits -= 1
        credits += at("credit", t - 1)
    print(name, "REQ edge", req[0][0], "DAT edges", [t for t, _ in dat])

    def storage(time):
        return tuple(at(cell, time) for cell in cells)

    writes = []
    other = []
    for t in edges("buffer_clock"):
        pre = t - 1
        if at("other", pre):
            other.append(t)
        if at("write", pre):
            data = at("payload", pre)
            halves = (data & ((1 << 256) - 1), data >> 256)
            response = tuple(at(key, pre) for key in ("accept", "response", "position", "last"))
            writes.append(Write(t, at("slot", pre), at("mask", pre), halves,
                                storage(pre), storage(t), response))
    for key in ("valid", "accept", "response"):
        if signals[key] != signals["write"]:
            raise ValueError(f"unpaired {key} in {name}")
    def accepted(channel, record):
        for edge in rising:
            pre = edge - 1
            valid = at(channel + "_valid", pre)
            ready = at(channel + "_ready", pre)
            if valid == ready == 1:
                payload = {key: at(f"{channel}_bits_{key}", pre) for key in fields[channel]}
                yield record(edge, lane, valid, ready, **payload)

    requests = tuple(accepted("a", FabricRequest))
    returns = tuple(accepted("d", FabricReturn))
    return History(name, request, emitted, source, dat, tuple(writes), tuple(signals["status"]),
                   tuple(other), req[0][0], requests, returns, rising[-1], transfers("tx_rsp"))


def histories():
    request, emitted, source = _verified_inputs()
    for name in ("observed-target", "target-id-control"):
        wave = Waveform(str(_ROOT / f"{name}.fst"))
        yield _observe(wave, name, request, emitted, source)


def _read_traces(wave, paths):
    wanted = set(paths.values())
    traces = {v.full_name: list(v.signal) for v in wave.all_vars() if v.full_name in wanted}
    if missing := wanted - traces.keys():
        raise ValueError(f"missing history observations {sorted(missing)}")
    return {key: traces[path] for key, path in paths.items()}


_OVERLAP = _ROOT.parent / "rxdat-wb-overlap-20261218"
_OVERLAP_MANIFEST = "8ba4acc33cfdac0b7a17d138a74816045d5d41f3dd4372f6a37a4a0f045110b6"
_ASYMMETRIC = _ROOT.parent / "rxdat-asymmetric-20261218"
_ASYMMETRIC_MANIFEST = "1819c1796f4183d93e1a672a271a75b9176a5cb14ea0d46f2f87f3362d20994a"
_L2TOP_BUILD = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"
_OVERLAP_START = 2 * 1090 + 1  # After dirty-line preparation, before the Get.
_ASYMMETRIC_WARMUP_START = 2 * (12 + 1054) + 1  # Setup steps plus first preload offer.


@dataclass(frozen=True)
class OverlapEmission:
    gap: int
    original: tuple[int, ...]
    routed: tuple[int, ...]
    words: tuple[int, ...]
    source: tuple[int, ...]
    dbid_response: int | None

    @property
    def beats(self):
        return tuple(_project(word) for word in self.words)


@dataclass(frozen=True)
class WarmupObservation:
    gets: tuple[FabricRequest, ...]
    returns: tuple[FabricReturn, ...]
    chi_requests: tuple[tuple[int, int], ...]
    writes: tuple[RefillCommit, ...]


@dataclass(frozen=True)
class OverlapHistory:
    requests: tuple
    replayed: tuple
    leaf: tuple[DatBeat, ...]
    writes: tuple[RefillCommit, ...]
    reads: tuple[RefillRead, ...]
    storage_samples: tuple[RefillStorageSample, ...]
    other_writes: tuple[int, ...]
    consumption_edges: tuple[int, ...]
    allocations: tuple[int, ...]
    lifetime: tuple[int, ...]
    write_owner: tuple[tuple[int, int], ...]
    gets: tuple[FabricRequest, ...]
    returns: tuple[FabricReturn, ...]
    last_edge: int
    acks: tuple
    rx_rsp: tuple
    warmup: WarmupObservation | None


def _verify_overlap_package():
    manifest = (_OVERLAP / "SHA256SUMS").read_bytes()
    if sha256(manifest).hexdigest() != _OVERLAP_MANIFEST:
        raise ValueError("unexpected WriteBackFull overlap manifest")
    for row in manifest.decode().splitlines():
        digest, name = row.split()
        if sha256((_OVERLAP / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"changed WriteBackFull overlap artifact: {name}")


def _overlap_emission(gap, root=_OVERLAP, *, expected_digest=None):
    raw = (root / f"llc-overlap/gap-{gap}.log").read_bytes()
    if expected_digest is not None and sha256(raw).hexdigest() != expected_digest:
        raise ValueError(f"changed WriteBackFull overlap emission for gap {gap}")
    log = raw.decode()
    reqs = re.findall(r"^RN input cycle=(\d+) original=(\w+) routed=(\w+)", log, re.M)
    ar = re.findall(r"^AXI AR addr=(\w+) len=(\w+) size=(\w+) burst=(\w+) id=(\w+)$", log, re.M)
    r = re.findall(r"^AXI R last=(\d+) id=(\w+) data=(\w+)$", log, re.M)
    dat = re.findall(r"^RN DAT (\w+)$", log, re.M)
    rsp = re.findall(r"^RN RSP (\w+)$", log, re.M)
    offsets = tuple(int(cycle) - int(reqs[0][0]) for cycle, _, _ in reqs)
    if offsets != ((0, gap) if gap else (0,)) or "PASS counted launch" not in log:
        raise ValueError(f"missing actual REQ acceptance for gap {gap}")
    original = tuple(int(raw, 16) for _, raw, _ in reqs)
    routed = tuple(int(raw, 16) for _, _, raw in reqs)
    address = (original[0] >> 72) & ((1 << 48) - 1)
    if tuple(tuple(int(field, 16) for field in row) for row in ar) != ((address, 1, 5, 1, 0),):
        raise ValueError(f"unexpected AXI AR for gap {gap}")
    if [(last, rid) for last, rid, _ in r] != [("0", "00"), ("1", "00")] or len(dat) != 2:
        raise ValueError(f"incomplete AXI R or CHI DAT for gap {gap}")
    if len(rsp) != int(bool(gap)):
        raise ValueError(f"unexpected WriteBackFull response count for gap {gap}")
    return OverlapEmission(
        gap, original, routed, tuple(int(raw, 16) for raw in dat),
        tuple(int(data, 16) for _, _, data in r), int(rsp[0], 16) if rsp else None,
    )


def overlap_emissions():
    """Return the bounded matched emission and three unmodified target controls."""
    _verify_overlap_package()
    return tuple(_overlap_emission(gap) for gap in (10, 19, 20, 0))


def gap10_emission():
    """Load just the original gap-10 REQ, AXI R, and RN DAT from the reviewed log."""
    return _overlap_emission(
        10, expected_digest="65a6c45f133163864319ec105f5f53f278f3cc17aebf9abf162a4e89904a6570",
    )


def _observe_overlap(wave, *, warmup_start=None):
    buf = _SLICE + "refillBuf."
    leaf = _SLICE + "rxdat."
    mshr = _SLICE + "mshrCtl.mshrs_0."
    lane = 2
    paths = {
        "clock": _TOP + "clock", "buffer_clock": buf + "clock",
        "reset": _TOP + "reset",
        "alloc": mshr + "io_alloc_valid", "status": mshr + "io_status_valid",
        "tag": mshr + "io_status_bits_reqTag", "set": mshr + "io_status_bits_set",
        "consume": mshr + "io_resps_rxdat_valid",
        "response": leaf + "io_in_valid", "last": leaf + "io_in_respInfo_last",
        "corrupt": leaf + "io_in_respInfo_corrupt", "mshr": leaf + "io_in_mshrId",
        "write": buf + "io_w_0_valid", "other": buf + "io_w_1_valid",
        "slot": buf + "io_w_0_bits_id", "mask": buf + "io_w_0_bits_beatMask",
        "payload": buf + "io_w_0_bits_data_data",
        "read": buf + "io_r_valid", "read_slot": buf + "io_r_bits_id",
        "read_data": buf + "io_resp_data_data",
        "credit": _TOP + "io_chi_rx_dat_lcrdv", "active": _TOP + "io_chi_rx_linkactiveack",
    }
    leaf_fields = {
        "valid": "valid", "txn_id": "bits_txnID", "home_nid": "bits_homeNID",
        "opcode": "bits_opcode", "resp_err": "bits_respErr", "resp": "bits_resp", "db_id": "bits_dbID",
        "data_id": "bits_dataID", "trace_tag": "bits_traceTag", "data": "bits_data",
        "data_check": "bits_dataCheck", "poison": "bits_poison",
    }
    paths.update({f"leaf_{field}": leaf + "io_out_" + pin for field, pin in leaf_fields.items()})
    cells = tuple((f"buffer_{slot}_0", f"buffer_{slot}_1") for slot in range(16))
    paths.update({cell: buf + cell for pair in cells for cell in pair})
    for channel in ("tx_req", "rx_dat", "tx_rsp", "rx_rsp"):
        for suffix in ("flitv", "flit"):
            paths[f"{channel}_{suffix}"] = f"{_TOP}io_chi_{channel}_{suffix}"
    fields = {
        "a": ("opcode", "source", "size", "address", "corrupt"),
        "d": ("opcode", "source", "size", "data", "denied", "corrupt"),
    }
    for channel, payload in fields.items():
        prefix = f"{_TOP}auto_inner_l1_l2_fabric_in_{lane}_{channel}_"
        for field in ("valid", "ready", *("bits_" + key for key in payload)):
            paths[f"{channel}_{field}"] = prefix + field

    signals = _read_traces(wave, paths)
    rising = tuple(t for t, value in signals["clock"] if value)
    buffer_rising = tuple(t for t, value in signals["buffer_clock"] if value)
    if rising != buffer_rising or rising != tuple(range(1, rising[-1] + 1, 2)):
        raise ValueError("unexpected clock or refill clock phase")
    edges = tuple(edge for edge in rising if edge >= _OVERLAP_START)

    def at(key, edge):
        return _sample(signals[key], edge - 1)

    def active(key, window=edges):
        return tuple(edge for edge in window if at(key, edge))

    if active("reset"):
        raise ValueError("reset asserted in overlap window")
    credits = 0
    for edge in rising:
        if at("rx_dat_flitv", edge):
            if not credits or not at("active", edge):
                raise ValueError(f"overlap replay without credit or link at {edge}")
            credits -= 1
        credits += at("credit", edge)

    def flits(channel, window=edges):
        return tuple((edge, at(channel + "_flit", edge)) for edge in active(channel + "_flitv", window))

    def fabric(channel, record, window=edges):
        for edge in window:
            valid = at(channel + "_valid", edge)
            ready = at(channel + "_ready", edge)
            if (valid, ready) == (1, 1):
                payload = {key: at(f"{channel}_bits_{key}", edge) for key in fields[channel]}
                yield record(edge, lane, valid, ready, **payload)

    def storage(time):
        state = tuple(tuple(_sample(signals[cell], time) for cell in pair) for pair in cells)
        if any(not isinstance(half, int) or not 0 <= half < (1 << 256)
               for pair in state for half in pair):
            raise ValueError(f"unknown refill storage at FST time {time}")
        return state

    consume = active("consume")
    if consume != active("response") or consume != active("leaf_valid"):
        raise ValueError("unpaired RXDAT and MSHR consumption edges")
    beats = tuple(DatBeat(**{field: at(f"leaf_{field}", edge) for field in leaf_fields})
                  for edge in consume)
    def commits(window=edges):
        for edge in active("write", window):
            data = at("payload", edge)
            yield RefillCommit(
                edge, at("slot", edge), at("mask", edge), data & ((1 << 256) - 1), data >> 256,
                storage(edge - 1), storage(edge), at("mshr", edge), at("leaf_data_id", edge),
                at("last", edge), at("corrupt", edge),
            )

    warmup = None
    if warmup_start is not None:
        window = tuple(edge for edge in rising if warmup_start <= edge < _OVERLAP_START)
        if not window or active("reset", window):
            raise ValueError("invalid warmup window")
        warmup = WarmupObservation(
            tuple(fabric("a", FabricRequest, window)), tuple(fabric("d", FabricReturn, window)),
            flits("tx_req", window), tuple(commits(window)),
        )

    writes = tuple(commits())
    reads = tuple(RefillRead(edge, at("read_slot", edge), edge + 2, at("read_data", edge + 2))
                  for edge in active("read"))
    returns = tuple(fabric("d", FabricReturn))
    storage_samples = ()
    if writes and returns:
        storage_samples = tuple(
            RefillStorageSample(edge, storage(edge - 1), storage(edge))
            for edge in buffer_rising if writes[-1].edge < edge <= returns[-1].edge
        )
    return OverlapHistory(
        flits("tx_req"), flits("rx_dat"), beats, writes, reads, storage_samples,
        active("other"), consume, active("alloc"), active("status"),
        tuple((at("tag", edge), at("set", edge)) for edge in consume),
        tuple(fabric("a", FabricRequest)), returns, edges[-1], flits("tx_rsp"), flits("rx_rsp"),
        warmup,
    )


def overlap_histories():
    """Observe both controlled parent segments from their manifest-bound FSTs."""
    _verify_overlap_package()
    events1, events2 = (
        json.loads((_OVERLAP / part / "events.json").read_bytes()) for part in ("wb-read1", "wb-read2")
    )
    if any(events["build_sha256"] != _L2TOP_BUILD for events in (events1, events2)):
        raise ValueError("unexpected registered L2Top build identity")
    if (_OVERLAP / "source/RXDAT.sv.txt").read_bytes() != (
        _ROOT.parents[1] / "inputs/rtl/RXDAT.sv"
    ).read_bytes():
        raise ValueError("overlap RXDAT does not match accepted RTL")
    for part in ("wb-read1", "wb-read2"):
        yield _observe_overlap(Waveform(str(_OVERLAP / part / "wb.fst")))


def asymmetric_history(part):
    """Observe one fixed, digest-pinned asymmetric L2Top segment."""
    if part not in ("ordered", "swapped"):
        raise ValueError(f"unknown asymmetric history: {part}")
    manifest = (_ASYMMETRIC / "SHA256SUMS").read_bytes()
    if sha256(manifest).hexdigest() != _ASYMMETRIC_MANIFEST:
        raise ValueError("unexpected asymmetric overlap manifest")
    digests = {name: digest for digest, name in (row.split() for row in manifest.decode().splitlines())}
    events_file, wave_file, gap_log = f"{part}/events.json", f"{part}/wb.fst", "llc-overlap/gap-10.log"
    for name in (events_file, wave_file, gap_log, f"{part}.py.txt"):
        if sha256((_ASYMMETRIC / name).read_bytes()).hexdigest() != digests[f"./{name}"]:
            raise ValueError(f"changed asymmetric overlap artifact: {name}")
    events = json.loads((_ASYMMETRIC / events_file).read_bytes())
    if events["build_sha256"] != _L2TOP_BUILD:
        raise ValueError(f"unexpected asymmetric L2Top build identity: {part}")

    emission = _overlap_emission(10, _ASYMMETRIC)
    history = _observe_overlap(
        Waveform(str(_ASYMMETRIC / wave_file)), warmup_start=_ASYMMETRIC_WARMUP_START,
    )
    print(f"{part}: opened {wave_file}, SHA-256 {digests[f'./{wave_file}']}")
    return emission, history


def gap10_link_histories():
    """Read the seven fixed L2Top link probes as diagnostic observations."""
    root = _ROOT.parent / "gap10-link-20261218"
    raw = (root / "SHA256SUMS").read_bytes()
    if sha256(raw).hexdigest() != "a4d89cb04eea7d404c67b01f0d0907d469436c9cd24017485d74c84ba2b7bdc9":
        raise ValueError("unexpected gap-10 link manifest")
    digests = {name: digest for digest, name in (row.split() for row in raw.decode().splitlines())}
    for index in range(7):
        part = f"probe-{index}"
        waveform, events = f"{part}/wb.fst", f"{part}/events.json"
        for name in (waveform, events):
            if sha256((root / name).read_bytes()).hexdigest() != digests[name]:
                raise ValueError(f"changed gap-10 link artifact: {name}")
        yield index, _observe_overlap(Waveform(str(root / waveform))), json.loads((root / events).read_bytes())


_EARLY_ACK = _ROOT.parent / "rxdat-early-ack-parents-20261224"
_EARLY_ACK_SUMS = "813ce3ffb455c5814f652421eaa7a37cfb7d24675a1b45227444470b327f0f1b"

def _early_ack_sources():
    """Open read-only, digest-bound parent traces and their recorded inputs."""
    raw = (_EARLY_ACK / "SHA256SUMS").read_bytes()
    if sha256(raw).hexdigest() != _EARLY_ACK_SUMS:
        raise ValueError("unexpected early CompAck manifest")
    digests = {name: digest for digest, name in (row.split() for row in raw.decode().splitlines())}
    for name, digest in digests.items():
        if sha256((_EARLY_ACK / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"changed early CompAck artifact: {name}")
    binding = json.loads((_EARLY_ACK / "binding.json").read_bytes())
    rtl_digest = sha256((_ROOT.parents[1] / "inputs/rtl/RXDAT.sv").read_bytes()).hexdigest()
    if set(binding["rtl"].values()) != {rtl_digest}:
        raise ValueError("parent witness uses different RXDAT bytes")
    for name, run in binding["runs"].items():
        task = int(run["task"].split("-")[-1])
        prefix = f'{task}-{run["order"]}'
        manifest, cases, receipt = (
            json.loads((_EARLY_ACK / f"{prefix}-{kind}.json").read_bytes())
            for kind in ("manifest", "cases", "receipt")
        )
        status = {"PASS": 158, "FAIL": 1} if task == 76 else {"PASS": 95, "UNCERTAIN": 1}
        dut = "l2top" if task == 76 else "coupled_l2"
        case = cases["cases"][run["node"]]
        native, = case["native_duts"]
        native_build, = (a["build"] for a in manifest["artifacts"] if a["kind"] == "native")
        if (receipt["selection"] != {"targets": ["tests"], "keyword": "", "markers": ""}
                or not receipt["full_selection"] or receipt["seed"] != 1 or receipt["dut"] != dut
                or receipt["order"] != run["order"] or receipt["run"] != f'results/{run["run"]}'
                or run["node"] not in cases["collection"] or case["status"] != "PASS"
                or cases["counts"] != status or manifest["tests"] != status
                or native["class"] != f"DUT{dut}" or native_build["name"] != native["class"]
                or case["waveforms"] != [{"path": run["source"], "native_dut": native}]
                or receipt["waveforms"][run["source"]][2] != (_EARLY_ACK / name).stat().st_size
                or run["sha256"] != digests[name]
                or receipt["source_after"]["workspace:inputs/rtl/RXDAT.sv"] != rtl_digest):
            raise ValueError(f"parent run, selection, or case mismatch: {name}")
        for kind in ("manifest", "cases"):
            if receipt["files"][f"{kind}.json"] != digests[f"{prefix}-{kind}.json"]:
                raise ValueError(f"parent receipt {kind} mismatch: {name}")
        for path, digest in native_build["files"].items():
            if receipt["source_after"][path.split("/ut_project/", 1)[1]] != digest:
                raise ValueError(f"parent build binding mismatch: {path}")
        port_set = "outer" if task == 76 else "inner"
        drive = json.loads((_EARLY_ACK / f"hot-{port_set}.json").read_bytes())
        events = json.loads((_EARLY_ACK / "hot-events.json").read_bytes())["events"]
        hot = json.loads((_EARLY_ACK / "clean-six.json").read_bytes())["hot"]
        yield task, Waveform(str(_EARLY_ACK / name)), drive, events, tuple(addr for _, addr in hot)


@dataclass(frozen=True)
class EarlyAckEdge:
    cycle: int
    tick: int
    leaf: DatBeat | None
    accept: tuple | None
    write: tuple | None
    second_write: bool
    read: tuple | None
    compack: tuple | None
    state_before: tuple
    state_after: tuple
    storage: RefillStorageSample


@dataclass(frozen=True)
class EarlyAckHistory:
    task: int
    source_request: int
    source_dat: tuple
    request: tuple
    incoming: tuple
    acknowledgments: tuple
    edges: tuple
    gets: tuple
    returns: tuple
    hot_source: tuple
    neighbor_request: int


def _early_ack_hot_source(events, addresses):
    """Pair each training read with independent source beats before TxnID reuse."""
    mask = 0xFFF
    requests = [(row[0], row[3], int(row[2], 16)) for row in events if row[1] == "req"]
    dat = [(row[0], int(row[2], 16)) for row in events if row[1] == "dat"]
    source = []
    for addr in addresses:
        ((req_edge, _, req),) = (event for event in requests if event[1] == addr)
        txn = (req >> 26) & mask
        until = min((n for n, _, word in requests if n > req_edge and (word >> 26) & mask == txn),
                    default=events[-1][0] + 1)
        words = tuple(word for n, word in dat if req_edge < n < until and (word >> 26) & mask == txn)
        if len(words) != 2 or tuple(_project(word).data_id for word in words) != (0, 2):
            raise ValueError(f"missing distinct source line beats for hot Get at {addr:#x}")
        source.append((addr, tuple(_project(word).data for word in words)))
    return tuple(source)


def _observe_early_ack(task, wave, drive, events, hot_addresses):
    from bisect import bisect_right

    top, l2, chi, phase = (
        ("TOP.l2top_top.", "L2Top.inner_l2cache.", "io_chi_", 1) if task == 76 else
        ("TOP.coupled_l2_top.", "CoupledL2.", "io_lcreditCHI_", 0)
    )
    sl = top + l2 + "slices_0."
    buf = sl + "refillBuf."
    leaf = sl + "rxdat."
    mshr = sl + "mshrCtl.mshrs_3."
    paths = {
        "clock": top + "clock", "reset": top + "reset", "slice_reset": sl + "reset",
        "slot_clock": mshr + "clock", "store_clock": buf + "clock",
        "write": buf + "io_w_0_valid", "slot": buf + "io_w_0_bits_id",
        "mask": buf + "io_w_0_bits_beatMask", "payload": buf + "io_w_0_bits_data_data",
        "write1": buf + "io_w_1_valid", "read": buf + "io_r_valid",
        "read_slot": buf + "io_r_bits_id", "read_data": buf + "io_resp_data_data",
        "leaf": leaf + "io_out_valid", "accept": mshr + "io_resps_rxdat_valid",
        "last": leaf + "io_in_respInfo_last",
        "rsp_valid": sl + "txrsp.io_out_valid", "rsp_ready": sl + "txrsp.io_out_ready",
        "rsp_txn": sl + "txrsp.io_out_bits_txnID", "rsp_target": sl + "txrsp.io_out_bits_tgtID",
        "rsp_opcode": sl + "txrsp.io_out_bits_opcode",
        "valid": mshr + "io_status_valid", "free": mshr + "io_msInfo_bits_willFree",
        "first": mshr + "io_msInfo_bits_w_grantfirst", "last_seen": mshr + "io_msInfo_bits_w_grantlast",
        "prefetch": mshr + "req_fromL2pft",
    }
    names = {
        "txn_id": "txnID", "home_nid": "homeNID", "opcode": "opcode", "resp_err": "respErr",
        "resp": "resp", "db_id": "dbID", "data_id": "dataID", "trace_tag": "traceTag",
        "data": "data", "data_check": "dataCheck", "poison": "poison",
    }
    paths.update({k: leaf + "io_out_bits_" + v for k, v in names.items()})
    response_fields = ("chiOpcode", "homeNID", "dbID", "resp", "respErr", "traceTag", "corrupt")
    paths.update({f"m_{f}": mshr + "io_resps_rxdat_bits_" + f for f in response_fields})
    paths.update({(slot, pos): buf + f"buffer_{slot}_{pos}" for slot in range(16) for pos in range(2)})
    paths.update({port + suffix: top + chi + port + "_" + suffix
                  for port in ("tx_req", "rx_dat", "tx_rsp") for suffix in ("flit", "flitv")})
    paths["dat_credit"] = top + chi + "rx_dat_lcrdv"
    paths["link_active"] = top + chi + "rx_linkactiveack"

    # At 076's ICache port the source is local. 083 carries the fabric source
    # and has no D size pin, so size is compared only where observed.
    fabric = "auto_inner_l1_l2_fabric_in_2_" if task == 76 else "auto_in_1_"
    fields = {"a": ("opcode", "source", "size", "address", "corrupt"),
              "d": ("opcode", "source", "data", "denied", "corrupt")}
    if task == 76:
        fields["d"] += ("size",)
    for channel, names_at_port in fields.items():
        paths.update({(channel, pin): top + fabric + channel + "_" + pin
                      for pin in ("valid", "ready", *("bits_" + key for key in names_at_port))})
    traces = _read_traces(wave, paths)

    def at(key, tick):
        tr = traces[key]
        index = bisect_right(tr, tick, key=lambda entry: entry[0]) - 1
        if index < 0:
            raise ValueError(f"early CompAck sample before {key} is initialized")
        return tr[index][1]

    tick_of = {t // 2: t for t, high in traces["clock"] if high}
    if (tuple(tick_of) != tuple(range(drive["edges"]))
            or any(t != 2*n + phase for n, t in tick_of.items())
            or traces["reset"][:2] != [(0, 1), (12 if task == 76 else 18, 0)]
            or traces["slice_reset"][:2] != [(0, 1), (17 if task == 76 else 18, 0)]):
        raise ValueError(f"unexpected parent clock/reset alignment ({task})")

    def state(t):
        return tuple(at(key, t) for key in ("valid", "first", "last_seen", "free", "prefetch"))

    def storage(t):
        return tuple(tuple(at((slot, pos), t) for pos in range(2)) for slot in range(16))

    # Source changes index the driven edge. For 083 writes before Step appear
    # in the same FST tick as the rising edge; the prior tick is stale for those inputs.
    source_dat, incoming, requests, acks = [], [], [], []
    credit = 0
    drive_valid = drive_word = 0
    addr = 0x81023000
    address_mask = (1 << 48) - 1
    source_req, = (int(row[2], 16) for row in events if row[1] == "req" and row[3] == addr)
    neighbor_req, = (int(row[2], 16) for row in events if row[1] == "req" and row[3] == 0x810B6800)
    for n, t in tick_of.items():
        if t <= 18:
            continue
        changes = drive["changes"].get(str(n), {})
        drive_valid = changes.get(chi + "rx_dat_flitv", drive_valid)
        drive_word = changes.get(chi + "rx_dat_flit", drive_word)
        pre = t - 1
        driven_tick = pre if task == 76 else t
        offered = at("rx_datflitv", driven_tick)
        word = at("rx_datflit", driven_tick)
        if offered != drive_valid or (offered and word != drive_word):
            raise ValueError(f"parent DAT drive differs at {task}/{n}")
        if offered:
            if not at("link_active", driven_tick) or not credit:
                raise ValueError(f"parent DAT without link credit at {task}/{n}")
            credit -= 1
        credit += at("dat_credit", pre)
        if 67290 <= n <= 68769 and offered and ((word >> 26) & 0xFFF) in (3, 5):
            source_dat.append((n, drive_word))
            incoming.append((n, word))
        if n < 67326 and at("tx_reqflitv", pre):
            word = at("tx_reqflit", pre)
            if (word >> 72) & address_mask == addr:
                requests.append((n, word))
        if 67326 < n <= 68771 and at("tx_rspflitv", pre):
            word = at("tx_rspflit", pre)
            if (word >> 26) & 0xFFF == 170:
                acks.append((n, word))

    edges = []
    for n in range(67327, 68773):
        t = tick_of[n]
        pre = t - 1
        if (at("slot_clock", pre), at("slot_clock", t), at("store_clock", pre), at("store_clock", t)) != (0, 1, 0, 1):
            raise ValueError(f"parent storage/MSHR clock mismatch at {task}/{n}")
        if at("reset", pre) or at("slice_reset", pre):
            raise ValueError(f"parent reset during transaction at {task}/{n}")
        beat = DatBeat(valid=1, **{key: at(key, pre) for key in names}) if at("leaf", pre) else None
        accept = (at("last", pre), *(at("m_" + key, pre) for key in response_fields)) if at("accept", pre) else None
        write = tuple(at(key, pre) for key in ("slot", "mask", "payload")) if at("write", pre) else None
        read = (at("read_slot", pre), at("read_data", t)) if at("read", pre) else None
        ack = (at("rsp_target", pre), at("rsp_txn", pre), at("rsp_opcode", pre)) if (
            at("rsp_valid", pre) and at("rsp_ready", pre)
        ) else None
        edges.append(EarlyAckEdge(n, t, beat, accept, write, bool(at("write1", pre)), read, ack,
                                  state(pre), state(t), RefillStorageSample(t, storage(pre), storage(t))))

    def transfers(channel):
        valid, ready = (channel, "valid"), (channel, "ready")
        ready_key = fabric + channel + "_ready"
        input_keys = ("valid", *("bits_" + key for key in fields["a"])) if channel == "a" else ("ready",)
        incoming_pins = {key: 0 for key in input_keys}
        for n, t in tick_of.items():
            if n >= 68830:
                break
            changes = drive["changes"].get(str(n), {})
            for key in incoming_pins:
                pin = fabric + channel + "_" + key
                incoming_pins[key] = changes.get(pin, incoming_pins[key])
            if not 68798 <= n:
                continue
            pre = t - 1
            driven = t if task == 83 else pre
            if channel == "a":
                if at(valid, driven) != incoming_pins["valid"] or (
                    incoming_pins["valid"] and any(at((channel, key), driven) != incoming_pins[key]
                                                  for key in input_keys)
                ):
                    raise ValueError(f"hot Get drive differs at {task}/{n}")
                valid_tick, ready_tick, payload_tick = driven, pre, driven
            else:
                if at(ready, driven) != incoming_pins["ready"]:
                    raise ValueError(f"hot Get D ready drive differs at {task}/{n}: {ready_key}")
                valid_tick, ready_tick, payload_tick = pre, driven, pre
            if at(valid, valid_tick) and at(ready, ready_tick):
                yield (n, *(at((channel, "bits_" + key), payload_tick) for key in fields[channel]))

    return EarlyAckHistory(task, source_req, tuple(source_dat), tuple(requests), tuple(incoming),
                           tuple(acks), tuple(edges), tuple(transfers("a")), tuple(transfers("d")),
                           _early_ack_hot_source(events, hot_addresses), neighbor_req)


def early_ack_history(task):
    """Project independently driven CHI inputs and actual fixed parent observations."""
    for parent, wave, drive, events, hot_addresses in _early_ack_sources():
        if parent == task:
            return _observe_early_ack(parent, wave, drive, events, hot_addresses)
    raise ValueError(f"unknown early CompAck parent {task}")
