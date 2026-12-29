"""Compare the bounded ordinary response with each accepted input's obligation.

The input-side UID is (reset epoch, accepted E0 cycle). S-RESP-FRAMING
sets the leaf comparison at E1 and the agent observes through E3. The
model supplies the compared fields from the pre-E0 write history. A hit
compares the full payload including all ten named metadata fields. A miss
compares hit and the two request echoes (set and replacer_info); the miss
selection and its payload remain under OPEN-002/003.
"""

from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from types import MappingProxyType

from toffee import Scoreboard

from suites.cache.l2.testbenches.directory.coverage import HIT_FIELDS, MISS_FIELDS, ReadComparison, ReadWindow
from suites.cache.l2.testbenches.directory.transactions import Metadata


_METADATA_FIELDS = frozenset(field.name for field in fields(Metadata))
_LOOKUP_FIELDS = {
    "unique_hit": HIT_FIELDS,
    "invalid_same_tag": MISS_FIELDS,
    "different_tag": MISS_FIELDS,
}


@dataclass(frozen=True)
class Obligation:
    epoch: int
    accepted_cycle: int
    expected: Mapping
    history: str
    candidates: frozenset[int] | None = None
    victims: Mapping | None = None
    refill_id: int = 0


class DirectoryChecker:
    def __init__(self):
        self.scoreboard = Scoreboard("directory.ordinary")
        self.offered = {}
        self.accepted = {}
        self.outstanding = {}
        self.completed = {}
        self.refill_tail = None

    def expect(self, edge, expected, history, *, candidates=None, victims=None, refill_id=0):
        """Freeze the model's fields under the observed E0 acceptance UID."""
        uid = edge.epoch, edge.cycle
        if not edge.accepted or not (edge.ordinary_request or candidates):
            raise AssertionError(f"response obligation lacks validated E0 acceptance at {uid}")
        if uid in self.accepted:
            raise AssertionError(f"duplicate ordinary response obligation for {uid}")

        required = _LOOKUP_FIELDS.get(history)
        if required is None or expected.keys() != required:
            raise ValueError(f"invalid comparison scope for {uid}: {history!r}, fields={tuple(expected)}")
        hit = history == "unique_hit"
        if expected["hit"] is not hit:
            raise ValueError(f"hit expectation conflicts with lookup history for {uid}: {history!r}")

        frozen = dict(expected)
        if hit:
            if expected["meta"].keys() != _METADATA_FIELDS:
                raise ValueError(f"incomplete or unknown expected metadata fields for {uid}")
            frozen["meta"] = MappingProxyType(dict(expected["meta"]))
        obligation = Obligation(*uid, MappingProxyType(frozen), history, candidates,
                                None if victims is None else MappingProxyType(dict(victims)), refill_id)
        self.accepted[uid] = obligation
        self.outstanding[edge.epoch, edge.cycle + 1] = obligation

    def check(self, sample):
        edge = sample.edge
        key = edge.epoch, edge.cycle
        obligation = self.outstanding.get(key)
        self._check_replacement(sample, obligation)
        actual = edge.ordinary
        if obligation is None:
            if actual is not None:
                raise AssertionError(f"unexpected ordinary response at {key}: {actual!r}")
            return
        uid = obligation.epoch, obligation.accepted_cycle
        if actual is None:
            raise AssertionError(f"missing ordinary response for {uid} at E1={edge.cycle}")
        for field, expected in obligation.expected.items():
            if field not in actual:
                raise AssertionError(f"missing compared field {field} for {uid}")
            observed = actual[field]
            if field == "meta":
                if not isinstance(observed, Mapping) or observed.keys() != _METADATA_FIELDS:
                    raise AssertionError(f"ordinary response meta fields mismatch for {uid}: {observed!r}")
                for name, value in expected.items():
                    self._compare(uid, f"meta.{name}", value, observed[name], actual)
            else:
                self._compare(uid, field, expected, observed, actual)
        self.outstanding.pop(key)
        self.completed[uid] = ReadComparison(
            *uid, frozenset(obligation.expected), obligation.history,
        )

    def _check_replacement(self, sample, obligation):
        edge = sample.edge
        key = edge.epoch, edge.cycle
        refill = obligation is not None and obligation.candidates is not None
        tail = self.refill_tail == key
        if sample.fast_forward:
            raise AssertionError(f"unexpected fast retry at {key}")
        if bool(sample.replacement is not None) != edge.replacement_valid:
            raise AssertionError(f"inconsistent replacement sample at {key}")
        if refill:
            uid = obligation.epoch, obligation.accepted_cycle
            actual = sample.replacement
            if actual is None:
                raise AssertionError(f"missing replacement response for {uid}")
            expected = {"id": obligation.refill_id, "set": obligation.expected["set"], "retry": 0}
            for field, value in expected.items():
                if actual[field] != value:
                    raise AssertionError(
                        f"replacement {field} mismatch for {uid}: expected {value}, observed {actual[field]}"
                    )
            way = actual["way"]
            if way not in obligation.candidates:
                raise AssertionError(f"replacement way {way} was not an eligible invalid candidate for {uid}")
            if actual["way_oh"] != 1 << way:
                raise AssertionError(f"replacement way mask mismatch for {uid}")
            if obligation.victims is None:
                if actual["meta"]["state"] != 0:
                    raise AssertionError(f"replacement candidate was not invalid for {uid}")
            else:
                expected_tag, expected_meta = obligation.victims[way]
                if actual["tag"] != expected_tag:
                    raise AssertionError(f"replacement victim tag mismatch for {uid}: "
                                         f"expected {expected_tag}, observed {actual['tag']}")
                if actual["meta"].keys() != _METADATA_FIELDS:
                    raise AssertionError(f"replacement victim metadata fields mismatch for {uid}")
                for field in _METADATA_FIELDS:
                    expected_value = getattr(expected_meta, field)
                    if actual["meta"][field] != expected_value:
                        raise AssertionError(f"replacement victim meta.{field} mismatch for {uid}: "
                                             f"expected {expected_value}, observed {actual['meta'][field]}")
            self.refill_tail = edge.epoch, edge.cycle + 1
        elif sample.replacement is not None:
            raise AssertionError(f"unexpected replacement valid at {key}: {sample.replacement!r}")
        if sample.replacement_hold != (refill or tail):
            raise AssertionError(f"replacement hold timing mismatch at {key}")
        if tail:
            self.refill_tail = None

    def check_psel(self, sample, expected):
        if sample.psel != expected:
            edge = sample.edge
            raise AssertionError(
                f"PSEL at {(edge.epoch, edge.cycle)}: expected {expected}, observed {sample.psel}"
            )

    def check_macro_accesses(self, sample, set_index, *, install_way=None):
        bank, row = set_index & 1, set_index >> 1
        install = install_way is not None
        way_mask = 1 << install_way if install else 0
        tag_part, tag_way = divmod(install_way, 4) if install else (0, 0)
        tag_mask = 1 << tag_way if install else 0
        expected = {
            ("tag", bank, tag_part, row, install, tag_mask),
            ("meta", bank, 0, row, install, way_mask),
            ("replacement", bank, 0, row, install, 0),
            ("origin", bank, 0, row, install, way_mask),
        }
        if not install:
            expected.add(("tag", bank, 1, row, False, 0))
        # The unselected tag half can read while the selected half writes.
        # Of the accesses on an install edge, the write set must be exact.
        observed = {(a.channel, a.bank, a.part, a.row, a.write, a.mask)
                    for a in sample.array_accesses if not install or a.write}
        if observed != expected:
            raise AssertionError(
                f"Directory macro access at E={sample.edge.cycle}: "
                f"expected {sorted(expected)}, observed {sorted(observed)}"
            )

    def compare_error_pair(self, before_uid, before, after_uid, after):
        """Check the same tag's E1 error across the agent's controlled write history."""
        if "error" not in before or "error" not in after:
            raise AssertionError(f"missing ordinary error for paired E1 samples {before_uid}, {after_uid}")
        self._compare(after_uid, f"error (baseline {before_uid})", before["error"], after["error"], after)
        for uid, peer in ((before_uid, after_uid), (after_uid, before_uid)):
            receipt = self.completed[uid]
            self.completed[uid] = replace(
                receipt, fields=receipt.fields | {"error"}, error_peers=receipt.error_peers | {peer},
            )

    def _compare(self, uid, field, expected, observed, payload):
        try:
            self.scoreboard.check(expected=expected, actual=observed)
        except AssertionError as error:
            raise AssertionError(
                f"ordinary response {field} mismatch for {uid}: "
                f"expected {expected!r}, observed {observed!r}; response={dict(payload)!r}"
            ) from error

    def require_drained(self):
        if self.refill_tail is not None:
            raise AssertionError(f"unsettled replacement hold tail: {self.refill_tail}")
        if self.outstanding:
            raise AssertionError(f"unsettled ordinary responses: {tuple(self.outstanding.values())}")

    def window(self, samples):
        edges = tuple(sample.edge for sample in samples)
        receipts = tuple(self.completed[edge.epoch, edge.cycle] for edge in edges if edge.accepted)
        window = ReadWindow(edges, receipts)
        window.reads()
        return window
