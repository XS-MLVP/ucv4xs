from itertools import product

import pytest

from suites.soc.mbist.testbenches.mbist_intf_frontend.transactions import Transfer, WIDTHS


def test_smoke(mbist_intf_frontend):
    exchange = mbist_intf_frontend.exchange
    write = Transfer(array=0xAB, request=1, write=1, mask=(1 << 75) | 7,
                     write_address=0x312, write_data=(1 << 191) | 0xCAFE)
    assert exchange(write) == write
    read = Transfer(array=4, request=1, read=1, read_address=0x289,
                    acknowledge=1, read_data=(1 << 190) | 0x1234)
    assert exchange(read) == read
    assert exchange(Transfer()) == Transfer()


def test_control_cross(mbist_intf_frontend):
    for request, ack, broadcast, read, write in product((0, 1), repeat=5):
        mbist_intf_frontend.exchange(Transfer(
            array=0x91, broadcast=broadcast, request=request, write=write, mask=0xA55A,
            write_address=0x155, write_data=(1 << 129) | 0xAB, read=read, read_address=0x2AA,
            acknowledge=ack, read_data=(1 << 127) | 0xCD,
        ))
    mbist_intf_frontend.require_all_controls()


@pytest.mark.parametrize("background", [0, 1])
def test_walk_each_bit_in_both_directions(mbist_intf_frontend, background):
    base = {name: ((1 << width) - 1) * background for name, width in WIDTHS.items()}
    mbist_intf_frontend.exchange(Transfer(**base))
    for name, width in WIDTHS.items():
        for bit in range(width):
            values = {**base, name: base[name] ^ (1 << bit)}
            mbist_intf_frontend.exchange(Transfer(**values))
    mbist_intf_frontend.exchange(Transfer(**base))
