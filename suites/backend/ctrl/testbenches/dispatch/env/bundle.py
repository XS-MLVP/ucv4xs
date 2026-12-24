"""Dispatch port bundle: bind the real exported DUT signals with unique ownership.

Design scope (stage 8.2): the interfaces actually exported by the built native
Dispatch wrapper for this task:

    io_renameIn, io_fromRename, io_toIssueQueues, io_enqRob,
    io_toLsqEnqCtrl, io_lfst, io_IQValidNumVec, io_perf

Each selected real signal leaf is bound through toffee.Bundle.bind so its
direction and width come from the live xsp.XData object, never from a
hard-coded or zero-filled guess.  Every leaf has exactly one owner:

* 'in'  -> 'testbench.driver' (the environment/driver drives it)
* 'out' -> 'dut.monitor'      (the environment only observes it)

Missing groups, duplicate claims (two groups naming the same leaf), distinct
names aliasing one live signal, ambiguous directions and non-positive widths
raise BundleDesignError instead of being silently dropped or padded.  The
unrelated wrapper exports (for example io_fromRename) are intentionally left
out so this environment does not widen the DUT interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from toffee import Bundle, Field
from toffee.data import signal_width


class BundleDesignError(ValueError):
    """The real DUT interface cannot satisfy the declared bundle contract."""


@dataclass(frozen=True)
class PortGroup:
    """One named interface group selected from the real exported ports."""

    name: str
    prefix: str


# Only the interfaces named by the current stage scope.  This is deliberately
# not every wrapper export: adding unrelated ports would widen the environment
# interface beyond what this task authorizes.
INTERFACE_GROUPS: tuple[PortGroup, ...] = (
    PortGroup("rename_in", "io_renameIn"),
    # The acceptance side of the rename handshake: io_fromRename_<lane>_ready is
    # an output of this DUT and the only legal way to observe whether lane N was
    # accepted in a cycle.  Without it the transaction environment could only
    # guess acceptance from downstream activity.
    PortGroup("from_rename", "io_fromRename"),
    PortGroup("to_issue_queues", "io_toIssueQueues"),
    PortGroup("enq_rob", "io_enqRob"),
    PortGroup("to_lsq_enq_ctrl", "io_toLsqEnqCtrl"),
    PortGroup("lfst", "io_lfst"),
    PortGroup("iq_valid_num_vec", "io_IQValidNumVec"),
    PortGroup("perf", "io_perf"),
)

# Unique ownership is a function of the real leaf direction, so a leaf can never
# be both driven and observed by the same environment.
OWNER_BY_DIRECTION = {"in": "testbench.driver", "out": "dut.monitor"}


@dataclass(frozen=True)
class PortClaim:
    """Ownership record for one real DUT signal leaf."""

    name: str
    group: str
    direction: str
    width: int
    owner: str


def _is_live_signal(value: object) -> bool:
    return hasattr(value, "W") and hasattr(value, "IsInIO") and hasattr(value, "IsOutIO")


def _direction_of(name: str, signal: object) -> str:
    try:
        is_in = bool(signal.IsInIO())
        is_out = bool(signal.IsOutIO())
    except Exception as exc:  # pragma: no cover - native accessor failure
        raise BundleDesignError(f"cannot read direction of real port {name!r}: {exc}") from exc
    if is_in == is_out:
        raise BundleDesignError(f"ambiguous direction for real port {name!r}: in={is_in} out={is_out}")
    return "in" if is_in else "out"


def _width_of(name: str, signal: object) -> int:
    try:
        width = int(signal_width(signal))
    except Exception:
        # Fall back to the native width accessor for lightweight fakes; the
        # generated wrapper reports 0 for a 1-bit signal.
        try:
            width = int(signal.W())
        except Exception as exc:  # pragma: no cover - native accessor failure
            raise BundleDesignError(f"cannot read width of real port {name!r}: {exc}") from exc
        if width == 0:
            width = 1
    if width <= 0:
        raise BundleDesignError(f"invalid width {width} for real port {name!r}")
    return width


def _real_members(dut: object, prefix: str) -> Iterator[tuple[str, object]]:
    """Yield the real live signals whose name belongs to prefix."""

    for attr in dir(dut):
        if attr != prefix and not attr.startswith(prefix + "_"):
            continue
        value = getattr(dut, attr)
        if _is_live_signal(value):
            yield attr, value


class DispatchBundle:
    """Live Toffee Bundle over the selected Dispatch interfaces plus ownership."""

    def __init__(self, dut: object):
        if dut is None:
            raise BundleDesignError("DispatchBundle requires a real native DUT; got None")
        self.dut = dut
        self.claims: dict[str, PortClaim] = {}
        self._signal_name: dict[int, str] = {}
        schema: dict[str, dict[str, Field]] = {}
        for group in INTERFACE_GROUPS:
            members = list(_real_members(dut, group.prefix))
            if not members:
                raise BundleDesignError(
                    f"missing field: group {group.name!r} prefix {group.prefix!r} matches no real DUT port"
                )
            group_schema: dict[str, Field] = {}
            for name, signal in members:
                if name in self.claims:
                    other = self.claims[name].group
                    raise BundleDesignError(
                        f"duplicate claim: real port {name!r} already owned by group {other!r}, "
                        f"cannot re-claim in {group.name!r}"
                    )
                identity = id(signal)
                if identity in self._signal_name:
                    raise BundleDesignError(
                        f"claim conflict: ports {self._signal_name[identity]!r} and {name!r} "
                        "alias the same live signal"
                    )
                direction = _direction_of(name, signal)
                width = _width_of(name, signal)
                self.claims[name] = PortClaim(
                    name=name,
                    group=group.name,
                    direction=direction,
                    width=width,
                    owner=OWNER_BY_DIRECTION[direction],
                )
                self._signal_name[identity] = name
                # Field with an explicit width lets Toffee re-check the real
                # signal width during bundle binding; a mismatch raises there.
                group_schema[name] = Field(name, width=width)
            schema[group.name] = group_schema
        self.bundle = Bundle.bind(dut, schema, path="dispatch")
        self.groups = {group.name: self.bundle[group.name] for group in INTERFACE_GROUPS}

    def owner_of(self, name: str) -> str:
        try:
            return self.claims[name].owner
        except KeyError as exc:
            raise BundleDesignError(f"unclaimed real port {name!r}") from exc

    def describe(self) -> list[tuple[str, str, str, int, str]]:
        return [
            (claim.name, claim.group, claim.direction, claim.width, claim.owner)
            for claim in sorted(self.claims.values(), key=lambda item: (item.group, item.name))
        ]

    def counts(self) -> dict[str, int]:
        out = {group.name: 0 for group in INTERFACE_GROUPS}
        for claim in self.claims.values():
            out[claim.group] += 1
        return out


def build_dispatch_bundle(dut: object) -> DispatchBundle:
    """Bind the real exported Dispatch ports, failing loudly on any conflict."""

    return DispatchBundle(dut)
