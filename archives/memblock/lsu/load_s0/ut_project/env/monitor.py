"""Cycle-level monitor and immutable snapshots for LoadUnitS0."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee import RisingEdge, SamplingMonitor
from toffee.events import XEvent

from .bundle import LoadUnitS0Bundle


class SnapshotValueError(AssertionError):
    """A snapshot leaf is missing, unknown (X/Z), or not integer-readable."""


def logic_to_int(value: Any, path: str = "value") -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    is_known = getattr(value, "is_known", None)
    if is_known is not None:
        known = is_known() if callable(is_known) else is_known
        if not known:
            raise SnapshotValueError(f"{path} contains unknown X/Z bits")
    as_int = getattr(value, "as_int", None)
    if callable(as_int):
        try:
            return int(as_int())
        except Exception as error:
            raise SnapshotValueError(f"{path} cannot be read as integer: {error}") from error
    if hasattr(value, "value"):
        raw = value.value
        if isinstance(raw, int):
            return raw
        try:
            return int(raw)
        except (TypeError, ValueError) as error:
            raise SnapshotValueError(f"{path} has non-integer value {raw!r}") from error
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise SnapshotValueError(f"{path} is not integer-readable: {value!r}") from error


def lookup_snapshot_node(node: Any, path: str | tuple[str, ...]) -> Any:
    parts = tuple(path.split(".")) if isinstance(path, str) else tuple(path)
    current = node
    for part in parts:
        if isinstance(current, Mapping):
            if part not in current:
                raise KeyError(f"snapshot path missing component {part!r} in {'.'.join(parts)}")
            current = current[part]
        elif hasattr(current, part):
            current = getattr(current, part)
        else:
            raise KeyError(f"snapshot path missing component {part!r} in {'.'.join(parts)}")
    return current


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """All relevant input and output leaves captured at one rising edge."""

    tick: int
    inputs: Any
    outputs: Any

    def value(self, dotted_path: str) -> int:
        parts = dotted_path.split(".")
        if parts[0] == "inputs":
            node = self.inputs
            rest = parts[1:]
        elif parts[0] == "outputs":
            node = self.outputs
            rest = parts[1:]
        else:
            raise ValueError(
                f"snapshot path must start with inputs. or outputs.: {dotted_path}"
            )
        return logic_to_int(lookup_snapshot_node(node, rest), dotted_path)


def snapshot_value(snapshot: Any, dotted_path: str) -> int:
    """Read one integer leaf from a CycleSnapshot or equivalent mapping."""
    if isinstance(snapshot, CycleSnapshot):
        return snapshot.value(dotted_path)
    parts = dotted_path.split(".")
    if parts[0] == "inputs":
        node = getattr(snapshot, "inputs", None)
        rest = parts[1:]
    elif parts[0] == "outputs":
        node = getattr(snapshot, "outputs", None)
        rest = parts[1:]
    else:
        raise ValueError(f"invalid snapshot path: {dotted_path}")
    if node is None and isinstance(snapshot, Mapping):
        node = snapshot.get(parts[0])
    return logic_to_int(lookup_snapshot_node(node, rest), dotted_path)


class DutCycleMonitor(SamplingMonitor[CycleSnapshot]):
    """Capture inputs + outputs atomically at every rising clock edge."""

    def __init__(
        self,
        clock: Any,
        bundle: LoadUnitS0Bundle,
        *,
        capacity: int = 4096,
    ) -> None:
        self.clock = clock
        self.bundle = bundle
        super().__init__(
            RisingEdge(clock),
            capture=self._capture_snapshot,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture_snapshot(self, event: XEvent) -> CycleSnapshot:
        return CycleSnapshot(
            tick=int(event.tick),
            inputs=self.bundle.inputs.sample(),
            outputs=self.bundle.outputs.sample(),
        )
