"""Independent checker and comparison path for DuplicatedTagArray.

The checker consumes immutable cycle snapshots from the monitor, feeds only
the sampled input fields into the independent model, and compares every
contract-relevant output through a Toffee Scoreboard in direct-check mode.
Non-accepted read cycles are never used as read-response evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from toffee import Scoreboard
from toffee.scoreboard import ScoreboardMismatch

from model import DuplicatedTagArrayModel, ModelExpectation
from transactions import CycleSnapshot, ReadRequest, ReadResponse


class CheckerIncompleteError(AssertionError):
    """Raised when the environment cannot close all transaction obligations."""


@dataclass(frozen=True, slots=True)
class CheckedCycle:
    """Result of checking one monitor snapshot.

    Distinguishes request emission (snapshot inputs), independent acceptance
    (accepted_reads / write_committed / mbist_captured), response return
    (read_responses on the following edge) and completion (env.finish()).
    """

    snapshot: CycleSnapshot
    expectation: ModelExpectation
    read_responses: tuple[ReadResponse, ...]

    @property
    def accepted_reads(self) -> tuple[ReadRequest, ...]:
        return self.expectation.accepted_reads

    @property
    def write_committed(self) -> bool:
        return self.expectation.write_committed

    @property
    def mbist_captured(self) -> bool:
        return self.expectation.mbist_captured


_INPUT_FIELDS = (
    "reset",
    "io_write_valid",
    "io_write_bits_idx",
    "io_write_bits_way_en",
    "io_write_bits_tag",
    "io_read_0_valid",
    "io_read_0_bits_idx",
    "io_read_1_valid",
    "io_read_1_bits_idx",
    "io_read_2_valid",
    "io_read_2_bits_idx",
    "io_read_3_valid",
    "io_read_3_bits_idx",
    "boreChildrenBd_bore_array",
    "boreChildrenBd_bore_all",
    "boreChildrenBd_bore_req",
    "boreChildrenBd_bore_writeen",
    "boreChildrenBd_bore_be",
    "boreChildrenBd_bore_addr",
    "boreChildrenBd_bore_indata",
    "boreChildrenBd_bore_readen",
    "boreChildrenBd_bore_addr_rd",
)

_DFT_CONTROL_FIELDS = tuple(
    (
        f"sigFromSrams_bore_{suffix}"
        if bank == 0
        else f"sigFromSrams_bore_{bank}_{suffix}"
    )
    for bank in range(8)
    for suffix in (
        "ram_hold",
        "ram_bypass",
        "ram_bp_clken",
        "ram_aux_clk",
        "ram_aux_ckbp",
        "ram_mcp_hold",
        "cgen",
    )
)


class DuplicatedTagArrayChecker:
    """Compare sampled DUT outputs with the independent model via Scoreboard."""

    def __init__(
        self,
        *,
        model: DuplicatedTagArrayModel | None = None,
        scoreboard: Scoreboard | None = None,
        coverage=None,
    ) -> None:
        self.model = model if model is not None else DuplicatedTagArrayModel()
        self.scoreboard = (
            scoreboard if scoreboard is not None else Scoreboard("DuplicatedTagArray")
        )
        self.coverage = coverage
        self.checked_cycles = 0
        self.accepted_read_count = 0
        self.checked_ack_count = 0
        self.checked_outdata_count = 0

    def _input_mapping(self, snapshot: CycleSnapshot) -> Mapping[str, int]:
        inputs = {}
        for name in _INPUT_FIELDS:
            inputs[name] = snapshot.field(name)
        for name in _DFT_CONTROL_FIELDS:
            value = snapshot.field(name)
            if value != 0:
                raise AssertionError(
                    f"functional-mode DFT control {name} must be 0, got {value}"
                )
        return inputs

    def _check(self, label: str, expected, actual) -> None:
        self.scoreboard.check(expected=expected, actual=actual)

    def on_snapshot(self, snapshot: CycleSnapshot) -> CheckedCycle:
        inputs = self._input_mapping(snapshot)
        expectation = self.model.step(inputs)

        # Ready is observed on every sampled rising edge and compared with
        # the independent reset/scan/write model.
        self._check("io_read_3_ready", expectation.ready, snapshot.ready)

        # MBIST ack is a single-cycle event; compare it on every edge.
        self._check("boreChildrenBd_bore_ack", expectation.ack, snapshot.mbist_ack)
        self.checked_ack_count += 1

        # outdata is compared when an MBIST read result becomes visible in
        # the selected bank; uninitialised/unselected cycles are not asserted.
        if expectation.outdata_valid:
            self._check(
                "boreChildrenBd_bore_outdata",
                expectation.outdata,
                snapshot.mbist_outdata,
            )
            self.checked_outdata_count += 1

        read_responses: list[ReadResponse] = []
        for port, (idx, expected_codewords) in expectation.read_responses.items():
            actual_codewords = snapshot.response(port)
            self._check(
                f"io_resp_{port}_0..3",
                expected_codewords,
                actual_codewords,
            )
            read_responses.append(
                ReadResponse(
                    port=port,
                    idx=idx,
                    cycle=snapshot.cycle,
                    codewords=actual_codewords,
                )
            )
            self.accepted_read_count += 1

        self.checked_cycles += 1
        if self.coverage is not None:
            # Sample formal functional coverage only after every comparison on
            # this snapshot passed the independent scoreboard.
            self.coverage.on_checked_cycle(snapshot, expectation)
        return CheckedCycle(
            snapshot=snapshot,
            expectation=expectation,
            read_responses=tuple(read_responses),
        )

    def finish(self) -> None:
        """Verify all checker obligations are closed without auto-completing."""
        obligations = self.model.pending_obligations()
        if not obligations.is_empty():
            raise CheckerIncompleteError(
                "outstanding transaction obligation(s): "
                + obligations.describe()
                + f" (req_reg={self.model.req_reg}, resp_reg={self.model.resp_reg})"
            )
        if self.scoreboard.status.failed:
            raise CheckerIncompleteError(
                f"scoreboard {self.scoreboard.name!r} recorded "
                f"{self.scoreboard.status.failed} failure(s)"
            )


__all__ = [
    "CheckedCycle",
    "CheckerIncompleteError",
    "DuplicatedTagArrayChecker",
    "ScoreboardMismatch",
]
