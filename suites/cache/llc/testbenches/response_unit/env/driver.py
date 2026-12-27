"""Unique driver for the ResponseUnit input channels.

All pin writes go through the validated ``Bundle`` objects built by
``PortBinder``.  The DUT has no input ``ready``/ack: an allocation or data
event is accepted on the rising edge where its ``valid`` is high.  The driver
therefore owns the write timing (rising-edge write mode) and drives a complete
idle cycle whenever a channel is not active, so stale ``valid`` bits cannot
leak into the next cycle.
"""

from __future__ import annotations

import copy
from typing import Any, Mapping

from .bundle import INPUT_SCHEMAS, PortBinder, iter_leaves
from .transactions import (
    AllocS4,
    AllocS6,
    Bypass0,
    Bypass1,
    CycleInputs,
    ReadyLevels,
    RnRxdat,
    RnRxrsp,
    SnRxdat,
    SnRxrsp,
)


def _idle_payload(schema: Mapping[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for name, spec in schema.items():
        if isinstance(spec, Mapping):
            payload[name] = _idle_payload(spec)
        else:
            payload[name] = 0
    return payload


class ResponseUnitDriver:
    """Drive every input channel from one owner; raises on invalid shape."""

    def __init__(self, dut: Any, binder: PortBinder):
        self.dut = dut
        self.clock = dut.clock
        self.reset_pin = dut.reset
        self.channels = {
            name: binder.bind_input(name) for name in INPUT_SCHEMAS
        }
        self._idle = {
            name: _idle_payload(schema) for name, schema in INPUT_SCHEMAS.items()
        }
        for schema in INPUT_SCHEMAS.values():
            for _dotted, spec in iter_leaves(schema):
                getattr(dut, spec.pin).AsRiseWrite()
        self.reset_pin.AsRiseWrite()
        self.last_inputs = CycleInputs()
        self._started = False

    # -- encoding -----------------------------------------------------------

    def encode(self, inputs: CycleInputs) -> dict[str, dict[str, Any]]:
        payload = copy.deepcopy(self._idle)

        if inputs.s4 is not None:
            s4: AllocS4 = inputs.s4
            payload["s4"].update(
                {
                    "valid": 1,
                    "state_w_datRsp": s4.state_w_datRsp,
                    "state_w_snpRsp": s4.state_w_snpRsp,
                    "state_w_compack": s4.state_w_compack,
                    "state_w_comp": s4.state_w_comp,
                    "is_miss": s4.is_miss,
                    "task": s4.task.as_port_fields(),
                }
            )
        if inputs.s6 is not None:
            s6: AllocS6 = inputs.s6
            payload["s6"].update(
                {
                    "valid": 1,
                    "state_w_snpRsp": s6.state_w_snpRsp,
                    "data_0": s6.data_0,
                    "data_1": s6.data_1,
                    "task": s6.task.as_port_fields(),
                }
            )
        if inputs.snRxdat is not None:
            ev: SnRxdat = inputs.snRxdat
            payload["snRxdat"].update(
                {
                    "valid": 1,
                    "txnID": ev.txnID,
                    "opcode": ev.opcode,
                    "dataID": ev.dataID,
                    "data": ev.data,
                }
            )
        if inputs.snRxrsp is not None:
            ev = inputs.snRxrsp
            payload["snRxrsp"].update(
                {"valid": 1, "txnID": ev.txnID, "opcode": ev.opcode}
            )
        if inputs.bypass0 is not None:
            ev: Bypass0 = inputs.bypass0
            payload["bypass0"].update(
                {"valid": 1, "txnID": ev.txnID, "opcode": ev.opcode, "data": ev.data}
            )
        if inputs.bypass1 is not None:
            ev: Bypass1 = inputs.bypass1
            payload["bypass1"].update(
                {
                    "valid": 1,
                    "txnID": ev.txnID,
                    "opcode": ev.opcode,
                    "dataID": ev.dataID,
                    "data": ev.data,
                }
            )
        if inputs.rnRxdat is not None:
            ev: RnRxdat = inputs.rnRxdat
            payload["rnRxdat"].update(
                {
                    "valid": 1,
                    "txnID": ev.txnID,
                    "opcode": ev.opcode,
                    "resp": ev.resp,
                    "srcID": ev.srcID,
                    "dataID": ev.dataID,
                    "data": ev.data,
                }
            )
        if inputs.rnRxrsp is not None:
            ev: RnRxrsp = inputs.rnRxrsp
            payload["rnRxrsp"].update(
                {"valid": 1, "txnID": ev.txnID, "opcode": ev.opcode, "srcID": ev.srcID}
            )
        ready: ReadyLevels = inputs.ready
        payload["ready"].update(
            {
                "txrsp": ready.txrsp,
                "txdat": ready.txdat,
                "urgentRead": ready.urgentRead,
            }
        )
        return payload

    # -- driving ------------------------------------------------------------

    def drive(self, inputs: CycleInputs) -> None:
        """Stage all input pins for the next rising edge."""
        payload = self.encode(inputs)
        for channel, value in payload.items():
            self.channels[channel].drive(value)
        self.last_inputs = inputs
        self._started = True

    def drive_reset(self, level: int) -> None:
        if level not in (0, 1):
            raise ValueError(f"reset level must be 0 or 1, got {level!r}")
        self.reset_pin.Set(int(level))

    def quiesce(self) -> None:
        """Return every input to idle and release reset."""
        self.drive(CycleInputs())
        self.drive_reset(0)

    @property
    def started(self) -> bool:
        return self._started
