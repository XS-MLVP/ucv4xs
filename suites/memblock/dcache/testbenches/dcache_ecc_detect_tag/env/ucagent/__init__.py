"""Test environment package for DCacheEccDetect_160."""

from toffee import CombStable, Execution, XCommClockBackend

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.checker.ucagent import check_flags, check_mask
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model.ucagent import decode
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.transactions.ucagent import EccRequest, EccResponse

from .bundle import (
    SPEC_INPUT_WIDTHS,
    SPEC_OUTPUT_WIDTHS,
    SPEC_WIDTHS,
    EccDetectBundle,
)

__all__ = [
    "SPEC_INPUT_WIDTHS",
    "SPEC_OUTPUT_WIDTHS",
    "SPEC_WIDTHS",
    "EccDetectBundle",
    "EccRequest",
    "EccResponse",
    "EccDetectEnv",
]


class EccDetectEnv:
    """Drive one combinational transaction, sample all outputs and compare."""

    def __init__(self, dut, ut_check):
        self.dut = dut
        self.check = ut_check
        self.bundle = EccDetectBundle(dut)
        self.bundle.assert_spec_widths()
        self._outstanding = 0

    def request(self, *, encoded, valid):
        """Build a validated request; unknown or missing fields fail here."""
        return EccRequest(encoded=encoded, valid=valid)

    def check_snapshot(
        self,
        encoded,
        valid,
        actual,
        *,
        flags_id,
        mask_id,
        expected=None,
    ):
        """Compare a captured snapshot using the independent model."""
        if expected is None:
            expected = decode(encoded, valid)
        check_flags(self.check, flags_id, expected, actual)
        check_mask(self.check, mask_id, expected, actual)

    async def execute(
        self,
        request,
        *,
        flags_id,
        mask_id,
        coverage_sampler=None,
    ):
        """Submit one request, sample the combinational response, and compare."""
        if not isinstance(request, EccRequest):
            raise TypeError("request must be an EccRequest")
        expected = decode(request.encoded, request.valid)
        self._outstanding += 1
        backend = XCommClockBackend(self.dut)
        try:
            async with Execution(backend):
                self.bundle.drive(request.encoded, request.valid)
                await CombStable()
                actual = self.bundle.sample()
                response = EccResponse(
                    request=request,
                    expected=expected,
                    io_errorMask=actual["io_errorMask"],
                    io_correctable=actual["io_correctable"],
                    io_uncorrectable=actual["io_uncorrectable"],
                    widths=dict(self.bundle.observed_widths),
                )
                if coverage_sampler is not None:
                    coverage_sampler(response.actual())
                self.check_snapshot(
                    request.encoded,
                    request.valid,
                    response.actual(),
                    flags_id=flags_id,
                    mask_id=mask_id,
                    expected=expected,
                )
                return response
        finally:
            self._outstanding -= 1
            backend.close()

    async def verify(
        self,
        encoded,
        valid,
        *,
        flags_id,
        mask_id,
        coverage_sampler=None,
    ):
        """Backward-compatible wrapper returning the sampled output mapping."""
        response = await self.execute(
            self.request(encoded=encoded, valid=valid),
            flags_id=flags_id,
            mask_id=mask_id,
            coverage_sampler=coverage_sampler,
        )
        return response.actual()

    def finish(self):
        """Report that the stateless combinational DUT has no outstanding work."""
        return {"outstanding": self._outstanding}
