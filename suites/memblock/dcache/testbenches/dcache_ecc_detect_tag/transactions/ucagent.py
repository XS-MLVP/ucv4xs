"""Public transaction types for DCacheEccDetect_160."""

from dataclasses import dataclass

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model.ucagent import EccResult

ENCODED_WIDTH = 43
VALID_WIDTH = 1


@dataclass(frozen=True)
class EccRequest:
    """One combinational request to the ECC detector."""

    encoded: int
    valid: int

    def __post_init__(self):
        if type(self.encoded) is not int:
            raise TypeError("encoded must be an int")
        if not 0 <= self.encoded < (1 << ENCODED_WIDTH):
            raise ValueError(f"encoded out of range: {self.encoded!r}")
        if type(self.valid) is not int:
            raise TypeError("valid must be an int")
        if self.valid not in (0, 1):
            raise ValueError(f"valid must be 0 or 1: {self.valid!r}")


@dataclass(frozen=True)
class EccResponse:
    """Immutable sampled result together with the independent expectation."""

    request: EccRequest
    expected: EccResult
    io_errorMask: int
    io_correctable: int
    io_uncorrectable: int
    widths: dict

    def actual(self):
        return {
            "io_errorMask": self.io_errorMask,
            "io_correctable": self.io_correctable,
            "io_uncorrectable": self.io_uncorrectable,
        }

    def width(self, name):
        try:
            return self.widths[name]
        except KeyError as exc:
            raise KeyError(f"unknown port name: {name!r}") from exc
