"""Independent checker/model for the IssuePipeFaluFmulFcvtFcmp environment.

The environment drives ``in_*`` inputs from a recorded request history and the
checker compares the observed ``out_*`` channels against expectations derived
only from that history and the confirmed specification rules.  It never reads a
DUT output to build an expected value.

Scope of this stage (facility interaction/comparison chain, not numeric DUT
proof):

* dispatch identity: ``out_ex0_bits_ctrl_*`` (robIdx/fuType/opcode/latency/frm/
  pdest) must equal the offered request;
* bypass controls: ``out_ex0_bits_bypassCtrl_fpRen/bypassDelay/bypassSource``
  must equal the offered request, and ``out_ex0_bits_data_src_0..2`` must equal
  the driven ``in_is1FpRdDataNext_*_data``.  The top level hardwires
  ``ex0Next_bits_data_src_* = in_is1FpRdDataNext_*_data``
  (IssuePipeFaluFmulFcvtFcmp.sv:297-299), so the *selected* operand is not an
  exported top-level output: the P-BYPASS mux result lives inside FEX0 and stays
  an observation gap (O-BYPASS-OBS).  :func:`bypass_select` encodes the confirmed
  P-BYPASS rule but is not asserted against this port;
* writeback identity: every offered robIdx must complete exactly once on
  ``out_robWbNext`` with ``fp/gp`` write-enable matching the request.

Numeric ALU/FCVT/FCMP data and fflags are *not* checked here; they need an
independent IEEE-754/ISA model (later stage) and must not be judged from a bin or
the RTL.  Response bits carry no robIdx (O-RESP-ID), so they are only tallied,
never used to infer identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: SPEC: P-BYPASS.  ``bypassDelay`` MSB (bit 1) or ``fpRen=0`` selects the
#: register-file read; otherwise delay==0 selects ``fpWbNext`` and delay==1
#: selects ``fpWb0``.  This is an independent formula, not copied from RTL.
def bypass_select(fp_ren: int, bypass_delay: int, fp_rd_data: int,
                  fp_wb_next: int, fp_wb0: int) -> int:
    if not fp_ren or (bypass_delay & 0b10):
        return fp_rd_data
    if bypass_delay == 0:
        return fp_wb_next
    if bypass_delay == 1:
        return fp_wb0
    raise ValueError(f"illegal bypassDelay {bypass_delay}")


@dataclass
class UopOffer:
    """A request actually driven into ``in_is0Next`` this run."""

    tag: int
    rob_flag: int
    rob_value: int
    rob_is_former: int
    fu_type: int
    opcode: int
    latency: int
    frm: int
    live_frm: int
    pdest: int
    fp_wen: int
    gp_wen: int
    fp_ren: tuple[int, int, int]
    bypass_delay: tuple[int, int, int]
    bypass_source: tuple[int, int, int]
    fp_rd_data: tuple[int, int, int]
    fp_wb_next: tuple[int, int, int]
    fp_wb0: tuple[int, int, int]
    accepted: bool = False
    accept_tick: int | None = None
    ex0_seen: bool = False
    wb_seen: bool = False

    @property
    def rob_key(self) -> tuple[int, int, int]:
        return (self.rob_flag, self.rob_value, self.rob_is_former)

    def expected_frm(self) -> int:
        return self.live_frm if self.frm == 0b111 else self.frm


@dataclass
class Snapshot:
    """One immutable rising-edge snapshot of the observed channels."""

    tick: int
    channels: dict[str, dict[str, int]]

    def channel(self, name: str) -> dict[str, int]:
        return self.channels[name]


@dataclass
class ResponseEvent:
    """One observed response-group event (no robIdx/pdest; O-RESP-ID)."""

    tick: int
    stage: str
    success: int
    fail: int
    src_cancel: tuple[int, int, int]


@dataclass
class WritebackEvent:
    """One observed ``out_*WbNext`` writeback joined by robIdx on the edge."""

    tick: int
    rob_key: tuple[int, int, int]
    fp_wen: int
    gp_wen: int
    fp_pdest: int
    gp_pdest: int
    fp_data: int
    gp_data: int
    fflags: int


class CheckerError(AssertionError):
    """A real comparison or completion failure."""


@dataclass
class CheckerReport:
    offers: int = 0
    ex0_checked: int = 0
    writeback_checked: int = 0
    success_events: int = 0
    fail_events: int = 0
    notes: list[str] = field(default_factory=list)


class IndependentChecker:
    """Compare observed channels with history-derived expectations."""

    def __init__(self) -> None:
        self.offers: list[UopOffer] = []
        self._next_tag = 0
        self.report = CheckerReport()
        self._pending_ex0: dict[tuple[int, int, int], list[UopOffer]] = {}
        self._pending_wb: dict[tuple[int, int, int], list[UopOffer]] = {}

    # -- request history ---------------------------------------------------
    def record_offer(self, **fields) -> UopOffer:
        offer = UopOffer(tag=self._next_tag, **fields)
        self._next_tag += 1
        self.offers.append(offer)
        self._pending_ex0.setdefault(offer.rob_key, []).append(offer)
        self._pending_wb.setdefault(offer.rob_key, []).append(offer)
        self.report.offers += 1
        return offer

    def mark_accepted(self, offer: UopOffer, tick: int | None = None) -> None:
        """Record the single-cycle accept event for an already driven request.

        There is no ``ready`` on this DUT: a request is accepted only at a
        rising edge where ``in_is0Next_valid`` was asserted and no matching
        flush applies.  The issue driver asserts valid for exactly one edge, so
        the environment calls this after that edge; a second call is an error.
        """
        if offer.accepted:
            raise CheckerError(f"request {offer.rob_key} accepted twice")
        offer.accepted = True
        offer.accept_tick = tick

    # -- observation -------------------------------------------------------
    def observe(self, snapshot: Snapshot) -> None:
        ex0 = snapshot.channel("ex0")
        if ex0.get("out_ex0_valid"):
            self._check_ex0(ex0)
        wb = snapshot.channel("writeback")
        if wb.get("out_robWbNext_valid"):
            self._check_writeback(wb)
        resp = snapshot.channel("response")
        if resp.get("out_ex0Resp_success"):
            self.report.success_events += 1
        if resp.get("out_ex0Resp_fail"):
            self.report.fail_events += 1

    def _take(self, pending, key, *, what: str) -> UopOffer:
        queue = pending.get(key)
        if not queue:
            raise CheckerError(
                f"{what}: robIdx {key} has no outstanding offered request"
            )
        return queue[0]

    def _check_ex0(self, ex0: dict[str, int]) -> None:
        key = (
            ex0["out_ex0_bits_ctrl_robIdx_flag"],
            ex0["out_ex0_bits_ctrl_robIdx_value"],
            ex0["out_ex0_bits_ctrl_robIdx_isFormer"],
        )
        offer = self._take(self._pending_ex0, key, what="ex0 dispatch")
        checks = {
            "fuType": offer.fu_type,
            "opcode": offer.opcode,
            "latency": offer.latency,
            "pdest": offer.pdest,
            "frm": offer.expected_frm(),
        }
        for field_name, expected in checks.items():
            actual = ex0[f"out_ex0_bits_ctrl_{field_name}"]
            if actual != expected:
                raise CheckerError(
                    f"ex0 dispatch robIdx {key}: ctrl.{field_name} "
                    f"expected {expected}, observed {actual}"
                )
        controls = (
            ("fpRen", offer.fp_ren,
             "out_ex0_bits_bypassCtrl_fpRen_{}"),
            ("bypassDelay", offer.bypass_delay,
             "out_ex0_bits_bypassCtrl_bypassDelay_{}"),
            ("bypassSource", offer.bypass_source,
             "out_ex0_bits_bypassCtrl_bypassSource_{}_idx"),
        )
        for field_name, expected, template in controls:
            for index in range(3):
                actual = ex0[template.format(index)]
                if actual != expected[index]:
                    raise CheckerError(
                        f"ex0 bypassCtrl robIdx {key}: "
                        f"{field_name}_{index} expected {expected[index]}, "
                        f"observed {actual}"
                    )
        # The exported top-level data_src is the is1 register-file read data,
        # not the FEX0 bypass-mux result (O-BYPASS-OBS gap).
        for index in range(3):
            actual = ex0[f"out_ex0_bits_data_src_{index}"]
            if actual != offer.fp_rd_data[index]:
                raise CheckerError(
                    f"ex0 data_src robIdx {key}: data_src_{index} is the is1 "
                    f"register-file read data; expected {offer.fp_rd_data[index]}, "
                    f"observed {actual} (bypass mux is inside FEX0, O-BYPASS-OBS)"
                )
        self._pending_ex0[key].pop(0)
        offer.ex0_seen = True
        self.report.ex0_checked += 1

    def _check_writeback(self, wb: dict[str, int]) -> None:
        key = (
            wb["out_robWbNext_bits_robIdx_flag"],
            wb["out_robWbNext_bits_robIdx_value"],
            wb["out_robWbNext_bits_robIdx_isFormer"],
        )
        offer = self._take(self._pending_wb, key, what="writeback")
        fp_wen = wb["out_fpWbNext_wen"]
        gp_wen = wb["out_gpWbNext_wen"]
        if fp_wen != offer.fp_wen:
            raise CheckerError(
                f"writeback robIdx {key}: fpWbNext_wen expected "
                f"{offer.fp_wen}, observed {fp_wen}"
            )
        if gp_wen != offer.gp_wen:
            raise CheckerError(
                f"writeback robIdx {key}: gpWbNext_wen expected "
                f"{offer.gp_wen}, observed {gp_wen}"
            )
        self._pending_wb[key].pop(0)
        offer.wb_seen = True
        self.report.writeback_checked += 1

    # -- completion --------------------------------------------------------
    def finalize(self, *, require_complete: bool = True) -> CheckerReport:
        if require_complete:
            never_accepted = [o for o in self.offers if not o.accepted]
            if never_accepted:
                raise CheckerError(
                    "driven requests were never accepted at a valid rising edge: "
                    f"{[o.rob_key for o in never_accepted]}"
                )
            missing_ex0 = [o for o in self.offers if not o.ex0_seen]
            missing_wb = [o for o in self.offers if not o.wb_seen]
            if missing_ex0:
                raise CheckerError(
                    "offered requests never reached ex0: "
                    f"{[o.rob_key for o in missing_ex0]}"
                )
            if missing_wb:
                raise CheckerError(
                    "offered requests never completed writeback: "
                    f"{[o.rob_key for o in missing_wb]}"
                )
        return self.report
