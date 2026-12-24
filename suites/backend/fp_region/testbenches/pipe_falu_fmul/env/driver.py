"""Sole driver of the IssuePipeFaluFmul input ports.

The driver owns the ``issue``, ``flush`` and ``side`` input channels through the
:class:`env.bundle.PortOwnership` registry, so a second driver claiming the same
ports fails at construction.  All writes go through the bound Bundle leaves
(not scattered raw port strings) and a missing/unknown field raises instead of
being silently defaulted.

Driving a request is *not* the same event as the DUT accepting it: the driver
only sets the levels.  Acceptance happens when the environment advances one
rising edge with ``in_is0Next_valid`` high (there is no ready/ack), which is
what :meth:`env.IssuePipeFaluFmulEnv.accept` records.
"""

from __future__ import annotations

from typing import Mapping

from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import Flush, M2Writeback, Uop


class DriverError(RuntimeError):
    """Raised for illegal drive requests."""


def _zero(bundle) -> None:
    for name in bundle.fields:
        bundle[name].value = 0


def _apply(bundle, values: Mapping[str, int], *, require_all: bool = False) -> None:
    fields = bundle.fields
    unknown = set(values) - set(fields)
    if unknown:
        raise DriverError("unknown drive field(s): %s" % sorted(unknown))
    if require_all:
        missing = set(fields) - set(values)
        if missing:
            raise DriverError("missing drive field(s): %s" % sorted(missing))
    for name, value in values.items():
        fields[name].value = int(value)


def _issue_values(uop: Uop) -> Mapping[str, int]:
    values = {
        "in_is0Next_bits_fuType": uop.fuType,
        "in_is0Next_bits_opcode": uop.opcode,
        "in_is0Next_bits_robIdx_flag": uop.robIdx_flag,
        "in_is0Next_bits_robIdx_value": uop.robIdx_value,
        "in_is0Next_bits_robIdx_isFormer": uop.robIdx_isFormer,
        "in_is0Next_bits_chanelIdx": uop.chanelIdx,
        "in_is0Next_bits_uopIdx": uop.uopIdx,
        "in_is0Next_bits_fmaSrc3Wait": uop.fmaSrc3Wait,
        "in_is0Next_bits_fmaSrc3LoadM4": uop.fmaSrc3LoadM4,
        "in_is0Next_bits_gpWen": uop.gpWen,
        "in_is0Next_bits_fpWen": uop.fpWen,
        "in_is0Next_bits_vpWen": uop.vpWen,
        "in_is0Next_bits_v0Wen": uop.v0Wen,
        "in_is0Next_bits_vlWen": uop.vlWen,
        "in_is0Next_bits_pdest": uop.pdest,
        "in_is0Next_bits_fflagsWen": uop.fflagsWen,
        "in_is0Next_bits_latency": uop.latency,
        "in_is0Next_bits_src12Rev": uop.src12Rev,
        "in_is0Next_bits_frm": uop.frm,
    }
    for source in range(3):
        values["in_is0Next_bits_gpRen_%d" % source] = uop.gpRen[source]
        values["in_is0Next_bits_fpRen_%d" % source] = uop.fpRen[source]
        values["in_is0Next_bits_vpRen_%d" % source] = uop.vpRen[source]
        values["in_is0Next_bits_psrc_%d" % source] = uop.psrc[source]
        values["in_is0Next_bits_bypassDelay_%d" % source] = uop.bypassDelay[source]
        values["in_is0Next_bits_bypassSource_%d_idx" % source] = uop.bypassSource[source]
    for branch in range(3):
        for dependency in range(3):
            values["in_is0Next_bits_loadDependency_%d_%d" % (branch, dependency)] = \
                uop.loadDependency[branch][dependency]
    return values


_FP_READ_FIELDS = (
    "in_is1FpRdDataNext_0_data",
    "in_is1FpRdDataNext_1_data",
    "in_is1FpRdDataNext_2_data",
)


def _fp_read_data(uop: Uop) -> Mapping[str, int]:
    return {
        "in_is1FpRdDataNext_0_data": uop.rd_data[0],
        "in_is1FpRdDataNext_1_data": uop.rd_data[1],
        "in_is1FpRdDataNext_2_data": uop.rd_data[2],
    }


def _flush_values(flush: Flush) -> Mapping[str, int]:
    return {
        "in_flush_valid": flush.valid,
        "in_flush_bits_robIdx_flag": flush.robIdx_flag,
        "in_flush_bits_robIdx_value": flush.robIdx_value,
        "in_flush_bits_robIdx_isFormer": flush.robIdx_isFormer,
        "in_flush_bits_level": flush.level,
        "in_flush_bits_isFromLoad": flush.isFromLoad,
        "in_flush_bits_isMisPred": flush.isMisPred,
        "in_flush_bits_interrupt": flush.interrupt,
    }


class IssueDriver:
    """Drive issue/flush/side input channels through bound bundles."""

    def __init__(self, bundles):
        self.bundles = bundles
        self.issue = bundles.claim_driver("driver.issue", "issue")
        self.flush = bundles.claim_driver("driver.flush", "flush")
        self.side = bundles.claim_driver("driver.side", "side")
        self._flush = Flush()

    def reset_inputs(self) -> None:
        """Bring every owned input to its idle level (used once after reset)."""
        _zero(self.issue)
        _zero(self.flush)
        _zero(self.side)
        self._flush = Flush()

    def idle(self) -> None:
        """Deassert the valid-bearing channels without touching held side data."""
        _zero(self.issue)
        _zero(self.flush)
        self._flush = Flush()

    def flush_asserted(self) -> bool:
        """Current committed flush level (used to classify acceptance)."""
        return bool(self._flush.valid)

    def drive_uop(self, uop: Uop, frm_live: int = 0, *,
                  drive_side_data: bool = True) -> None:
        """Emit one uop on the entry channel (level write, no time advance).

        Every ``in_is0Next_*`` payload field must be supplied by the uop; a
        silently zero-filled field is treated as a contract error.

        ``in_is1FpRdDataNext_*`` is the register-file read data for the uop
        that currently occupies the is0/is1Next stage, i.e. the uop accepted on
        the *previous* edge.  For pipelined (back-to-back) traffic the data must
        therefore be presented one cycle after acceptance, not while the next
        uop is being emitted; ``drive_side_data=False`` leaves it untouched and
        :meth:`drive_side_data` applies it at the right phase.
        """
        uop.validate()
        _zero(self.issue)
        values = dict(_issue_values(uop))
        values["in_is0Next_valid"] = 1
        _apply(self.issue, values, require_all=True)
        side_values = {"in_frm": int(frm_live) & 0b111}
        if drive_side_data:
            side_values.update(_fp_read_data(uop))
        _apply(self.side, side_values)

    def drive_side_data(self, uop: Uop) -> None:
        """Present ``uop``'s raw FP-read data for its is0/is1Next cycle."""
        _apply(self.side, _fp_read_data(uop))

    def clear_side_data(self) -> None:
        """Return the raw FP-read data inputs to idle zero."""
        _apply(self.side, {name: 0 for name in _FP_READ_FIELDS})

    def clear_issue(self) -> None:
        _zero(self.issue)

    def drive_flush(self, flush: Flush) -> None:
        """Set the cancel channel; non-cancel payload stays at idle zero."""
        _zero(self.flush)
        _apply(self.flush, _flush_values(flush))
        self._flush = flush

    def clear_flush(self) -> None:
        _zero(self.flush)
        self._flush = Flush()

    def drive_frm(self, frm_live: int) -> None:
        self.side["in_frm"].value = int(frm_live) & 0b111

    def drive_m2_slot(self, slot: int, writeback: M2Writeback) -> None:
        if not 0 <= slot <= 6:
            raise DriverError("M2 slot out of range: %r" % (slot,))
        prefix = "in_fpWbM2Vec_%d_" % slot
        _apply(self.side, {
            prefix + "wen": writeback.wen,
            prefix + "pdest": writeback.pdest,
            prefix + "loadDependency_0": writeback.loadDependency[0],
            prefix + "loadDependency_1": writeback.loadDependency[1],
            prefix + "loadDependency_2": writeback.loadDependency[2],
        })

    def drive_fp_wb0(self, slot: int, data: int, next_data=None) -> None:
        if not 0 <= slot <= 6:
            raise DriverError("fpWb0 slot out of range: %r" % (slot,))
        values = {"in_fpWb0_%d" % slot: data}
        if next_data is not None:
            values["in_fpWb0Next_%d" % slot] = next_data
        _apply(self.side, values)

    def drive_load_cancel(self, branch: int, ld1: int = 0, ld2: int = 0) -> None:
        if not 0 <= branch <= 2:
            raise DriverError("load-cancel branch out of range: %r" % (branch,))
        _apply(self.side, {
            "in_ldCancel_%d_ld1Cancel" % branch: ld1,
            "in_ldCancel_%d_ld2Cancel" % branch: ld2,
        })

    def drive_ex0_fail_lat1(self, index: int, value: int) -> None:
        if not 0 <= index <= 3:
            raise DriverError("ex0RespFailLat1 index out of range: %r" % (index,))
        _apply(self.side, {"in_ex0RespFailLat1_%d" % index: value})

    def drive_rd_fail(self, value: int) -> None:
        _apply(self.side, {"in_is0RdFail": value})


__all__ = ["DriverError", "IssueDriver"]
