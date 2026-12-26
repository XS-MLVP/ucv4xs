from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_frontend.checker import check_outputs
from suites.soc.mbist.testbenches.mbist_pipe_frontend.model import Distribution
from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import Child, Command, Returns


@pytest.mark.parametrize("index", [0, 10, 14, 15, 30])
def test_detect_wrong_child(index):
    model = Distribution()
    model.advance(Command(230, request=True, write=True, address=1023, mask=511, data=(1 << 48) + 1), Returns())
    valid = model.observe(Returns())
    assert valid.children[15] == Child(230, 1, 1, 0, 1, 255, 0, 255, 1)
    assert valid.children[0] == Child(0, 1, 0, 0, 0, 0, 0, 3, (1 << 48) + 1)
    check_outputs(valid, valid, "control")
    children = list(valid.children)
    children[index] = replace(children[index], write=1 - children[index].write)
    with pytest.raises(AssertionError, match=f"child {index}"):
        check_outputs(valid, replace(valid, children=tuple(children)), "injected")


def test_corrupt_return_and_ack():
    model = Distribution()
    model.advance(Command(244, request=True, read=True), Returns())
    valid = model.observe(Returns(1, (0,) * 29 + (1 << 191, 0)))
    assert valid.data == 1 << 191 and valid.ack == 1
    for field in ("data", "ack"):
        with pytest.raises(AssertionError, match=field):
            check_outputs(valid, replace(valid, **{field: 0}), "injected")
