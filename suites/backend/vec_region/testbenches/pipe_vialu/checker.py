"""Independent expectations, comparison and transaction conservation.

Expected values come from the offered-request history (``Uop`` /
``FlushBoundary``) and from the confirmed contract, never from reading a DUT
output.  Comparison goes through a Toffee ``Scoreboard`` in direct mode so a
mismatch raises a pytest-native failure; the environment wraps it in a
:class:`CheckpointError` that names the ``C-*`` checkpoint where the error is
expected to be recognised.

The ledger separates ``offered / accepted / completed / cancelled /
outstanding`` and never auto-completes or auto-cancels a transaction to make the
books balance.  ``finish`` uses :meth:`TransactionLedger.problems`; a non-empty
result is a real conservation failure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Mapping, Optional, Set, Tuple

from toffee import Scoreboard


class CheckpointError(AssertionError):
    """A mismatch attributed to a named ``C-*`` checkpoint."""

    def __init__(self, checkpoint: str, detail: str, kind: str = "mismatch"):
        self.checkpoint = checkpoint
        self.detail = detail
        self.kind = kind
        super().__init__(f"[{checkpoint}] {kind}: {detail}")


class StimulusDomainError(ValueError):
    """A request was built or driven outside the legal producer domain.

    This is an admission-time validation error, not a DUT result.  It is raised
    when a request carries an impossible width, a missing required producer
    field, or an out-of-domain relationship (for example gp/fp/vp all active on
    one source).  A deliberate out-of-domain probe sets ``Uop.probe=True`` and is
    still recorded as out-of-domain, never as a normal functional counter-example.
    """


# Exact declared bit widths of the ``in_is0Next_bits_*`` producer fields.
_UOP_WIDTHS = {
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "chanelIdx": 3,
    "uopIdx": 3,
    "fuType": 32,
    "opcode": 12,
    "gpRen_0": 1,
    "gpRen_1": 1,
    "gpRen_2": 1,
    "fpRen_0": 1,
    "fpRen_1": 1,
    "fpRen_2": 1,
    "vpRen_0": 1,
    "vpRen_1": 1,
    "vpRen_2": 1,
    "psrc_0": 8,
    "psrc_1": 8,
    "psrc_2": 8,
    "psrcV0_valid": 1,
    "psrcV0_bits": 5,
    "psrcVl_valid": 1,
    "psrcVl_bits": 5,
    "imm": 5,
    "immType": 4,
    "bypassDelay_0": 2,
    "bypassDelay_1": 2,
    "bypassDelay_2": 2,
    "bypassSource_0": 4,
    "bypassSource_1": 4,
    "bypassSource_2": 4,
    "gpWen": 1,
    "fpWen": 1,
    "vpWen": 1,
    "pdest": 8,
    "v0Wen": 1,
    "vlWen": 1,
    "pdestV0": 5,
    "vxsatWen": 1,
    "latency": 3,
    "vm": 1,
    "src12Rev": 1,
    "vtype_illegal": 1,
    "vtype_vma": 1,
    "vtype_vta": 1,
    "vtype_vsew": 3,
    "vtype_vlmul": 3,
    "rdFail": 1,
    "wtFail": 1,
    "ldCancel": 1,
}


def _check_width(name: str, value: int, width: int) -> None:
    if isinstance(value, bool):
        if width != 1:
            raise StimulusDomainError(
                f"{name}={value!r} must be a {width}-bit integer, not a bool"
            )
        value = int(value)
    elif not isinstance(value, int):
        raise StimulusDomainError(
            f"{name}={value!r} must be an integer field value"
        )
    if value < 0 or value >= (1 << width):
        raise StimulusDomainError(
            f"{name}={value} does not fit its declared {width}-bit producer field"
        )


def _compare_mappings(expected: Mapping, actual: Mapping) -> None:
    """Structural comparison that reports every differing field."""

    differences = []
    for name in sorted(set(expected) | set(actual)):
        exp = expected.get(name, "<missing>")
        act = actual.get(name, "<missing>")
        if exp != act:
            differences.append(f"{name}: expected={exp!r} actual={act!r}")
    if differences:
        raise AssertionError("; ".join(differences))


@dataclass(frozen=True)
class FlushBoundary:
    """A legal redirect boundary driving ``in_flush_*``."""

    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    level: int = 0

    def __post_init__(self) -> None:
        _check_width("flush.robIdx_flag", self.robIdx_flag, 1)
        _check_width("flush.robIdx_value", self.robIdx_value, 8)
        _check_width("flush.robIdx_isFormer", self.robIdx_isFormer, 1)
        _check_width("flush.level", self.level, 1)


@dataclass(frozen=True)
class Uop:
    """One vector-integer micro-op presented on ``in_is0Next``.

    Defaults are the legal, non-cancelled value; a test only sets the fields its
    scenario needs.  Identity fields are ``robIdx`` + ``uopIdx`` because ex0
    exports exactly those (``chanelIdx`` is not visible at ex0).
    """

    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    uopIdx: int = 0
    fuType: int = 0
    opcode: int = 0
    gpRen_0: int = 0
    gpRen_1: int = 0
    gpRen_2: int = 0
    fpRen_0: int = 0
    fpRen_1: int = 0
    fpRen_2: int = 0
    vpRen_0: int = 0
    vpRen_1: int = 0
    vpRen_2: int = 0
    psrc_0: int = 0
    psrc_1: int = 0
    psrc_2: int = 0
    psrcV0_valid: int = 0
    psrcV0_bits: int = 0
    psrcVl_valid: int = 0
    psrcVl_bits: int = 0
    imm: int = 0
    immType: int = 0
    bypassDelay_0: int = 0
    bypassDelay_1: int = 0
    bypassDelay_2: int = 0
    bypassSource_0: int = 0
    bypassSource_1: int = 0
    bypassSource_2: int = 0
    gpWen: int = 0
    fpWen: int = 0
    vpWen: int = 0
    pdest: int = 0
    v0Wen: int = 0
    vlWen: int = 0
    pdestV0: int = 0
    vxsatWen: int = 0
    latency: int = 0
    vm: int = 0
    src12Rev: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    rdFail: int = 0
    wtFail: int = 0
    ldCancel: int = 0
    flush: Optional[FlushBoundary] = None
    probe: bool = False

    def __post_init__(self) -> None:
        """Reject unknown widths at construction time (never silent zero-fill).

        Unknown keyword fields are already refused by the generated dataclass
        ``__init__``.  This method adds the declared-width check for every
        producer field so an over-width or non-integer value cannot reach the
        driver.  ``validate_domain`` below adds the relational legal-domain rules.
        """

        for name, width in _UOP_WIDTHS.items():
            _check_width(name, getattr(self, name), width)
        if self.flush is not None and not isinstance(self.flush, FlushBoundary):
            raise StimulusDomainError(
                f"flush must be a FlushBoundary or None, got {type(self.flush).__name__}"
            )
        if not isinstance(self.probe, bool):
            raise StimulusDomainError(f"probe must be a bool, got {self.probe!r}")
        self.validate_domain()

    def validate_domain(self) -> None:
        """Reject out-of-domain field relationships before driving a request.

        Legal producer domain: per source at most one of gpRen/fpRen/vpRen is
        active (OPEN-BYPASS-01); ``vtype_vsew`` encodes an ISA element width
        (0..3); ``latency`` names an existing pipeline stage (0..3).  A caller
        that deliberately needs an out-of-domain probe sets ``probe=True``; the
        probe is then admitted for observation but must stay labelled
        out-of-domain and is never used as a normal functional counter-example.
        """

        if self.probe:
            return

        problems = []
        for source in range(3):
            gp = getattr(self, f"gpRen_{source}")
            fp = getattr(self, f"fpRen_{source}")
            vp = getattr(self, f"vpRen_{source}")
            if gp + fp + vp > 1:
                problems.append(
                    f"source {source} gp/fp/vp ren mutual exclusion violated "
                    f"(gp={gp}, fp={fp}, vp={vp})"
                )
        if self.vtype_vsew not in (0, 1, 2, 3):
            problems.append(
                f"vtype_vsew={self.vtype_vsew} is not a legal 8/16/32/64 encoding"
            )
        if self.latency > 3:
            problems.append(
                f"latency={self.latency} exceeds the legal stage encoding 0..3"
            )
        if problems:
            raise StimulusDomainError(
                "illegal request domain: " + "; ".join(problems)
            )

    @classmethod
    def legal(cls, *, robIdx_value: int, uopIdx: int, **fields) -> "Uop":
        """Build a minimal legal request, requiring the identity fields.

        ``robIdx_value`` and ``uopIdx`` are required keyword arguments, so a
        missing identity is a Python ``TypeError`` instead of a silent zero.  The
        resulting object is domain-validated before it can be offered.
        """

        uop = cls(robIdx_value=robIdx_value, uopIdx=uopIdx, **fields)
        uop.validate_domain()
        return uop

    def identity(self) -> Tuple[int, int, int, int]:
        return (self.robIdx_flag, self.robIdx_value, self.robIdx_isFormer, self.uopIdx)


@dataclass(frozen=True)
class Ex0Sample:
    """The identity + write-enable fields exported with ``out_ex0_*``."""

    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    uopIdx: int
    latency: int
    vpWen: int
    v0Wen: int
    pdest: int
    pdestV0: int
    src_0: int
    src_1: int
    src_2: int

    @classmethod
    def from_snapshot(cls, snapshot) -> "Ex0Sample":
        return cls(
            robIdx_flag=snapshot.get("out_ex0_bits_ctrl_robIdx_flag"),
            robIdx_value=snapshot.get("out_ex0_bits_ctrl_robIdx_value"),
            robIdx_isFormer=snapshot.get("out_ex0_bits_ctrl_robIdx_isFormer"),
            uopIdx=snapshot.get("out_ex0_bits_ctrl_uopIdx"),
            latency=snapshot.get("out_ex0_bits_ctrl_latency"),
            vpWen=snapshot.get("out_ex0_bits_ctrl_vpWen"),
            v0Wen=snapshot.get("out_ex0_bits_ctrl_v0Wen"),
            pdest=snapshot.get("out_ex0_bits_ctrl_pdest"),
            pdestV0=snapshot.get("out_ex0_bits_ctrl_pdestV0"),
            src_0=snapshot.get("out_ex0_bits_data_src_0"),
            src_1=snapshot.get("out_ex0_bits_data_src_1"),
            src_2=snapshot.get("out_ex0_bits_data_src_2"),
        )

    def identity(self) -> Tuple[int, int, int, int]:
        return (self.robIdx_flag, self.robIdx_value, self.robIdx_isFormer, self.uopIdx)


@dataclass(frozen=True)
class OfferResult:
    """Outcome of presenting one request on a single acceptance edge.

    The fields deliberately separate the stages the task asks to distinguish:

    * ``presented``  - the driver drove a legal request for exactly one edge.
    * ``accepted``   - the request is expected to enter is0 (valid and not
                       flush-cancelled); this is independent expectation, not a
                       read of the DUT.
    * ``is0_fail``   - the observed ``out_is0Resp_fail`` pulse on that same edge.
    * ``cancelled``  - the request was accepted but discarded at is0 (expected).

    A *response* is a later ``out_ex0_valid`` snapshot (see ``receive``) and
    *completion/settlement* is the per-identity ledger accounting returned by
    ``finish``.  Keeping these on separate fields prevents an offer from being
    mistaken for a completed transaction.
    """

    identity: Tuple[int, int, int, int]
    presented: bool
    accepted: bool
    cancelled: bool
    is0_fail: int
    snapshot: object

    def __getitem__(self, key: str):
        try:
            return getattr(self, key)
        except AttributeError as exc:
            raise KeyError(key) from exc


class IndependentExpected:
    """Expected results derived from the request history only."""

    # From docs/spec/design: fixed four-stage is0->is1->is2->ex0 advance.
    PIPELINE_LATENCY_CYCLES = 4

    def accepts(self, uop: Uop) -> bool:
        """No ready; a valid, un-cancelled uop is accepted."""

        return not self.is0_fail(uop) and not self.flush_cancels(uop)

    def is0_fail(self, uop: Uop) -> bool:
        return bool(uop.rdFail and uop.ldCancel)

    def flush_cancels(self, uop: Uop) -> bool:
        """Conservative legal-domain check: a flush with the same boundary."""

        boundary = uop.flush
        if boundary is None:
            return False
        if boundary.robIdx_flag != uop.robIdx_flag:
            return False
        if boundary.robIdx_value == uop.robIdx_value:
            return True
        return uop.robIdx_value > boundary.robIdx_value

    def expected_ex0_identity(self, uop: Uop) -> Mapping[str, int]:
        return {
            "robIdx_flag": uop.robIdx_flag,
            "robIdx_value": uop.robIdx_value,
            "robIdx_isFormer": uop.robIdx_isFormer,
            "uopIdx": uop.uopIdx,
        }


@dataclass
class TransactionLedger:
    """Per-identity accounting of offered/accepted/completed/cancelled."""

    offered: int = 0
    expected_accepted: int = 0
    accepted: int = 0
    completed: int = 0
    cancelled: int = 0
    accepted_uops: Dict[Tuple[int, int, int, int], Uop] = field(default_factory=dict)
    completed_ids: Set[Tuple[int, int, int, int]] = field(default_factory=set)
    cancelled_ids: Set[Tuple[int, int, int, int]] = field(default_factory=set)
    spurious: list = field(default_factory=list)
    duplicates: list = field(default_factory=list)

    @property
    def outstanding(self) -> int:
        return self.accepted - self.completed - self.cancelled

    def record_offer(
        self,
        uop: Uop,
        *,
        accepted: bool,
        cancelled: bool,
        expected_accept: bool = True,
    ) -> None:
        self.offered += 1
        if expected_accept:
            self.expected_accepted += 1
        if not accepted:
            return
        identity = uop.identity()
        self.accepted += 1
        self.accepted_uops[identity] = uop
        if cancelled:
            self.cancelled += 1
            self.cancelled_ids.add(identity)

    def record_completion(self, identity: Tuple[int, int, int, int]) -> str:
        if identity in self.completed_ids:
            self.duplicates.append(identity)
            return "duplicate"
        if identity in self.cancelled_ids:
            self.spurious.append(("cancelled", identity))
            return "spurious"
        if identity not in self.accepted_uops:
            self.spurious.append(("unknown", identity))
            return "spurious"
        self.completed_ids.add(identity)
        self.completed += 1
        return "ok"

    def record_cancel(self, identity: Tuple[int, int, int, int]) -> str:
        if identity not in self.accepted_uops:
            self.spurious.append(("cancel_unknown", identity))
            return "spurious"
        if identity in self.completed_ids:
            self.spurious.append(("cancel_completed", identity))
            return "spurious"
        if identity not in self.cancelled_ids:
            self.cancelled_ids.add(identity)
            self.cancelled += 1
        return "ok"

    def problems(self) -> list:
        issues = []
        if self.offered < self.accepted:
            issues.append(f"offered {self.offered} < accepted {self.accepted}")
        if self.expected_accepted != self.accepted:
            issues.append(
                f"accept mismatch: expected_accepted={self.expected_accepted} "
                f"actual accepted={self.accepted}"
            )
        if self.accepted != self.completed + self.cancelled + self.outstanding:
            issues.append(
                "accepted != completed + cancelled + outstanding "
                f"({self.accepted} != {self.completed}+{self.cancelled}+{self.outstanding})"
            )
        if self.outstanding < 0:
            issues.append(f"negative outstanding {self.outstanding}")
        if self.outstanding > 0:
            identity = sorted(
                set(self.accepted_uops) - self.completed_ids - self.cancelled_ids
            )
            issues.append(f"outstanding {self.outstanding} identities={identity}")
        if self.spurious:
            issues.append(f"spurious completions/cancels {self.spurious}")
        if self.duplicates:
            issues.append(f"duplicate completions {self.duplicates}")
        return issues

    def summary(self) -> Mapping[str, int]:
        return {
            "offered": self.offered,
            "expected_accepted": self.expected_accepted,
            "accepted": self.accepted,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "outstanding": self.outstanding,
        }


class IssuePipeChecker:
    """Direct-mode checker backed by a Toffee ``Scoreboard``."""

    def __init__(self, name: str = "IssuePipeVialu.checker"):
        self.name = name
        self.scoreboard = Scoreboard(name, compare=_compare_mappings)

    def check_fields(
        self,
        expected: Mapping[str, int],
        actual: Mapping[str, int],
        *,
        checkpoint: str,
        label: str = "fields",
    ) -> None:
        try:
            self.scoreboard.check(expected=dict(expected), actual=dict(actual))
        except AssertionError as exc:  # ScoreboardMismatch is an AssertionError
            raise CheckpointError(checkpoint, f"{label}: {exc}") from exc

    def check_ex0_identity(
        self,
        uop: Uop,
        sample: Ex0Sample,
        *,
        checkpoint: str = "C-INGRESS",
    ) -> None:
        expected = dict(IndependentExpected().expected_ex0_identity(uop))
        actual = {
            "robIdx_flag": sample.robIdx_flag,
            "robIdx_value": sample.robIdx_value,
            "robIdx_isFormer": sample.robIdx_isFormer,
            "uopIdx": sample.uopIdx,
        }
        self.check_fields(expected, actual, checkpoint=checkpoint, label="ex0 identity")

    def check_ledger(self, ledger: TransactionLedger, *, checkpoint: str) -> None:
        issues = ledger.problems()
        if issues:
            raise CheckpointError(checkpoint, "; ".join(issues), kind="conservation")

    def check_constant_zero(self, snapshot, *, checkpoint: str = "C-EXEC-WB") -> None:
        """Check contract-constant outputs, gated by their valid condition.

        ``resp.is0.success`` / ``resp.is1.fail`` are constant regardless of any
        transaction.  The payload constants (``data_v0``, ``v0wb.data``,
        ``exceptionVec_2``) are only meaningful when the corresponding producer
        is valid; the contract explicitly says an invalid payload is not a
        result, so they are not asserted on idle snapshots.
        """

        constants = {
            "out_is0Resp_success": snapshot.get("out_is0Resp_success"),
            "out_is1Resp_fail": snapshot.get("out_is1Resp_fail"),
        }
        if snapshot.ex0_valid:
            constants["out_ex0_bits_data_v0"] = snapshot.get("out_ex0_bits_data_v0")
        if snapshot.get("out_v0WbNext_wen"):
            constants["out_v0WbNext_data"] = snapshot.get("out_v0WbNext_data")
        if snapshot.get("out_robWbNext_valid"):
            constants["out_robWbNext_bits_exceptionVec_2"] = snapshot.get(
                "out_robWbNext_bits_exceptionVec_2"
            )
        nonzero = {k: v for k, v in constants.items() if v != 0}
        if nonzero:
            raise CheckpointError(
                checkpoint, f"constant-zero fields violated: {nonzero}"
            )

    def status(self) -> Mapping[str, int]:
        return {
            "checked": getattr(self.scoreboard, "_checked", 0),
            "passed": getattr(self.scoreboard, "_passed", 0),
            "failed": getattr(self.scoreboard, "_failed", 0),
        }


__all__ = [
    "CheckpointError",
    "StimulusDomainError",
    "FlushBoundary",
    "Uop",
    "OfferResult",
    "Ex0Sample",
    "IndependentExpected",
    "TransactionLedger",
    "IssuePipeChecker",
]
