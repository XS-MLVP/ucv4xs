"""Typed known-value MBIST levels and observation windows for L2Slice_2.

All values are raw leaf-port encodings.  Addresses are not scaled and masks are
bit counts; this module deliberately does not claim the unconfirmed product
controller or SRAM semantics tracked by the OPEN requirements.
"""

from dataclasses import dataclass, field
from typing import Literal

Phase = Literal["PRE", "POST", "MID", "ASSERT", "RELEASE"]


class TransactionContractError(ValueError):
    """A typed leaf-port transaction or expected window is out of contract."""


def _validate_fields(record, widths: tuple[int, ...]) -> None:
    for (name, value), width in zip(vars(record).items(), widths, strict=True):
        if type(value) is not int or not 0 <= value < 1 << width:
            raise TransactionContractError(f"{name}={value!r} does not fit {width} bits")


@dataclass(frozen=True)
class ParentCommand:
    """A complete leaf port-level command. Addresses are raw encodings."""

    array: int
    all: int
    req: int
    writeen: int
    be: int
    addr: int
    indata: int
    readen: int
    addr_rd: int

    def __post_init__(self):
        _validate_fields(self, (7, 1, 1, 1, 8, 13, 148, 1, 13))


@dataclass(frozen=True)
class ChildResponse:
    """Child ACK level and presented word. ACK carries no observed identity."""

    ack: int
    outdata: int

    def __post_init__(self):
        _validate_fields(self, (1, 148))


@dataclass(frozen=True)
class Inputs:
    """Parent and both child drive groups, held through a window until changed."""

    parent: ParentCommand
    child0: ChildResponse
    child1: ChildResponse

    def __post_init__(self):
        if not isinstance(self.parent, ParentCommand):
            raise TypeError("parent must be a ParentCommand")
        if not all(isinstance(child, ChildResponse) for child in (self.child0, self.child1)):
            raise TypeError("both children require a ChildResponse")
        if self.child1.outdata >= 1 << 137:
            raise TransactionContractError("child1 outdata does not fit 137 bits")


IDLE_COMMAND = ParentCommand(0, 0, 0, 0, 0, 0, 0, 0, 0)
IDLE_RESPONSE = ChildResponse(0, 0)
IDLE_INPUTS = Inputs(IDLE_COMMAND, IDLE_RESPONSE, IDLE_RESPONSE)


@dataclass(frozen=True)
class Outputs:
    """The two forwarded commands, parent ACK, and the observed parent word.

    For expected values, outdata=None denotes an explicitly unproved power-up
    history. Other fields require values in every planned window.
    """

    child0: ParentCommand
    child1: ParentCommand
    ack: int
    outdata: int | None

    def __post_init__(self):
        if not all(isinstance(child, ParentCommand) for child in (self.child0, self.child1)):
            raise TypeError("both outputs require a forwarded command")
        if self.child0.array >= 1 << 6 or max(self.child0.addr, self.child0.addr_rd) >= 1 << 10:
            raise TransactionContractError(
                "child0 forwarded array or address exceeds the leaf width"
            )
        if self.child1.be >= 2 or self.child1.indata >= 1 << 137:
            raise TransactionContractError(
                "child1 forwarded mask or data exceeds the leaf width"
            )
        if type(self.ack) is not int or self.ack not in (0, 1):
            raise TransactionContractError("ack must be a one-bit level")
        if self.outdata is not None and (
            type(self.outdata) is not int or not 0 <= self.outdata < 1 << 148
        ):
            raise TransactionContractError("outdata does not fit 148 bits")


@dataclass(frozen=True)
class WindowObservation:
    """Decoded immutable observation from one actual simulator event."""

    ordinal: int
    edge: int
    timestamp: int
    phase: Phase
    reset: int
    inputs: Inputs
    outputs: Outputs


ResponseVisibility = Literal["not-observable"]
CompletionScope = Literal["observation-ledger-only"]
ProductCompletionStatus = Literal["not-proven"]


@dataclass(frozen=True)
class ResponseLevel:
    """Observed parent ACK/word level without inventing response identity.

    L2Slice_2 exports no valid, tag, source, or parent-consumption witness, so
    ``valid`` and ``identity`` are fixed to ``not-observable``.  ACK is only a
    one-bit level and must not be treated as target acceptance or completion.
    """

    ordinal: int
    edge: int
    timestamp: int
    phase: Phase
    ack: int
    outdata: int | None
    valid: ResponseVisibility = field(default="not-observable", init=False)
    identity: ResponseVisibility = field(default="not-observable", init=False)

    def __post_init__(self):
        if type(self.ordinal) is not int or self.ordinal < 1:
            raise TransactionContractError("ordinal must be a positive integer")
        if type(self.edge) is not int or self.edge < 0:
            raise TransactionContractError("edge must be a nonnegative integer")
        if type(self.timestamp) is not int or self.timestamp < 1:
            raise TransactionContractError("timestamp must be positive")
        if self.phase not in ("PRE", "POST", "MID", "ASSERT", "RELEASE"):
            raise TransactionContractError(f"Unknown observation phase: {self.phase!r}")
        if type(self.ack) is not int or self.ack not in (0, 1):
            raise TransactionContractError("ack must be a one-bit level")
        if self.outdata is not None and (
            type(self.outdata) is not int or not 0 <= self.outdata < 1 << 148
        ):
            raise TransactionContractError("outdata does not fit 148 bits")

    @classmethod
    def from_observation(cls, observation: WindowObservation) -> "ResponseLevel":
        if not isinstance(observation, WindowObservation):
            raise TypeError("response level requires a WindowObservation")
        return cls(
            observation.ordinal,
            observation.edge,
            observation.timestamp,
            observation.phase,
            observation.outputs.ack,
            observation.outputs.outdata,
        )


@dataclass(frozen=True)
class RequestIssue:
    """One emitted request level and the PRE/POST windows that observed it.

    This object proves that a complete typed level was driven and that the
    selected rising edge was sampled.  Acceptance is intentionally fixed to
    ``not-observable`` because the current leaf has no acceptance witness.
    """

    pre: WindowObservation
    post: WindowObservation
    acceptance: ResponseVisibility = field(default="not-observable", init=False)

    def __post_init__(self):
        if not all(isinstance(item, WindowObservation) for item in (self.pre, self.post)):
            raise TypeError("RequestIssue requires PRE and POST WindowObservation values")
        if self.pre.phase != "PRE" or self.post.phase != "POST":
            raise TransactionContractError("RequestIssue requires a PRE then POST pair")
        if self.pre.edge != self.post.edge:
            raise TransactionContractError("RequestIssue PRE and POST must name one edge")
        if self.post.timestamp <= self.pre.timestamp:
            raise TransactionContractError("RequestIssue POST must follow PRE")
        if self.pre.inputs != self.post.inputs:
            raise TransactionContractError("RequestIssue inputs changed across the sampled edge")

    @property
    def emitted(self) -> Inputs:
        """The complete input level accepted by the transaction API."""
        return self.post.inputs

    @property
    def response(self) -> ResponseLevel:
        """Return only the observed ACK/word level; no validity is implied."""
        return ResponseLevel.from_observation(self.post)


@dataclass(frozen=True)
class CompletionReceipt:
    """The bounded result of settling planned observation windows."""

    checked_windows: int
    scope: CompletionScope = field(default="observation-ledger-only", init=False)
    product_completion: ProductCompletionStatus = field(
        default="not-proven", init=False
    )

    def __post_init__(self):
        if type(self.checked_windows) is not int or self.checked_windows < 1:
            raise TransactionContractError("checked_windows must be a positive integer")
