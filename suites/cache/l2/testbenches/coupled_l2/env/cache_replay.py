"""Drive a hash-bound CoupledL2 projection and sample actual handshake edges."""

from ucv.runtime import historical_path

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from .bundle import CoupledL2Bundle, Field, KEYWORD_INPUTS


ROOT = historical_path("l2", "coupled_l2")
PORTS = ROOT / "operator_inputs/rtl2spec/evidence/ports.csv"
PORTS_SHA = "b451c4657ee9aa44db8acb77374a0cba193a109610eead7e1e11c42cb9643986"
TOP = "CoupledL2Dut_top.CoupledL2"
CHI = "io_lcreditCHI_"
CHI_CHANNELS = ("tx_req", "rx_dat", "tx_rsp", "rx_rsp", "tx_dat")
TL_FIELDS = {
    "a": ("opcode", "param", "size", "source", "address", "corrupt",
          "user_alias", "user_needHint", "user_reqSource", "user_vaddr"),
    "b": ("opcode", "param", "address", "data"),
    "c": ("opcode", "param", "size", "source", "address", "corrupt"),
    "d": ("opcode", "param", "source", "sink", "denied", "corrupt"),
    "e": ("sink",),
}


@dataclass(frozen=True)
class LinkEvent:
    edge: int
    channel: str
    lane: int
    fields: dict


def _verified(path, digest):
    with path.open("rb") as source:
        actual = hashlib.file_digest(source, "sha256").hexdigest()
    assert actual == digest, (path, "SHA256", actual, digest)
    return path


class GrantAckMonitor:
    """Capture valid-only E events and a following idle sample per L1 port."""

    def __init__(self, replay):
        self.replay = replay
        self.events = []
        self.idle_edges = {}
        self.ack_lanes = set()

    def observe(self, edge):
        for lane in range(4):
            prefix = f"auto_in_{lane}_e_"
            if self.replay.value(prefix + "valid"):
                self.events.append(LinkEvent(edge, "e", lane, {
                    "sink": self.replay.value(prefix + "bits_sink"),
                }))
                self.ack_lanes.add(lane)
            elif lane in self.ack_lanes and lane not in self.idle_edges:
                self.idle_edges[lane] = edge

    def sample_qualified(self, coverage):
        from ..coverage import Observation, SamplePhase

        scenario = "SC-L1-E-EVENT"
        for event in self.events:
            coverage.sample(Observation(
                scenario, "grant_acknowledged", event.edge, SamplePhase.RISE,
                f"auto_in_{event.lane}_e:valid/sink after consumed GrantData",
            ))
        for lane, edge in self.idle_edges.items():
            coverage.sample(Observation(
                scenario, "idle", edge, SamplePhase.RISE, f"auto_in_{lane}_e:valid=0",
            ))


class CacheReplay:
    """Drive only approved inputs. All observations come from the registered DUT."""

    def __init__(self, dut, source, edges, hashes, *, projection_source=None,
                 check_links=False, allow_snoop=False, allow_probes=False):
        self.dut = dut
        self.edge_count = edges
        self.hashes = hashes
        self.check_links = check_links
        self.allow_snoop = allow_snoop
        self.allow_probes = allow_probes
        folder = ROOT / "operator_inputs" / source
        for name, digest in hashes.items():
            _verified(folder / name, digest)
        inner_name, = (name for name in hashes if name.endswith("/inner.json"))
        inner = json.loads((folder / inner_name).read_text())
        if projection_source is None:
            outer_name, = (name for name in hashes if name.endswith("/outer.json"))
            fst_name, = (name for name in hashes if name.endswith(".fst"))
            projection_source = hashes[fst_name]
            outer = json.loads((folder / outer_name).read_text())
            self._check_projection(outer, projection_source, edges, 221)
        self._check_projection(inner, projection_source, edges, 150)
        self.projection_source = projection_source
        self.changes = {int(edge): delta for edge, delta in inner["changes"].items()}
        assert min(self.changes) == 0 and max(self.changes) < edges

        with _verified(PORTS, PORTS_SHA).open(newline="") as source_file:
            rows = tuple(
                Field(row["name"], int(row["width"]), row["direction"])
                for row in csv.DictReader(source_file)
            )
        assert len(rows) == 321
        rows += tuple(Field(name, 1, "input") for name in KEYWORD_INPUTS)
        assert self.changes[0].keys().isdisjoint(KEYWORD_INPUTS)
        self.changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
        bundle = CoupledL2Bundle(dut, rows)
        assert len(bundle.metadata) == 325
        port = dut.GetXPort()
        self.pins = {name: port.Get(name) for name in port.GetKeys()}
        self.widths = {row.name: row.width for row in rows
                       if row.direction == "input" and row.name != "clock"}
        assert self.widths.keys() == self.changes[0].keys() == {
            name for name, pin in self.pins.items() if name != "clock" and pin.IsInIO()
        }
        self.tl = []
        self.probe_offers = []
        self.chi = []
        self.stalled = {}
        channels = (*CHI_CHANNELS, "rx_snp") if check_links or allow_snoop else CHI_CHANNELS
        self.credits = dict.fromkeys(channels, 0)
        self.previous_pend = dict.fromkeys(channels, 0)
        self.first_credit = {}
        self.reset_release = None

    @staticmethod
    def _check_projection(vector, source, edges, width):
        assert (vector["source"], vector["edges"]) == (source, edges)
        assert len(vector["changes"]["0"]) == width
        assert vector["changes"]["0"]["reset"] == 1

    def internal(self, names):
        for name in names:
            path = f"{TOP}.{name}"
            if "__V" in name or self.dut.xcfg.At(path) is None:
                raise ValueError(f"no readable design signal metadata for {path}")
        signals = tuple(self.dut.GetInternalSignal(f"{TOP}.{name}") for name in names)
        missing = tuple(name for name, pin in zip(names, signals) if pin is None)
        assert not missing, ("native observation unavailable", missing)
        return signals

    @staticmethod
    def sample(pins):
        return tuple(int(pin.value) for pin in pins)

    def value(self, name):
        return int(self.pins[name].value)

    def _sample_tl(self, edge, reset):
        for lane in range(4):
            for channel in "abcde":
                prefix = f"auto_in_{lane}_{channel}_"
                valid = self.value(prefix + "valid")
                if reset or (channel == "b" and not self.allow_probes):
                    assert not valid, (edge, lane, channel, "unexpected TL valid")
                    continue
                slot = lane, channel
                if not valid and slot not in self.stalled:
                    continue
                assert valid, (edge, lane, channel, "valid dropped while stalled")
                fields = {name: self.value(prefix + "bits_" + name)
                          for name in TL_FIELDS[channel]}
                if (channel, fields.get("opcode")) in (("c", 5), ("c", 7), ("d", 1), ("d", 5)):
                    fields["data"] = self.value(prefix + "bits_data")
                if slot in self.stalled:
                    assert fields == self.stalled[slot], (edge, lane, channel, "payload changed while stalled")
                ready = channel == "e" or bool(self.value(prefix + "ready"))
                event = LinkEvent(edge, channel, lane, fields)
                if channel == "b":
                    self.probe_offers.append((event, ready))
                if ready:
                    self.tl.append(event)
                    self.stalled.pop(slot, None)
                else:
                    self.stalled[slot] = fields

    def _sample_chi(self, edge, reset):
        for channel in (*CHI_CHANNELS, "rx_snp"):
            prefix = CHI + channel + "_"
            valid = self.value(prefix + "flitv")
            if valid:
                assert not reset and (channel != "rx_snp" or self.allow_snoop), (
                    edge, channel, "unexpected CHI flit"
                )
                direction = CHI + channel[:2] + "_linkactive"
                assert self.value(direction + "req") and self.value(direction + "ack"), (edge, channel, "inactive link")
                assert self.credits[channel] > 0, (edge, channel, "credit underflow")
                if self.check_links:
                    assert self.previous_pend[channel], (edge, channel, "flit without prior pend")
                    self.first_credit.setdefault(channel, self.credits[channel])
                self.credits[channel] -= 1
                self.chi.append((edge, channel, self.value(prefix + "flit")))
            if channel in self.credits and not reset:
                self.credits[channel] += self.value(prefix + "lcrdv")
                if self.check_links:
                    assert self.credits[channel] <= 15, (edge, channel, "credit overflow")
                    self.previous_pend[channel] = self.value(prefix + "flitpend")

    def _sample_tlb(self, edge, reset, observer):
        tlb_valid = self.value("io_l2_tlb_req_req_valid")
        if edge == 0:
            # The parent-reset fixture has not executed a reset edge yet.
            self.initial_tlb_valid = tlb_valid
        elif observer is None or reset:
            assert not tlb_valid, (edge, "unexpected TLB request after first reset edge")
        else:
            observer(edge)

    def run(self, observers=(), *, tlb_observer=None):
        levels = {}
        previous_reset = None
        for edge in range(self.edge_count):
            for name, level in self.changes.get(edge, {}).items():
                assert 0 <= level < 1 << self.widths[name], (edge, name, level)
                self.pins[name].ImmSet(level)
                levels[name] = level
            assert self.dut.GetXClock().GetHalfTick() == 2 * edge
            self.dut.RefreshComb()
            for name, level in levels.items():
                assert self.value(name) == level, (edge, name, "pre-rise input projection")
            reset = levels["reset"]
            if previous_reset == 1 and reset == 0:
                assert self.reset_release is None, (edge, "second reset release")
                self.reset_release = edge
            assert edge == 0 or not reset or previous_reset, (edge, "unexpected reset reassertion")
            previous_reset = reset
            self._sample_tl(edge, reset)
            self._sample_chi(edge, reset)
            self._sample_tlb(edge, reset, tlb_observer)
            if not reset:
                for observer in observers:
                    observer(edge)
            self.dut.Step(1)
        assert self.reset_release is not None and self.reset_release > 0
        assert not self.stalled, ("pending stalled channels", self.stalled)
        assert self.dut.GetXClock().GetHalfTick() == 2 * self.edge_count

    def check_link_drain(self, *, retained_debits=None):
        """Check the peer's terminal credit budget (normally fully replenished)."""
        assert self.check_links
        retained_debits = retained_debits or {}
        assert retained_debits.keys() <= self.first_credit.keys()
        for channel, available_before_first_flit in self.first_credit.items():
            debit = retained_debits.get(channel, 0)
            assert 0 <= debit <= available_before_first_flit
            expected = available_before_first_flit - debit
            assert self.credits[channel] == expected, (
                channel, "terminal credit budget", self.credits[channel], expected
            )

    def record(self, record_property):
        record_property("parent_input_sha256", json.dumps(self.hashes, sort_keys=True))
        record_property("accepted_projection", json.dumps({
            "edges": self.edge_count, "inner_inputs": len(self.widths),
            "projection_source": self.projection_source,
            "reset_release_edge": self.reset_release, "initial_tlb_valid": self.initial_tlb_valid,
            "tl_events": len(self.tl),
            "chi_flits": len(self.chi), "remaining_credits": self.credits,
        }, sort_keys=True))

class GrantFlightMonitor:
    """Observe allocation and reclamation at the slice-0 GrantBuffer boundary."""

    def __init__(self, replay):
        self.replay = replay
        prefix = "slices_0.grantBuf."
        self.slots = tuple(replay.internal(tuple(
            prefix + f"inflightGrant_{index}_{field}"
            for field in ("valid", "bits_set", "bits_tag")
        )) for index in range(16))
        self.allocation = replay.internal(tuple(prefix + name for name in (
            "io_d_task_valid", "io_d_task_bits_task_opcode", "io_d_task_bits_task_mergeA",
            "inflight_insertIdx", "io_d_task_bits_task_sourceId",
            "io_d_task_bits_task_set", "io_d_task_bits_task_tag",
        )))
        self.ack = replay.internal(tuple(prefix + name for name in (
            "io_e_valid", "io_e_bits_sink",
        )))
        self.states = []
        self.allocations = []
        self.acks = []

    def observe(self, edge):
        active = {}
        for index, pins in enumerate(self.slots):
            valid, set_index, tag = self.replay.sample(pins)
            if valid:
                active[index] = (set_index, tag)
        self.states.append((edge, active))
        valid, opcode, merge, index, source, set_index, tag = self.replay.sample(self.allocation)
        if valid and (opcode in (4, 5) or merge):
            self.allocations.append((edge, index, source, set_index, tag))
        valid, sink = self.replay.sample(self.ack)
        if valid:
            self.acks.append((edge, sink))


def retime_receive_inputs(replay, channel, send_edges):
    """Derive a controlled HN schedule using the unchanged original flits.

    The source history and other inputs stay intact. Actual credit and
    subsequent responses remain checked against newly observed acceptances.
    """
    assert channel in ("rx_snp", "rx_rsp")
    names = tuple(CHI + channel + "_" + name for name in ("flitpend", "flitv", "flit"))
    pend, valid, payload = names
    original = []
    levels = dict.fromkeys(names, 0)
    for edge, changes in sorted(replay.changes.items()):
        levels.update({name: changes[name] for name in names if name in changes})
        if levels[valid]:
            assert levels[pend] and payload in changes, "source must use individual flits"
            original.append((edge, levels[payload]))
    assert len(original) == len(send_edges)
    assert sorted(set(send_edges)) == list(send_edges)
    assert send_edges[0] == original[0][0]
    for edge, changes in replay.changes.items():
        if edge:
            for name in names:
                changes.pop(name, None)
    for edge, (_, word) in zip(send_edges, original, strict=True):
        replay.changes.setdefault(edge - 1, {})[pend] = 1
        replay.changes.setdefault(edge, {}).update({pend: 1, valid: 1, payload: word})
        replay.changes.setdefault(edge + 1, {}).update({pend: 0, valid: 0, payload: 0})
    return tuple(original)
