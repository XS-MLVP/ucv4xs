"""Inferred structural oracle for the current two-state MbistIntfL2 leaf."""

from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import MbistLevels


def expected_outputs(levels: MbistLevels) -> dict[str, int]:
    """Project frozen levels onto corresponding logical outputs in P-SELECT through P-RETURN.

    The projection is grounded in the registered verification spec and its
    same-source RTL line mapping. It takes no simulator state as input.
    """
    return levels.as_fields()
