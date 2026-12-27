"""DataStorage functional reach coverage and its monitor interface.

The design IDs and S-* scenarios below refer to docs/spec/design/data_storage.md
and docs/spec/verification/data_storage.md. The latter's behavior_matrix owns
the result status and the close conditions. No hit implies a comparison or PASS.
Groups use Toffee's default 100% goals. Bounded combinations use joint bins
so only the explicitly planned combinations enter the denominator.
"""

from collections.abc import Hashable
from dataclasses import dataclass
from enum import Enum
from itertools import product

from toffee import Bin, CoverGroupDef, CoverPointDef


def _point(name, checkpoint, trace, labels):
    return CoverPointDef(
        name, {label: Bin.values(label) for label in labels},
        description=f"{checkpoint} | {trace}",
    )


def _joint(*axes):
    return tuple(".".join(map(str, combination)) for combination in product(*axes))


_BANKS = range(2)
_SLICES = range(8)
_OPS = ("read", "write")
_STATES = ("blocked", "clock_only", "read", "write")
_BOUNDARIES = ("low", "interior", "high")

GROUP_DEFS = (
    CoverGroupDef("G-INGRESS", (
        _point("qualifier", "C-INGRESS-QUAL", "P-INGRESS S-INGRESS-QUAL S-INGRESS-MIXED",
               ("idle", "valid_only", "en_only", "accepted")),
        _point("bank_operation", "C-INGRESS-QUAL", "S-INGRESS-QUAL", _joint(_BANKS, _OPS)),
        _point("target_address", "C-INGRESS-ADDR", "S-INGRESS-ADDR",
               _joint(_BANKS, _BOUNDARIES)),
        _point("way_set_boundaries", "C-INGRESS-ADDR", "S-INGRESS-ADDR",
               _joint(("way0", "way7"), ("set0", "set_last"), _BANKS)),
    )),
    CoverGroupDef("G-MCP2", (
        _point("expiration", "C-HOLD-LIFETIME", "P-HOLD S-HOLD-EXPIRY", _joint(_BANKS, _OPS)),
        _point("priority", "C-HOLD-PRIORITY", "S-HOLD-ALTERNATE S-HOLD-SAME-BANK",
               _joint(("alternate", "same_bank_diagnostic"), _BANKS, _OPS, _OPS)),
    )),
    CoverGroupDef("G-STORAGE", (
        _point("write_slice", "C-STORAGE-COMMIT", "P-STORAGE S-STORAGE-COMMIT",
               _joint(_SLICES, ("write",))),
        _point("hold_reissue", "C-STORAGE-HOLD", "S-STORAGE-HOLD",
               _joint(_SLICES, ("held", "explicit_reissue"))),
    )),
    CoverGroupDef("G-READ-WINDOW", (
        _point("selected_read", "C-READ-WINDOW", "P-READ S-READ-WINDOW",
               _joint(_BANKS, ("isolated", "alternating"))),
        _point("zero_and_empty", "C-READ-EMPTY", "S-READ-EMPTY",
               ("selected_zero", "selected_nonzero", "idle_empty", "write_empty")),
        _point("hazard", "C-READ-HAZARD", "S-READ-HAZARD",
               _joint(_BANKS, ("blocked_slice", "overtaken_by_read", "overtaken_by_write"))),
    )),
    CoverGroupDef("G-ECC", (
        _point("clean_read", "C-ECC-CLEAN", "P-ECC S-ECC-CLEAN",
               _joint(_BANKS, ("zero", "nonzero"))),
    )),
    CoverGroupDef("G-MBIST-DISPATCH", (
        _point("ack_sample", "C-MBIST-ACK", "P-MBIST-SELECT S-MBIST-ACK",
               ("asserted", "held", "withdrawn")),
        _point("command_lifetime", "C-MBIST-ACK", "S-MBIST-ACK",
               _joint(_OPS, ("first", "extended", "expired", "refreshed"))),
        _point("single_select", "C-MBIST-SELECT", "S-MBIST-SELECT", _joint(_SLICES, ("single",))),
        _point("routing", "C-MBIST-SELECT", "S-MBIST-SELECT",
               ("miss_low", "miss_high", "miss_preserves_selection",
                "broadcast_selected", "broadcast_no_selection", "broadcast_no_req")),
    )),
    CoverGroupDef("G-MBIST-ACCESS", (
        _point("target_address", "C-MBIST-ADDR", "P-MBIST-TARGET S-MBIST-ADDRESS",
               _joint((335, 340), _OPS, ("low", "high"))),
        _point("address_differential", "C-MBIST-ADDR", "S-MBIST-ADDRESS",
               _joint((335, 340), ("split_addr", "read_high_bit", "be0", "be1"))),
        _point("takeover", "C-MBIST-MODE", "S-MBIST-TAKEOVER",
               ("read", "write", "write_priority", "held_write_with_read",
                "overlap_with_ordinary")),
    )),
    CoverGroupDef("G-MBIST-RESULT", (
        _point("visible_result", "C-MBIST-WAIT", "P-MBIST-SELECT S-MBIST-WAIT",
               ("no_selection", "waiting_old", "after_capture_new", "after_capture_stale")),
        _point("capture", "C-MBIST-CAPTURE", "P-MBIST-CAPTURE S-MBIST-CAPTURE",
               _joint(_SLICES, ("mbist",))
               + ("ack_withdrawn", "ordinary", "no_target_edge", "intervening_target")),
    )),
    CoverGroupDef("G-DFT-CLOCK", (
        _point("gate", "C-DFT-GATE", "P-DFT-CLOCK S-DFT-GATE",
               _joint(_SLICES, (0, 1), (0, 1), ("functional", "no_functional"))),
        _point("gate_outcome", "C-DFT-GATE", "S-DFT-GATE", _STATES),
        _point("aux", "C-DFT-AUX", "S-DFT-AUX",
               _joint(_SLICES, ("unselected", "selected_idle", "selected_access"))),
    )),
    CoverGroupDef("G-DFT-WRAPPER", (
        _point("bypass_controls", "C-DFT-BYPASS", "P-DFT-BYPASS S-DFT-BYPASS",
               _joint(_SLICES, (0, 1), (0, 1))),
    )),
    CoverGroupDef("G-RESET", (
        _point("clear", "C-RESET-CLEAR", "P-RESET S-RESET-CLEAR",
               ("idle", "ordinary_pending", "mbist_pending", "capture_pending")),
        _point("recovery", "C-RESET-RECOVER", "S-RESET-RECOVER",
               ("committed_preserved", "suppressed_not_replayed", "first_read", "first_capture")),
        _point("edge_probe", "C-RESET-EDGE", "S-RESET-EDGE",
               ("old_capture_eligible", "old_capture_cleared", "ordinary_qualified", "aux_edge")),
    )),
)

# Eligibility and ownership stay in the behavior_matrix. These IDs deliberately
# have no positive-weight DUT bins at this layer while their prerequisites are open.
DEFERRED_CHECKPOINTS = {
    "C-ECC-FAULT": ("G-ECC", "S-ECC-FAULT", "Independent bit map and authorized injection"),
    "C-OPEN-PARENT": ("G-PARENT", "S-OPEN-PARENT", "Same-baseline s3/s5 contract and integration trace"),
    "C-OPEN-ECC": ("G-ECC", "S-OPEN-ECC", "Authoritative vectors and system recovery contract"),
    "C-OPEN-MBIST": ("G-MBIST-ACCESS/G-MBIST-RESULT", "S-OPEN-MBIST", "Controller contract and consumption trace"),
    "C-OPEN-DFT": ("G-DFT-CLOCK/G-DFT-WRAPPER/G-RESET", "S-OPEN-DFT", "Product macro and safe clock/reset contract"),
    "C-OPEN-EXEC": ("G-EVIDENCE", "S-OPEN-EXEC", "Current signed execution and checker evidence"),
}

_ECC_MATH = CoverGroupDef("ecc_math_selftest", (
    _point("vector", "C-ECC-MATH", "P-ECC-CODE-RULE S-ECC-MATH",
           ("clean_zero", "clean_nonzero", "single_data", "single_hamming", "single_overall", "double")),
))


def ecc_math_selftest_coverage():
    """Create local coverage for independent mathematical vectors."""
    return _ECC_MATH.instantiate("data_storage.ecc_math_selftest", capture=False)


def _joint_value(*values):
    return ".".join(map(str, values))


def _known(*values):
    return all(value is not None for value in values)


def _one_bank(mask):
    return {1: 0, 2: 1}.get(mask)


def _boundary(address):
    return {0: "low", 4095: "high"}.get(address, "interior")


@dataclass(frozen=True, slots=True)
class Stamp:
    """Input-side UID, reset epoch, main-cycle number and simulator timestamp.

    The monitor provides one settled snapshot at each documented phase. For
    periodic windows without a transaction, use an input-side cycle identity.
    UIDs may recur across epochs. Distinct target pulses of the same UID have
    distinct timestamps. A missing observable field is represented by None.
    """

    epoch: int
    uid: Hashable
    cycle: int
    tick: int
    substep: int = 0


@dataclass(frozen=True, slots=True)
class Ingress:
    """N pre-edge pins and the accept mask from the same main edge."""

    stamp: Stamp
    en: bool
    valid: bool
    write: bool
    way: int
    set_index: int
    accepted_banks: int | None

    def bins(self):
        bank = _one_bank(self.accepted_banks)
        if self.en and self.valid and bank is not None:
            yield "G-INGRESS", {"qualifier": "accepted",
                                "bank_operation": _joint_value(bank, "write" if self.write else "read")}
        elif self.accepted_banks == 0 and not (self.en and self.valid):
            qualification = {(False, False): "idle", (False, True): "valid_only",
                             (True, False): "en_only"}[self.en, self.valid]
            yield "G-INGRESS", {"qualifier": qualification}


@dataclass(frozen=True, slots=True)
class HoldWindow:
    """Before/after N+1 presentation of accepted A and any current B.

    Use input identities for A/B and actual presented identities from a
    distinguishable address/direction/payload trace. Emit after the window.
    """

    stamp: Stamp
    prior: Ingress
    current: Ingress | None
    prior_visible_before: bool
    prior_visible_after: bool
    current_visible_before: bool

    def bins(self):
        bank = _one_bank(self.prior.accepted_banks)
        if (bank is None or self.stamp.epoch != self.prior.stamp.epoch
                or self.stamp.cycle != self.prior.stamp.cycle + 1):
            return
        prior_op = "write" if self.prior.write else "read"
        if self.current is None:
            if self.prior_visible_before and not self.prior_visible_after:
                yield "G-MCP2", {"expiration": _joint_value(bank, prior_op)}
            return
        new_bank = _one_bank(self.current.accepted_banks)
        if (new_bank is None or not self.current_visible_before
                or self.current.stamp.epoch != self.stamp.epoch
                or self.current.stamp.cycle != self.stamp.cycle):
            return
        if self.prior_visible_before == (bank != new_bank):
            history = "alternate" if bank != new_bank else "same_bank_diagnostic"
            current_op = "write" if self.current.write else "read"
            yield "G-MCP2", {"priority": _joint_value(history, bank, prior_op, current_op)}


@dataclass(frozen=True, slots=True)
class MbistCommand:
    """M pre-edge command pins, correlated with the eventual target pulse."""

    req: bool
    all_slices: bool
    array: int
    read: bool
    write: bool
    addr: int
    addr_rd: int
    be: bool
    indata: int


@dataclass(frozen=True, slots=True)
class SliceWindow:
    """One slice's actual rising edge or a closed edge search window.

    False means the entire window was observed without a target edge. For
    a rising edge, en, mode, addr and wdata come from the edge's pin sample.
    DFT control values come from the slice or wrapper at the documented phase.
    Auxiliary probes use the observed source edge after a low/low selection.
    """

    stamp: Stamp
    slice: int
    edge: bool
    enabled: bool | None
    write: bool | None
    address: int | None
    wdata: int | None
    mbist_ack: bool | None
    ingress: Ingress | None = None
    command: MbistCommand | None = None
    ram_hold: bool | None = None
    suppressed_write: "SliceWindow | None" = None
    main_edge: bool | None = None
    functional_enable: bool | None = None
    mcp_hold: bool | None = None
    cgen: bool | None = None
    aux_selected: bool | None = None
    aux_edge: bool | None = None
    aux_selection_at_low: bool | None = None
    wrapper_bypass: bool | None = None
    wrapper_bp_clken: bool | None = None

    @property
    def operation(self):
        if not self.edge:
            return "blocked"
        if self.enabled is False:
            return "clock_only"
        if self.enabled is True and self.write is not None:
            return "write" if self.write else "read"
        return None

    def bins(self):
        op = self.operation
        if self.mbist_ack is False and self.ingress is not None:
            yield from self._ordinary_bins(op)
        if self.mbist_ack is True and self.command is not None and self.command.req:
            yield from self._mbist_bins(op)
        if (self.main_edge is True and self.aux_selected is False
                and _known(self.mcp_hold, self.cgen, self.functional_enable, op)):
            enable = "functional" if self.functional_enable else "no_functional"
            yield "G-DFT-CLOCK", {
                "gate": _joint_value(self.slice, int(self.mcp_hold), int(self.cgen), enable),
                "gate_outcome": op,
            }
        if (self.aux_edge is True and self.aux_selection_at_low is True
                and self.main_edge is False and _known(self.aux_selected, op)):
            if not self.aux_selected and op == "blocked":
                yield "G-DFT-CLOCK", {"aux": _joint_value(self.slice, "unselected")}
            elif self.aux_selected and op in ("clock_only", *_OPS):
                activity = "selected_idle" if op == "clock_only" else "selected_access"
                yield "G-DFT-CLOCK", {"aux": _joint_value(self.slice, activity)}
        if op in _OPS and _known(self.wrapper_bypass, self.wrapper_bp_clken):
            yield "G-DFT-WRAPPER", {
                "bypass_controls": _joint_value(self.slice, int(self.wrapper_bypass),
                                                int(self.wrapper_bp_clken)),
            }

    def _ordinary_bins(self, op):
        origin = self.ingress
        if (origin.stamp.epoch != self.stamp.epoch or origin.stamp.uid != self.stamp.uid
                or _one_bank(origin.accepted_banks) != self.slice // 4):
            return
        if op in _OPS and self.address is not None:
            bank = self.slice // 4
            values = {"target_address": _joint_value(bank, _boundary(self.address))}
            if origin.way in (0, 7) and origin.set_index in (0, 1, 1022, 1023):
                endpoint = "set0" if origin.set_index < 2 else "set_last"
                values["way_set_boundaries"] = _joint_value(f"way{origin.way}", endpoint, bank)
            yield "G-INGRESS", values
        if origin.write and op == "write" and _known(self.address, self.wdata):
            values = {"write_slice": _joint_value(self.slice, "write")}
            prior = self.suppressed_write
            if (prior is not None and prior.stamp.epoch == self.stamp.epoch
                    and prior.stamp.tick < self.stamp.tick and prior.stamp.uid != self.stamp.uid
                    and prior.slice == self.slice and prior.ram_hold is True
                    and prior.operation == "clock_only" and prior.ingress is not None
                    and prior.ingress.write
                    and (prior.ingress.way, prior.ingress.set_index) == (origin.way, origin.set_index)):
                values["hold_reissue"] = _joint_value(self.slice, "explicit_reissue")
            yield "G-STORAGE", values
        elif origin.write and self.ram_hold is True and op == "clock_only":
            yield "G-STORAGE", {"hold_reissue": _joint_value(self.slice, "held")}

    def _mbist_bins(self, op):
        if op not in _OPS or self.address is None:
            return
        if op == "write" and self.wdata is None:
            return
        command = self.command
        # Bank 1's first slice shares template 335 with all of bank 0.
        template = 335 if self.slice < 5 else 340
        boundary = _boundary(self.address)
        values = {}
        if command.addr == command.addr_rd < 4096 and boundary in ("low", "high"):
            values["target_address"] = _joint_value(template, op, boundary)
        if (command.addr_rd & 4096) and command.addr == (command.addr_rd & 4095):
            differential = "read_high_bit"
        elif command.addr != command.addr_rd and command.addr_rd < 4096:
            differential = "split_addr"
        else:
            differential = None
        if differential is not None:
            yield "G-MBIST-ACCESS", {"address_differential": _joint_value(template, differential)}
        if op == "write" and command.addr == command.addr_rd < 4096:
            yield "G-MBIST-ACCESS", {"address_differential": _joint_value(template, f"be{int(command.be)}")}
        if self.ingress is not None and self.ingress.en and self.ingress.valid:
            takeover = "overlap_with_ordinary"
        elif command.read and command.write:
            takeover = "write_priority" if op == "write" else (
                "held_write_with_read" if self.ram_hold is True else None
            )
        elif command.read != command.write and (op == "write") == command.write:
            takeover = op
        else:
            takeover = None
        if takeover is not None:
            values["takeover"] = takeover
        if values:
            yield "G-MBIST-ACCESS", values


@dataclass(frozen=True, slots=True)
class ReadWindow:
    """One settled main-clock window, with the input history at N.

    Masks come from a complete slice-edge ledger. The missing target mask
    and later access mode require an observed search window. Supply the
    adjacent main-edge snapshot to distinguish an accepted alternating read
    from an observed empty input. Clean-write provenance covers all four
    selected slices.
    """

    stamp: Stamp
    request: Ingress | None
    producer: Ingress
    bank_mask: int | None
    data: int
    error: bool
    read_slices: int | None = None
    blocked_slices: int | None = None
    adjacent_input: Ingress | None = None
    overtaking_access: SliceWindow | None = None
    known_clean_writes: bool | None = None

    def bins(self):
        if (self.stamp.epoch != self.producer.stamp.epoch
                or self.stamp.cycle != self.producer.stamp.cycle + 1):
            return
        if self.request is None:
            if self.bank_mask == 0 and self.data == 0 and not self.error:
                if not self.producer.en and not self.producer.valid:
                    yield "G-READ-WINDOW", {"zero_and_empty": "idle_empty"}
                elif self.producer.write and _one_bank(self.producer.accepted_banks) is not None:
                    yield "G-READ-WINDOW", {"zero_and_empty": "write_empty"}
            return
        bank = _one_bank(self.bank_mask)
        if (bank is None or self.request.stamp != self.producer.stamp
                or self.request.stamp.uid != self.stamp.uid or self.request.write
                or bank != _one_bank(self.request.accepted_banks)):
            return
        selected_mask = 0xF << (4 * bank)
        values = {}
        if self.blocked_slices is not None and self.blocked_slices & selected_mask:
            values["hazard"] = _joint_value(bank, "blocked_slice")
        overtaker = self.overtaking_access
        if (overtaker is not None and overtaker.stamp.epoch == self.stamp.epoch
                and overtaker.stamp.cycle == self.stamp.cycle and overtaker.stamp.tick <= self.stamp.tick
                and overtaker.stamp.uid != self.stamp.uid and overtaker.slice // 4 == bank
                and overtaker.operation in _OPS):
            if values:
                yield "G-READ-WINDOW", values
            yield "G-READ-WINDOW", {"hazard": _joint_value(bank, "overtaken_by_" + overtaker.operation)}
            return
        if self.read_slices == selected_mask and self.blocked_slices == 0:
            adjacent = self.adjacent_input
            if (adjacent is not None and adjacent.stamp.epoch == self.stamp.epoch
                    and adjacent.stamp.cycle == self.stamp.cycle):
                if not adjacent.en and not adjacent.valid and adjacent.accepted_banks == 0:
                    values["selected_read"] = _joint_value(bank, "isolated")
                elif not adjacent.write and _one_bank(adjacent.accepted_banks) == 1 - bank:
                    values["selected_read"] = _joint_value(bank, "alternating")
            values["zero_and_empty"] = "selected_nonzero" if self.data else "selected_zero"
            if self.known_clean_writes is True and not self.error:
                yield "G-ECC", {"clean_read": _joint_value(bank, "nonzero" if self.data else "zero")}
        if values:
            yield "G-READ-WINDOW", values


@dataclass(frozen=True, slots=True)
class Dispatch:
    """One main edge's pre-edge command and post-edge ACK and distribution."""

    stamp: Stamp
    command: MbistCommand
    previous: MbistCommand
    ack: bool
    read_select: int | None
    write_select: int | None
    selected_before: int | None
    selected_after: int | None
    read_start_cycle: int | None
    write_start_cycle: int | None

    def bins(self):
        values = {}
        if self.ack and self.command.req:
            values["ack_sample"] = "held" if self.previous.req else "asserted"
        elif not self.ack and not self.command.req and self.previous.req:
            values["ack_sample"] = "withdrawn"
        if values:
            yield "G-MBIST-DISPATCH", values
        for op, active, prior, select, started in (
            ("read", self.command.read, self.previous.read, self.read_select, self.read_start_cycle),
            ("write", self.command.write, self.previous.write, self.write_select, self.write_start_cycle),
        ):
            if select is None or started is None:
                continue
            age = self.stamp.cycle - started
            if age == 0 and active and select:
                lifetime = "refreshed" if prior else "first"
            elif not active and age == 1 and select:
                lifetime = "extended"
            elif not active and age == 2 and select == 0:
                lifetime = "expired"
            else:
                continue
            yield "G-MBIST-DISPATCH", {"command_lifetime": _joint_value(op, lifetime)}
        if not _known(self.read_select, self.write_select, self.selected_after):
            return
        spread = self.read_select | self.write_select
        code = self.command.array
        known_code = 0x1B <= code <= 0x22
        if self.command.all_slices and spread == 0xFF:
            if not self.command.req and not self.ack:
                routing = "broadcast_no_req"
            elif self.ack and self.selected_after == code and known_code:
                routing = "broadcast_selected"
            elif self.ack and self.selected_after == code and not known_code:
                routing = "broadcast_no_selection"
            else:
                return
            yield "G-MBIST-DISPATCH", {"routing": routing}
        elif self.command.req and not self.command.all_slices:
            if known_code and spread == (1 << (code - 0x1B)) and self.selected_after == code:
                yield "G-MBIST-DISPATCH", {"single_select": _joint_value(code - 0x1B, "single")}
            elif spread == 0 and code in (0x1A, 0x23):
                if _known(self.selected_before) and 0x1B <= self.selected_before <= 0x22:
                    if self.selected_after == self.selected_before:
                        yield "G-MBIST-DISPATCH", {"routing": "miss_preserves_selection"}
                elif self.selected_before == self.selected_after == 0:
                    routing = "miss_low" if code == 0x1A else "miss_high"
                    yield "G-MBIST-DISPATCH", {"routing": routing}


@dataclass(frozen=True, slots=True)
class Capture:
    """Actual R+2 capture phase for a slice, using R's sampled qualification.

    target_read records actual target access for the R identity, even when
    a missing edge leaves the prior array address. An intervening access has
    its own distinct target event. Word equality is for binning reach only.
    """

    stamp: Stamp
    slice: int
    r: Stamp
    rck_en: bool
    capture_seen: bool
    pre_edge_word: int | None
    captured_word: int | None
    r_mbist_ack: bool
    ack: bool
    target_read: bool | None
    intervening_target: SliceWindow | None = None

    def bins(self):
        if (self.stamp.epoch != self.r.epoch or self.stamp.uid != self.r.uid
                or self.stamp.cycle != self.r.cycle + 2 or not self.rck_en
                or not self.capture_seen or not _known(self.pre_edge_word, self.captured_word)):
            return
        if self.r_mbist_ack:
            if self.target_read is True:
                yield "G-MBIST-RESULT", {"capture": _joint_value(self.slice, "mbist")}
            if not self.ack:
                yield "G-MBIST-RESULT", {"capture": "ack_withdrawn"}
        else:
            yield "G-MBIST-RESULT", {"capture": "ordinary"}
        if self.target_read is False:
            yield "G-MBIST-RESULT", {"capture": "no_target_edge"}
        other = self.intervening_target
        if (other is not None and other.stamp.epoch == self.stamp.epoch
                and other.stamp.uid != self.stamp.uid and other.slice == self.slice
                and self.r.tick < other.stamp.tick < self.stamp.tick and other.operation in _OPS):
            yield "G-MBIST-RESULT", {"capture": "intervening_target"}


@dataclass(frozen=True, slots=True)
class MbistResult:
    """One visible MBIST result at a settled main-clock observation phase.

    waiting refers to an outstanding R+2 window in the capture ledger. The
    previous word must belong to the observed selected slice. A fresh capture
    is linked by UID, slice, epoch and exact settled timestamp.
    """

    stamp: Stamp
    ack: bool
    selected_code: int | None
    outdata: int
    waiting: bool
    previous_word: int | None = None
    capture: Capture | None = None

    def bins(self):
        if self.selected_code is None:
            return
        if not 0x1B <= self.selected_code <= 0x22:
            if self.ack and self.outdata == 0:
                yield "G-MBIST-RESULT", {"visible_result": "no_selection"}
            return
        if self.waiting and self.ack and self.capture is None and self.outdata == self.previous_word:
            yield "G-MBIST-RESULT", {"visible_result": "waiting_old"}
        capture = self.capture
        if (capture is None or capture.stamp != self.stamp or capture.slice != self.selected_code - 0x1B
                or not capture.capture_seen or not capture.rck_en or capture.r.epoch != self.stamp.epoch
                or capture.r.uid != self.stamp.uid or self.stamp.cycle != capture.r.cycle + 2
                or capture.captured_word != self.outdata or self.previous_word is None):
            return
        if capture.target_read is True and self.outdata != self.previous_word:
            yield "G-MBIST-RESULT", {"visible_result": "after_capture_new"}
        elif capture.target_read is False and self.outdata == self.previous_word:
            yield "G-MBIST-RESULT", {"visible_result": "after_capture_stale"}


class ResetPhase(Enum):
    ASSERT_SETTLED = "assert_settled"
    RECOVERY = "recovery"
    SAME_TIME_EDGE = "same_time_edge"
    ASSERTED_TARGET = "asserted_target"


@dataclass(frozen=True, slots=True)
class ResetWindow:
    """Reset phase snapshot with preceding identity history from the monitor.

    Pending flags come from the old epoch's ledger. Recovery uses real read
    or capture events and retained/unchanged observed word identities. The
    reset-same-time probe needs the actual old eligibility at the sampled edge.
    The recovery read/capture fields carry the first post-release read/capture
    identity established by the monitor's new-epoch ledger.
    """

    stamp: Stamp
    phase: ResetPhase
    previous_epoch: int
    reset_asserted: bool
    public_outputs: tuple[int, bool, bool, int]
    before_next_main: bool | None = None
    ordinary_pending: bool | None = None
    mbist_pending: bool | None = None
    capture_pending: bool | None = None
    old_capture_eligible: bool | None = None
    ordinary_qualification: bool | None = None
    target: SliceWindow | None = None
    first_read: ReadWindow | None = None
    first_capture: Capture | None = None
    committed_word_preserved: bool | None = None
    suppressed_word_unchanged: bool | None = None

    def bins(self):
        if self.stamp.epoch <= self.previous_epoch:
            return
        group = "G-RESET"
        if self.phase is ResetPhase.ASSERT_SETTLED:
            if (not self.reset_asserted or self.before_next_main is not True
                    or any(self.public_outputs)
                    or not _known(self.ordinary_pending, self.mbist_pending, self.capture_pending)):
                return
            history = ("capture_pending" if self.capture_pending else "mbist_pending" if self.mbist_pending
                       else "ordinary_pending" if self.ordinary_pending else "idle")
            yield group, {"clear": history}
        elif self.phase is ResetPhase.RECOVERY and not self.reset_asserted:
            first_read = self.first_read
            if (first_read is not None and first_read.stamp == self.stamp
                    and any("selected_read" in values for _, values in first_read.bins())):
                yield group, {"recovery": "first_read"}
                if self.committed_word_preserved is True:
                    yield group, {"recovery": "committed_preserved"}
                if self.suppressed_word_unchanged is True:
                    yield group, {"recovery": "suppressed_not_replayed"}
            first_capture = self.first_capture
            if (first_capture is not None and first_capture.stamp == self.stamp
                    and first_capture.target_read is True and any(first_capture.bins())):
                yield group, {"recovery": "first_capture"}
        elif self.phase is ResetPhase.SAME_TIME_EDGE and self.reset_asserted:
            if self.old_capture_eligible is not None and not any(self.public_outputs):
                label = "old_capture_eligible" if self.old_capture_eligible else "old_capture_cleared"
                yield group, {"edge_probe": label}
        elif self.phase is ResetPhase.ASSERTED_TARGET and self.reset_asserted:
            if self.ordinary_qualification is True:
                yield group, {"edge_probe": "ordinary_qualified"}
            if (self.target is not None and self.target.edge and self.target.aux_edge is True
                    and self.target.stamp == self.stamp):
                yield group, {"edge_probe": "aux_edge"}


Observation = Ingress | HoldWindow | SliceWindow | ReadWindow | Dispatch | Capture | MbistResult | ResetWindow


class ComparisonOutcome(Enum):
    PASS = "pass"
    FAIL = "fail"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True, slots=True)
class Comparison:
    """One checker decision, keyed by identity, phase, checkpoint and obligation."""

    stamp: Stamp
    checkpoint: str
    obligation: str
    outcome: ComparisonOutcome
    independent_basis: str
    phase: str
    slice: int | None = None


class DataStorageCoverage:
    """Per-execution consumer for immutable Monitor snapshots.

    Construct once inside the managed collection scope. Send snapshots after
    actual sampling, including an exhausted search window for absent edges.
    Deliver canonical settled timestamps and explicit reset epochs. The
    monitor/checker owns deadlines and accepted/observed data; it records
    comparisons independently, including failures for windows never reached.
    """

    def __init__(self, *, capture: bool = True):
        self.groups = {
            definition.name: definition.instantiate(f"data_storage.{definition.name}", capture=capture)
            for definition in GROUP_DEFS
        }
        self._sample_fields = {
            definition.name: dict.fromkeys(point.name for point in definition.points)
            for definition in GROUP_DEFS
        }
        self._observations = {}
        self._comparisons = {}

    @property
    def comparisons(self):
        return tuple(self._comparisons.values())

    def sample(self, observation: Observation) -> bool:
        """Sample once per physical phase and slice. Return False for a replay."""
        stamp = observation.stamp
        phase = observation.phase if isinstance(observation, ResetWindow) else None
        slice_index = getattr(observation, "slice", None)
        if slice_index is not None and slice_index not in _SLICES:
            raise ValueError(f"DataStorage slice {slice_index} is out of range")
        time = (stamp.tick, stamp.substep) if isinstance(observation, (SliceWindow, ResetWindow)) else stamp.cycle
        # A physical slice edge cannot belong to two input identities. An
        # absent-edge search uses the owner UID because search windows can
        # close simultaneously without sharing any physical edge.
        search_uid = stamp.uid if isinstance(observation, SliceWindow) and not observation.edge else None
        key = type(observation), stamp.epoch, time, phase, slice_index, search_uid
        if key in self._observations:
            if self._observations[key] != observation:
                raise ValueError(f"Conflicting samples for {key}")
            return False
        for group, values in observation.bins():
            # Toffee evaluates every point on each group sample. None is
            # outside all declared bins and leaves unobserved points unhit.
            self.groups[group].sample(self._sample_fields[group] | values)
        self._observations[key] = observation
        return True

    def record_comparison(self, comparison: Comparison) -> None:
        """Record actual checker outcomes without mutating coverage counters."""
        if not comparison.independent_basis.strip():
            raise ValueError("A comparison needs its actual basis and applicability")
        key = (comparison.stamp, comparison.phase, comparison.slice,
               comparison.checkpoint, comparison.obligation)
        if key in self._comparisons and self._comparisons[key] != comparison:
            raise ValueError(f"Conflicting checker outcomes for {key}")
        self._comparisons[key] = comparison
