from dataclasses import replace

import pytest

from suites.soc.aia.testbenches.imsic.checker import check_response
from suites.soc.aia.testbenches.imsic.model import InterruptFiles
from suites.soc.aia.testbenches.imsic.transactions import Access, Response


@pytest.mark.parametrize("field", ["valid", "data", "illegal", "pending", "top", "ack"])
def test_response_corruption(field):
    files = InterruptFiles()
    for address, value in ((0x70, 1), (0x84, 3), (0xC4, 3)):
        files.cycle(Access(address, operation=1, data=value))
    request = Access(0x84)
    expected = files.cycle(request)
    control = Response(1, 3, 0, 1, (0x800080, 0, 0), 0)
    check_response(request, expected, control)
    fault = (0, 0x800080, 0) if field == "top" else getattr(control, field) ^ 1
    with pytest.raises(AssertionError, match=field):
        check_response(request, expected, replace(control, **{field: fault}))
