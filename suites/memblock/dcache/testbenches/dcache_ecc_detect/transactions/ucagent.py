from dataclasses import dataclass


SPEC_INPUT_WIDTHS = {"encoded": 22, "valid": 1}
SPEC_OUTPUT_WIDTHS = {"error_mask": 16, "correctable": 1, "uncorrectable": 1}


@dataclass(frozen=True)
class EccRequest:
    encoded: int
    valid: int = 1

    def __post_init__(self):
        if type(self.encoded) is not int or not 0 <= self.encoded < (1 << 22):
            raise ValueError(f"encoded out of 22-bit range: {self.encoded!r}")
        if type(self.valid) is not int or self.valid not in (0, 1):
            raise ValueError(f"valid must be 0 or 1: {self.valid!r}")


@dataclass(frozen=True)
class EccResponse:
    error_mask: int
    correctable: int
    uncorrectable: int
    widths: tuple = (16, 1, 1)

    def as_tuple(self):
        return (self.error_mask, self.correctable, self.uncorrectable)
