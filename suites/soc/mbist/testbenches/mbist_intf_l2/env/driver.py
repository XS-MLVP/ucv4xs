"""Drive a complete input vector on the claimed native bundle."""

from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import MbistLevels


class WindowDriver:
    def __init__(self, bundle):
        self._bundle = bundle

    def claim(self):
        return self._bundle.claim_inputs("MBIST window driver")

    @staticmethod
    def drive(inputs, levels: MbistLevels):
        # AsImmWrite is configured by native_dut before its initial evaluation.
        inputs.drive(levels.as_fields())
