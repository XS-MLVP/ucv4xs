"""Read the accepted order-187 parent stimulus for the Directory cold replay."""

from bisect import bisect_left
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.directory.transactions import ColdRefill, ColdRefillInstall, Metadata, Mshr0Status, ParentColdWindow, TagWrite
from .bundle import META_PORTS, MSHR0_PORTS


_PARENT_WAVE_SHA = "62fbc0e01ee189c8def818a4ef1a0ed0af7eed1d2985003cd2f4243750bc928c"
_HISTORY_SHA = "5e98eaeb7c31fbc3b0283bd0a19491654a4269e2b77212abfb3c95628e54f276"
_SLICE = "TOP.l2top_top.L2Top.inner_l2cache.slices_0."
_ANCHOR_EDGES = {1023: 1168, 1022: 1288, 992: 4888}


def load_cold_installs():
    """Sample valid MSHR0 and MainPipe write inputs strictly before each parent edge."""
    from pywellen import Waveform

    package = historical_path("l2", "directory") / "operator_inputs/directory-refill-187-20261222"
    source = package / "dut-51.fst"
    assert sha256(source.read_bytes()).hexdigest() == _PARENT_WAVE_SHA
    raw_history = (package / "history.json").read_bytes()
    assert sha256(raw_history).hexdigest() == _HISTORY_SHA
    history = json.loads(raw_history)
    assert len(history) == 96

    waveform = Waveform(str(source))
    signals = {var.full_name[len(_SLICE):]: var for var in waveform.all_vars()
               if var.full_name.startswith(_SLICE)}
    rising = [time for time, value in signals["clock"].signal if time > 0 and value == 1]
    assert rising == list(range(1, 2 * 12943, 2))

    @lru_cache(maxsize=None)
    def changes(name):
        return tuple(zip(*signals[name].signal))

    def before_edge(name, edge):
        times, values = changes(name)
        index = bisect_left(times, rising[edge]) - 1
        assert index >= 0, (name, edge)
        return int(values[index])

    def directory_input(pin, edge):
        return before_edge("directory." + pin, edge)

    def mshr_input(pin, edge):
        value = directory_input(pin, edge)
        producer = before_edge("mshrCtl." + pin, edge)
        assert value == producer, (pin, edge, value, producer)
        return value

    def mshr0_frame(refill, edge):
        assert [slot for slot in range(16) if directory_input(f"io_msInfo_{slot}_valid", edge)] == [0]
        assert mshr_input("io_msInfo_0_valid", edge) == 1
        frame = Mshr0Status(
            **{field: mshr_input(pin, edge) for field, (pin, _) in MSHR0_PORTS.items()},
            meta=Metadata.from_fields(**{
                field: mshr_input("io_msInfo_0_bits_meta_" + pin, edge)
                for field, (pin, _) in META_PORTS.items()
            }),
        )
        assert (frame.set_index, frame.tag, frame.block, frame.hit) == (refill.set_index, refill.tag, 0, 0)
        return frame

    installs = []
    masks = dict.fromkeys((*MSHR0_PORTS, *(f"meta_{field}" for field in META_PORTS)), 0)
    differing_windows = 0
    for index, event in enumerate(history):
        address = 0x811FFFC0 - 64 * (4 * index + 3)
        refill = ColdRefill((address >> 8) & 0x3FF, address >> 18)
        assert event["s"] == refill.set_index
        edge = event["accept"]
        if refill.set_index in _ANCHOR_EDGES:
            assert edge == _ANCHOR_EDGES[refill.set_index]
        frames = tuple(mshr0_frame(refill, edge + offset) for offset in range(3))
        differing_windows += int(len(set(frames)) > 1)
        for frame in frames:
            for field in MSHR0_PORTS:
                masks[field] |= getattr(frame, field)
            for field in META_PORTS:
                masks[f"meta_{field}"] |= getattr(frame.meta, field)

        write_edge = edge + 2
        for channel in ("meta", "tag"):
            prefix = f"io_{channel}WReq_"
            actual = [directory_input(prefix + key, write_edge)
                      for key in ("valid", "bits_set", "bits_wayOH")]
            assert actual == [1, refill.set_index, 1], (channel, write_edge, actual)
        assert directory_input("io_tagWReq_bits_wtag", write_edge) == refill.tag
        meta = Metadata.from_fields(**{
            field: directory_input("io_metaWReq_bits_wmeta_" + pin, write_edge)
            for field, (pin, _) in META_PORTS.items()
        })
        installs.append(ColdRefillInstall(refill, meta, frames))

    print(f"076 order 187: {len(installs)} MainPipe write pairs and {3 * len(installs)} valid MSHR0 "
          f"frames verified; {differing_windows} windows change MSHR0 payload between edges")
    print(f"076 order 187 MSHR0 bit masks across valid frames: {json.dumps(masks, sort_keys=True)}")
    for install in installs:
        set_index = install.refill.set_index
        if set_index in _ANCHOR_EDGES:
            phases = [(frame.req_timer, frame.meta_tag) for frame in install.mshr0]
            print(f"076 order 187 MSHR0 set {set_index} (timer, meta tag) by edge: {phases}")
    return tuple(installs)


_PARENT_TOP = _SLICE.removesuffix("inner_l2cache.slices_0.")
_PARENT_SLICE = _SLICE.removeprefix(_PARENT_TOP)
_PARENT_TRIALS = (
    ("cross", "directory-parents-20261222/trial",
     "4660f69552c53bfefd617252d5e49f0e7bc9e458d297777121f04a7661965d5d",
     "4f3d6b26f45886ff74a2889b21cd7defee950d6d400bd35d6fcc729350326334"),
    ("data0", "directory-dataerr-20261222/data0",
     "489993eff60671b8d6ba4a5bbc6358b4ee9765ac9a735ab7d6e7fbcf64460ab5",
     "406c18ce7f67015957ca2803bc16e199500042d0b0dcb0e45d7ad3d315de3c52"),
    ("data1", "directory-dataerr-20261222/data1",
     "7db80c5fc2cb565471437dadaa834a9448610c2d7d2532833ab727467a2671ed",
     "ee4d613e4ead3f1bec11b8f8834ea995a57312468cbc47dc9565d5924152d8c0"),
)
_PARENT_REQUEST = (
    "valid", "ready", "bits_set", "bits_tag", "bits_wayMask", "bits_replacerInfo_channel",
    "bits_replacerInfo_opcode", "bits_replacerInfo_reqSource", "bits_replacerInfo_refill_prefetch",
    "bits_refill", "bits_mshrId", "bits_cmoAll", "bits_cmoWay",
)
_PARENT_TAG = ("valid", "bits_set", "bits_wayOH", "bits_wtag")
_PARENT_META = ("valid", "bits_set", "bits_wayOH",
                *(f"bits_wmeta_{pin}" for pin, _ in META_PORTS.values()))
_PARENT_RESP = (
    "valid", "bits_hit", "bits_set", "bits_tag", "bits_way", "bits_error",
    "bits_replacerInfo_channel", "bits_replacerInfo_opcode", "bits_replacerInfo_reqSource",
    "bits_replacerInfo_refill_prefetch", *(f"bits_meta_{pin}" for pin, _ in META_PORTS.values()),
)
_PARENT_REPL = (
    "valid", "bits_set", "bits_tag", "bits_way", "bits_mshrId", "bits_retry", "bits_validHold",
    *(f"bits_meta_{pin}" for pin, _ in META_PORTS.values()),
)
_PARENT_MSHR = (
    *(pin.removeprefix("io_msInfo_0_bits_") for pin, _ in MSHR0_PORTS.values()),
    *(f"meta_{pin}" for pin, _ in META_PORTS.values()),
)


def _pinned_bytes(path, digest):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == digest, path
    return data


@lru_cache(maxsize=None)
def load_parent_cold_window(target, ordinal, *, trace=False):
    """Bind external handshakes, producer frames, and cold allocations to their source waves."""
    for name, relative, waveform_sha, events_sha in _PARENT_TRIALS:
        if name != target:
            continue
        root = historical_path("l2", "directory") / "operator_inputs"
        trial = root / relative
        events = json.loads(_pinned_bytes(trial / "events.json", events_sha))
        assert events["build"] == "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"
        _pinned_bytes(trial.parent / "source/Directory.sv",
                      "15a3e83ca95aadf06db8ed172b0aabe125b7f8aab0ad36b6aabaf0983d0f41e7")
        wave = trial / "parent.fst"
        _pinned_bytes(wave, waveform_sha)
        return _audit_trial(name, wave, events, ordinal, trace)
    raise ValueError(target)


def _audit_trial(name, path, history, ordinal, trace):
    from pywellen import Waveform

    wave = Waveform(str(path))
    signals = {var.full_name.removeprefix(_PARENT_TOP): var for var in wave.all_vars()
               if var.full_name.startswith(_PARENT_TOP)}
    rising = [time for time, value in signals[_PARENT_SLICE + "clock"].signal
              if time > 0 and value == 1]
    assert rising == list(range(1, 2 * (history["end"] + 13), 2)), (name, len(rising))

    @lru_cache(maxsize=None)
    def changes(pin):
        return tuple(zip(*signals[pin].signal))

    def before_edge(pin, edge):
        times, values = changes(pin)
        index = bisect_left(times, rising[edge]) - 1
        assert index >= 0, (name, pin, edge)
        return int(values[index])

    def sample(interface, fields, edge):
        return [before_edge(interface + field, edge) for field in fields]

    def local(interface, fields, edge):
        return sample(_PARENT_SLICE + interface, fields, edge)

    def bound(prefix, producer, fields, edge):
        data = local("directory.io_" + prefix, fields, edge)
        assert data == local(producer, fields, edge), (name, prefix, producer, edge, data)
        return data

    def emit(kind, edge, *values):
        if not trace:
            return
        start = starts[ordinal]
        stop = starts[ordinal + 1]
        later = (1136, 1138, 1149, 1151, 1161, 1163) if name == "cross" else (
            1135, 1137, 1141, 1143, 1158, 1160)
        if start <= edge < stop or start > edge >= 1018 and kind == "write" and edge < 1022:
            print(json.dumps([name, kind, edge, *values], separators=(",", ":")))
        elif kind in ("request", "observed", "write") and edge in later:
            print(json.dumps([name, kind, edge, *values], separators=(",", ":")))

    def mshrs(edge):
        valid = tuple(str(slot) + "_valid" for slot in range(16))
        mask = bound("msInfo_", "mshrCtl.io_msInfo_", valid, edge)
        return {slot: bound(f"msInfo_{slot}_bits_", f"mshrCtl.io_msInfo_{slot}_bits_",
                            _PARENT_MSHR, edge) for slot, present in enumerate(mask) if present}

    lane = "auto_inner_l1_l2_fabric_in_0_"
    transactions = [(edge + 12, kind, data) for edge, kind, *data in history["events"]]
    starts = [edge for edge, kind, _ in transactions if kind == "a"]
    source = 2 if name == "cross" else 3
    addresses = [data[1] for _, kind, data in transactions if kind == "a"][:2]
    acceptances = []
    for edge, kind, data in transactions:
        if edge > 1165:
            break
        if kind == "a":
            _, address, va = data
            fields = ("valid", "ready", "bits_opcode", "bits_param", "bits_size", "bits_address",
                      "bits_source", "bits_user_alias", "bits_user_vaddr", "bits_user_reqSource",
                      "bits_user_needHint")
            value = sample(lane + "a_", fields, edge)
            assert value == [1, 1, 6, int(source == 3), 6, address, 0, (va >> 12) & 3,
                             va >> 6, source, 1], (name, edge, value)
            emit(kind, edge, value)
            acceptances.append((edge, (address >> 8) & 1023, address >> 18))
        elif kind in ("req", "dat", "ack"):
            flit = int(data[0], 16)
            channel = {"req": "tx_req", "dat": "rx_dat", "ack": "tx_rsp"}[kind]
            assert sample("io_chi_" + channel + "_", ("flitv", "flit"), edge) == [1, flit]
            emit(kind, edge, data[0])
        elif kind == "d":
            _, opcode, identity = data
            controls = sample(lane + "d_", ("valid", "ready", "bits_opcode", "bits_source",
                                            "bits_sink", "bits_param", "bits_denied", "bits_corrupt"),
                              edge)
            assert controls[:4] == [1, 1, opcode, identity] and controls[6] == 0
            emit(kind, edge, controls)
        elif kind == "e":
            _, sink, _ = data
            controls = sample(lane + "e_", ("valid", "ready", "bits_sink"), edge)
            assert controls == [1, 1, sink]
            emit(kind, edge, controls)
        elif kind == "c":
            identity = data[0]
            controls = sample(lane + "c_", ("valid", "ready", "bits_opcode", "bits_param",
                                            "bits_address", "bits_source", "bits_size", "bits_corrupt"),
                              edge)
            assert controls[:2] == [1, 1] and controls[5:7] == [17, 6]
            if identity < 2:
                assert controls[2] == 6 and controls[4] == addresses[identity] and controls[7] == 0
            emit(kind, edge, controls)

    active_sets = {set_index for _, set_index, _ in acceptances[:2]}
    tags = {}
    metas = {}
    read_due = {}
    cold_reads = []
    windows = []
    for edge in range(12, 1168):
        req = local("directory.io_read_", _PARENT_REQUEST, edge)
        if req[:2] == [1, 1]:
            assert req == bound("read_", "reqArb.io_dirRead_s1_", _PARENT_REQUEST, edge)
            _, _, set_index, tag, mask, channel, opcode, req_source, prefetch, refill, identity, cmo, _ = req
            if set_index in active_sets:
                emit("request", edge, req)
                entries = {way: (tags[set_index, way], meta) for (index, way), meta in metas.items()
                           if index == set_index and meta[1] and (set_index, way) in tags}
                matches = {way: values for way, values in entries.items() if values[0] == tag}
                read_due[edge + 2] = (req, matches)
                if refill:
                    assert len(cold_reads) < 2 and not matches
                    outer, expected_set, expected_tag = acceptances[len(cold_reads)]
                    assert (set_index, tag, mask, channel, opcode, req_source, prefetch, cmo) == (
                        expected_set, expected_tag, 255, 1, 5, source, 0, 0)
                    assert starts[len(cold_reads)] == outer < edge
                    ordinary = [n for n, (earlier, match) in read_due.items()
                                if outer <= n - 2 < edge and earlier[2:4] == req[2:4]
                                and earlier[5:8] == [1, 6, source] and not earlier[9] and not match]
                    assert len(ordinary) == 1, (name, edge, ordinary)
                    cold_reads.append(edge)
                    frames = {}
                    for tick_edge in range(ordinary[0] - 2, edge + 9):
                        slots = mshrs(tick_edge)
                        emit("mshr", tick_edge, slots)
                        assert set(slots) == ({0} if edge - 12 <= tick_edge <= edge + 3 else set())
                        if slots:
                            payload = slots[0]
                            port_count = len(MSHR0_PORTS)
                            frames[tick_edge] = Mshr0Status(
                                **dict(zip(MSHR0_PORTS, payload[:port_count], strict=True)),
                                meta=Metadata.from_fields(
                                    **dict(zip(META_PORTS, payload[port_count:], strict=True))),
                            )
                    emit("prestate", edge, entries)
                    for offset in range(5):
                        observed_edge = edge + offset
                        resp = local("directory.io_resp_", _PARENT_RESP, observed_edge)
                        repl = local("directory.io_replResp_", _PARENT_REPL, observed_edge)
                        emit("feedback", observed_edge, resp, repl)
                        assert (resp[0], repl[0], repl[6]) == (offset == 2, offset == 2, offset in (2, 3))
                        if offset == 2:
                            assert (resp[1], repl[1], repl[4], repl[5]) == (0, set_index, identity, 0)
                            parent_way = repl[3]
                            assert parent_way not in entries
                    write = edge + 2
                    assert bound("tagWReq_", "mainPipe.io_tagWReq_", _PARENT_TAG, write) == [
                        1, set_index, 1 << parent_way, tag,
                    ]
                    install_meta = bound("metaWReq_", "mainPipe.io_metaWReq_", _PARENT_META, write)
                    released = bound("metaWReq_", "mainPipe.io_metaWReq_", _PARENT_META, edge + 11)
                    assert install_meta[:3] == released[:3] == [1, set_index, 1 << parent_way]
                    preexisting = neighbor_meta = None
                    if entries:
                        (way, (neighbor_tag, neighbor_data)), = entries.items()
                        preexisting = TagWrite(set_index, way, neighbor_tag)
                        neighbor_meta = Metadata.from_fields(**dict(zip(META_PORTS, neighbor_data, strict=True)))
                    windows.append(ParentColdWindow(
                        ColdRefillInstall(
                            ColdRefill(set_index, tag, identity, req_source),
                            Metadata.from_fields(**dict(zip(META_PORTS, install_meta[3:], strict=True))),
                            tuple(frames[n] for n in range(edge, edge + 3)),
                            way=parent_way,
                        ),
                        tuple(frames.get(n) for n in range(edge - 14, edge)),
                        frames[edge + 3],
                        Metadata.from_fields(**dict(zip(META_PORTS, released[3:], strict=True))),
                        preexisting,
                        neighbor_meta,
                    ))

        tag_write = local("directory.io_tagWReq_", _PARENT_TAG, edge)
        meta_write = local("directory.io_metaWReq_", _PARENT_META, edge)
        if tag_write[0]:
            assert tag_write == bound("tagWReq_", "mainPipe.io_tagWReq_", _PARENT_TAG, edge)
            _, index, mask, data = tag_write
            for way in range(8):
                if mask & (1 << way):
                    tags[index, way] = data
        if meta_write[0]:
            assert meta_write == bound("metaWReq_", "mainPipe.io_metaWReq_", _PARENT_META, edge)
            _, index, mask, *data = meta_write
            for way in range(8):
                if mask & (1 << way):
                    metas[index, way] = data
        if (tag_write[0] and tag_write[1] in active_sets
                or meta_write[0] and meta_write[1] in active_sets):
            task = local("mainPipe.task_s3_", ("valid", "bits_channel", "bits_opcode", "bits_set",
                                               "bits_tag", "bits_mshrTask", "bits_mshrId"), edge)
            emit("write", edge, task, tag_write if tag_write[0] else None,
                 meta_write if meta_write[0] else None)

        if edge in read_due:
            req, matches = read_due[edge]
            resp = local("directory.io_resp_", _PARENT_RESP, edge)
            assert resp[0] == 1 and resp[2] == req[2] and resp[6:10] == req[5:9], (
                name, edge, req, resp)
            if not req[9]:
                assert resp[1] == int(bool(matches)), (name, edge, req, matches, resp)
                if matches:
                    assert matches[resp[4]] == (resp[3], resp[10:]), (name, edge, matches, resp)
            emit("observed", edge, resp, matches)

    assert len(cold_reads) == 2, (name, cold_reads)
    return windows[ordinal]


@lru_cache(maxsize=1)
def load_full_set_groups():
    """Read the 64 serial nine-install producer histories with all valid frames.

    The physical parent choice authenticates its write book only. The native
    model and checker independently qualify the actual selected way.
    """
    from pywellen import Waveform
    from suites.cache.l2.testbenches.directory.transactions import FullSetRefill, FullSetWindow, Read

    root = historical_path("l2", "directory")
    package = root / "operator_inputs/directory-fullset-20261222"
    wave_path = package / "cdp.fst"
    wave_sha = "7a6bcf8278a274d48b69a7c11753929980fd35759f6c0bb1f6876a1bf71918f5"
    rtl_sha = "15a3e83ca95aadf06db8ed172b0aabe125b7f8aab0ad36b6aabaf0983d0f41e7"
    _pinned_bytes(wave_path, wave_sha)
    _pinned_bytes(package / "Directory.sv", rtl_sha)
    _pinned_bytes(root / "inputs/rtl/Directory.sv", rtl_sha)
    history = json.loads(_pinned_bytes(package / "active/history.json",
                         "01699ea9d8aae4e98f5f457de845c2be88c91bf69fee6220b3399bc3513bc2d2"))
    proof = json.loads(_pinned_bytes(package / "parent-proof.json",
                       "afa52e86cae0a957c359ae1187d0622a8886402822b976ccc364a884e6d4cda4"))
    assert history["parent"] == proof["outer"] == wave_sha
    assert history["checks"] == 704 and proof["rejected"] == 704
    assert len(history["history"]) == 64
    wave = Waveform(str(wave_path))
    signals = {v.full_name.removeprefix(_SLICE): v for v in wave.all_vars()
               if v.full_name.startswith(_SLICE)}
    rising = [t for t, x in signals["clock"].signal if t > 0 and x == 1]
    assert rising == list(range(1, 2 * 27550, 2))

    @lru_cache(None)
    def changes(name):
        return tuple(zip(*signals[name].signal))

    def before(name, edge):
        ts, xs = changes(name)
        index = bisect_left(ts, rising[edge]) - 1
        assert index >= 0, (name, edge)
        return int(xs[index])

    def read(prefix, fields, edge):
        return [before(prefix + field, edge) for field in fields]

    def directory(prefix, fields, edge):
        return read("directory.io_" + prefix, fields, edge)

    def bound(prefix, producer, fields, edge):
        data = directory(prefix, fields, edge)
        assert data == read(producer, fields, edge), (prefix, edge)
        return data

    def mshr_frame(edge):
        valid = tuple(f"{slot}_valid" for slot in range(16))
        slots = bound("msInfo_", "mshrCtl.io_msInfo_", valid, edge)
        assert not any(slots[1:]), (edge, slots)
        if not slots[0]:
            return None
        payload = bound("msInfo_0_bits_", "mshrCtl.io_msInfo_0_bits_", _PARENT_MSHR, edge)
        count = len(MSHR0_PORTS)
        return Mshr0Status(**dict(zip(MSHR0_PORTS, payload[:count], strict=True)),
                          meta=Metadata.from_fields(**dict(zip(META_PORTS, payload[count:], strict=True))))

    def flags(edge):
        return (before("directory.io_resp_valid", edge), before("directory.io_replResp_valid", edge),
                before("directory.io_replResp_bits_validHold", edge))

    groups = []
    tail_lengths = set()
    for g, group in enumerate(history["history"]):
        index = 16 * g + 1
        assert group["group"] == g and group["index"] == index
        assert len(group["rows"]) == 9
        sweep = directory("metaWReq_", _PARENT_META, 1032 - index)
        assert sweep[:3] == [1, index, 255] and sweep[4] == 0
        book = {}
        windows = []
        for j, row in enumerate(group["rows"]):
            edge = row["edge"]
            tag = 8256 + g + 64 * j
            refill = FullSetRefill(index, tag, 0, 16 if j == 0 else 1)
            ordinary = Read(index, tag, (1, 5, 16, 0) if j == 0 else (1, 4, 1, 0))
            assert row["tag"] == tag and row["response"] == edge + 2
            prior = edge - 15
            for accepted, transaction, is_refill in ((prior, ordinary, 0), (edge, refill, 1)):
                request = bound("read_", "reqArb.io_dirRead_s1_", _PARENT_REQUEST, accepted)
                assert request == [1, 1, index, tag, 255, *transaction.replacer_info, is_refill, 0, 0, 0]
            frames = tuple(mshr_frame(n) for n in range(prior, edge + 3))
            assert frames[:3] == (None, None, None) and all(frames[3:])
            tail = []
            n = edge + 3
            while (frame := mshr_frame(n)) is not None:
                tail.append(frame)
                n += 1
                assert n <= edge + 30
            tail_lengths.add(len(tail))
            for k in range(prior, n + 1):
                if k not in (prior, edge):
                    assert not (before("directory.io_read_valid", k)
                                and before("directory.io_read_ready", k)), (g, j, k)
                assert flags(k) == (int(k in (prior + 2, edge + 2)), int(k == edge + 2),
                                    int(k in (edge + 2, edge + 3))), (g, j, k, flags(k))
                actual_slot = [slot for slot in range(16)
                               if before(f"mshrCtl.mshrs_{slot}.io_replResp_valid", k)]
                assert actual_slot == ([0] if k == edge + 2 else [])
            ordinary_response = directory("resp_", _PARENT_RESP, prior + 2)
            assert ordinary_response[:3] == [1, 0, index]
            assert ordinary_response[6:10] == list(ordinary.replacer_info)
            write_edge = edge + 2
            way = row["way"]
            assert bound("tagWReq_", "mainPipe.io_tagWReq_", _PARENT_TAG, write_edge) == [1,index,1<<way,tag]
            meta = bound("metaWReq_", "mainPipe.io_metaWReq_", _PARENT_META, write_edge)
            assert meta == [1,index,1<<way,*row["metadata"]]
            metadata = Metadata.from_fields(**dict(zip(META_PORTS, meta[3:], strict=True)))
            assert metadata.state and (metadata.prefetch, metadata.prefetch_src, metadata.accessed) == (
                (1, 9, 0) if j == 0 else (0, 0, 1))
            response = directory("replResp_", _PARENT_REPL, write_edge)
            assert response[:7] == [1,index,response[2],way,0,0,1]
            if j < 8:
                assert way not in book and response[8] == 0
            else:
                assert len(book) == 8 and (response[2], response[7:]) == book[way]
                # Check the displaced address against the independent CHI
                # evict/Comp history from the controlled outer input.
                assert (response[2] << 18) | (index << 8) == 0x81000100 + g * 0x41000
                completion = proof["facts"]["completion"][g]
                assert completion[1] >> 72 & ((1 << 48) - 1) == 0x81000100 + g * 0x41000
            book[way] = (tag, meta[3:])
            windows.append(FullSetWindow(
                ColdRefillInstall(refill, metadata, frames[-3:], way),
                ordinary, frames[1:-3], tuple(tail),
            ))
        groups.append(tuple(windows))
    print(f"Bound {len(groups)} groups, {len(groups)*9} installations, MSHR0 tail lengths {sorted(tail_lengths)}")
    return tuple(groups)
