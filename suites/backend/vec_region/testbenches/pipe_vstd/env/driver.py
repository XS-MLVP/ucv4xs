"""Single-owner input driver for the IssuePipeVstd environment.

One driver owns every input transaction leaf (bundles built in ``env/bundle.py``
minus ``clock``/``reset``, which belong to the clock backend and reset API).
Constructing a second live driver over the same physical leaves raises
``DriverClaimError`` instead of silently double-driving a pin.

The DUT has no ready/valid handshake: a request is accepted on the sampling
``posedge clock`` while its ``valid`` is high, and the upstream producer must
hold the payload stable across that edge.  ``apply_*`` therefore writes the
whole payload before the env advances the single ``Execution`` clock; the env
deasserts ``valid`` after the accepted edge so one request is not accepted
twice.
"""

from typing import Any, Dict

__all__ = ["DriverClaimError", "InputDriver"]


class DriverClaimError(RuntimeError):
    """Raised when two drivers try to own the same physical input leaf."""


class InputDriver:
    _claimed: Dict[int, str] = {}

    def __init__(self, ports: Any) -> None:
        self.ports = ports
        self.leaves: Dict[str, Any] = dict(ports.input_leaves)
        self._owned = False
        self._values: Dict[str, int] = {source: 0 for source in self.leaves}

    # -- ownership ---------------------------------------------------------
    def claim(self) -> None:
        if self._owned:
            return
        conflicts = []
        for source, leaf in self.leaves.items():
            prior = InputDriver._claimed.get(id(leaf))
            if prior is not None:
                conflicts.append(f"{source} already owned by {prior}")
        if conflicts:
            raise DriverClaimError("; ".join(conflicts))
        for source, leaf in self.leaves.items():
            InputDriver._claimed[id(leaf)] = f"driver:{source}"
        self._owned = True

    def release(self) -> None:
        if not self._owned:
            return
        for leaf in self.leaves.values():
            InputDriver._claimed.pop(id(leaf), None)
        self._owned = False

    # -- value application -------------------------------------------------
    def _set(self, source: str, value: int) -> None:
        if source not in self._values:
            raise DriverClaimError(f"attempt to drive unowned input {source!r}")
        self._values[source] = int(value)
        self.leaves[source].value = int(value)

    def set_channel(self, channel: str, values: Dict[str, int]) -> None:
        source_map = self.ports.channel_fields[channel]
        for logical, value in values.items():
            if logical not in source_map:
                raise KeyError(f"unknown field {channel}.{logical}")
            self._set(source_map[logical], value)

    def clear_channel(self, channel: str) -> None:
        source_map = self.ports.channel_fields[channel]
        for logical in source_map:
            self._set(source_map[logical], 0)

    def reset_idle(self) -> None:
        for channel in self.ports.input_bundles:
            self.clear_channel(channel)

    # -- transaction helpers ----------------------------------------------
    def apply_issue(self, request: Any) -> None:
        self.set_channel("issue_request", request.inputs())

    def clear_issue(self) -> None:
        self.clear_channel("issue_request")

    def apply_status(self, status: Any) -> None:
        self.set_channel("issue_status", status.inputs())

    def clear_status(self) -> None:
        self.clear_channel("issue_status")

    def apply_flush(self, flush: Any) -> None:
        self.set_channel("flush", flush.inputs())

    def clear_flush(self) -> None:
        self.clear_channel("flush")

    def set_vp_read_data(self, value: int) -> None:
        self.set_channel("vp_read_data", {"data": value})

    def set_writeback_lane(self, channel: str, lane: int, value: int) -> None:
        self.set_channel(channel, {f"lane{lane}": value})

    def state(self) -> Dict[str, int]:
        return dict(self._values)
