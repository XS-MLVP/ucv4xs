"""Functional coverage for the Directory leaf on public-292ba8ef6 / DefaultConfig.

Monitor snapshots and checker receipts enter through DirectoryCoverage. All groups
use this transaction path. Even valid-low requires matching an input observation
to subsequent response silence, so a separate signal binding would double count
or lose the association. The environment samples E0 inputs before the edge and
both response channels after each edge before it creates a checker receipt.

A bin records a reached case with the specific comparisons required below.
The checker retains field-level evidence and failures. The scoped, independent
input-history oracle does not promote inferred requirements or independent-spec
OPEN items to confirmed. See docs/spec/verification/directory.md for the matrix.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef

from suites.cache.l2.testbenches.directory.transactions import ACQUIRE_BLOCK, RELEASE, RELEASE_DATA, Metadata


def _cases(name, checkpoint, *bins):
    return CoverPointDef(name, {value: Bin.values(value) for value in bins}, description=checkpoint)


FORMAL_GROUPS = {
    "reset": CoverGroupDef("reset", (
        _cases("epoch", "G-RESET CK-RESET S-RESET-EPOCH", "quiet_first_read"),
    )),
    "accept": CoverGroupDef("accept", (
        _cases("ingress", "G-ACCEPT CK-HOLD-REQ S-INGRESS-ACCEPT",
               "isolated", "valid_low", "read0_write1", "read1_write0"),
    )),
    "array": CoverGroupDef("array", (
        # Explicit bank x local-row cross. All four combinations are applicable.
        _cases("bank_by_row", "G-ARRAY CK-BANK S-ARRAY-ISOLATION",
               "bank0_first", "bank1_first", "bank0_last", "bank1_last"),
    )),
    "response": CoverGroupDef("response", (
        _cases("framing", "G-RESPONSE CK-RESPONSE S-RESP-FRAMING",
               "isolated", "bubble", "adjacent"),
    )),
    "lookup": CoverGroupDef("lookup", (
        _cases("outcome", "G-LOOKUP CK-HIT S-LOOKUP-HISTORY",
               "hit_way0", "hit_way7", "invalid_same_tag", "different_tag"),
    )),
    "update": CoverGroupDef("update", (
        # Explicit restricted channel x way partition. Ways 3/4 distinguish
        # the two tag macros. Any legally selected meta way exercises meta-only.
        _cases("channel_way", "G-UPDATE CK-MASK S-WRITE-ISOLATION",
               "tag_way3", "tag_way4", "meta"),
    )),
    "error_meta": CoverGroupDef("error_meta", (
        _cases("marks", "G-ERROR CK-METERR S-ERROR-META", "selected_and_neighbor"),
    )),
}


# Exact checkpoint-to-gap traceability for both fully and partly deferred checks.
# Deferred fields and histories have no formal samples until the gap is closed.
COVERAGE_GAPS = {
    "CK-RESET": ("S-RESET-OUTSTANDING", "Need Slice cancellation and retention rules for in-flight reset."),
    "CK-SWEEP": ("S-RESET-SWEEP", "Need legal DFT overlap, nonzero prestate and actual per-bank zero writes."),
    "CK-HOLD-REQ": ("S-INGRESS-BLOCK", "Need producer eligibility, priority, wait and withdrawal rules."),
    "CK-BANK": ("S-ARRAY-ACCESS", "Need approved access observations for tag/meta/repl/origin and mode overlap."),
    "CK-RESPONSE": ("S-RESP-REFILL", "Need legal refill history and consumer valid/hold windows."),
    "CK-HIT": ("S-LOOKUP-HISTORY", "Miss payload and repeated matching tags need producer/consumer rules."),
    "CK-MASK": ("S-WRITE-PAIR", "Need producer approval for concurrent updates and extended masks."),
    "CK-CMO": ("S-CMO-SOURCES", "Need CMO legality and distinct primary, original-match and error windows."),
    "CK-OCC": ("S-OCC-MATCH", "Need independent MSHR occupancy eligibility and retained-state rules."),
    "CK-CHOICE": ("S-REPLACE-CHOICE", "Need independent candidate policy and visible replacement prestate."),
    "CK-POLICY": ("S-REPLACE-UPDATE", "Need update rules and witnessed repl/origin/PSEL effects."),
    "CK-METERR": ("S-ERROR-META", "Need production domain for all mark pairs and error consumption rules."),
    "CK-CODE": ("S-ERROR-CODE", "Need approved injection, full 37-bit codeword evidence and an error oracle."),
    "CK-MBIST": ("S-MBIST-SINGLE / S-MBIST-CONTROL", "Need legal mode/IDs and distinct M0 ack, M1 access, M2 readback evidence."),
    "CK-OPEN-001": ("S-OPEN-RESET", "Need Slice/DFT reset release, sweep and retention contract and traces."),
    "CK-OPEN-002": ("S-OPEN-CONSUMERS", "Need versioned producer/consumer rules and actual parent routing traces."),
    "CK-OPEN-003": ("S-OPEN-ENCODING", "Need producer encodings, masks, duplicate tags, concurrent writes and CMO rules."),
    "CK-OPEN-004": ("S-OPEN-REISSUE / S-OPEN-GRANT", "Need parent same-identity reissue acceptance and mask; Grant belongs to integration."),
    "CK-OPEN-005": ("S-OPEN-ERROR", "Need independent reliability and consumer evidence for classification and recovery."),
    "CK-OPEN-006": ("S-OPEN-DFT / S-OPEN-DFT-MACRO", "Need DFT rules and macro observations; physical signoff belongs to integration."),
}


@dataclass(frozen=True)
class WriteIntent:
    """Observed write valid and payload at the edge, with no acceptance implied."""

    epoch: int
    cycle: int
    channel: str
    set_index: int
    way_mask: int
    data: int | Mapping

    @property
    def single_way(self):
        if self.way_mask in (1, 2, 4, 8, 16, 32, 64, 128):
            return self.way_mask.bit_length() - 1
        return None


@dataclass(frozen=True)
class MetaArrayWrite:
    """Actual enabled write at a metadata macro, in bank-local coordinates."""

    bank: int
    row: int
    way_mask: int


@dataclass(frozen=True)
class EdgeSnapshot:
    """All channels on one rising edge, including cycles with no response.

    The ordinary response mapping is present only while its actual valid is high.
    Its logical keys include set, replacer_info (four fields), hit, way, tag,
    way_oh, meta (ten fields including tag_err/data_err), and error.
    Both booleans and payloads come from the monitor. read_payload is the observed
    (set, tag, replacer_info) even when read_valid is low. Monitor qualification
    uses the real ordinary/non-CMO request and approved functional mode.
    """

    epoch: int
    cycle: int
    reset: bool
    read_valid: bool
    read_ready: bool
    read_payload: tuple
    ordinary_request: bool
    ordinary: Mapping | None
    replacement_valid: bool
    writes: tuple[WriteIntent, ...]
    meta_writes: tuple[MetaArrayWrite, ...] | None = None

    @property
    def accepted(self):
        return self.read_valid and self.read_ready and not self.reset


IDENTITY_FIELDS = frozenset({"set", "replacer_info"})
HIT_FIELDS = IDENTITY_FIELDS | {"hit", "way", "tag", "way_oh", "meta"}
MISS_FIELDS = IDENTITY_FIELDS | {"hit"}


@dataclass(frozen=True)
class ReadComparison:
    """Successful checker receipt for (epoch, E0 cycle), from input history.

    Use only after comparing the named fields to the independent accepted-input
    and write-history oracle. A meta entry means all ten metadata fields were
    compared. lookup_history is the independent model's classification from the
    initialized set, or None when no lookup result was compared. error_peers
    identifies successful paired ordinary error comparisons by peer E0 UID.
    """

    epoch: int
    accepted_cycle: int
    fields: frozenset[str]
    lookup_history: str | None
    error_peers: frozenset[tuple[int, int]] = frozenset()


@dataclass(frozen=True)
class ReadWindow:
    """Immutable window submitted by the monitor/checker after bounded drain.

    A read accepted at E0 owns a response at E1 within its reset epoch. There
    is at most one read accepted per edge, so (epoch, edge) is a unique key.
    Include every cycle, both valid states, and the two quiet edges through
    E3 after the last accepted read. The checker handles failed comparisons,
    missing or unexpected outputs, and unsettled identities before publishing.
    """

    edges: tuple[EdgeSnapshot, ...]
    comparisons: tuple[ReadComparison, ...]

    def reads(self):
        """Return (E0, E1 ordinary payload, checker receipt) by accepted cycle."""
        if not self.edges:
            raise ValueError("coverage requires a monitored window")
        first = self.edges[0]
        if any(edge.epoch != first.epoch or edge.cycle != first.cycle + offset
               for offset, edge in enumerate(self.edges)):
            raise ValueError("coverage window must be continuous and in one epoch")
        by_cycle = {edge.cycle: edge for edge in self.edges}
        accepted = {edge.cycle: edge for edge in self.edges if edge.accepted}
        observed = {edge.cycle: edge.ordinary for edge in self.edges if edge.ordinary is not None}
        receipts = {item.accepted_cycle: item for item in self.comparisons}
        if (len(receipts) != len(self.comparisons) or receipts.keys() != accepted.keys()
                or observed.keys() != {cycle + 1 for cycle in accepted}
                or any(edge.replacement_valid for edge in self.edges)
                or (accepted and self.edges[-1].cycle < max(accepted) + 3)):
            raise ValueError("coverage window lacks complete ordinary response conservation")
        reads = {}
        for cycle, edge in accepted.items():
            observation = observed[cycle + 1]
            receipt = receipts[cycle]
            read_set, _, replacer_info = edge.read_payload
            if (not edge.ordinary_request or by_cycle[cycle + 1].reset
                    or receipt.epoch != first.epoch
                    or not IDENTITY_FIELDS <= receipt.fields <= observation.keys()
                    or observation["set"] != read_set
                    or observation["replacer_info"] != replacer_info):
                raise ValueError(f"coverage receipt does not match observed ordinary read at E0={cycle}")
            reads[cycle] = (edge, observation, receipt)
        return reads


@dataclass(frozen=True)
class WriteReadback:
    """Checker evidence for a legal single-way write intent and its effects.

    Monitor must supply the actual E0 write edge. Checked reads identify a new
    target and retained sentinels. Tag-only also requires the old-tag miss.
    The checker compares against distinct old/new or target/sentinel values;
    for meta-only it must establish a change to the selected metadata and an
    unchanged tag. Retained metadata is checked for a tag-only update.
    """

    edge: EdgeSnapshot
    intent: WriteIntent
    readback: ReadWindow
    target_cycle: int
    sentinel_cycles: tuple[int, ...]
    old_tag_cycle: int | None


@dataclass(frozen=True)
class ReleaseDataHistory:
    """A selected and neighbor history surrounding one projected C write."""

    write: WriteReadback
    before_cycle: int
    before_neighbor_cycle: int
    release_cycle: int

    @property
    def read_cycles(self):
        return (
            self.before_cycle, self.before_neighbor_cycle, self.release_cycle,
            self.write.target_cycle, *self.write.sentinel_cycles,
        )


class DirectoryCoverage:
    """One runtime per group and one sample per observed event and bin.

    Call from the monitor's checker consumer after field comparisons and drain.
    Use capture=False for auxiliary selftests, and inspect groups via report().
    """

    def __init__(self, *, capture: bool = True):
        self.groups = {
            name: group.instantiate(f"directory.{name}", capture=capture)
            for name, group in FORMAL_GROUPS.items()
        }
        self._seen = set()

    def _record(self, group, point, value, identity):
        key = (group, point, value, identity)
        if key not in self._seen:
            self.groups[group].sample({point: value})
            self._seen.add(key)

    def sample_reads(self, window: ReadWindow):
        """CK-HOLD-REQ, CK-RESPONSE and CK-HIT from settled ordinary reads.

        A comparable valid-low input uses the same payload as a later isolated
        request, with no ordinary or replacement valid at its own E1. Adjacent
        and bubble bins require two actual accepts and checked E1 identities.
        Lookup misses use only hit and identity. The miss class is selected
        from the independently initialized and discriminating tag/state history.
        """
        reads = window.reads()
        cycles = tuple(reads)
        if len(cycles) == 1:
            edge, _, _ = reads[cycles[0]]
            key = (edge.epoch, edge.cycle)
            self._record("accept", "ingress", "isolated", key)
            self._record("response", "framing", "isolated", key)
            for quiet, next_edge in zip(window.edges, window.edges[1:]):
                if (quiet.cycle < edge.cycle and not quiet.reset and not quiet.read_valid
                        and quiet.ordinary_request and quiet.read_payload == edge.read_payload
                        and not next_edge.reset and next_edge.ordinary is None):
                    self._record("accept", "ingress", "valid_low", (edge.epoch, quiet.cycle))
        for earlier, later in zip(cycles, cycles[1:]):
            lhs, _, _ = reads[earlier]
            rhs, _, _ = reads[later]
            if later - earlier in (1, 2) and lhs.read_payload != rhs.read_payload:
                framing = "adjacent" if later - earlier == 1 else "bubble"
                self._record("response", "framing", framing, (rhs.epoch, earlier, later))
        for edge, actual, receipt in reads.values():
            if receipt.lookup_history == "unique_hit" and HIT_FIELDS <= receipt.fields and actual["hit"]:
                if actual["way"] in (0, 7):
                    self._record("lookup", "outcome", f'hit_way{actual["way"]}', (edge.epoch, edge.cycle))
            if receipt.lookup_history in ("invalid_same_tag", "different_tag"):
                if MISS_FIELDS <= receipt.fields and not actual["hit"]:
                    self._record("lookup", "outcome", receipt.lookup_history, (edge.epoch, edge.cycle))

    def sample_reset(self, window: ReadWindow, *, no_reset: ReadWindow):
        """CK-RESET: observed idle reset and first new UID against no-reset control.

        The monitored reset epoch starts at the quiet assertion edge and includes
        the full post-release quiet window, the first accepted read and its E3.
        The checker confirms that there were no pending identities at assertion.
        After the quiet window it may establish fresh write history before reading.
        """
        reads = window.reads()
        controls = no_reset.reads()
        if len(reads) != 1 or len(controls) != 1 or not window.edges[0].reset:
            return
        edge, actual, receipt = next(iter(reads.values()))
        control, control_actual, control_receipt = next(iter(controls.values()))
        release = next(item for item in window.edges if not item.reset)
        prior = tuple(item for item in window.edges if item.cycle < edge.cycle)
        quiet_until = release.cycle + 513
        if (edge.cycle >= quiet_until and all(not item.read_valid for item in prior)
                and all(not item.writes for item in prior if item.cycle < quiet_until)
                and all(not item.reset for item in prior if item.cycle >= release.cycle)
                and all(not item.reset for item in no_reset.edges)
                and edge.read_payload == control.read_payload
                and HIT_FIELDS <= receipt.fields and HIT_FIELDS <= control_receipt.fields
                and actual["hit"] and control_actual["hit"]):
            self._record("reset", "epoch", "quiet_first_read", (edge.epoch, edge.cycle))

    @staticmethod
    def _hit(reads, cycle):
        edge, actual, receipt = reads[cycle]
        if receipt.lookup_history != "unique_hit" or not HIT_FIELDS <= receipt.fields or not actual["hit"]:
            raise ValueError(f"coverage needs a compared unique hit at E0={cycle}")
        return edge, actual

    def sample_array(self, window: ReadWindow, *, target_cycle: int, bank_cycle: int, row_cycle: int):
        """CK-BANK: hit readbacks for an endpoint and distinct bank/row sentinels."""
        reads = window.reads()
        edge, target = self._hit(reads, target_cycle)
        _, other_bank = self._hit(reads, bank_cycle)
        _, neighbor = self._hit(reads, row_cycle)
        address = target["set"]
        row, bank = divmod(address, 2)
        if (row not in (0, 511) or other_bank["set"] != (address ^ 1)
                or neighbor["set"] != address + (2 if row == 0 else -2)
                or any(target["tag"] == item["tag"] or target["meta"] == item["meta"]
                       for item in (other_bank, neighbor))):
            return
        row_name = "first" if row == 0 else "last"
        self._record("array", "bank_by_row", f"bank{bank}_{row_name}", (edge.epoch, edge.cycle))

    def _write_readbacks(self, write: WriteReadback):
        intent = write.intent
        if ((intent.epoch, intent.cycle) != (write.edge.epoch, write.edge.cycle)
                or intent not in write.edge.writes or write.edge.reset
                or intent.channel not in ("tag", "meta") or intent.single_way is None):
            raise ValueError("write coverage requires an observed single-way write intent")
        reads = write.readback.reads()
        edge, actual = self._hit(reads, write.target_cycle)
        if (edge.epoch != intent.epoch or edge.cycle <= intent.cycle
                or (actual["set"], actual["way"]) != (intent.set_index, intent.single_way)):
            raise ValueError("write readback does not match its observed target")
        field = "tag" if intent.channel == "tag" else "meta"
        if actual[field] != intent.data:
            raise ValueError(f"compared readback does not match observed {field} write payload")
        return reads, actual

    @staticmethod
    def _meta_access_checked(write):
        intent = write.intent
        row, bank = divmod(intent.set_index, 2)
        expected = (MetaArrayWrite(bank, row, intent.way_mask),)
        return all(
            frame.meta_writes == (expected if frame.cycle == intent.cycle else ())
            for frame in write.readback.edges
        )

    def _release_overlap_checked(self, write, reads, original, target, concurrent, release_cycle):
        intent = write.intent
        owned = asdict(Metadata(state=2, clients=1, accessed=1))
        cold = asdict(Metadata(state=3, accessed=1))
        if release_cycle != intent.cycle - 2 or release_cycle not in reads or len(reads) != 10:
            return False
        release_edge, release = self._hit(reads, release_cycle)
        target_edge, _ = self._hit(reads, write.target_cycle)
        readback_offset = 13 if intent.set_index == 12 else 12
        return (
            write.target_cycle == intent.cycle + readback_offset and intent.channel == "meta" and intent.single_way == 0 and intent.set_index in (12, 13)
            and release_edge.read_payload == (intent.set_index, 8256, RELEASE)
            and (release["way"], release["meta"]) == (0, owned)
            and target_edge.read_payload == (intent.set_index, 8256, ACQUIRE_BLOCK)
            and write.edge.read_payload == (intent.set_index ^ 1, 8256, ACQUIRE_BLOCK)
            and original["meta"] == owned and target["meta"] == concurrent["meta"] == cold
            and self._meta_access_checked(write)
        )

    def cross_bank_checked(self, write: WriteReadback, *, baseline_cycles: tuple[int, ...],
                           release_cycle: int | None = None):
        """Require checked prestate, concurrent read and post-write isolation.

        The readback window includes the baselines, one write, all later reads
        and the final E3, with no intervening writes or reset. The other bank
        sentinel uses the same local row and way as the write target, so a
        misrouted write with an otherwise correct mask changes a checked entry.
        In the qualified Release history the other bank stores identical data,
        so require direct checks of the native bank/row/mask in that window.
        """
        reads, target = self._write_readbacks(write)
        intent = write.intent
        edge, concurrent = self._hit(reads, intent.cycle)
        if (edge != write.edge or concurrent["set"] != (intent.set_index ^ 1)
                or concurrent["way"] != intent.single_way
                or any(item.reset for item in write.readback.edges)
                or tuple(item for frame in write.readback.edges for item in frame.writes) != (intent,)):
            return False

        baselines = {}
        for cycle in baseline_cycles:
            before_edge, actual = self._hit(reads, cycle)
            if before_edge.cycle + 3 >= intent.cycle:
                return False
            baselines[actual["set"], actual["way"]] = actual
        original = baselines.get((target["set"], target["way"]))
        if original is None or original[intent.channel] == target[intent.channel]:
            return False
        retained_field = "meta" if intent.channel == "tag" else "tag"
        if original[retained_field] != target[retained_field]:
            return False

        exact_release = release_cycle is not None
        if exact_release and not self._release_overlap_checked(
            write, reads, original, target, concurrent, release_cycle,
        ):
            return False

        controls = set()
        for cycle in write.sentinel_cycles:
            after_edge, actual = self._hit(reads, cycle)
            previous = baselines.get((actual["set"], actual["way"]))
            if (after_edge.cycle <= intent.cycle or previous is None
                    or any(previous[field] != actual[field] for field in HIT_FIELDS)):
                return False
            bank_readback = (
                after_edge.cycle > write.target_cycle + 1
                and actual["set"] == concurrent["set"] and actual["way"] == concurrent["way"]
                and all(actual[field] == concurrent[field] for field in HIT_FIELDS)
            )
            if not (exact_release and bank_readback):
                if target["tag"] == actual["tag"] or target["meta"] == actual["meta"]:
                    return False
            if actual["set"] == intent.set_index and actual["way"] != intent.single_way:
                controls.add("way")
            if bank_readback:
                controls.add("bank")
            if (actual["set"] & 1) == (intent.set_index & 1) and abs(actual["set"] - intent.set_index) == 2:
                controls.add("row")
        return controls == {"way", "bank", "row"}

    def sample_cross_bank(self, write: WriteReadback, *, baseline_cycles: tuple[int, ...],
                          release_cycle: int):
        """CK-HOLD-REQ/CK-BANK: sample only the qualified Release overlap."""
        if release_cycle is not None and self.cross_bank_checked(
            write, baseline_cycles=baseline_cycles, release_cycle=release_cycle,
        ):
            read_bank = write.edge.read_payload[0] & 1
            write_bank = write.intent.set_index & 1
            self._record("accept", "ingress", f"read{read_bank}_write{write_bank}",
                         (write.intent.epoch, write.intent.cycle))

    def sample_write(self, write: WriteReadback, before: ReadWindow, *, before_cycle: int):
        """CK-MASK: separated legal tag/meta writes with independent readbacks.

        The pre-write hit identifies the old selected entry. The checker supplies
        its post-write hit and retained same-set other way, same-bank adjacent set,
        and other-bank same-row readbacks. A tag update also needs a miss for
        the original tag. The write edge carries exactly one intent.
        """
        reads, target = self._write_readbacks(write)
        intent = write.intent
        old_edge, original = self._hit(before.reads(), before_cycle)
        if (len(write.edge.writes) != 1 or old_edge.epoch != intent.epoch
                or old_edge.cycle + 1 >= intent.cycle
                or (original["set"], original["way"]) != (target["set"], target["way"])):
            return
        if intent.channel == "tag":
            if original["tag"] == target["tag"] or original["meta"] != target["meta"]:
                return
        elif original["tag"] != target["tag"] or original["meta"] == target["meta"]:
            return
        controls = set()
        for cycle in write.sentinel_cycles:
            edge, actual = self._hit(reads, cycle)
            if edge.cycle <= intent.cycle or edge.epoch != intent.epoch:
                raise ValueError("write isolation requires post-write comparisons")
            if target["tag"] == actual["tag"] or target["meta"] == actual["meta"]:
                continue
            if actual["set"] == intent.set_index and actual["way"] != intent.single_way:
                controls.add("way")
            if actual["set"] == (intent.set_index ^ 1):
                controls.add("bank")
            if (actual["set"] & 1) == (intent.set_index & 1) and abs(actual["set"] - intent.set_index) == 2:
                controls.add("row")
        if controls != {"way", "bank", "row"}:
            return
        if intent.channel == "tag":
            if intent.single_way not in (3, 4) or write.old_tag_cycle is None:
                return
            edge, actual, receipt = reads[write.old_tag_cycle]
            if (edge.cycle <= intent.cycle or edge.epoch != intent.epoch or actual["set"] != intent.set_index
                    or edge.read_payload[1] != original["tag"]
                    or not MISS_FIELDS <= receipt.fields or actual["hit"]):
                return
            outcome = f"tag_way{intent.single_way}"
        else:
            outcome = "meta"
        self._record("update", "channel_way", outcome, (intent.epoch, intent.cycle, intent.channel))

    def metadata_marks_checked(self, write: WriteReadback, *, before_cycle: int,
                               before_neighbor_cycle: int, neighbor_cycle: int):
        """Require same-epoch selected and neighbor comparisons around a mark write.

        The error comparison's peer UIDs must identify this exact pair of E1
        responses. Only the relative invariant is checked; absolute error and
        mark producer legality still require independent contracts.
        """
        reads, selected = self._write_readbacks(write)
        intent = write.intent
        if (intent.channel != "meta" or write.edge not in write.readback.edges
                or any(edge.reset for edge in write.readback.edges)
                or tuple(item for edge in write.readback.edges for item in edge.writes) != (intent,)):
            return False
        old_edge, original = self._hit(reads, before_cycle)
        old_neighbor_edge, old_neighbor = self._hit(reads, before_neighbor_cycle)
        _, neighbor = self._hit(reads, neighbor_cycle)
        before_receipt = reads[before_cycle][2]
        after_receipt = reads[write.target_cycle][2]
        if (max(old_edge.cycle, old_neighbor_edge.cycle) + 3 >= intent.cycle
                or neighbor_cycle <= intent.cycle or neighbor_cycle not in write.sentinel_cycles
                or (original["set"], original["way"], original["tag"])
                != (selected["set"], selected["way"], selected["tag"])
                or neighbor["set"] != selected["set"] or neighbor["way"] == selected["way"]
                or any(old_neighbor[field] != neighbor[field] for field in HIT_FIELDS)
                or "error" not in before_receipt.fields or "error" not in after_receipt.fields
                or (intent.epoch, write.target_cycle) not in before_receipt.error_peers
                or (intent.epoch, before_cycle) not in after_receipt.error_peers
                or original["error"] != selected["error"]):
            return False
        mark_fields = {"tag_err", "data_err"}
        changed = {field for field in original["meta"] if original["meta"][field] != selected["meta"][field]}
        selected_marks = tuple(selected["meta"][field] for field in ("tag_err", "data_err"))
        neighbor_marks = tuple(neighbor["meta"][field] for field in ("tag_err", "data_err"))
        return bool(changed and changed <= mark_fields and any(selected_marks) and selected_marks != neighbor_marks)

    def sample_metadata_marks(self, write: WriteReadback, *, before_cycle: int,
                              before_neighbor_cycle: int, neighbor_cycle: int):
        """CK-METERR: independently authorized mark change and retained neighbor."""
        if self.metadata_marks_checked(write, before_cycle=before_cycle,
                                       before_neighbor_cycle=before_neighbor_cycle,
                                       neighbor_cycle=neighbor_cycle):
            self._record("error_meta", "marks", "selected_and_neighbor",
                         (write.intent.epoch, write.intent.cycle))

    def _release_data_reads(self, history: ReleaseDataHistory, bit: int):
        write = history.write
        intent = write.intent
        reads, _ = self._write_readbacks(write)
        cycles = history.read_cycles
        if (len(cycles) != 5 or tuple(reads) != cycles or history.release_cycle != intent.cycle - 2
                or history.before_neighbor_cycle + 3 >= history.release_cycle
                or write.target_cycle != intent.cycle + 4 or cycles[-1] != intent.cycle + 21
                or write.edge not in write.readback.edges or intent.channel != "meta"
                or (intent.set_index, intent.single_way) != (12, 1)
                or any(edge.reset or edge.read_valid != edge.accepted for edge in write.readback.edges)
                or tuple(item for edge in write.readback.edges for item in edge.writes) != (intent,)
                or not self._meta_access_checked(write)):
            raise ValueError("ReleaseData needs one native write and complete target/neighbor history")

        owned = Metadata(state=2, clients=1, accessed=1)
        cold = Metadata(state=3, accessed=1)
        released = Metadata(dirty=1, state=3, accessed=1, data_err=bit)
        expected = (
            ((12, 8256, ACQUIRE_BLOCK), 1, owned),
            ((12, 8257, ACQUIRE_BLOCK), 0, cold),
            ((12, 8256, RELEASE_DATA), 1, owned),
            ((12, 8256, ACQUIRE_BLOCK), 1, released),
            ((12, 8257, ACQUIRE_BLOCK), 0, cold),
        )
        for cycle, (identity, way, meta) in zip(cycles, expected, strict=True):
            edge, actual = self._hit(reads, cycle)
            if edge.read_payload != identity or (actual["tag"], actual["way"], actual["meta"]) != (
                identity[1], way, asdict(meta),
            ):
                raise ValueError(f"ReleaseData identity or payload differs at E0={cycle}")
        return tuple(reads[cycle] for cycle in cycles)

    def release_data_peers(self, clean: ReleaseDataHistory, marked: ReleaseDataHistory):
        """Link two independent epochs with the same checked ReleaseData schedule."""
        clean_reads = self._release_data_reads(clean, 0)
        marked_reads = self._release_data_reads(marked, 1)
        first, second = clean.write.intent, marked.write.intent
        if (second.epoch != first.epoch + 1
                or clean.write.readback.edges[-1].cycle >= marked.write.readback.edges[0].cycle
                or tuple(cycle - first.cycle for cycle in clean.read_cycles)
                != tuple(cycle - second.cycle for cycle in marked.read_cycles)):
            raise ValueError("ReleaseData controls require matching schedules in consecutive reset epochs")
        return tuple(zip(clean_reads, marked_reads, strict=True))

    def release_data_pair_checked(self, clean: ReleaseDataHistory, marked: ReleaseDataHistory):
        """Require successful bilateral error receipts for every exact E1 peer."""
        try:
            peers = self.release_data_peers(clean, marked)
        except (KeyError, ValueError):
            return False
        return all(
            "error" in lhs_receipt.fields and "error" in rhs_receipt.fields
            and (rhs.epoch, rhs.cycle) in lhs_receipt.error_peers
            and (lhs.epoch, lhs.cycle) in rhs_receipt.error_peers
            and lhs_actual["error"] == rhs_actual["error"]
            for (lhs, lhs_actual, lhs_receipt), (rhs, rhs_actual, rhs_receipt) in peers
        )

    def sample_release_data_pair(self, clean: ReleaseDataHistory, marked: ReleaseDataHistory):
        """CK-METERR: only the exact qualified clean/marked ReleaseData pair."""
        if self.release_data_pair_checked(clean, marked):
            intent = marked.write.intent
            self._record("error_meta", "marks", "selected_and_neighbor", (intent.epoch, intent.cycle))
