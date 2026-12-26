"""Independent oracle, direct comparison and bounded completion obligations.

The oracle is built only from verification-side inputs and environment-side
L2 response records (never from DUT internal state or DUT output feedback):
* `IndependentByteMemory` models a 64-byte line byte array updated by
  legal store requests and by actual L2 GrantData beats supplied by the
  environment peer.
* `DCacheChecker` uses Toffee `Scoreboard.check(expected=..., actual=...) `
  for field-level comparisons and tracks per-UID offered/accepted/completed/
  cancelled/outstanding obligations with a bounded `finish`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import Scoreboard

from transactions import TransactionError


def _logic_known(value: Any) -> bool:
    known = getattr(value, "is_known", None)
    if known is not None:
        return bool(known)
    return int(getattr(value, "x_mask", 0)) == 0


def _logic_value(value: Any) -> int:
    raw = getattr(value, "value", value)
    return int(raw)

__all__ = [
    "CheckerError",
    "ObligationError",
    "IndependentByteMemory",
    "DCacheChecker",
    "IDLE_OUTPUT_ZERO_PINS",
]


class CheckerError(AssertionError):
    """A checker or oracle obligation failed."""


class ObligationError(CheckerError):
    """A bounded completion obligation was not settled."""


# Independent property O-NONX: after reset with idle inputs these public
# valid/event outputs must be deasserted (no spurious completion/error event).
IDLE_OUTPUT_ZERO_PINS = (
    "io_lsu_loadWakeup_0_valid",
    "io_lsu_loadWakeup_1_valid",
    "io_lsu_store_main_pipe_hit_resp_valid",
    "io_lsu_store_replay_resp_valid",
    "io_lsu_atomics_resp_valid",
    "io_lsu_release_valid",
    "io_error_valid",
    "io_cmoOpResp_valid",
    "io_sms_agt_evict_req_valid",
    "io_l1Miss",
    "auto_client_nodes_out_0_a_valid",
    "auto_client_nodes_out_0_c_valid",
    "auto_client_nodes_out_0_e_valid",
    "auto_client_nodes_out_1_a_valid",
    "auto_client_nodes_out_1_c_valid",
    "auto_client_nodes_out_1_e_valid",
    "auto_spec_fabric_source_out_candidate_0_valid",
    "auto_spec_fabric_source_out_candidate_1_valid",
    "auto_spec_fabric_source_out_candidate_2_valid",
    "auto_spec_fabric_source_out_resolve_0_valid",
    "auto_spec_fabric_source_out_resolve_1_valid",
    "auto_spec_fabric_source_out_resolve_2_valid",
)


class IndependentByteMemory:
    """Independent 64B-line byte model updated only from input/peer records."""

    def __init__(self, line_bytes: int = 64, fill: int = 0) -> None:
        if line_bytes != 64:
            raise ValueError("DCache candidate geometry uses 64-byte lines")
        self.line_bytes = line_bytes
        self.fill = fill & 0xFF
        self._lines: dict[int, bytearray] = {}

    @staticmethod
    def line_address(address: int) -> int:
        return address & ~0x3F

    def _line(self, address: int) -> bytearray:
        line_addr = self.line_address(address)
        line = self._lines.get(line_addr)
        if line is None:
            line = bytearray([self.fill] * self.line_bytes)
            self._lines[line_addr] = line
        return line

    def write_line(self, line_address: int, data512: int) -> None:
        """Install a full 64B line from two 256-bit L2 GrantData beats."""

        line = self._line(line_address)
        for index in range(self.line_bytes):
            line[index] = (data512 >> (8 * index)) & 0xFF

    def apply_store(self, addr: int, data512: int, mask64: int) -> None:
        """Apply a legal 64-bit byte mask store to the independent line."""

        if mask64 < 0 or mask64 >= (1 << 64):
            raise TransactionError("store mask must be 64-bit")
        if data512 < 0 or data512 >= (1 << 512):
            raise TransactionError("store data must be 512-bit")
        line = self._line(addr)
        base = addr & 0x3F
        for index in range(self.line_bytes):
            if (mask64 >> index) & 1:
                pos = (base + index) % self.line_bytes
                line[pos] = (data512 >> (8 * index)) & 0xFF

    def read_window(self, address: int, width_bytes: int = 16) -> int:
        """Return the little-endian byte window starting at address."""

        if width_bytes <= 0 or width_bytes > self.line_bytes:
            raise ValueError("invalid window width")
        line = self._line(address)
        base = address & 0x3F
        value = 0
        for index in range(width_bytes):
            value |= line[(base + index) % self.line_bytes] << (8 * index)
        return value

    def read_aligned_window(self, address: int, width_bytes: int = 16) -> int:
        """Return the 16-byte-aligned load response window (DC-R-003).

        The response data port carries a 16-byte-aligned window; mask bits map
        to byte lanes of that aligned window, not to an unaligned start.
        """

        if width_bytes <= 0 or width_bytes > self.line_bytes:
            raise ValueError("invalid window width")
        aligned = address & ~0xF
        return self.read_window(aligned, width_bytes)

    def mask_window(self, window_value: int, mask16: int) -> int:
        """Apply a 16-bit byte mask to a 16-byte window value."""

        if mask16 < 0 or mask16 >= (1 << 16):
            raise TransactionError("load mask must be 16-bit")
        out = 0
        for index in range(16):
            if (mask16 >> index) & 1:
                byte = (window_value >> (8 * index)) & 0xFF
                out |= byte << (8 * index)
        return out


@dataclass
class Obligation:
    uid: Any
    kind: str
    state: str = "offered"
    accepted_cycle: int | None = None
    completed_cycle: int | None = None
    detail: str = ""


class DCacheChecker:
    """Field comparison, independent byte oracle and per-UID obligations."""

    def __init__(self, name: str = "dcache") -> None:
        self.scoreboard = Scoreboard(name)
        self.memory = IndependentByteMemory()
        self._obligations: dict[Any, Obligation] = {}
        self.offered_count = 0
        self.accepted_count = 0
        self.responded_count = 0
        self.completed_count = 0
        self.cancelled_count = 0

    # -- direct field comparison -----------------------------------------
    def check_fields(
        self,
        snapshot: Any,
        expected: Mapping[str, int],
        *,
        context: str,
    ) -> None:
        """Compare expected integers with a snapshot's sampled pins."""

        actual: dict[str, int] = {}
        for name in expected:
            if name not in snapshot.values:
                raise CheckerError(f"{context}: snapshot has no pin {name!r}")
            sampled = snapshot.values[name]
            if not _logic_known(sampled):
                raise CheckerError(
                    f"{context}: pin {name} is unknown at cycle {snapshot.cycle}"
                )
            actual[name] = _logic_value(sampled)
        self.scoreboard.check(
            expected=dict(expected),
            actual=actual,
            context=None,
        )

    def check_snapshot_value(
        self, expected: Any, actual: Any, *, context: str = "compare"
    ) -> None:
        """Generic direct comparison used by negative-control self-tests."""

        self.scoreboard.check(expected=expected, actual=actual)

    def check_load_window(
        self,
        snapshot: Any,
        pin_name: str,
        *,
        address: int,
        mask16: int,
        context: str = "load-response",
    ) -> int:
        """Compare only mask-selected bytes of the 16B load response window.

        Expected bytes come only from the independent byte memory (updated by
        input history and environment GrantData).  Unselected bytes are
        don't-care per DC-R-003 and never enter the comparison.
        """

        if pin_name not in snapshot.values:
            raise CheckerError(f"{context}: snapshot has no pin {pin_name!r}")
        sampled = snapshot.values[pin_name]
        if not _logic_known(sampled):
            raise CheckerError(
                f"{context}: pin {pin_name} is unknown at cycle {snapshot.cycle}"
            )
        expected_window = self.memory.read_aligned_window(address, 16)
        expected_masked = self.memory.mask_window(expected_window, mask16)
        actual_masked = self.memory.mask_window(_logic_value(sampled), mask16)
        self.scoreboard.check(
            expected={"masked_window": expected_masked},
            actual={"masked_window": actual_masked},
        )
        return actual_masked

    def check_l2_a_request(
        self,
        observation: Any,
        request: Any,
        *,
        expected_opcode: int = 6,
        expected_size: int = 6,
        expected_channel: int | None = None,
        source_range: tuple[int, int] = (0, 15),
        context: str = "l2-a-request",
    ) -> None:
        """Compare an observed A-channel request to input history and O-TL.

        Opcode/size/source/channel rules are inferred candidates from the
        design spec; the address and identity come from the input request.
        """

        expected = {
            "opcode": int(expected_opcode),
            "size": int(expected_size),
            "address": int(request.vaddr) & ((1 << 48) - 1),
        }
        actual = {
            "opcode": int(observation.opcode),
            "size": int(observation.size),
            "address": int(observation.address),
        }
        if expected_channel is not None:
            expected["channel"] = int(expected_channel)
            actual["channel"] = int(observation.channel)
        self.scoreboard.check(expected=expected, actual=actual)
        low, high = source_range
        if not low <= int(observation.source) <= high:
            raise CheckerError(
                f"{context}: source {observation.source} is outside {low}..{high}"
            )

    # -- independent properties ------------------------------------------
    def check_outputs_known(self, snapshot: Any) -> None:
        from env.bundle import OUTPUT_OBSERVERS

        unknown = [
            name
            for name in OUTPUT_OBSERVERS
            if not _logic_known(snapshot.values[name])
        ]
        if unknown:
            raise CheckerError(
                "unknown (X/Z) bits on DUT outputs at cycle "
                f"{snapshot.cycle}: {', '.join(unknown[:8])}"
            )

    def check_reset_idle(self, snapshot: Any) -> None:
        """O-NONX: idle public outputs are known and no spurious event fires."""

        self.check_outputs_known(snapshot)
        actual = {name: _logic_value(snapshot.values[name]) for name in IDLE_OUTPUT_ZERO_PINS}
        expected = {name: 0 for name in IDLE_OUTPUT_ZERO_PINS}
        self.scoreboard.check(expected=expected, actual=actual)

    # -- per-UID obligation ledger ---------------------------------------
    def note_offered(self, uid: Any, kind: str) -> None:
        if uid in self._obligations:
            raise CheckerError(f"duplicate obligation uid {uid!r}")
        self._obligations[uid] = Obligation(uid=uid, kind=kind, state="offered")
        self.offered_count += 1

    def note_accepted(self, uid: Any, cycle: int) -> None:
        obligation = self._obligations.get(uid)
        if obligation is None:
            obligation = Obligation(uid=uid, kind="request", state="offered")
            self._obligations[uid] = obligation
            self.offered_count += 1
        if obligation.state != "offered":
            raise CheckerError(
                f"uid {uid!r} cannot be accepted from state {obligation.state}"
            )
        obligation.state = "accepted"
        obligation.accepted_cycle = int(cycle)
        self.accepted_count += 1

    def note_responded(self, uid: Any, cycle: int, detail: str = "") -> None:
        """Record that a response was actually observed and compared.

        This is distinct from acceptance (handshake) and completion (finish);
        a responded obligation is still outstanding until completed/cancelled.
        """

        obligation = self._obligations.get(uid)
        if obligation is None or obligation.state != "accepted":
            state = None if obligation is None else obligation.state
            raise CheckerError(
                f"uid {uid!r} cannot record response from state {state}"
            )
        obligation.state = "responded"
        obligation.detail = detail
        self.responded_count += 1

    def note_completed(self, uid: Any, cycle: int) -> None:
        obligation = self._obligations.get(uid)
        if obligation is None or obligation.state not in ("accepted", "responded"):
            state = None if obligation is None else obligation.state
            raise CheckerError(
                f"uid {uid!r} cannot complete from state {state}"
            )
        obligation.state = "completed"
        obligation.completed_cycle = int(cycle)
        self.completed_count += 1

    def note_cancelled(self, uid: Any, cycle: int, detail: str = "") -> None:
        obligation = self._obligations.get(uid)
        if obligation is None or obligation.state not in ("accepted", "responded"):
            state = None if obligation is None else obligation.state
            raise CheckerError(
                f"uid {uid!r} cannot cancel from state {state}"
            )
        obligation.state = "cancelled"
        obligation.completed_cycle = int(cycle)
        obligation.detail = detail
        self.cancelled_count += 1

    def outstanding(self) -> tuple[Any, ...]:
        return tuple(
            uid
            for uid, obligation in self._obligations.items()
            if obligation.state not in ("completed", "cancelled")
        )

    def status(self) -> dict[str, Any]:
        return {
            "offered": self.offered_count,
            "accepted": self.accepted_count,
            "responded": self.responded_count,
            "completed": self.completed_count,
            "cancelled": self.cancelled_count,
            "outstanding": self.outstanding(),
            "scoreboard": self.scoreboard.status,
        }

    def finish(self, *, timeout_cycles: int = 0, observe_cycles: int = 0) -> None:
        """Bounded completion check; never resets or fabricates responses."""

        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("finish cycle budgets must be nonnegative")
        pending = self.outstanding()
        if pending:
            raise ObligationError(
                f"unsettled accepted/offered obligations at finish: {pending!r}"
            )

    def reset_obligations(self) -> None:
        """Fresh per-test ledger; does not clear the independent memory."""

        self._obligations.clear()
        self.offered_count = 0
        self.accepted_count = 0
        self.responded_count = 0
        self.completed_count = 0
        self.cancelled_count = 0
