from toffee import CombStable

from suites.memblock.dcache.testbenches.dcache_ecc_detect.model import ucagent as model
from suites.memblock.dcache.testbenches.dcache_ecc_detect.env.ucagent.bundle import PortBundle
from suites.memblock.dcache.testbenches.dcache_ecc_detect.env.ucagent.driver import CombinationalDriver
from suites.memblock.dcache.testbenches.dcache_ecc_detect.env.ucagent.monitor import OutputMonitor
from suites.memblock.dcache.testbenches.dcache_ecc_detect.transactions.ucagent import EccRequest, EccResponse


_UNSET = object()


class Environment:
    """Public transaction interface for the combinational ECC detector.

    A combinational transaction has no clock, ready/valid handshake, reset or
    backpressure: driving a valid request is immediately accepted, and the
    first stable output snapshot is that request's response. The counters make
    offered, accepted, completed and outstanding obligations explicit.
    """

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self.port_bundle = PortBundle(dut)
        self.inputs = self.port_bundle.inputs
        self.outputs = self.port_bundle.outputs
        self.driver = CombinationalDriver(self.inputs)
        self.monitor = OutputMonitor(self.port_bundle)
        self.offered = 0
        self.accepted = 0
        self.completed = 0
        self.cancelled = 0

    def _coerce_request(self, request, encoded, valid, unknown):
        if unknown:
            names = ", ".join(sorted(unknown))
            raise TypeError(f"unknown request field(s): {names}")
        if request is not None:
            if encoded is not None or valid is not _UNSET:
                raise TypeError(
                    "provide either request or encoded/valid fields, not both"
                )
            if not isinstance(request, EccRequest):
                raise TypeError(f"expected EccRequest, got {type(request).__name__}")
            return request
        if encoded is None:
            raise TypeError("missing required request field: encoded")
        return EccRequest(
            encoded=encoded,
            valid=1 if valid is _UNSET else valid,
        )

    async def _execute(self, request):
        self.offered += 1
        self.driver.drive(request)
        await CombStable()
        self.accepted += 1
        response = self.monitor.sample()
        self.completed += 1
        return response

    async def observe(self, encoded=None, valid=1, **unknown):
        if unknown:
            names = ", ".join(sorted(unknown))
            raise TypeError(f"unknown request field(s): {names}")
        if encoded is None:
            raise TypeError("missing required request field: encoded")
        return await self._execute(EccRequest(encoded=encoded, valid=valid))

    async def offer(self, request=None, *, encoded=None, valid=_UNSET, **unknown):
        request = self._coerce_request(request, encoded, valid, unknown)
        return await self._execute(request)

    async def send(self, request=None, *, encoded=None, valid=_UNSET, **unknown):
        request = self._coerce_request(request, encoded, valid, unknown)
        return await self._execute(request)

    async def check(
        self,
        matrix_id,
        encoded=None,
        valid=_UNSET,
        on_observed=None,
        *,
        request=None,
        **unknown,
    ):
        request = self._coerce_request(request, encoded, valid, unknown)
        response = await self._execute(request)
        expected = model.decode(encoded=request.encoded, valid=request.valid)
        if on_observed is not None:
            on_observed(request.encoded, request.valid, response)
        if self.ut_check is None:
            raise RuntimeError("Environment requires ut_check for comparison")
        self.ut_check(matrix_id, expected=expected, actual=response.as_tuple())
        return response

    async def finish(self):
        outstanding = self.offered - self.completed
        if self.accepted != self.completed or outstanding != 0 or self.cancelled != 0:
            raise AssertionError(
                "unsettled transactions: "
                f"offered={self.offered}, accepted={self.accepted}, "
                f"completed={self.completed}, cancelled={self.cancelled}, "
                f"outstanding={outstanding}"
            )
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "outstanding": outstanding,
        }
