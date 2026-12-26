"""Independent output comparator for PTWFilterEntry_2.

The comparator consumes the same immutable ``OutputSnapshot`` that the
environment records for coverage sampling.  Comparisons follow the confirmed
contract in docs/spec/design/PTWFilterEntry_2.md:

  * ``valid`` and ``refill`` are always defined and compared.
  * ``bits_vpn``/``bits_s2xlate`` are only meaningful when ``valid=1``.
  * ``io_getGpa``/``io_fromHwPrefetch`` are only compared when ``refill=1``;
    the ``refill=0`` gating requirement is open (R-GETGPA-GATE), so it is
    reported as unproven rather than silently required to be zero.

Widths are checked separately so a clipped output is recorded as a missing-bit
gap while all observable bits are still compared; if the binding later exposes
the restored bits, the same compare path automatically compares them in full.
"""

from dataclasses import dataclass

from toffee import Scoreboard

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.model import ExpectedOutput
from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent.transactions import OutputSnapshot


SPEC_OUTPUT_WIDTHS = {
    "ptw_req_0_valid": 1,
    "ptw_req_0_vpn": 38,
    "ptw_req_0_s2xlate": 2,
    "refill": 1,
    "getGpa": 1,
    "fromHwPrefetch": 1,
}


def default_check(name, expected, actual):
    """Compare one field value through Toffee's Scoreboard."""
    Scoreboard(f"PTWFilterEntry_2.{name}").check(expected=expected, actual=actual)


@dataclass(frozen=True)
class ComparisonRecord:
    field: str
    expected: int
    actual: int
    compared: bool


class OutputComparator:
    """Compare independent expected outputs against an immutable snapshot."""

    def __init__(self, check_fn=None):
        self.check_fn = check_fn or default_check

    def width_gaps(self, snapshot: OutputSnapshot):
        """Return missing/extra bit report separately from value comparison."""
        gaps = []
        for port, spec_width in SPEC_OUTPUT_WIDTHS.items():
            actual_width = snapshot.widths.get(port)
            if actual_width != spec_width:
                gaps.append(
                    {
                        "port": port,
                        "spec_width": spec_width,
                        "actual_width": actual_width,
                    }
                )
        return gaps

    def check_widths(self, snapshot: OutputSnapshot, check_fn=None):
        """Compare each output width with the specification width."""
        check = check_fn or self.check_fn
        for port, spec_width in SPEC_OUTPUT_WIDTHS.items():
            actual_width = snapshot.widths.get(port)
            check(f"width.{port}", spec_width, actual_width)

    def compare(self, expected: ExpectedOutput, actual: OutputSnapshot, *, check_fn=None):
        """Compare every contract-defined field; return the full record list."""
        check = check_fn or self.check_fn
        records = []
        mask_vpn = (1 << min(actual.widths.get("ptw_req_0_vpn", 38), 38)) - 1
        mask_s2 = (1 << min(actual.widths.get("ptw_req_0_s2xlate", 2), 2)) - 1
        mask_valid = (1 << min(actual.widths.get("ptw_req_0_valid", 1), 1)) - 1
        mask_refill = (1 << min(actual.widths.get("refill", 1), 1)) - 1
        mask_gpa = (1 << min(actual.widths.get("getGpa", 1), 1)) - 1
        mask_pref = (1 << min(actual.widths.get("fromHwPrefetch", 1), 1)) - 1

        def compare_field(name, exp, act, mask, compared=True):
            records.append(ComparisonRecord(name, exp, act, compared))
            if compared:
                check(name, exp & mask, act & mask)

        compare_field("valid", expected.valid, actual.valid, mask_valid)
        compare_field("refill", expected.refill, actual.refill, mask_refill)
        compare_field(
            "vpn",
            expected.vpn,
            actual.vpn,
            mask_vpn,
            compared=expected.compare_vpn,
        )
        compare_field(
            "s2xlate",
            expected.s2xlate,
            actual.s2xlate,
            mask_s2,
            compared=expected.compare_vpn,
        )
        compare_field(
            "getGpa",
            expected.getGpa,
            actual.getGpa,
            mask_gpa,
            compared=expected.compare_attr,
        )
        compare_field(
            "fromHwPrefetch",
            expected.fromHwPrefetch,
            actual.fromHwPrefetch,
            mask_pref,
            compared=expected.compare_attr,
        )
        return records
