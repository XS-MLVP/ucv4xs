"""Single-cycle input driver for the declared IssueQueue port bundle.

The driver owns every DUT input except the free-running clock.  A transaction
is a full nested mapping for that input tree; partial overrides are merged over
an all-zero idle mapping so the DUT never receives a silently zero-filled or
stale field.
"""

from typing import Any, Dict, Mapping

from toffee import Bundle, SyncSingleCycleDriver

from .bundle import GROUP_DIRECTIONS


def _zero_value(node: Any) -> Any:
    if isinstance(node, Bundle):
        return {name: _zero_value(child) for name, child in node.items()}
    if isinstance(node, tuple):
        return tuple(_zero_value(child) for child in node)
    return 0


def _merge_mapping(defaults: Any, overrides: Any, path: str) -> Any:
    if isinstance(defaults, Mapping):
        if not isinstance(overrides, Mapping):
            raise TypeError(f"{path} override must be a mapping")
        unknown = sorted(set(overrides) - set(defaults))
        if unknown:
            raise KeyError(f"{path} has unknown fields: {', '.join(unknown)}")
        merged = dict(defaults)
        for name, value in overrides.items():
            merged[name] = _merge_mapping(defaults[name], value, f"{path}.{name}")
        return merged
    if isinstance(overrides, Mapping):
        raise TypeError(f"{path} override must be a scalar value")
    return overrides


def build_input_bundle(ports: Bundle) -> Bundle:
    """Collect every non-clock DUT input into one exact-shape Bundle."""

    fields: Dict[str, Any] = {"reset": ports.control.reset}
    for name in ports:
        if name == "control":
            continue
        direction = GROUP_DIRECTIONS.get(name)
        if direction is None:
            raise KeyError(f"port group {name} has no declared direction")
        if direction == "in":
            fields[name] = ports[name]
    return Bundle(fields, path="issue_queue.inputs")


class IssueQueueDriver:
    """Drive one complete input cycle through a Toffee single-cycle driver."""

    def __init__(self, clock: Any, ports: Bundle) -> None:
        self.inputs = build_input_bundle(ports)
        self.idle = _zero_value(self.inputs)
        self.driver = SyncSingleCycleDriver(
            clock,
            self.inputs,
            idle=self.idle,
            name="issue_queue_inputs",
        )

    def input_values(self, overrides: Mapping[str, Any] | None = None) -> Dict[str, Any]:
        """Return a complete input mapping with explicit overrides merged in."""

        return _merge_mapping(self.idle, overrides or {}, "issue_queue.inputs")

    async def send(self, overrides: Mapping[str, Any] | None = None) -> Any:
        """Drive one input cycle and await its clock-edge acceptance event."""

        return await self.driver.send(self.input_values(overrides))

    async def __aenter__(self) -> "IssueQueueDriver":
        await self.driver.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.driver.__aexit__(exc_type, exc, traceback)

    async def aclose(self) -> None:
        close = getattr(self.driver, "aclose", None)
        if close is not None:
            await close()


__all__ = ["IssueQueueDriver", "build_input_bundle"]
