"""Cycle environment for TlbStorageWrapper_3.

One ``Execution`` owns the clock backend, a single input driver that claims all
input pins, and a ``SamplingMonitor`` that captures the immutable snapshot of
all output channels at every rising edge.  The DUT has no response valid or
ready handshake: each sampled cycle is paired explicitly with the request
issued for that same rising edge, and only ports whose expected hit is supplied
are compared.  A custom cycle driver is used instead of a single-request Toffee
Sync driver because one edge can carry three independent read requests, a
shared write, an sfence and persistent CSR context at the same time.

The public transaction API separates four stages:

- ``issue`` offers a legal request payload and drives it to the next rising
  edge, returning an ``AcceptedTransaction`` record (the DUT accepts requests
  with no ready handshake).
- ``response`` consumes the sampled snapshot for the oldest accepted cycle,
  decodes it with recorded sampled widths and optionally compares an
  independent expectation.
- ``finish`` verifies that every accepted cycle has had its response consumed
  and reports the cycle/response counts.
- Convenience methods ``cycle``, ``read``, ``read_ports``, ``write``,
  ``sfence`` and ``reset`` combine the above without touching physical pins.
"""

from __future__ import annotations

from dataclasses import replace

from toffee import (
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution

from . import INPUT_PORT_NAMES, SPEC_INPUT_PORTS, TlbStoragePorts
from .checker import compare_cycle, make_check
from .transactions import (
    AcceptedTransaction,
    CsrContext,
    CycleResponse,
    ExpectedPort,
    ReadRequest,
    SfenceRequest,
    WriteEntry,
)

from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.coverage import create_coverage


def _blank_inputs():
    return {name: 0 for name in INPUT_PORT_NAMES}


def _validate_input_value(name, value):
    width = SPEC_INPUT_PORTS[name]
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(
            f"{name} must be an unsigned {width}-bit integer, got {value!r}"
        )


class WidthReport(dict):
    """Mapping of port name to (direction, spec_width, bound_width)."""


class TlbCycleDriver:
    """Exclusive owner of every input pin for one-cycle transaction drive."""

    def __init__(self, ports):
        self.ports = ports
        self.clock = ports.dut.clock
        self.claimed = False
        self._idle_driven = False

    async def __aenter__(self):
        if self.claimed:
            raise RuntimeError("TlbCycleDriver is already claimed by another owner")
        self.claimed = True
        for pin in self.ports.inputs.values():
            pin.AsImmWrite()
        for pin in self.ports.control.values():
            pin.AsImmWrite()
        self.drive_idle()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self.claimed:
            try:
                self.drive_idle()
            finally:
                self.claimed = False
        return False

    async def aclose(self):
        await self.__aexit__(None, None, None)

    def drive_idle(self):
        self.ports.inputs.drive(_blank_inputs())
        self.ports.control.drive({"reset": 0})
        self._idle_driven = True

    async def drive_cycle(self, payload, *, reset=0):
        """Drive all inputs in the falling-edge window and accept one edge."""
        if not self.claimed:
            raise RuntimeError("TlbCycleDriver must be entered before driving")
        if type(reset) is not int or reset not in (0, 1):
            raise ValueError(f"reset must be 0 or 1, got {reset!r}")
        if set(payload) != set(INPUT_PORT_NAMES):
            missing = sorted(set(INPUT_PORT_NAMES) - set(payload))
            extra = sorted(set(payload) - set(INPUT_PORT_NAMES))
            raise ValueError(
                f"cycle payload must cover all inputs exactly: missing={missing} extra={extra}"
            )
        for name, value in payload.items():
            _validate_input_value(name, value)
        await FallingEdge(self.clock)
        self.ports.inputs.drive(payload)
        self.ports.control.drive({"reset": int(reset)})
        return await RisingEdge(self.clock)


class TlbStorageEnv:
    """Transaction environment bound to one registered native DUT."""

    def __init__(self, dut, *, check=None, ut_check=None, coverage=None):
        self.dut = dut
        self.ports = TlbStoragePorts(dut)
        self.check = check if check is not None else make_check(ut_check)
        self.coverage = coverage if coverage is not None else create_coverage()
        self.driver = TlbCycleDriver(self.ports)
        self.monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=lambda _event: self.ports.outputs.sample(),
            delivery="lossless",
            capacity=256,
        )
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = None
        self.csr = CsrContext()
        self._cycle_count = 0
        self._response_count = 0
        self._pending = []
        self._closed = False
        self.last_response = None

    async def __aenter__(self):
        if self._closed:
            raise RuntimeError("environment cannot be restarted after close")
        self.execution = ucagent_execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        result = False
        try:
            if self.execution is not None:
                result = bool(
                    await self.execution.__aexit__(exc_type, exc, tb)
                )
        finally:
            self.execution = None
            self.backend.close()
            self._closed = True
        return result

    @property
    def pending_count(self):
        return len(self._pending)

    def set_context(self, **kwargs):
        """Update persistent CSR context fields used on subsequent cycles."""
        unknown = sorted(set(kwargs) - set(CsrContext.__dataclass_fields__))
        if unknown:
            raise ValueError(f"unknown CSR context fields: {unknown}")
        self.csr = replace(self.csr, **kwargs)
        return self.csr

    def width_mismatches(self):
        """Return spec-vs-bound width mismatches for all ports."""
        return self.ports.width_mismatches()

    def _normalize_reads(self, reads):
        if reads is None:
            return {}
        if isinstance(reads, dict):
            items = list(reads.items())
        elif isinstance(reads, (list, tuple)):
            items = list(enumerate(reads))
        else:
            raise TypeError(
                f"reads must be a dict or list/tuple, got {type(reads)!r}"
            )
        normalized = {}
        for port, request in items:
            if type(port) is not int or port not in (0, 1, 2):
                raise ValueError(f"read port must be 0, 1 or 2, got {port!r}")
            if port in normalized:
                raise ValueError(f"duplicate read port {port}")
            if request is None:
                continue
            if not isinstance(request, ReadRequest):
                raise TypeError(
                    f"read port {port} requires ReadRequest, got {type(request)!r}"
                )
            normalized[port] = request
        return normalized

    def _build_payload(
        self,
        *,
        reads=None,
        write=None,
        sfence=None,
        csr=None,
        pf_clear=0,
        extra=None,
        allow_write_sfence=False,
    ):
        payload = _blank_inputs()
        context = self.csr if csr is None else csr
        if not isinstance(context, CsrContext):
            raise TypeError(f"csr must be CsrContext, got {type(context)!r}")
        payload.update(context.pin_fields())

        if write is not None and sfence is not None and not allow_write_sfence:
            raise ValueError(
                "write and sfence must not be driven on the same cycle "
                "unless allow_write_sfence=True"
            )

        normalized_reads = self._normalize_reads(reads)
        for port, request in normalized_reads.items():
            payload.update(request.pin_fields(port))

        if write is not None:
            if not isinstance(write, WriteEntry):
                raise TypeError(f"write must be WriteEntry, got {type(write)!r}")
            payload.update(write.pin_fields())

        if sfence is not None:
            if not isinstance(sfence, SfenceRequest):
                raise TypeError(f"sfence must be SfenceRequest, got {type(sfence)!r}")
            payload.update(sfence.pin_fields())

        if type(pf_clear) is not int or pf_clear not in (0, 1):
            raise ValueError(f"pf_clear must be 0 or 1, got {pf_clear!r}")
        payload["io_pfClear"] = pf_clear

        if extra is not None:
            if not isinstance(extra, dict):
                raise TypeError(f"extra must be a dict, got {type(extra)!r}")
            for name, value in extra.items():
                if name not in payload:
                    raise ValueError(f"unknown input port in extra: {name}")
                _validate_input_value(name, value)
                payload[name] = value
        return payload

    async def issue(
        self,
        *,
        reads=None,
        write=None,
        sfence=None,
        csr=None,
        pf_clear=0,
        reset=0,
        extra=None,
        allow_write_sfence=False,
        matrix_prefix="",
    ):
        """Offer one cycle of requests and return the accepted-cycle record.

        The payload is validated and driven in the falling-edge window, then the
        rising edge accepts it.  The sampled response is returned separately by
        ``response``.
        """
        if self._closed or self.execution is None:
            raise RuntimeError("environment is not entered")
        normalized_reads = self._normalize_reads(reads)
        payload = self._build_payload(
            reads=normalized_reads,
            write=write,
            sfence=sfence,
            csr=csr,
            pf_clear=pf_clear,
            extra=extra,
            allow_write_sfence=allow_write_sfence,
        )
        await self.driver.drive_cycle(payload, reset=reset)
        self._cycle_count += 1
        context = self.csr if csr is None else csr
        accepted = AcceptedTransaction(
            tick=self._cycle_count,
            reads=tuple(sorted(normalized_reads.items())),
            write=write,
            sfence=sfence,
            csr=context,
            reset=int(reset),
            accepted=bool(
                normalized_reads or write is not None or sfence is not None
            )
            and int(reset) == 0,
            matrix_prefix=matrix_prefix,
        )
        self._pending.append(accepted)
        return accepted

    async def response(
        self,
        accepted,
        *,
        expected=None,
        expected_multi_hit=None,
        matrix_prefix=None,
        decode=True,
    ):
        """Consume and return the sampled response for one accepted cycle."""
        if not self._pending:
            raise RuntimeError("no accepted transaction is waiting for a response")
        oldest = self._pending[0]
        if accepted is not oldest:
            raise RuntimeError(
                "response order mismatch: oldest accepted tick is "
                f"{oldest.tick}, got {getattr(accepted, 'tick', accepted)!r}"
            )
        if expected is not None:
            if not decode:
                raise ValueError("expected comparison requires decode=True")
            requested = set(oldest.read_ports)
            if isinstance(expected, dict):
                expected_ports = set(expected)
            elif isinstance(expected, (list, tuple)):
                expected_ports = {
                    index
                    for index, item in enumerate(expected)
                    if item is not None
                }
            else:
                raise TypeError(
                    "expected must be a dict or list/tuple of ExpectedPort, "
                    f"got {type(expected)!r}"
                )
            if not expected_ports <= requested:
                raise ValueError(
                    "expected compares ports "
                    f"{sorted(expected_ports)} that were not requested on "
                    f"accepted tick {oldest.tick} (requested {sorted(requested)})"
                )
        transfer = await self.monitor.recv()
        self._response_count += 1
        response = (
            replace(CycleResponse.from_transfer(transfer), tick=oldest.tick)
            if decode
            else None
        )
        self.last_response = response
        self._pending.pop(0)
        prefix = oldest.matrix_prefix if matrix_prefix is None else matrix_prefix
        if response is not None and expected is not None:
            compare_cycle(
                expected,
                response,
                self.check,
                expected_multi_hit=expected_multi_hit,
                label_prefix=prefix,
            )
        elif response is not None and expected_multi_hit is not None:
            compare_cycle(
                {},
                response,
                self.check,
                expected_multi_hit=expected_multi_hit,
                label_prefix=prefix,
            )
        return response

    async def cycle(
        self,
        *,
        reads=None,
        write=None,
        sfence=None,
        csr=None,
        pf_clear=0,
        reset=0,
        extra=None,
        allow_write_sfence=False,
        expected=None,
        expected_multi_hit=None,
        matrix_prefix="",
        decode=True,
    ):
        """Issue one cycle and immediately return its sampled response."""
        if self._pending:
            raise RuntimeError(
                f"{len(self._pending)} accepted transaction(s) still need response(); "
                "drain them before issuing a combined cycle"
            )
        accepted = await self.issue(
            reads=reads,
            write=write,
            sfence=sfence,
            csr=csr,
            pf_clear=pf_clear,
            reset=reset,
            extra=extra,
            allow_write_sfence=allow_write_sfence,
            matrix_prefix=matrix_prefix,
        )
        return await self.response(
            accepted,
            expected=expected,
            expected_multi_hit=expected_multi_hit,
            matrix_prefix=matrix_prefix,
            decode=decode,
        )

    async def reset(self, *, idle_cycles=1):
        """Apply active-high asynchronous reset, release, and settle idle."""
        if self._pending:
            raise RuntimeError("drain pending accepted transactions before reset")
        await self.cycle(reset=1, decode=False)
        for _ in range(max(1, int(idle_cycles))):
            await self.cycle(reset=0, decode=False)
        self.csr = CsrContext()
        return None

    async def write(
        self,
        entry,
        *,
        csr=None,
        expected=None,
        expected_multi_hit=None,
        matrix_prefix="",
    ):
        """Apply one shared write-port request on its own rising edge."""
        return await self.cycle(
            write=entry,
            csr=csr,
            expected=expected,
            expected_multi_hit=expected_multi_hit,
            matrix_prefix=matrix_prefix,
        )

    async def read(
        self,
        port,
        request,
        *,
        csr=None,
        expected=None,
        expected_multi_hit=None,
        matrix_prefix="",
    ):
        """Issue one read request on ``port`` and return the cycle response."""
        return await self.cycle(
            reads={port: request},
            csr=csr,
            expected=expected,
            expected_multi_hit=expected_multi_hit,
            matrix_prefix=matrix_prefix,
        )

    async def read_ports(
        self,
        requests,
        *,
        csr=None,
        expected=None,
        expected_multi_hit=None,
        matrix_prefix="",
    ):
        """Issue up to three read requests concurrently and return the response."""
        return await self.cycle(
            reads=requests,
            csr=csr,
            expected=expected,
            expected_multi_hit=expected_multi_hit,
            matrix_prefix=matrix_prefix,
        )

    async def sfence(
        self,
        request=None,
        *,
        csr=None,
        expected=None,
        expected_multi_hit=None,
        matrix_prefix="",
    ):
        """Issue one sfence request; default is plain global rs1=rs2=1."""
        if request is None:
            request = SfenceRequest.plain_global()
        return await self.cycle(
            sfence=request,
            csr=csr,
            expected=expected,
            expected_multi_hit=expected_multi_hit,
            matrix_prefix=matrix_prefix,
        )

    async def finish(self):
        """Verify every accepted cycle has a consumed response and no debt remains."""
        if self._closed:
            raise RuntimeError("environment is already closed")
        if self._pending:
            ticks = [item.tick for item in self._pending]
            raise RuntimeError(
                f"unresolved accepted transactions at ticks {ticks}"
            )
        if self._cycle_count != self._response_count:
            raise RuntimeError(
                f"unbalanced cycles: driven={self._cycle_count} "
                f"sampled={self._response_count}"
            )
        return {
            "cycles": self._cycle_count,
            "responses": self._response_count,
            "outstanding": 0,
        }


__all__ = [
    "AcceptedTransaction",
    "CsrContext",
    "CycleResponse",
    "ExpectedPort",
    "ReadRequest",
    "SfenceRequest",
    "TlbCycleDriver",
    "TlbStorageEnv",
    "WriteEntry",
    "WidthReport",
]
