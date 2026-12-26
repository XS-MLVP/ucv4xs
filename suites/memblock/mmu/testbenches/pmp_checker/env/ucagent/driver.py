"""Unique combinational input driver for the PMPChecker test environment.

PMPChecker has no clock, reset, valid/ready handshake or output backpressure.
A stable input group is therefore written immediately to every input pin by
this single driver.  Ownership is claimed exactly once; a second claim or an
incomplete/out-of-range drive raises before touching the DUT.
"""

from __future__ import annotations

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.bundle import input_widths


class DriverError(RuntimeError):
    """Raised when driver ownership or input values violate the contract."""


class PMPDriver:
    """Own, validate and write the complete PMPChecker input Bundle."""

    def __init__(self, inputs):
        self._inputs = inputs
        self._widths = input_widths()
        self._claimed_by = None

    @property
    def claimed_by(self):
        return self._claimed_by

    def claim(self, owner="env"):
        """Claim exclusive ownership of all input pins."""
        if not owner:
            raise DriverError("owner must be a non-empty string")
        if self._claimed_by is not None:
            raise DriverError(
                f"PMPChecker input bundle already claimed by {self._claimed_by!r}"
            )
        self._claimed_by = owner
        for pin in self._inputs.values():
            pin.AsImmWrite()

    def release(self, owner=None):
        """Release ownership; only the current owner may release it."""
        if self._claimed_by is None:
            return
        if owner is not None and owner != self._claimed_by:
            raise DriverError(
                f"release by {owner!r} does not own input bundle ({self._claimed_by!r})"
            )
        self._claimed_by = None

    def validate(self, values):
        """Validate a complete input mapping before writing any pin."""
        if not isinstance(values, dict):
            raise DriverError("input values must be a complete dict")
        expected = set(self._widths)
        provided = set(values)
        missing = sorted(expected - provided)
        extra = sorted(provided - expected)
        if missing or extra:
            raise DriverError(
                f"input shape mismatch: missing={missing[:8]} extra={extra[:8]}"
            )
        for name, value in values.items():
            if type(value) is not int:
                raise DriverError(f"input {name!r} must be int, got {value!r}")
            width = self._widths[name]
            if not 0 <= value < (1 << width):
                raise DriverError(
                    f"input {name!r}={value!r} does not fit {width} bits"
                )

    def drive(self, values):
        """Write one complete stable input group to the real DUT pins."""
        if self._claimed_by is None:
            raise DriverError("input bundle must be claimed before driving")
        self.validate(values)
        self._inputs.drive(values)
