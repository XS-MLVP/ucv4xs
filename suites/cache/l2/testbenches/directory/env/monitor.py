"""Capture E0 inputs and E0/E1 post-edge observations as immutable data."""

from dataclasses import dataclass
from types import MappingProxyType

from suites.cache.l2.testbenches.directory.coverage import EdgeSnapshot, MetaArrayWrite, WriteIntent
from suites.cache.l2.testbenches.directory.transactions import Metadata, Mshr0Status, cold_refill_profile, multislot_address, ordinary_read_profile
from .bundle import INPUTS, META_PORTS, MSHR0_PORTS, MSHR_EXTRA_INPUTS, OUTPUTS, REPLACER_PORTS


@dataclass(frozen=True)
class ArrayAccess:
    channel: str
    bank: int
    part: int
    row: int
    write: bool
    mask: int = 0


@dataclass(frozen=True)
class DirectorySample:
    edge: EdgeSnapshot
    replacement: MappingProxyType | None
    replacement_hold: bool
    fast_forward: bool
    cmo_hit_invalid: bool
    snoop_error: bool
    meta_on_hit: MappingProxyType
    refill_request: bool = False
    psel: int | None = None
    array_accesses: tuple[ArrayAccess, ...] = ()
    mshr0: Mshr0Status | None = None
    mshr_context: tuple = ()


def _meta(values, prefix="meta_"):
    return MappingProxyType({key: values[prefix + key] for key in META_PORTS})


class DirectoryMonitor:
    # Capture on both sides of the same edge. A single channel recv would lose
    # coincident response/sideband samples and make E0 ready phase ambiguous.
    def __init__(self, ports):
        self.ports = ports
        self._meta_write_pins = None
        self._psel = None
        self._refill_arrays = {}

    def observe_meta_writes(self):
        if self._meta_write_pins is None:
            self._meta_write_pins = self.ports.bind_meta_write_observation()

    def observe_refill(self):
        self._psel, self._refill_arrays = self.ports.bind_refill_observation()

    def array_accesses_before_edge(self):
        accesses = []
        for channel, banks in self._refill_arrays.items():
            for bank, parts in enumerate(banks):
                for part, pins in enumerate(parts):
                    if pins["RW0_en"].value:
                        write = bool(pins["RW0_wmode"].value)
                        accesses.append(ArrayAccess(
                            channel, bank, part, int(pins["RW0_addr"].value), write,
                            int(pins["RW0_wmask"].value) if write and "RW0_wmask" in pins else 0,
                        ))
        return tuple(accesses)

    def before_edge(self, *, multislot=False):
        before = self.ports.sample((*INPUTS, "read_ready"))
        if not multislot:
            return before
        extra = (name for name in MSHR_EXTRA_INPUTS if before[name.split("_", 1)[0] + "_valid"])
        return before | self.ports.sample(extra)

    def meta_writes_before_edge(self):
        if self._meta_write_pins is None:
            return None
        return tuple(
            MetaArrayWrite(bank, int(pins["RW0_addr"].value), int(pins["RW0_wmask"].value))
            for bank, pins in enumerate(self._meta_write_pins)
            if pins["RW0_en"].value and pins["RW0_wmode"].value
        )

    def capture_outputs(self):
        return self.ports.sample(OUTPUTS.keys())

    def after_edge(self, epoch, cycle, before, after, meta_writes, array_accesses, *, multislot=False):
        ordinary = replacement = None
        if after["resp_valid"]:
            ordinary = MappingProxyType({
                **{key: after[key] for key in ("hit", "set", "tag", "way", "way_oh", "error")},
                "replacer_info": tuple(after[f"resp_{key}"] for key in REPLACER_PORTS),
                "meta": _meta(after, "resp_meta_"),
            })
        if after["replacement_valid"]:
            replacement = MappingProxyType({
                **{key: after[f"replacement_{key}"]
                   for key in ("set", "tag", "way", "way_oh", "id", "retry")},
                "meta": _meta(after, "repl_meta_"),
            })
        writes = tuple(
            WriteIntent(
                epoch, cycle, channel, before[f"{channel}_set"], before[f"{channel}_mask"], data,
            )
            for channel, data in (("tag", before["tag_data"]), ("meta", _meta(before)))
            if before[f"{channel}_valid"]
        )
        read_payload = (
            before["read_set"], before["read_tag"], tuple(before[key] for key in REPLACER_PORTS),
        )
        ordinary_request = (
            before["read_way_mask"] == 0xff and not (before["refill"] or before["cmo_all"])
            and ordinary_read_profile(*read_payload)
        )
        context = tuple(
            (slot, Mshr0Status(
                **{field: before[f"ms{slot}_{field}"] for field in MSHR0_PORTS},
                meta=Metadata.from_fields(**_meta(before, f"ms{slot}_meta_")),
            ))
            for slot in range(16 if multislot else 1) if before[f"ms{slot}_valid"]
        )
        by_slot = dict(context)
        mshr0 = by_slot.get(0)
        recipient = by_slot.get(before["mshr_id"])
        capacity_refill = (
            multislot and multislot_address(*read_payload[:2])
            and read_payload[2] == (1, 5, 3, 0)
            and before["mshr_id"] == max(0, read_payload[0] - 1)
            and recipient is not None and recipient.channel == 1
            and (recipient.set_index, recipient.tag) == read_payload[:2]
            and not (recipient.block or recipient.hit)
            and sum(status.set_index == read_payload[0] for _, status in context) == 1
        )
        legacy_refill = (
            before["read_way_mask"] == 0xff and before["refill"] and not before["cmo_all"]
            and not before['cmo_way'] and cold_refill_profile(*read_payload)
            and before["mshr_id"] == 0 and mshr0 is not None
            and (mshr0.set_index, mshr0.tag) == read_payload[:2]
            and not (mshr0.block or mshr0.hit)
            and not any(before[f"ms{slot}_valid"] for slot in range(1, 16))
        )
        refill_request = legacy_refill or (
            capacity_refill and before["read_way_mask"] == 0xff and before["refill"]
            and not (before["cmo_all"] or before["cmo_way"])
        )
        edge = EdgeSnapshot(
            epoch, cycle, bool(before["reset"]), bool(before["read_valid"]),
            bool(before["read_ready"]), read_payload, ordinary_request,
            ordinary, replacement is not None, writes, meta_writes,
        )
        return DirectorySample(
            edge, replacement, bool(after["replacement_hold"]), bool(after["retry_fast_forward"]),
            bool(after["cmo_hit_invalid"]), bool(after["snoop_error"]), _meta(after, "hit_meta_"),
            bool(refill_request), None if self._psel is None else int(self._psel.value),
            array_accesses, mshr0, context if multislot else (),
        )
