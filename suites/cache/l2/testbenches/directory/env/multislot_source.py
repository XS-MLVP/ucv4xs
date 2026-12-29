"""Read the reviewed 14/15-slot producer histories at the Directory cut."""

from bisect import bisect_left
from functools import lru_cache
from hashlib import file_digest
import json
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.directory.transactions import Metadata, Mshr0Status, MultislotHistory, MultislotRefill, Read
from .bundle import META_PORTS, MSHR0_PORTS
from .cold_refill_source import _PARENT_META, _PARENT_MSHR, _PARENT_REPL, _PARENT_REQUEST, _PARENT_RESP, _PARENT_TAG

_ROOT = historical_path("l2", "directory") / "operator_inputs/mshr-capacity-20261222"
_MANIFEST_SHA = "826ce6bdcbea2dcb16f059eb120af32e05f2092b60c8d06a93ac1c4d2613bfd6"
_PREFIXES = ("TOP.l2top_top.L2Top.", "TOP.coupled_l2_top.CoupledL2.")
_SLICE_PATHS = ("inner_l2cache.slices_0.", "slices_0.")
_LEDGER_FIELDS = ("channel", "set", "reqTag", "reqTimer", "willFree", "dirHit", "w_grantfirst", "w_grantlast")


def _digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def _source(relative, digests):
    path = _ROOT / relative
    assert _digest(path) == digests[relative], relative
    return path


class _ParentWave:
    def __init__(self, path, prefix, slice_path, *, edges=1552):
        from pywellen import Waveform

        self.wave = Waveform(str(path))
        self.signals = {pin.full_name.removeprefix(prefix): pin for pin in self.wave.all_vars()
                        if pin.full_name.startswith(prefix)}
        self.slice = slice_path
        self.rising = tuple(time for time, value in self.signals["clock"].signal if value == 1)
        if edges is not None:
            assert self.rising == tuple(range(1, 2 * edges, 2))
        self.changes = lru_cache(maxsize=None)(self._changes)

    def _changes(self, pin):
        if pin not in self.signals:
            raise KeyError((pin, [name for name in self.signals if name.endswith(pin.split(".")[-1])][:20]))
        return tuple(zip(*self.signals[pin].signal))

    def before(self, pin, edge):
        times, values = self.changes(pin)
        index = bisect_left(times, self.rising[edge]) - 1
        assert index >= 0, (pin, edge)
        return int(values[index])

    def leaf(self, pin, edge):
        return self.before(self.slice + pin, edge)

    def values(self, prefix, fields, edge):
        return tuple(self.leaf(prefix + field, edge) for field in fields)

    def bound(self, cut, peer, fields, edge):
        data = self.values("directory.io_" + cut, fields, edge)
        assert data == self.values(peer, fields, edge), (cut, edge)
        return data


def _check_projection(projection, wave, prefix=""):
    assert projection["edges"] == len(wave.rising)
    pins = projection["changes"]["0"]
    expected = {}
    for edge in range(12):
        expected.update(projection["changes"].get(str(edge), {}))
    for edge in range(12, len(wave.rising)):
        expected.update(projection["changes"].get(str(edge), {}))
        assert all(wave.before(prefix + pin, edge) == expected[pin] for pin in pins), edge


def _check_source_events(wave, events, count, outer):
    """Ground the request addresses and generations in actual A handshakes."""
    outer_base = [(entry["cycle"] + 12, entry["source"], int(entry["addr"], 16))
                  for entry in outer if entry["event"] == "a"]
    accepted_a = [entry for entry in events if len(entry) > 2 and entry[2] == "a"]
    by_edge = {entry[0]: tuple(entry[2:]) for entry in events
               if len(entry) > 2 and entry[2] in ("a", "b", "c", "d", "e")}
    # Two return beats and E are checked against the accepted generation below.
    assert len(outer_base) == len(accepted_a) == count + 1
    inner_prefix = "auto_in_0_"
    if wave.slice.startswith("inner_l2cache."):
        inner_prefix = "inner_l2cache." + inner_prefix
    actual_a = []
    for edge in range(12, len(wave.rising)):
        name = inner_prefix + "a_"
        if wave.before(name + "valid", edge) and wave.before(name + "ready", edge):
            actual_a.append([edge, 0, "a", *[wave.before(name + "bits_" + f, edge)
                                             for f in ("opcode", "source", "address")]])
    assert actual_a == accepted_a, (actual_a, accepted_a)
    for index, (external, internal) in enumerate(zip(outer_base, accepted_a, strict=True)):
        slot = max(index - 1, 0)
        expected_edge = 1063 if index == 0 else 1113 + 3 * slot
        assert tuple(internal) == (expected_edge, 0, "a", 6, 64 + slot, 0x80200000 + 256 * index)
        assert external == (expected_edge - 1, slot, internal[-1])
        completion = 1074 if index == 0 else 1232 + 8 * slot
        for response in (completion + 7, completion + 8):
            assert by_edge[response] == ("d", 5, 64 + slot, 0, 0, 0, 0), (index, response)
            name = inner_prefix + "d_"
            assert wave.before(name + "valid", response) and wave.before(name + "ready", response)
            assert wave.before(name + "bits_source", response) == 64 + slot
        assert by_edge[completion + 11] == ("e", 0)
        name = inner_prefix + "e_"
        assert wave.before(name + "valid", completion + 11)
        ready_pin = name + "ready"
        if wave.slice.startswith("inner_l2cache."):
            ready_pin = "inner_l1_l2_fabric.auto_in_0_e_ready"
        if ready_pin in wave.signals:
            assert wave.before(ready_pin, completion + 11)
    for edge, channel, fields in (
        (1188, "b", {"opcode": 6, "param": 2, "address": 0x80200000}),
        (1202, "c", {"opcode": 4, "param": 1, "address": 0x80200000, "source": 81}),
    ):
        name = inner_prefix + channel + "_"
        assert by_edge[edge] == (channel,)
        assert wave.before(name + "valid", edge) and wave.before(name + "ready", edge)
        assert {field: wave.before(name + "bits_" + field, edge) for field in fields} == fields
    return accepted_a


def _capture(wave, ledger, count):
    frames = {}
    accepts = {}
    returns = {}
    writes = {}
    holds = []
    ledger_positions = tuple(_PARENT_MSHR.index(field) for field in _LEDGER_FIELDS)
    for edge in range(12, len(wave.rising)):
        expected = ledger[edge - 12]
        assert expected["n"] == edge
        active = []
        for slot in range(16):
            pin = f"msInfo_{slot}_"
            if wave.bound(pin, "mshrCtl.io_" + pin, ("valid",), edge)[0]:
                bits = wave.bound(pin + "bits_", "mshrCtl.io_" + pin + "bits_", _PARENT_MSHR, edge)
                active.append((slot, bits))
        assert [slot for slot, _ in active] == expected["live"], (edge, count)
        assert [[bits[pos] for pos in ledger_positions] for _, bits in active] == expected["slots"], (edge, count)
        if active:
            frames[edge] = tuple(active)
        valid, ready = wave.bound("read_", "reqArb.io_dirRead_s1_", ("valid", "ready"), edge)
        if valid and ready:
            accepts[edge] = wave.bound("read_", "reqArb.io_dirRead_s1_", _PARENT_REQUEST, edge)
        tag = wave.bound("tagWReq_", "mainPipe.io_tagWReq_", ("valid",), edge)[0]
        meta = wave.bound("metaWReq_", "mainPipe.io_metaWReq_", ("valid",), edge)[0]
        if tag or meta:
            writes[edge] = (
                wave.bound("tagWReq_", "mainPipe.io_tagWReq_", _PARENT_TAG, edge) if tag else None,
                wave.bound("metaWReq_", "mainPipe.io_metaWReq_", _PARENT_META, edge) if meta else None,
            )
        ordinary_valid = wave.leaf("directory.io_resp_valid", edge)
        repl_valid = wave.leaf("directory.io_replResp_valid", edge)
        hold = wave.leaf("directory.io_replResp_bits_validHold", edge)
        assert hold == wave.leaf("mainPipe.io_replResp_bits_validHold", edge), edge
        consumers = [slot for slot in range(16) if wave.leaf(f"mshrCtl.mshrs_{slot}.io_replResp_valid", edge)]
        if repl_valid:
            replacement = wave.values("directory.io_replResp_", _PARENT_REPL, edge)
            assert consumers == [replacement[4]], (edge, consumers)
            slot = consumers[0]
            assert wave.leaf("mainPipe.io_replResp_bits_set", edge) == replacement[1], edge
            keys = ("bits_tag", "bits_way", "bits_retry", *_PARENT_REPL[7:])
            observed = wave.values(f"mshrCtl.mshrs_{slot}.io_replResp_", keys, edge)
            assert observed == (replacement[2], replacement[3], replacement[5], *replacement[7:]), (edge, slot)
        else:
            assert not consumers, (edge, consumers)
            replacement = None
        ordinary = wave.values("directory.io_resp_", _PARENT_RESP, edge) if ordinary_valid else None
        if ordinary or replacement:
            returns[edge] = ordinary, replacement
        if hold:
            holds.append(edge)
    return frames, accepts, returns, writes, tuple(holds)


@lru_cache(maxsize=2)
def load_multislot_history(count, *, trace=True):
    """Check the two independent waveform cuts and return their common input history."""
    assert count in (14, 15)
    manifest = _ROOT / "SHA256SUMS"
    assert _digest(manifest) == _MANIFEST_SHA
    digests = dict(tuple(reversed(line.split())) for line in manifest.read_text().splitlines())

    def read(relative):
        return json.loads(_source(relative, digests).read_bytes())

    outer_wave_path = _source(f"{count}/cdp.fst", digests)
    waves = (
        _ParentWave(outer_wave_path, _PREFIXES[0], _SLICE_PATHS[0]),
        _ParentWave(_source(f"{count}-inner-v2/inner.fst", digests), _PREFIXES[1], _SLICE_PATHS[1]),
    )
    outer_projection = read(f"{count}/outer.json")
    inner_projection = read(f"{count}/inner.json")
    assert outer_projection["source"] == inner_projection["source"] == digests[f"{count}/cdp.fst"]
    assert len(outer_projection["changes"]["0"]) == 221 and len(inner_projection["changes"]["0"]) == 150
    _check_projection(outer_projection, waves[0])
    _check_projection(inner_projection, waves[0], "inner_l2cache.")
    _check_projection(inner_projection, waves[1])
    external = read(f"{count}/events.json")
    events = read(f"{count}-inner-v2/events.json")
    for wave in waves:
        accepted_a = _check_source_events(wave, events, count, external)
    observed = tuple(_capture(wave, read(f"{count}-{layer}/ledger.json"), count)
                     for wave, layer in zip(waves, ("outer", "inner"), strict=True))
    def qualified(data):
        frames, accepts, returns, writes, holds = data
        qualified_frames = {}
        way = _PARENT_MSHR.index("way")
        block = _PARENT_MSHR.index("blockRefill")
        hit = _PARENT_MSHR.index("dirHit")
        tag = _PARENT_MSHR.index("metaTag")
        state = _PARENT_MSHR.index("meta_state")
        for edge, active in frames.items():
            current = []
            for slot, fields in active:
                live = list(fields)
                if not (fields[block] or fields[hit]):
                    live[way] = None
                if not fields[state]:
                    live[tag] = None
                current.append((slot, tuple(live)))
            qualified_frames[edge] = tuple(current)
        qualified_returns = {}
        for edge, (ordinary, replacement) in returns.items():
            if ordinary and not ordinary[1]:
                ordinary = (*ordinary[:3], None, None, *ordinary[5:10])
            if replacement and not replacement[8]:
                replacement = (*replacement[:2], None, *replacement[3:8], *replacement[8:])
            qualified_returns[edge] = ordinary, replacement
        return qualified_frames, accepts, qualified_returns, writes, holds

    for name, outer, inner in zip(("frames", "accepts", "returns", "writes", "holds"),
                                  qualified(observed[0]), qualified(observed[1]), strict=True):
        if isinstance(outer, dict):
            differences = [(edge, outer.get(edge), inner.get(edge))
                           for edge in sorted(outer.keys() | inner.keys()) if outer.get(edge) != inner.get(edge)]
            assert not differences, (name, len(differences), differences[:2])
        else:
            assert outer == inner, (name, outer, inner)
    frames, accepts, returns, writes, holds = observed[0]
    _check_generations(count, accepted_a, frames, accepts, returns, writes, holds)
    if trace:
        print(f"multislot {count}: {sum(map(len, frames.values()))} bound valid slot frames, "
              f"{len(accepts)} leaf acceptances, {len(returns)} response edges")
        for edge, request in accepts.items():
            response = returns.get(edge + 2)
            if request[9]:
                replacement = response[1]
                live = frames[edge]
                print(f"refill n={edge} set={request[2]} id={request[10]} "
                      f"live={[slot for slot, _ in live]} same_set="
                      f"{[slot for slot, fields in live if fields[1] == request[2]]} "
                      f"return={edge+2}:{replacement[4]} hold_only={edge+3}")
            else:
                print(f"ordinary n={edge} set={request[2]} encoding={request[5:9]} hit={response[0][1]}")
        print("late writes", {edge: data for edge, data in writes.items() if edge >= 1060})
        b_history = [(edge, fields[4], fields[9], fields[11], fields[6])
                     for edge in range(1187, 1205) for slot, fields in frames[edge] if slot == count]
        print("reserved B slot (edge, source, block, hit, will_free)", b_history)
    return accepted_a, frames, accepts, returns, writes, holds

def _check_generations(count, accepted_a, frames, accepts, returns, writes, holds):
    first_write = (0, 2, 1, 0, 0, 0, 1, 0, 0, 0)
    names = {name: _PARENT_MSHR.index(name) for name in ("w_replResp", "channel", "set", "reqTag",
                                                         "blockRefill", "dirHit", "willFree")}
    checked_reads = {1184}
    replacements = set()
    for generation, (ordinary, _, _, _, _, address) in enumerate(accepted_a):
        slot = max(0, generation - 1)
        accept = 1078 if generation == 0 else 1236 + 8 * slot
        response = accept + 2
        set_index, tag = (address >> 8) & 1023, address >> 18
        assert accepts[ordinary] == (1, 1, set_index, tag, 255, 1, 6, 3, 0, 0, 0, 0, 0)
        assert accepts[accept] == (1, 1, set_index, tag, 255, 1, 5, 3, 0, 1, slot, 0, 0)
        checked_reads.update((ordinary, accept))
        replacements.add(response)
        for edge in range(accept, response + 1):
            active = dict(frames[edge])
            owner = active[slot]
            assert tuple(owner[names[f]] for f in ("channel", "set", "reqTag", "blockRefill", "dirHit")) == (
                1, set_index, tag, 0, 0)
            assert len({fields[names["set"]] for fields in active.values()}) == len(active)
        assert returns[ordinary + 2][0][1:3] == (0, set_index)
        normal, replacement = returns[response]
        assert normal[1:3] == (0, set_index) and normal[6:10] == (1, 5, 3, 0)
        assert replacement[1] == set_index and replacement[4:7] == (slot, 0, 1)
        assert replacement[8] == 0
        assert returns.get(response + 1, (None, None))[1] is None
        assert response + 1 in holds
        close = dict(frames[response + 1])[slot]
        assert close[names["w_replResp"]] == close[names["willFree"]] == 1
        assert slot not in dict(frames.get(response + 2, ()))
        tag_intent, meta_intent = writes[response]
        mask = 1 << replacement[3]
        assert tag_intent == (1, set_index, mask, tag)
        assert meta_intent == (1, set_index, mask, *first_write)
    assert set(accepts) == checked_reads
    assert set(holds) == replacements | {edge + 1 for edge in replacements}
    assert {edge for edge, (_, replacement) in returns.items() if replacement is not None} == replacements
    assert accepts[1184] == (1, 1, 0, 8200, 255, 2, 0, 0, 0, 0, 0, 0, 0)
    readback, replacement = returns[1186]
    assert readback[1:4] == (1, 0, 8200) and readback[10:] == first_write and replacement is None
    for edge in range(1187, 1205):
        b = dict(frames[edge])[count]
        assert tuple(b[names[f]] for f in ("channel", "set", "reqTag", "blockRefill", "dirHit", "willFree")) == (
            2, 0, 8200, 0, 1, int(edge == 1204))
    assert all(count not in dict(frames.get(n, ())) for n in (1186, 1205))
    assert writes[1206] == (None, (1, 0, writes[1080][0][2], *(0,) * 10))
    assert {edge for edge in writes if edge >= 1060} == replacements | {1206}


def multislot_replay(count):
    """Project the checked producer inputs onto the Directory logical API."""
    _, frames, accepts, _, writes, _ = load_multislot_history(count)
    projected = {}
    for edge, active in frames.items():
        records = []
        for slot, payload in active:
            fields = dict(zip(MSHR0_PORTS, payload[:len(MSHR0_PORTS)], strict=True))
            metadata = Metadata.from_fields(**dict(zip(META_PORTS, payload[len(MSHR0_PORTS):], strict=True)))
            # The two waves carry different cold reset residue on miss victim
            # fields. Qualify them before driving the replay's valid inputs.
            if not (fields["block"] or fields["hit"]):
                fields["way"] = 0
            if metadata.state == 0:
                fields["meta_tag"] = 0
            records.append((slot, Mshr0Status(**fields, meta=metadata)))
        projected[edge] = tuple(records)

    reads = {}
    installs = {}
    for edge, fields in accepts.items():
        set_index, tag = fields[2:4]
        if fields[9]:
            refill = MultislotRefill(set_index, tag, fields[10], fields[7])
            reads[edge] = refill
            metadata = Metadata.from_fields(**dict(zip(META_PORTS, writes[edge + 2][1][3:], strict=True)))
            installs[edge + 2] = refill, metadata
        else:
            reads[edge] = Read(set_index, tag, fields[5:9])
    return MultislotHistory(count, projected, reads, installs, 1206)
