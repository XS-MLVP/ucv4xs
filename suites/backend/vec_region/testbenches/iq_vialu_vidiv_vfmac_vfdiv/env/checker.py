"""Independent checker for IssueQueueVialuVidivVfmacVfdiv.

The checker compares real output snapshots against an *independent* expected
built from the driven input history and the published contract formulas.  It
never reads DUT-internal state and never derives expected from the actual
output.  Every mismatch raises :class:`CheckerError` with the exact field,
expected and actual value so a self-check can prove the comparison fires.
"""

from dataclasses import dataclass

__all__ = [
    "CheckerError",
    "IssueEvent",
    "IssueQueueChecker",
    "Observation",
    "as_int",
    "expected_busy_group",
    "issue_identity_from_entry",
]


class CheckerError(AssertionError):
    """Raised when a real observation disagrees with the independent expected."""


def as_int(value):
    """Convert a sampled ``LogicValue``/``XData`` value to a Python int."""
    is_known = getattr(value, "is_known", None)
    if is_known is False:
        raise CheckerError(f"sampled value contains X/Z: {value!r}")
    if hasattr(value, "value"):
        value = value.value
    return int(value)


@dataclass(frozen=True)
class Observation:
    """Immutable snapshot of one clock edge taken by the monitor."""

    cycle: int
    values: object

    def int(self, key):
        try:
            value = self.values[key]
        except KeyError as error:
            raise CheckerError(f"snapshot is missing {key!r}") from error
        return as_int(value)

    def issue(self, name):
        return self.int("issue__" + name)

    @property
    def issue_valid(self):
        return self.issue("valid")

    @property
    def valid_num(self):
        return self.int("capacity__validNum")

    @property
    def can_accept(self):
        return self.int("capacity__canAccept")

    def issue_event(self):
        """Return the combinational issue/completion event for this snapshot."""
        valid = self.issue_valid
        payload = {}
        if valid:
            for name in ISSUE_EVENT_FIELDS:
                payload[name] = self.issue(name)
        return IssueEvent(cycle=self.cycle, valid=valid, payload=payload)


#: Fields read for an issue event.  The subset is the uop identity plus the
#: fields whose value can be derived independently from the enqueue request.
ISSUE_EVENT_FIELDS = (
    "fuType",
    "opcode",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "uopIdx",
    "psrc_0",
    "psrc_1",
    "psrc_2",
    "psrcV0_valid",
    "psrcV0_bits",
    "psrcVl_valid",
    "psrcVl_bits",
    "pdest",
    "pdestV0",
    "latency",
    "imm",
    "immType",
    "gpRen_0",
    "gpRen_1",
    "gpRen_2",
    "fpRen_0",
    "fpRen_1",
    "fpRen_2",
    "vpRen_0",
    "vpRen_1",
    "vpRen_2",
)


@dataclass(frozen=True)
class IssueEvent:
    """A combinational ``out_deq_0`` issue/completion event (not a request)."""

    cycle: int
    valid: int
    payload: dict

    def field(self, name):
        return self.payload.get(name)

    def matches(self, expected):
        if self.valid != 1:
            return False
        return all(self.payload.get(name) == int(value) for name, value in expected.items())


def issue_identity_from_entry(entry):
    """Derive the expected issue payload from an *enqueue request* only.

    The confirmed part is the uop identity (ROB index, uop index, sources,
    destination, latency).  The ``inferred`` part (``imm[4:0]`` crop,
    ``srcType[2:0]`` -> gp/fp/vp ren, ``selImm`` -> ``immType``, ``v0Ren``/
    ``vlRen`` -> psrcV0/Vl valid) is the R-ENQ-PAYLOAD mapping (OP-01/02/04/06);
    it is kept separate here and never read back from the DUT.
    """
    expected = {
        "fuType": entry["fuType"],
        "opcode": entry["opcode"],
        "robIdx_flag": entry["robIdx_flag"],
        "robIdx_value": entry["robIdx_value"],
        "robIdx_isFormer": entry["robIdx_isFormer"],
        "uopIdx": entry["uopIdx"],
        "psrc_0": entry["psrc_0"],
        "psrc_1": entry["psrc_1"],
        "psrc_2": entry["psrc_2"],
        "psrcV0_valid": entry["v0Ren"] & 1,
        "psrcV0_bits": entry["psrcV0"],
        "psrcVl_valid": entry["vlRen"] & 1,
        "psrcVl_bits": entry["psrcVl"],
        "pdest": entry["pdest"],
        "pdestV0": entry["pdestV0"],
        "latency": entry["latency"],
        "imm": entry["imm"] & 0x1F,
        "immType": entry["selImm"] & 0xF,
    }
    for index in range(3):
        src_type = entry[f"srcType_{index}"]
        expected[f"gpRen_{index}"] = (src_type >> 0) & 1
        expected[f"fpRen_{index}"] = (src_type >> 1) & 1
        expected[f"vpRen_{index}"] = (src_type >> 2) & 1
    return expected


def expected_busy_group(write_enable, fu_type, latency):
    """Contract formula for one busy group: ``(valid, bits, non_fixed)``."""
    if not write_enable:
        return (0, 0, 0)
    if (fu_type >> 23) & 1 or (fu_type >> 25) & 1:
        return (0, 0, 1)
    return (1, (latency + 3) & 0xF, 0)


class IssueQueueChecker:
    """Independent expected values and comparisons for the port-level contract."""

    def __init__(self):
        self.offers = []
        self.issue_history = []
        self.checks = 0

    # -- independent bookkeeping -------------------------------------------------
    def record_offer(self, uid, fields):
        """Record an offered entry from its *input* fields (independent history)."""
        record = dict(fields)
        record["uid"] = uid
        self.offers.append(record)
        return record

    # -- snapshot comparisons ----------------------------------------------------
    def expect_issue_identity(self, observation, expected):
        """Compare a subset of ``out_deq_0`` payload fields to expected input."""
        self.checks += 1
        if expected:
            if observation.issue_valid != 1:
                raise CheckerError(
                    f"cycle {observation.cycle}: expected issue valid=1 for {expected}, "
                    "got 0"
                )
            self.issue_history.append((observation.cycle, dict(expected)))
        for name, want in expected.items():
            got = observation.issue(name)
            if got != int(want):
                raise CheckerError(
                    f"cycle {observation.cycle}: issue.{name} expected {int(want)} "
                    f"got {got}"
                )
        return True

    def expect_issue_from_entry(self, observation, entry):
        """Compare the issue payload to an independent expectation from the request."""
        return self.expect_issue_identity(
            observation, issue_identity_from_entry(entry)
        )

    def issue_matches_entry(self, observation, entry):
        """Return whether the snapshot issues exactly this entry (no raise)."""
        if observation.issue_valid != 1:
            return False
        return observation.issue_event().matches(issue_identity_from_entry(entry))

    def expect_no_issue(self, observation):
        self.checks += 1
        if observation.issue_valid != 0:
            raise CheckerError(
                f"cycle {observation.cycle}: expected issue valid=0, "
                f"got {observation.issue_valid}"
            )
        return True

    def expect_capacity(self, observation, stash_valid, fast_valid):
        """Compare ``out_validNum`` and ``out_canAccept`` to the contract formula."""
        self.checks += 1
        want_valid_num = stash_valid + fast_valid
        got_valid_num = observation.valid_num
        if got_valid_num != want_valid_num:
            raise CheckerError(
                f"cycle {observation.cycle}: out_validNum expected {want_valid_num} "
                f"(stash={stash_valid}, fast={fast_valid}), got {got_valid_num}"
            )
        free = 14 - fast_valid
        want_can_accept = 1 if free >= 2 else 0
        got_can_accept = observation.can_accept
        if got_can_accept != want_can_accept:
            raise CheckerError(
                f"cycle {observation.cycle}: out_canAccept expected {want_can_accept} "
                f"(free={free}), got {got_can_accept}"
            )
        return True

    def expect_capacity_signals(self, observation, expected_valid_num):
        self.checks += 1
        got = observation.valid_num
        if got != expected_valid_num:
            raise CheckerError(
                f"cycle {observation.cycle}: out_validNum expected {expected_valid_num}, "
                f"got {got}"
            )
        return True

    def expect_busy(self, observation, write_enable, fu_type, latency):
        """Compare both busy groups, keyed by the issue-valid same cycle."""
        self.checks += 1
        if observation.issue_valid == 0:
            want_vp = want_v0 = (0, 0, 0)
        else:
            is_vp = bool(write_enable & 1)
            want_vp = expected_busy_group(is_vp, fu_type, latency)
            is_v0 = bool(write_enable & 2)
            want_v0 = expected_busy_group(is_v0, fu_type, latency)
        for group, want in (("vp", want_vp), ("v0", want_v0)):
            got = (
                observation.int(f"busy_out__{group}_valid"),
                observation.int(f"busy_out__{group}_bits"),
                observation.int(f"busy_out__{group}_nonfixed"),
            )
            if got != want:
                raise CheckerError(
                    f"cycle {observation.cycle}: busy {group} expected {want}, got {got}"
                )
        return True

    def expect_reset_empty(self, observation):
        self.checks += 1
        problems = []
        if observation.issue_valid != 0:
            problems.append(f"issue_valid={observation.issue_valid}")
        if observation.valid_num != 0:
            problems.append(f"validNum={observation.valid_num}")
        if observation.can_accept != 1:
            problems.append(f"canAccept={observation.can_accept}")
        for group in ("vp", "v0"):
            if observation.int(f"busy_out__{group}_valid") != 0:
                problems.append(f"{group}_valid")
            if observation.int(f"busy_out__{group}_bits") != 0:
                problems.append(f"{group}_bits")
        if problems:
            raise CheckerError(
                f"cycle {observation.cycle}: reset state not empty: {problems}"
            )
        return True

    def expect_issue_empty_payload(self, observation):
        """When issue valid is low the payload must be zero (no stale residue)."""
        if observation.issue_valid != 0:
            return True
        self.checks += 1
        for name in (
            "fuType",
            "opcode",
            "robIdx_value",
            "psrc_0",
            "pdest",
            "imm",
            "immType",
            "latency",
        ):
            got = observation.issue(name)
            if got != 0:
                raise CheckerError(
                    f"cycle {observation.cycle}: idle {name} expected 0 got {got}"
                )
        return True
