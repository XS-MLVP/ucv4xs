"""Independent checker for FusionDecoder cycle observations.

The checker owns its expected values and structural properties.  It never reads
the DUT to create an expected value.  ``reached`` counts observed cycles,
``checked`` counts performed comparisons, and ``finish`` settles the declared
completion obligations without inventing responses or resetting the DUT.
"""

from __future__ import annotations

from typing import Mapping

from toffee import Scoreboard


def _project(actual, expected):
    if isinstance(expected, Mapping):
        if not isinstance(actual, Mapping):
            raise AssertionError(f"expected mapping but actual is {type(actual).__name__}")
        projected = {}
        for key, child in expected.items():
            if key not in actual:
                raise AssertionError(f"actual snapshot is missing field {key!r}")
            projected[key] = _project(actual[key], child)
        return projected
    return actual


class FusionDecoderChecker:
    def __init__(self) -> None:
        self.board = Scoreboard("fusiondecoder.cycle", max_differences=20)
        self.reached = 0
        self.checked = 0
        self.accepted = 0
        self.reset_high_cycles = 0
        self.reset_release_seen = False
        self.last_snapshot = None
        self._expected_cycles = None
        self._expected_accepted = None
        self._require_reset = False

        self.offered = 0
        self.transactions_accepted = 0
        self.transactions_rejected = 0
        self.completed = 0
        self.outstanding = {}
        self._expected_offered = None
        self._expected_transactions_accepted = None
        self._expected_completed = None

    def expect_cycles(self, count: int) -> None:
        if count <= 0:
            raise ValueError("expected cycle count must be positive")
        self._expected_cycles = count

    def expect_accepted(self, count: int) -> None:
        if count < 0:
            raise ValueError("expected accepted count cannot be negative")
        self._expected_accepted = count

    def expect_offered(self, count: int) -> None:
        if count < 0:
            raise ValueError("expected offered count cannot be negative")
        self._expected_offered = count

    def expect_transactions_accepted(self, count: int) -> None:
        if count < 0:
            raise ValueError("expected transaction accepted count cannot be negative")
        self._expected_transactions_accepted = count

    def expect_completed(self, count: int) -> None:
        if count < 0:
            raise ValueError("expected completed count cannot be negative")
        self._expected_completed = count

    def require_reset_release(self) -> None:
        self._require_reset = True

    def record_offer(self, uid: int, pair: int) -> None:
        """Record request emission; acceptance and response stay outstanding."""

        if uid in self.outstanding:
            raise AssertionError(f"duplicate transaction uid={uid}")
        self.offered += 1
        self.outstanding[uid] = pair

    def record_accept(self, uid: int) -> None:
        """Record a real acceptance edge; the response is still outstanding."""

        if uid not in self.outstanding:
            raise AssertionError(f"acceptance for unknown transaction uid={uid}")
        self.transactions_accepted += 1

    def record_reject(self, uid: int) -> None:
        """Record a legal wait/rejection; no response obligation remains."""

        if uid not in self.outstanding:
            raise AssertionError(f"rejection for unknown transaction uid={uid}")
        self.transactions_rejected += 1
        del self.outstanding[uid]

    def record_complete(self, uid: int) -> None:
        """Settle the one-response obligation of an accepted transaction."""

        if uid not in self.outstanding:
            raise AssertionError(f"completion for unknown transaction uid={uid}")
        self.completed += 1
        del self.outstanding[uid]

    def observe(self, snapshot, *, accepted_pairs=(), reset_high=False) -> None:
        self.reached += 1
        self.last_snapshot = snapshot
        self.accepted += len(accepted_pairs)

        if reset_high:
            self.reset_high_cycles += 1
        elif self.reset_high_cycles:
            self.reset_release_seen = True

        self._check_properties(snapshot, reset_high=reset_high)

    def _check_properties(self, snapshot, *, reset_high=False) -> None:
        clear = snapshot.outputs["clear"]
        out = snapshot.outputs["out"]
        info = snapshot.outputs["info"]

        for slot in range(7):
            expected_valid = int(clear[f"clear{slot + 1}"])
            actual_valid = int(out[f"out{slot}"]["valid"])
            self.checked += 1
            if actual_valid != expected_valid:
                raise AssertionError(
                    f"R-CLEAR property failed at tick={snapshot.tick} slot={slot}: "
                    f"out_valid={actual_valid}, clear.slot{slot + 1}={expected_valid}"
                )

            payload = out[f"out{slot}"]
            self.checked += 1
            if int(payload["fuOpType_bits"]) >> 7:
                raise AssertionError(
                    f"R-REPLACE-FUOPTYPE high5 property failed at tick={snapshot.tick} "
                    f"slot={slot}: fuOpType_bits=0x{int(payload['fuOpType_bits']):03x}"
                )
            self.checked += 1
            if int(payload["lsrc2_bits"]) >> 5:
                raise AssertionError(
                    f"R-REPLACE-LSRC2 zero-extension property failed at tick={snapshot.tick} "
                    f"slot={slot}: lsrc2_bits=0x{int(payload['lsrc2_bits']):02x}"
                )
            self.checked += 1
            if int(payload["selImm_valid"]) != int(payload["imm_valid"]):
                raise AssertionError(
                    f"R-REPLACE-IMM agreement property failed at tick={snapshot.tick} "
                    f"slot={slot}: selImm_valid={payload['selImm_valid']}, imm_valid={payload['imm_valid']}"
                )
            self.checked += 1
            sel_imm_valid = int(payload["selImm_valid"])
            sel_imm_bits = int(payload["selImm_bits"])
            if sel_imm_valid == 0 and sel_imm_bits != 0:
                raise AssertionError(
                    f"R-REPLACE-IMM zero property failed at tick={snapshot.tick} "
                    f"slot={slot}: selImm_valid=0 but selImm_bits=0x{sel_imm_bits:x}"
                )
            if sel_imm_valid == 1 and sel_imm_bits != 0xE:
                raise AssertionError(
                    f"R-REPLACE-IMM encoding property failed at tick={snapshot.tick} "
                    f"slot={slot}: selImm_valid=1 but selImm_bits=0x{sel_imm_bits:x}"
                )
            self.checked += 1
            imm_valid = int(payload["imm_valid"])
            imm_bits = int(payload["imm_bits"])
            if imm_valid == 0 and imm_bits != 0:
                raise AssertionError(
                    f"R-REPLACE-IMM zero property failed at tick={snapshot.tick} "
                    f"slot={slot}: imm_valid=0 but imm_bits=0x{imm_bits:08x}"
                )

            source = info[f"info{slot}"]
            source_count = (
                int(source["rs2FromRs1"])
                + int(source["rs2FromRs2"])
                + int(source["rs2FromZero"])
            )
            self.checked += 1
            if int(payload["valid"]) and source_count > 1:
                raise AssertionError(
                    f"R-RS2 mutual-exclusion property failed at tick={snapshot.tick} "
                    f"slot={slot}: {source_count} source flags set"
                )

        if reset_high:
            self.checked += 1
            if snapshot.clear_vector() != 0:
                raise AssertionError(
                    f"R-RESET property failed at tick={snapshot.tick}: "
                    f"reset high but clear_vector=0x{snapshot.clear_vector():02x}"
                )
            self.checked += 1
            if snapshot.out_valid_vector() != 0:
                raise AssertionError(
                    f"R-RESET property failed at tick={snapshot.tick}: "
                    f"reset high but out_valid_vector=0x{snapshot.out_valid_vector():02x}"
                )

    def check_expected(self, expected: Mapping, actual: Mapping) -> None:
        projected = _project(actual, expected)
        self.checked += 1
        self.board.check(expected=expected, actual=projected)

    def finish(self) -> None:
        if self.reached == 0:
            raise AssertionError("checker reached no cycle observations")
        if self.checked == 0:
            raise AssertionError("checker performed no comparisons")
        if self._expected_cycles is not None and self.reached != self._expected_cycles:
            raise AssertionError(
                f"completion obligation failed: reached={self.reached}, "
                f"expected_cycles={self._expected_cycles}"
            )
        if self._expected_accepted is not None and self.accepted != self._expected_accepted:
            raise AssertionError(
                f"completion obligation failed: accepted={self.accepted}, "
                f"expected_accepted={self._expected_accepted}"
            )
        if self._require_reset and not (self.reset_high_cycles and self.reset_release_seen):
            raise AssertionError(
                "completion obligation failed: reset high and release were not both observed"
            )
        if self.outstanding:
            raise AssertionError(
                "completion obligation failed: offered transactions are not settled: "
                f"outstanding={sorted(self.outstanding)}"
            )
        if self._expected_offered is not None and self.offered != self._expected_offered:
            raise AssertionError(
                f"completion obligation failed: offered={self.offered}, "
                f"expected_offered={self._expected_offered}"
            )
        if (
            self._expected_transactions_accepted is not None
            and self.transactions_accepted != self._expected_transactions_accepted
        ):
            raise AssertionError(
                "completion obligation failed: "
                f"transactions_accepted={self.transactions_accepted}, "
                f"expected_transactions_accepted={self._expected_transactions_accepted}"
            )
        if self._expected_completed is not None and self.completed != self._expected_completed:
            raise AssertionError(
                f"completion obligation failed: completed={self.completed}, "
                f"expected_completed={self._expected_completed}"
            )
        if self.offered and self.completed != self.transactions_accepted:
            raise AssertionError(
                "completion obligation failed: accepted transactions without a response: "
                f"accepted={self.transactions_accepted}, completed={self.completed}"
            )
