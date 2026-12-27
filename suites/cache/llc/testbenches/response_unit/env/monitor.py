"""Same-cycle sampling monitor for every ResponseUnit output channel.

The monitor captures an immutable ``OutputSnapshot`` containing ``txrsp``,
``txdat``, ``urgentRead`` and all 16 ``respInfo`` views in one synchronous
callback, so downstream checks and coverage always consume one consistent
same-cycle view rather than rereading live pins at different moments.

Sampling phase: the callback fires on the rising clock edge *before* the DUT
registers update, so a snapshot describes the outputs the DUT presented during
the cycle that just ended.  Inputs driven ``AsRiseWrite`` are applied on that
same edge; a handshake therefore pairs this snapshot's ``valid`` with the
driver's ``ready`` for the edge.
"""

from __future__ import annotations

from typing import Any

from toffee import RisingEdge, SamplingMonitor

from .bundle import PortBinder
from .transactions import (
    OutputSnapshot,
    RespInfoOut,
    RespInfoSnapshot,
    TxdatOut,
    TxrspOut,
    UrgentOut,
)

_TXRSP_FIELDS = [
    "valid", "tgtID", "srcID", "txnID", "dbID", "chiOpcode", "resp",
    "fwdState", "pCrdType",
]
_TXDAT_FIELDS = [
    "valid", "tgtID", "srcID", "txnID", "homeNID", "dbID", "resp",
    "fwdState", "data_0", "data_1",
]
_URGENT_FIELDS = [
    "valid", "set", "bank", "tag", "tgtID", "srcID", "txnID", "pCrdType",
]
_SLOT_FIELDS = [
    "valid", "set", "tag", "opcode", "reqID", "w_snpRsp", "w_compdata",
    "w_compack", "is_miss",
]


def _read_fields(bundle_value: Any, names: list[str]) -> dict[str, int]:
    values: dict[str, int] = {}
    for name in names:
        values[name] = bundle_value[name].as_int()
    return values


class ResponseUnitMonitor:
    """Own the output Bundles and capture immutable per-edge snapshots."""

    def __init__(self, dut: Any, binder: PortBinder):
        self.dut = dut
        self.clock = dut.clock
        self.binder = binder
        self.txrsp_bundle = binder.bind_output("txrsp")
        self.txdat_bundle = binder.bind_output("txdat")
        self.urgent_bundle = binder.bind_output("urgentRead")
        self.respinfo_bundles = [
            binder.bind_output(f"respinfo_{index}") for index in range(16)
        ]
        self._widths: dict[str, int] = {}
        for channel in ["txrsp", "txdat", "urgentRead"] + [
            f"respinfo_{index}" for index in range(16)
        ]:
            for key, value in binder.actual_widths(channel).items():
                self._widths[f"{channel}.{key}"] = value
        self.sampling = SamplingMonitor(
            trigger=RisingEdge(self.clock),
            capture=self._on_rising_edge,
            delivery="latest",
            capacity=1,
        )
        self.latest: OutputSnapshot | None = None
        self.history: list[OutputSnapshot] = []
        self._edge = 0

    def _on_rising_edge(self, event: Any = None) -> OutputSnapshot:
        snapshot = self.sample_now(cycle=self._edge)
        self._edge += 1
        self.history.append(snapshot)
        return snapshot

    def sample_now(self, *, cycle: int | None = None) -> OutputSnapshot:
        """Read every output channel in one synchronous pass.

        This does not advance time or record history, so callers may use it
        for ad-hoc observation; edge-driven captures go through
        ``_on_rising_edge``.
        """
        txrsp_vals = _read_fields(self.txrsp_bundle.sample(), _TXRSP_FIELDS)
        txdat_vals = _read_fields(self.txdat_bundle.sample(), _TXDAT_FIELDS)
        urgent_vals = _read_fields(self.urgent_bundle.sample(), _URGENT_FIELDS)

        slots: list[RespInfoOut] = []
        slot_widths: list[dict[str, int]] = []
        for index, bundle in enumerate(self.respinfo_bundles):
            vals = _read_fields(bundle.sample(), _SLOT_FIELDS)
            slots.append(RespInfoOut(**vals))
            prefix = f"respinfo_{index}."
            slot_widths.append(
                {name: self._widths[prefix + name] for name in _SLOT_FIELDS}
            )

        snapshot = OutputSnapshot(
            cycle=self._edge if cycle is None else cycle,
            txrsp=TxrspOut(**txrsp_vals),
            txdat=TxdatOut(**txdat_vals),
            urgentRead=UrgentOut(**urgent_vals),
            respinfo=RespInfoSnapshot(
                slots=tuple(slots), slot_widths=tuple(slot_widths)
            ),
            widths=dict(self._widths),
        )
        self.latest = snapshot
        return snapshot
