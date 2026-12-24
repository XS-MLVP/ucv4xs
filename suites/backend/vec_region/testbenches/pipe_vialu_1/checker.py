"""Environment-level independent checker for IssuePipeVialu_1.

This is the facility checker, not the full functional model.  It derives its
expectations from the *input* uop history and the accepted design rules, never
from live DUT output:

* R-RESPONSE constants: ``resp.is0.success`` and ``resp.is1.fail`` are always 0.
* R-RDADDR mapping: for each enabled vector lane ``ren`` follows ``vpRen_i`` and
  ``addr`` is ``psrc_i[6:0]``; V0/VL ``ren`` follow ``psrcV0_valid``/``psrcVl_valid``
  and ``addr`` their 5-bit ``*_bits``; robIdx/chanelIdx pass through unchanged.
* R-RDFAIL rule: ``RdFail & LdCancel`` blocks the read request for the resident
  uop (all ``ren`` low); the DUT's fail debit is sampled on the acceptance edge.

Per-identity obligations are kept as an offered/accepted/completed/cancelled
ledger keyed by robIdx identity so a test can assert conservation without
assuming completion where the contract does not guarantee it.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple


class CheckViolation(AssertionError):
    """A facility contract was violated by an observed DUT response."""


@dataclass(frozen=True)
class ExpectedReadRequest:
    """Independent expected is1 read request derived only from the offered uop."""

    vp_ren: Tuple[int, int, int]
    vp_addr: Tuple[int, int, int]
    identity: Tuple[int, int, int]
    chanel: int
    v0_ren: int
    v0_addr: int
    vl_ren: int
    vl_addr: int
    blocked: bool


def _identity(uop) -> Tuple[int, int, int, int]:
    return (
        int(getattr(uop, "robIdx_flag", 0)) & 1,
        int(getattr(uop, "robIdx_value", 0)) & 0xFF,
        int(getattr(uop, "robIdx_isFormer", 0)) & 1,
        int(getattr(uop, "chanelIdx", 0)) & 0x7,
    )


def _ex0_rob_idx(observation) -> Tuple[int, int]:
    return (
        int(observation.ex0_robIdx_flag) & 1,
        int(observation.ex0_robIdx_value) & 0xFF,
    )


@dataclass
class IssuePipeChecker:
    """Independent property/identity checker fed by the environment snapshots."""

    offered: List[Tuple[int, int, int, int]] = field(default_factory=list)
    accepted: List[Tuple[int, int, int, int]] = field(default_factory=list)
    completed: List[Tuple[int, int]] = field(default_factory=list)
    cancelled: List[Tuple[int, int, int, int]] = field(default_factory=list)
    violations: List[str] = field(default_factory=list)
    cycles: int = 0
    _completed_seen: set = field(default_factory=set)
    _last_ex0_key: Any = None

    # -- primitive checks -------------------------------------------------
    def _fail(self, message: str) -> None:
        self.violations.append(message)
        raise CheckViolation(message)

    def _expect_equal(self, label: str, actual: Any, expected: Any) -> None:
        if actual != expected:
            self._fail(f"{label}: observed {actual!r}, expected {expected!r}")

    def _check_response_constants(self, observation) -> None:
        self._expect_equal("R-RESPONSE is0.success", int(observation.is0_success), 0)
        self._expect_equal("R-RESPONSE is1.fail", int(observation.is1_fail), 0)

    # -- independent expected request (input history only) ----------------
    @staticmethod
    def expected_read_request(uop, *, rd_fail: int = 0, ld_cancel: int = 0) -> ExpectedReadRequest:
        """Derive the legal is1 read request from the offered uop alone.

        Never consults DUT output or internals. ``blocked`` is the R-RDFAIL
        ``RdFail & LdCancel`` rule; when blocked the request is expected absent.
        """
        blocked = bool(int(rd_fail) & int(ld_cancel))
        raw_ren = tuple(int(value) & 1 for value in getattr(uop, "vpRen", (0, 0, 0)))
        vp_ren = (0, 0, 0) if blocked else raw_ren
        psrc = tuple(int(value) for value in getattr(uop, "psrc", (0, 0, 0)))
        vp_addr = (0, 0, 0) if blocked else tuple(value & 0x7F for value in psrc)
        identity = (
            int(getattr(uop, "robIdx_flag", 0)) & 1,
            int(getattr(uop, "robIdx_value", 0)) & 0xFF,
            int(getattr(uop, "robIdx_isFormer", 0)) & 1,
        )
        chanel = int(getattr(uop, "chanelIdx", 0)) & 0x7
        v0_ren = 0 if blocked else int(getattr(uop, "psrcV0_valid", 0)) & 1
        vl_ren = 0 if blocked else int(getattr(uop, "psrcVl_valid", 0)) & 1
        v0_addr = (int(getattr(uop, "psrcV0_bits", 0)) & 0x1F) if v0_ren else 0
        vl_addr = (int(getattr(uop, "psrcVl_bits", 0)) & 0x1F) if vl_ren else 0
        return ExpectedReadRequest(
            vp_ren=vp_ren,
            vp_addr=vp_addr,
            identity=identity,
            chanel=chanel,
            v0_ren=v0_ren,
            v0_addr=v0_addr,
            vl_ren=vl_ren,
            vl_addr=vl_addr,
            blocked=blocked,
        )

    # -- dispatch / read-request check -----------------------------------
    def record_offer(self, uop, *, rd_fail: int = 0, ld_cancel: int = 0) -> bool:
        """Record request emission and expected acceptance; return blocked flag."""
        key = _identity(uop)
        blocked = bool(int(rd_fail) & int(ld_cancel))
        self.offered.append(key)
        if blocked:
            self.cancelled.append(key)
        else:
            self.accepted.append(key)
        return blocked

    def check_read_request(self, uop, observation, *, rd_fail: int = 0, ld_cancel: int = 0):
        """Compare the observed is1 read request against the independent expected."""
        self._check_response_constants(observation)
        expected = self.expected_read_request(uop, rd_fail=rd_fail, ld_cancel=ld_cancel)
        self._expect_equal("R-RDADDR vp ren", tuple(observation.vp_rd_ren), expected.vp_ren)

        observed_identity = tuple(tuple(int(v) for v in row) for row in observation.vp_rd_identity)
        observed_chanel = tuple(int(v) for v in observation.vp_rd_chanel)
        for lane, enabled in enumerate(expected.vp_ren):
            if not enabled:
                continue
            self._expect_equal(
                f"R-RDADDR vp{lane} addr", int(observation.vp_rd_addr[lane]), expected.vp_addr[lane]
            )
            self._expect_equal(
                f"R-RDADDR vp{lane} robIdx", observed_identity[lane], expected.identity
            )
            self._expect_equal(
                f"R-RDADDR vp{lane} chanelIdx", observed_chanel[lane], expected.chanel
            )

        self._expect_equal("R-RDADDR v0 ren", int(observation.v0_rd_ren), expected.v0_ren)
        self._expect_equal("R-RDADDR vl ren", int(observation.vl_rd_ren), expected.vl_ren)
        if expected.v0_ren:
            self._expect_equal("R-RDADDR v0 addr", int(observation.v0_rd_addr), expected.v0_addr)
        if expected.vl_ren:
            self._expect_equal("R-RDADDR vl addr", int(observation.vl_rd_addr), expected.vl_addr)
        return observation

    def check_dispatch(self, uop, observation, *, rd_fail: int = 0, ld_cancel: int = 0):
        """Backward-compatible one-shot check of offer plus read request."""
        self.check_read_request(uop, observation, rd_fail=rd_fail, ld_cancel=ld_cancel)
        self.record_offer(uop, rd_fail=rd_fail, ld_cancel=ld_cancel)
        return observation

    # -- per-cycle check --------------------------------------------------
    def observe_cycle(self, observation) -> None:
        self.cycles += 1
        self._check_response_constants(observation)
        if int(observation.ex0_valid):
            key = _ex0_rob_idx(observation)
            if key != self._last_ex0_key:
                self.record_completion(key)
            self._last_ex0_key = key
        else:
            self._last_ex0_key = None

    # -- obligations ------------------------------------------------------
    def record_completion(self, key) -> None:
        key = (int(key[0]) & 1, int(key[1]) & 0xFF)
        if key in self._completed_seen:
            self._fail(f"duplicate completion for identity {key}")
        self._completed_seen.add(key)
        self.completed.append(key)

    def record_cancel(self, key) -> None:
        """Settle an accepted obligation cancelled by a matching flush or reset.

        The caller only invokes this after it actually drove the cancelling
        flush/reset and observed that no completion was produced.  Moving the
        ledger entry from ``accepted`` to ``cancelled`` prevents ``finish`` from
        demanding a completion the contract says will never arrive; it does not
        turn a missing completion into a pass for scenarios that expect one.
        """
        flag = int(key[0]) & 1
        value = int(key[1]) & 0xFF
        for index, entry in enumerate(self.accepted):
            if (entry[0], entry[1]) == (flag, value):
                removed = self.accepted.pop(index)
                self.cancelled.append(removed)
                return
        raise CheckViolation(
            f"cannot cancel identity {(flag, value)}: not an accepted obligation"
        )

    def outstanding(self) -> List[Tuple[int, int, int, int]]:
        completed_ids = {(flag, value) for flag, value in self.completed}
        return [key for key in self.accepted if (key[0], key[1]) not in completed_ids]

    def finish(self) -> Dict[str, Any]:
        """Fail if an accepted uop was never completed; never invents responses."""
        remaining = self.outstanding()
        if remaining:
            self._fail(f"outstanding accepted uops without completion: {remaining}")
        return self.summary()

    def summary(self) -> Dict[str, Any]:
        return {
            "cycles": self.cycles,
            "offered": len(self.offered),
            "accepted": len(self.accepted),
            "completed": len(self.completed),
            "cancelled": len(self.cancelled),
            "outstanding": len(self.outstanding()),
            "violations": list(self.violations),
        }
