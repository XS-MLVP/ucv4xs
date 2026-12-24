"""Independent checker for FpRFReadArbiter's combinational interface.

The expected value is derived only from the request payloads the driver
offered and from the confirmed spec rules, never from DUT-internal state:

* pass-through: ``io_out_*`` valid equals the routed input valid and, when
  valid, every payload field equals the input payload (``#P-PASS``);
* acceptance: the 47 pass-through/unused input ``ready`` pins are constant 1
  (``#P-ACCEPT``, ``#P-UNUSED``);
* two-input arbitration: output valid equals ``valid0 | valid1``; with one
  valid input the output takes that input and both ``ready`` pins are 1; with
  two valid inputs exactly one ``ready`` is asserted and the output takes the
  input whose ``ready`` is asserted.  The uniqueness/consistency relation is
  checked here; which request is *older* is an independent age oracle owned by
  the reference-model stage, so this checker never claims age correctness.

The checker also compares the sampled input payload pins against the offered
values, so a broken driver wire fails at the same checkpoint instead of being
masked by an accidental output match.

A Toffee ``Scoreboard`` is intentionally not used here: this DUT has no
decoupled response channel (no output ``ready`` and no queued response), so
there is no accepted-request/response transfer to associate or drain.  The
same-cycle snapshot is the whole observable result, and it is evaluated
directly against the offer history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Tuple

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import PAYLOAD_FIELDS


class CheckerMismatch(AssertionError):
    """A checked field/relation disagreed with the independent expectation."""


def _base(name: str) -> str:
    for prefix in ("io_in_", "io_out_"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


@dataclass
class CheckStats:
    cycles: int = 0
    pass_checked: int = 0
    unused_ready_checked: int = 0
    arb_valid_checked: int = 0
    arb_single_checked: int = 0
    arb_dual_checked: int = 0
    arb_idle_checked: int = 0

    def as_dict(self) -> Dict[str, int]:
        return {
            "cycles": self.cycles,
            "pass_checked": self.pass_checked,
            "unused_ready_checked": self.unused_ready_checked,
            "arb_valid_checked": self.arb_valid_checked,
            "arb_single_checked": self.arb_single_checked,
            "arb_dual_checked": self.arb_dual_checked,
            "arb_idle_checked": self.arb_idle_checked,
        }


class FpRFReadArbiterChecker:
    """Compare one cycle snapshot against offered requests and spec rules."""

    def __init__(
        self,
        *,
        pass_routes: Iterable[Tuple[str, str]],
        arb_groups: Iterable[Tuple[str, str, str, str]],
        unused_inputs: Iterable[str],
    ) -> None:
        self.pass_routes: Tuple[Tuple[str, str], ...] = tuple(
            (_base(src), _base(dst)) for src, dst in pass_routes
        )
        self.arb_groups: Tuple[Tuple[str, str, str, str], ...] = tuple(
            (group, _base(ch0), _base(ch1), _base(out))
            for group, ch0, ch1, out in arb_groups
        )
        self.unused_inputs: Tuple[str, ...] = tuple(_base(ch) for ch in unused_inputs)
        self.stats = CheckStats()

    # -- public ------------------------------------------------------------
    def check_cycle(self, offered: Mapping[str, Mapping[str, int]], snapshot) -> None:
        self.stats.cycles += 1
        self._check_input_readback(offered, snapshot)
        self._check_pass_through(offered, snapshot)
        self._check_unused_ready(snapshot)
        self._check_arbitration(offered, snapshot)

    # -- checks ------------------------------------------------------------
    def _tick(self, snapshot) -> int:
        return getattr(snapshot, "tick", -1)

    def _check_input_readback(self, offered, snapshot) -> None:
        for channel, expected in offered.items():
            actual = snapshot.input_fields(channel)
            for name in PAYLOAD_FIELDS:
                if actual[name] != int(expected[name]):
                    raise CheckerMismatch(
                        f"tick={self._tick(snapshot)} input drive mismatch "
                        f"in_{channel}.{name}: offered={int(expected[name])} "
                        f"sampled={actual[name]}"
                    )

    def _check_pass_through(self, offered, snapshot) -> None:
        for src, dst in self.pass_routes:
            exp = offered[src]
            act = snapshot.output_fields(dst)
            if act["valid"] != int(exp["valid"]):
                raise CheckerMismatch(
                    f"tick={self._tick(snapshot)} pass route in_{src}->out_{dst} "
                    f"valid mismatch: expected={int(exp['valid'])} actual={act['valid']}"
                )
            if exp["valid"]:
                for name in PAYLOAD_FIELDS:
                    if act[name] != int(exp[name]):
                        raise CheckerMismatch(
                            f"tick={self._tick(snapshot)} pass route in_{src}->out_{dst} "
                            f"field {name}: expected={int(exp[name])} actual={act[name]}"
                        )
            if snapshot.input_ready(src) != 1:
                raise CheckerMismatch(
                    f"tick={self._tick(snapshot)} pass route in_{src} ready "
                    f"must be 1, actual={snapshot.input_ready(src)}"
                )
            self.stats.pass_checked += 1

    def _check_unused_ready(self, snapshot) -> None:
        for channel in self.unused_inputs:
            ready = snapshot.input_ready(channel)
            if ready != 1:
                raise CheckerMismatch(
                    f"tick={self._tick(snapshot)} unused in_{channel} ready "
                    f"must be 1, actual={ready}"
                )
            self.stats.unused_ready_checked += 1

    def _check_arbitration(self, offered, snapshot) -> None:
        for group, ch0, ch1, out in self.arb_groups:
            p0 = offered[ch0]
            p1 = offered[ch1]
            v0 = int(p0["valid"])
            v1 = int(p1["valid"])
            act = snapshot.output_fields(out)
            expected_valid = v0 | v1
            if act["valid"] != expected_valid:
                raise CheckerMismatch(
                    f"tick={self._tick(snapshot)} arb {group} out_{out} valid "
                    f"must be OR({v0},{v1})={expected_valid}, actual={act['valid']}"
                )
            r0 = snapshot.input_ready(ch0)
            r1 = snapshot.input_ready(ch1)
            self.stats.arb_valid_checked += 1

            if v0 and v1:
                self.stats.arb_dual_checked += 1
                if r0 + r1 != 1:
                    raise CheckerMismatch(
                        f"tick={self._tick(snapshot)} arb {group} dual-valid must "
                        f"assert exactly one ready, actual ready=({r0},{r1})"
                    )
                selected = p0 if r0 else p1
                for name in PAYLOAD_FIELDS:
                    if act[name] != int(selected[name]):
                        raise CheckerMismatch(
                            f"tick={self._tick(snapshot)} arb {group} out_{out} "
                            f"field {name}: selected-input={int(selected[name])} "
                            f"actual={act[name]}"
                        )
            elif v0 or v1:
                self.stats.arb_single_checked += 1
                if r0 != 1 or r1 != 1:
                    raise CheckerMismatch(
                        f"tick={self._tick(snapshot)} arb {group} single-valid must "
                        f"keep both ready=1 (ready=!valid||selected), actual=({r0},{r1})"
                    )
                selected = p0 if v0 else p1
                for name in PAYLOAD_FIELDS:
                    if act[name] != int(selected[name]):
                        raise CheckerMismatch(
                            f"tick={self._tick(snapshot)} arb {group} out_{out} "
                            f"field {name}: valid-input={int(selected[name])} "
                            f"actual={act[name]}"
                        )
            else:
                self.stats.arb_idle_checked += 1
                if r0 != 1 or r1 != 1:
                    raise CheckerMismatch(
                        f"tick={self._tick(snapshot)} arb {group} idle must keep "
                        f"both ready=1, actual=({r0},{r1})"
                    )
                if act["valid"] != 0:
                    raise CheckerMismatch(
                        f"tick={self._tick(snapshot)} arb {group} idle out_{out} "
                        f"valid must be 0, actual={act['valid']}"
                    )

    def summary(self) -> Dict[str, int]:
        return self.stats.as_dict()
