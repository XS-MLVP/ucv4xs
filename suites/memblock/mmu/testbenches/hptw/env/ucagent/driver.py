"""Single owner of every HPTW input pin."""

from __future__ import annotations

from collections import OrderedDict

from .bundle import INPUT_GROUPS, PortBindingError


class HptwPinDriver:
    """The only component that writes HPTW input pins.

    State is kept per channel and every write goes through ``Bundle.drive``
    after checking that the complete group shape matches the bound ports.
    Missing or unknown fields raise instead of being silently zero-filled.
    """

    def __init__(self, bundle, initial_state):
        self.bundle = bundle
        self._state = OrderedDict()
        if set(initial_state) != set(INPUT_GROUPS):
            raise PortBindingError("initial driver state must cover every input group")
        for group, schema in INPUT_GROUPS.items():
            supplied = dict(initial_state[group])
            if set(supplied) != set(schema):
                missing = sorted(set(schema) - set(supplied))
                extra = sorted(set(supplied) - set(schema))
                raise PortBindingError(
                    f"initial state for {group} has missing={missing} extra={extra}"
                )
            self._state[group] = supplied
        self._apply()

    def _apply(self):
        for group, fields in self._state.items():
            self.bundle.inputs[group].drive(dict(fields))

    def update(self, **groups):
        """Replace one or more complete channel groups and write all inputs."""
        for group, fields in groups.items():
            if group not in self._state:
                raise PortBindingError(f"unknown input group {group!r}")
            supplied = dict(fields)
            schema = INPUT_GROUPS[group]
            if set(supplied) != set(schema):
                missing = sorted(set(schema) - set(supplied))
                extra = sorted(set(supplied) - set(schema))
                raise PortBindingError(
                    f"update for {group} has missing={missing} extra={extra}"
                )
            self._state[group] = supplied
        self._apply()

    def state(self) -> OrderedDict:
        """Return an immutable-by-use copy of the currently driven inputs."""
        return OrderedDict((group, dict(fields)) for group, fields in self._state.items())
