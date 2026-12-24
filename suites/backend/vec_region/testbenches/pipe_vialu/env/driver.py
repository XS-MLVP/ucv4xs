"""The single driver for the IssuePipeVialu ``in_is0Next`` / flush inputs.

Only this object writes DUT input pins.  Tests call the environment transaction
API and never touch a physical pin or the clock.

The DUT has no ``ready``: an input is accepted at a rising edge when
``in_is0Next_valid`` is high and the uop is not cancelled by flush or the is0
failure condition.  The driver therefore holds a legal request for exactly one
sampling edge, then de-asserts ``valid`` so the stage cannot accept the same uop
twice.
"""

from __future__ import annotations

from typing import Dict

from toffee import ClockCycles, Driver, RisingEdge


class UopDriver(Driver):
    """Drive reset and one in-flight ``is0`` uop at a time."""

    def __init__(self, inputs, clock):
        self.inputs = inputs
        self.clock = clock
        self._state: Dict[str, int] = {name: 0 for name in self.inputs.keys()}
        self._closed = False

    # -- lifecycle ---------------------------------------------------------
    def close(self) -> None:
        if self._closed:
            return
        self._clear_is0()
        self._state["reset"] = 0
        self._write()
        self._closed = True

    # -- low level helpers -------------------------------------------------
    def _write(self) -> None:
        if self._closed:
            raise RuntimeError("driver is closed")
        self.inputs.drive(self._state)

    def set_pins(self, **fields: int) -> None:
        for name, value in fields.items():
            if name not in self._state:
                raise KeyError(f"unknown input pin {name!r}")
            self._state[name] = int(value)
        self._write()

    def _clear_is0(self) -> None:
        self._state["in_is0Next_valid"] = 0
        self._state["in_is0RdFail"] = 0
        self._state["in_is0WtFail"] = 0
        self._state["in_is0LdCancel"] = 0

    def _load_is0(self, request) -> None:
        self._clear_is0()
        self._state["in_is0Next_valid"] = 1
        self._state["in_is0Next_bits_fuType"] = request.fuType
        self._state["in_is0Next_bits_opcode"] = request.opcode
        self._state["in_is0Next_bits_robIdx_flag"] = request.robIdx_flag
        self._state["in_is0Next_bits_robIdx_value"] = request.robIdx_value
        self._state["in_is0Next_bits_robIdx_isFormer"] = request.robIdx_isFormer
        self._state["in_is0Next_bits_chanelIdx"] = request.chanelIdx
        self._state["in_is0Next_bits_uopIdx"] = request.uopIdx
        self._state["in_is0Next_bits_gpRen_0"] = request.gpRen_0
        self._state["in_is0Next_bits_gpRen_1"] = request.gpRen_1
        self._state["in_is0Next_bits_gpRen_2"] = request.gpRen_2
        self._state["in_is0Next_bits_fpRen_0"] = request.fpRen_0
        self._state["in_is0Next_bits_fpRen_1"] = request.fpRen_1
        self._state["in_is0Next_bits_fpRen_2"] = request.fpRen_2
        self._state["in_is0Next_bits_vpRen_0"] = request.vpRen_0
        self._state["in_is0Next_bits_vpRen_1"] = request.vpRen_1
        self._state["in_is0Next_bits_vpRen_2"] = request.vpRen_2
        self._state["in_is0Next_bits_psrc_0"] = request.psrc_0
        self._state["in_is0Next_bits_psrc_1"] = request.psrc_1
        self._state["in_is0Next_bits_psrc_2"] = request.psrc_2
        self._state["in_is0Next_bits_psrcV0_valid"] = request.psrcV0_valid
        self._state["in_is0Next_bits_psrcV0_bits"] = request.psrcV0_bits
        self._state["in_is0Next_bits_psrcVl_valid"] = request.psrcVl_valid
        self._state["in_is0Next_bits_psrcVl_bits"] = request.psrcVl_bits
        self._state["in_is0Next_bits_imm"] = request.imm
        self._state["in_is0Next_bits_immType"] = request.immType
        self._state["in_is0Next_bits_bypassDelay_0"] = request.bypassDelay_0
        self._state["in_is0Next_bits_bypassDelay_1"] = request.bypassDelay_1
        self._state["in_is0Next_bits_bypassDelay_2"] = request.bypassDelay_2
        self._state["in_is0Next_bits_bypassSource_0_idx"] = request.bypassSource_0
        self._state["in_is0Next_bits_bypassSource_1_idx"] = request.bypassSource_1
        self._state["in_is0Next_bits_bypassSource_2_idx"] = request.bypassSource_2
        self._state["in_is0Next_bits_gpWen"] = request.gpWen
        self._state["in_is0Next_bits_fpWen"] = request.fpWen
        self._state["in_is0Next_bits_vpWen"] = request.vpWen
        self._state["in_is0Next_bits_pdest"] = request.pdest
        self._state["in_is0Next_bits_v0Wen"] = request.v0Wen
        self._state["in_is0Next_bits_vlWen"] = request.vlWen
        self._state["in_is0Next_bits_pdestV0"] = request.pdestV0
        self._state["in_is0Next_bits_vxsatWen"] = request.vxsatWen
        self._state["in_is0Next_bits_latency"] = request.latency
        self._state["in_is0Next_bits_vm"] = request.vm
        self._state["in_is0Next_bits_src12Rev"] = request.src12Rev
        self._state["in_is0Next_bits_vtype_illegal"] = request.vtype_illegal
        self._state["in_is0Next_bits_vtype_vma"] = request.vtype_vma
        self._state["in_is0Next_bits_vtype_vta"] = request.vtype_vta
        self._state["in_is0Next_bits_vtype_vsew"] = request.vtype_vsew
        self._state["in_is0Next_bits_vtype_vlmul"] = request.vtype_vlmul
        self._state["in_is0RdFail"] = request.rdFail
        self._state["in_is0WtFail"] = request.wtFail
        self._state["in_is0LdCancel"] = request.ldCancel

    def _load_flush(self, request) -> None:
        flush = request.flush
        self._state["in_flush_valid"] = 1 if flush is not None else 0
        if flush is None:
            return
        self._state["in_flush_bits_robIdx_flag"] = flush.robIdx_flag
        self._state["in_flush_bits_robIdx_value"] = flush.robIdx_value
        self._state["in_flush_bits_robIdx_isFormer"] = flush.robIdx_isFormer
        self._state["in_flush_bits_level"] = flush.level

    # -- transaction API used by the environment --------------------------
    async def send(self, request):
        """Present ``request`` for one rising edge, then de-assert ``valid``.

        The request is re-validated here as the last gate before any physical
        pin is written, so a caller cannot reach the pins with an out-of-domain
        payload even if it bypasses the environment helper.
        """

        if self._closed:
            raise RuntimeError("driver is closed")
        validator = getattr(request, "validate_domain", None)
        if callable(validator):
            validator()
        self._load_is0(request)
        self._load_flush(request)
        self._write()
        await RisingEdge(self.clock)
        # The edge has sampled the request.  Drop valid so is0 cannot accept it
        # again on the following edge; keep the edge snapshot owned by monitor.
        self._clear_is0()
        self._state["in_flush_valid"] = 0
        self._write()
        return request

    async def reset(self, assert_cycles: int = 2, release_cycles: int = 1) -> None:
        """Assert asynchronous reset for ``assert_cycles`` then release it."""

        self._clear_is0()
        self._state["in_flush_valid"] = 0
        self._state["reset"] = 1
        self._write()
        await ClockCycles(self.clock, assert_cycles)
        self._state["reset"] = 0
        self._write()
        await ClockCycles(self.clock, release_cycles)

    async def idle(self) -> None:
        """Advance one rising edge with ``valid=0`` and no flush."""

        self._clear_is0()
        self._state["in_flush_valid"] = 0
        self._write()
        await RisingEdge(self.clock)

    def flush_once(self, flush) -> None:
        self._state["in_flush_valid"] = 1
        self._state["in_flush_bits_robIdx_flag"] = flush.robIdx_flag
        self._state["in_flush_bits_robIdx_value"] = flush.robIdx_value
        self._state["in_flush_bits_robIdx_isFormer"] = flush.robIdx_isFormer
        self._state["in_flush_bits_level"] = flush.level
        self._write()


__all__ = ["UopDriver"]
